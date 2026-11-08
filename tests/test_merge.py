"""MR 21: shard planning by measured throughput, and the merge checks. No model.

Shards are built with MR 11's run_batch and a scripted extract over dev-subset rows; the 240-item test case uses test
item_ids only (no text, no labels), with score.py's EMPTY record per item.
"""
import datetime as dt
import importlib.util
import json

import pytest

from pipeline.batch import RunKeys, run_batch
from s2d.io import REPO, read_jsonl, sha256_file, write_jsonl
from s2d.models import ASPECTS
from s2d.split import load_dev
from s2d.writer import fallback_record


def _load(name):
    spec = importlib.util.spec_from_file_location(name, REPO / f"scripts/runs/{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


shard = _load("shard")
merge = _load("merge_predictions")

DEV = load_dev()
DEV_ORDER = [r["item_id"] for r in read_jsonl(REPO / "data/dev_subset.jsonl")]
TEST_ORDER = [r["item_id"] for r in read_jsonl(REPO / "data/official/data/test_inputs.jsonl")]
KEYS = RunKeys("p" * 64, "c" * 64, "m" * 64, "g" * 64, (("RULING_1", True),))


def extract(row):
    off = {"item_id": row["item_id"], "signal_type": "efficacy", "actionable": "no", **{a: None for a in ASPECTS}}
    return {"item_id": row["item_id"], "status": "ok", "error_state": None, "official": off, "n_chunks": 1,
            "calls": [], "notes": []}


def make_shard(tmp_path, name, rows, keys=KEYS, host=None, backend="replay", items_sha="i" * 64):
    work, out = tmp_path / f"work-{name}", tmp_path / f"{name}.jsonl"
    res = run_batch(rows, extract, keys, out, work, 2, host=host or name)
    meta = {"out": str(out), "predictions_sha256": sha256_file(out), "keys": keys.view(), "backend": backend,
            "items_sha256": items_sha, "fallback_ids": res.fallback_ids, "throughput": res.throughput,
            "n_items": len(rows)}
    (work / "meta.json").write_text(json.dumps(meta))
    return work


def run_merge(tmp_path, works, expect="dev_subset", **kw):
    argv = [*sum((["--shard", str(w)] for w in works), []), "--expect", expect,
            "--out", str(tmp_path / "merged.jsonl"), "--run-dir", str(tmp_path / "run")]
    return merge.main(argv)


def two_dev_shards(tmp_path, **kw):
    a, b = DEV[:20], DEV[20:]
    return [make_shard(tmp_path, "m1", a), make_shard(tmp_path, "air", b, **kw)]


# ---------- shard plan ----------
def test_allocation_follows_measured_throughput_not_an_even_split():
    ids = [f"X-{i:04d}" for i in range(300)]
    alloc = shard.allocate(ids, {"m1": 1200.0, "air": 600.0, "air2": 300.0})
    assert {h: len(v) for h, v in alloc.items()} == {"m1": 171, "air": 86, "air2": 43}
    assert sorted(sum(alloc.values(), [])) == sorted(ids)               # disjoint and complete


def test_allocation_interleaves_so_long_items_spread():
    alloc = shard.allocate([f"X-{i}" for i in range(6)], {"a": 1.0, "b": 1.0})
    assert alloc == {"a": ["X-0", "X-2", "X-4"], "b": ["X-1", "X-3", "X-5"]}


def test_host_without_measured_rate_gets_nothing_and_no_rates_is_refused():
    assert set(shard.allocate(["A", "B"], {"m1": 10.0, "air": 0})) == {"m1"}
    with pytest.raises(ValueError):
        shard.allocate(["A"], {"air": 0})
    with pytest.raises(ValueError):
        shard.allocate(["A", "A"], {"m1": 1.0})


def test_plan_records_counts_and_finish_times(tmp_path):
    p = shard.plan([f"X-{i}" for i in range(300)], {"m1": 1200.0, "air": 600.0}, {"m1": "t", "air": "r"},
                   "scoring", "f", "s", dt.datetime(2026, 11, 8, 2, 0))
    assert p["hosts"]["m1"]["items"] == 200 and p["hosts"]["air"]["items"] == 100
    assert p["hosts"]["m1"]["estimated_finish"] == "2026-11-08T02:10"
    assert p["estimated_hours"] == round(100 / 600, 3) and p["workload"] == "scoring"


def test_shard_cli_reads_rate_from_throughput_json(tmp_path):
    tp = tmp_path / "throughput.json"
    tp.write_text(json.dumps({"by_host": {"m1": {"items_per_hour": 1207.9}}}))
    rc = shard.main(["--items", "data/dev_subset.jsonl", "--workload", "scoring", "--throughput", f"m1={tp}",
                     "--rate", "air=400", "--plan-dir", str(tmp_path / "plan"), "--start", "2026-11-08T02:00"])
    assert rc == 0
    p = json.loads((tmp_path / "plan/plan.json").read_text())
    got = (tmp_path / "plan/m1.ids").read_text().split() + (tmp_path / "plan/air.ids").read_text().split()
    assert sorted(got) == sorted(DEV_ORDER) and p["hosts"]["m1"]["items"] > p["hosts"]["air"]["items"]
    assert p["hosts"]["air"]["rate_source"].startswith("--rate")
    assert shard.main(["--items", "data/dev_subset.jsonl", "--workload", "x", "--throughput", f"air={tp}",
                       "--plan-dir", str(tmp_path / "p2")]) == 2                    # no measured rate for air


# ---------- merge: accept ----------
def test_merge_accepts_consistent_complete_shards_in_input_order(tmp_path):
    assert run_merge(tmp_path, two_dev_shards(tmp_path)) == 0
    merged = read_jsonl(tmp_path / "merged.jsonl")
    assert [r["item_id"] for r in merged] == DEV_ORDER
    m = json.loads((tmp_path / "run/manifest.json").read_text())
    assert m["scored"] is False and m["merge"]["ids_equal_expected"] and m["merge"]["submittable"]
    assert m["time_cost"]["throughput_kind"] == "multi_machine_shards" and set(m["time_cost"]["by_host"]) == {
        "m1", "air"}
    assert {"code_config", "model_runtime", "data_scoring", "time_cost"} <= set(m)


def test_single_machine_throughput_is_labelled_separately(tmp_path):
    w = [make_shard(tmp_path, "a", DEV[:20], host="m1"), make_shard(tmp_path, "b", DEV[20:], host="m1")]
    assert run_merge(tmp_path, w) == 0
    assert json.loads((tmp_path / "run/manifest.json").read_text())["time_cost"]["throughput_kind"] == \
        "single_machine"


def test_merged_test_set_is_240_ids_equal_to_inputs_and_schema_valid(tmp_path):
    works = []
    for n, part in enumerate((TEST_ORDER[:150], TEST_ORDER[150:])):
        out = tmp_path / f"t{n}.jsonl"
        write_jsonl(out, [fallback_record(i) for i in part])
        work = tmp_path / f"wt{n}"
        work.mkdir()
        (work / "meta.json").write_text(json.dumps({
            "out": str(out), "predictions_sha256": sha256_file(out), "keys": KEYS.view(), "backend": "replay",
            "items_sha256": "i" * 64, "fallback_ids": [], "throughput": {"by_host": {f"h{n}": {}}}}))
        works.append(work)
    assert run_merge(tmp_path, works, expect="test") == 0
    merged = read_jsonl(tmp_path / "merged.jsonl")
    assert len(merged) == 240 and [r["item_id"] for r in merged] == TEST_ORDER
    assert json.loads((tmp_path / "run/manifest.json").read_text())["merge"]["validation_problems"] == []


# ---------- merge: refuse ----------
def assert_refused(tmp_path, works, capsys, match, expect="dev_subset"):
    assert run_merge(tmp_path, works, expect=expect) == 2
    assert match in capsys.readouterr().err
    assert not (tmp_path / "merged.jsonl").exists() and not (tmp_path / "run").exists()


def test_duplicate_id_across_shards_is_refused(tmp_path, capsys):
    w = [make_shard(tmp_path, "m1", DEV[:21]), make_shard(tmp_path, "air", DEV[20:])]
    assert_refused(tmp_path, w, capsys, f"duplicate item_id {DEV[20]['item_id']}")


def test_duplicate_id_inside_one_shard_is_refused(tmp_path, capsys):
    w = two_dev_shards(tmp_path)
    meta = json.loads((w[1] / "meta.json").read_text())
    rows = read_jsonl(meta["out"])
    write_jsonl(meta["out"], rows + rows[:1])
    meta["predictions_sha256"] = sha256_file(meta["out"])
    (w[1] / "meta.json").write_text(json.dumps(meta))
    assert_refused(tmp_path, w, capsys, "twice in")


def test_missing_id_is_refused(tmp_path, capsys):
    w = [make_shard(tmp_path, "m1", DEV[:20]), make_shard(tmp_path, "air", DEV[21:])]
    assert_refused(tmp_path, w, capsys, "missing from all shards")


def test_unexpected_id_is_refused(tmp_path, capsys):
    assert_refused(tmp_path, two_dev_shards(tmp_path), capsys, "not in the expected set", expect="test")


@pytest.mark.parametrize("field", ["prompt_sha256", "chunk_prompt_sha256", "model_sha256", "config_sha256",
                                   "rulings"])
def test_hash_mismatch_between_shards_is_refused(tmp_path, capsys, field):
    vals = {"prompt_sha256": "q" * 64, "chunk_prompt_sha256": "d" * 64, "model_sha256": "n" * 64,
            "config_sha256": "h" * 64, "rulings": (("RULING_1", False),)}
    other = RunKeys(**{**KEYS.__dict__, field: vals[field]})
    assert_refused(tmp_path, two_dev_shards(tmp_path, keys=other), capsys, f"{field} differs")


def test_different_input_file_or_backend_is_refused(tmp_path, capsys):
    assert_refused(tmp_path, two_dev_shards(tmp_path, items_sha="j" * 64), capsys, "items_sha256 differs")


def test_shard_file_edited_after_run_is_refused(tmp_path, capsys):
    w = two_dev_shards(tmp_path)
    out = json.loads((w[0] / "meta.json").read_text())["out"]
    rows = read_jsonl(out)
    rows[0]["signal_type"] = "safety"
    write_jsonl(out, rows)
    assert_refused(tmp_path, w, capsys, "changed after the run")


def test_unfinished_shard_is_refused(tmp_path, capsys):
    w = two_dev_shards(tmp_path)
    (w[1] / "meta.json").unlink()
    assert_refused(tmp_path, w, capsys, "no meta.json")


def test_schema_invalid_line_is_refused(tmp_path, capsys):
    w = two_dev_shards(tmp_path)
    meta = json.loads((w[0] / "meta.json").read_text())
    rows = read_jsonl(meta["out"])
    rows[0]["signal_type"] = "not_a_signal"
    write_jsonl(meta["out"], rows)
    meta["predictions_sha256"] = sha256_file(meta["out"])
    (w[0] / "meta.json").write_text(json.dumps(meta))
    assert_refused(tmp_path, w, capsys, "schema")


def test_fallback_over_cap_is_written_but_not_submittable(tmp_path):
    w = two_dev_shards(tmp_path)
    meta = json.loads((w[0] / "meta.json").read_text())
    meta["fallback_ids"] = [r["item_id"] for r in DEV[:5]]               # 5/39 > 2 %
    (w[0] / "meta.json").write_text(json.dumps(meta))
    assert run_merge(tmp_path, w) == 3
    assert json.loads((tmp_path / "run/manifest.json").read_text())["merge"]["submittable"] is False
