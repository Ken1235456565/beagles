"""MR 11: resumable batch runner, retries, cache key, throughput log. No model: scripted extract or replay.

Fixture rows come from the dev subset only.
"""
import json
import subprocess

import pytest

from pipeline import batch
from pipeline.batch import BatchError, Journal, RunKeys, extract_with_retries, run_batch
from s2d.io import REPO, read_jsonl
from s2d.models import ASPECTS
from s2d.split import load_dev
from s2d.writer import fallback_record

DEV = load_dev()
ROWS = DEV[:6]
IDS = [r["item_id"] for r in ROWS]
KEYS = RunKeys("p" * 64, "c" * 64, "m" * 64, "g" * 64, (("RULING_1", True),))
RECORDING = REPO / "tests/recordings/replay_basic.json"
RECORDED = ["CT-0003", "FDA-0005", "NW-0007"]


def official(iid):
    return {"item_id": iid, "signal_type": "efficacy", "actionable": "yes", **{a: None for a in ASPECTS}}


class Fake:
    """extract(row): fails the first fails[id] attempts, raises interrupt_at's KeyboardInterrupt, counts calls."""

    def __init__(self, fails=None, interrupt_at=None, chunks=None):
        self.fails, self.interrupt_at, self.chunks = dict(fails or {}), interrupt_at, chunks or {}
        self.calls: dict[str, int] = {}

    def __call__(self, row):
        iid = row["item_id"]
        if iid == self.interrupt_at:
            self.interrupt_at = None
            raise KeyboardInterrupt
        n = self.calls[iid] = self.calls.get(iid, 0) + 1
        base = {"item_id": iid, "calls": [{"key": iid}], "n_chunks": self.chunks.get(iid, 1), "notes": []}
        if n <= self.fails.get(iid, 0):
            return {**base, "status": "error", "error_state": f"invalid_json (attempt {n})", "official": None}
        return {**base, "status": "ok", "error_state": None, "official": official(iid)}


def run(tmp_path, fake, rows=ROWS, keys=KEYS, retries=2, host="m1", **kw):
    return run_batch(rows, fake, keys, tmp_path / "pred.jsonl", tmp_path / "work", retries, host=host, **kw)


# ---------- resume ----------
def test_interrupted_run_resumes_without_reprocessing_and_matches_one_shot(tmp_path):
    one = tmp_path / "one"
    run(one, Fake())
    once = (one / "pred.jsonl").read_text()

    fake = Fake(interrupt_at=IDS[3])
    with pytest.raises(KeyboardInterrupt):
        run(tmp_path, fake)
    assert not (tmp_path / "pred.jsonl").exists()                  # nothing scored from a half run
    assert [e["item_id"] for e in Journal(tmp_path / "work/journal.jsonl").entries] == IDS[:3]
    res = run(tmp_path, fake)
    assert res.n_reused == 3 and res.n_processed == 3
    assert all(fake.calls[i] == 1 for i in IDS)                    # done IDs never re-run
    assert (tmp_path / "pred.jsonl").read_text() == once           # same ID set and lines as one shot
    assert [r["item_id"] for r in read_jsonl(tmp_path / "pred.jsonl")] == IDS


def test_torn_last_journal_line_is_dropped_and_that_item_reruns(tmp_path):
    fake = Fake(interrupt_at=IDS[2])
    with pytest.raises(KeyboardInterrupt):
        run(tmp_path, fake)
    jp = tmp_path / "work/journal.jsonl"
    full = json.dumps({"v": 1, "item_id": IDS[2], "cache_key": KEYS.cache_key(ROWS[2]), "host": "m1",
                       "record": {}})
    with open(jp, "a", encoding="utf-8") as f:                    # power cut halfway through writing item 3
        f.write(full[: len(full) // 2])
    res = run(tmp_path, fake)
    assert res.journal_dropped_bytes == len(full) // 2
    assert fake.calls[IDS[2]] == 1 and res.n_processed == 4
    for line in jp.read_text().splitlines():                       # no half record anywhere
        json.loads(line)
    internal = read_jsonl(tmp_path / "work/internal.jsonl")
    assert [r["item_id"] for r in internal] == IDS and all(r["status"] == "ok" for r in internal)
    assert not list((tmp_path / "work").glob(".*.tmp")) and not list(tmp_path.glob(".*.tmp"))


def test_unparseable_last_line_with_newline_is_also_dropped(tmp_path):
    run(tmp_path, Fake(), rows=ROWS[:2])
    jp = tmp_path / "work/journal.jsonl"
    with open(jp, "a") as f:
        f.write('{"v": 1, "item_id": "x", "rec\n')
    j = Journal(jp)
    assert len(j.entries) == 2 and j.dropped_bytes > 0
    assert jp.read_text().count("\n") == 2


# ---------- cache key ----------
@pytest.mark.parametrize("field", ["prompt_sha256", "chunk_prompt_sha256", "model_sha256", "config_sha256",
                                   "rulings"])
def test_changed_prompt_model_or_config_is_not_reused(tmp_path, field):
    run(tmp_path, Fake())
    changed = RunKeys(**{**KEYS.__dict__, field: (("RULING_1", False),) if field == "rulings" else "x" * 64})
    fake = Fake()
    res = run(tmp_path, fake, keys=changed)
    assert res.n_reused == 0 and res.n_processed == len(IDS) and all(fake.calls[i] == 1 for i in IDS)
    again = Fake()
    res = run(tmp_path, again, keys=changed)                       # same keys again -> reused
    assert res.n_reused == len(IDS) and again.calls == {}


def test_changed_input_reruns_only_that_item(tmp_path):
    run(tmp_path, Fake())
    rows = [dict(r) for r in ROWS]
    rows[1]["title"] = (rows[1].get("title") or "") + " (corrected)"
    fake = Fake()
    res = run(tmp_path, fake, rows=rows)
    assert fake.calls == {IDS[1]: 1} and res.n_reused == len(IDS) - 1


# ---------- retries ----------
@pytest.mark.parametrize("fails,status,attempts", [(0, "ok", 1), (1, "ok", 2), (2, "ok", 3), (3, "error", 3)])
def test_retry_cap_states(fails, status, attempts):
    fake = Fake(fails={IDS[0]: fails})
    rec = extract_with_retries(ROWS[0], fake, max_retries=2)
    assert rec["status"] == status and rec["n_attempts"] == attempts == fake.calls[IDS[0]]
    assert rec["retries"] == attempts - 1 and rec["retry_exhausted"] == (status == "error")
    assert rec["n_model_calls"] == attempts
    assert [a["status"] for a in rec["attempts"]] == ["error"] * min(fails, 3) + ["ok"] * (status == "ok")
    if status == "error":
        assert rec["official"] is None and "attempt 3" in rec["error_state"]


def test_zero_retries_means_one_attempt():
    fake = Fake(fails={IDS[0]: 1})
    assert extract_with_retries(ROWS[0], fake, max_retries=0)["n_attempts"] == 1
    with pytest.raises(ValueError):
        extract_with_retries(ROWS[0], fake, max_retries=-1)


def test_exhausted_item_gets_empty_record_and_failure_entry_and_ids_stay_complete(tmp_path):
    res = run(tmp_path, Fake(fails={IDS[2]: 9, IDS[4]: 2}))
    lines = read_jsonl(tmp_path / "pred.jsonl")
    assert [l["item_id"] for l in lines] == IDS                    # output ID set == input ID set
    assert lines[2] == fallback_record(IDS[2])                     # score.py EMPTY (MR-REVIEW-001 R2)
    assert lines[4] == official(IDS[4])                            # last allowed retry succeeded
    assert res.fallback_ids == [IDS[2]]
    fails = read_jsonl(tmp_path / "work/failures.jsonl")
    assert [f["item_id"] for f in fails] == [IDS[2]] and fails[0]["n_attempts"] == 3
    internal = {r["item_id"]: r for r in read_jsonl(tmp_path / "work/internal.jsonl")}
    assert internal[IDS[2]]["retry_exhausted"] and internal[IDS[4]]["retries"] == 2


def test_failed_items_are_not_rerun_on_resume_unless_asked(tmp_path):
    run(tmp_path, Fake(fails={IDS[0]: 9}))
    fake = Fake()
    assert run(tmp_path, fake).fallback_ids == [IDS[0]] and fake.calls == {}
    res = run(tmp_path, fake, retry_failed=True)
    assert fake.calls == {IDS[0]: 1} and res.fallback_ids == []


# ---------- throughput, lock, input ----------
def test_throughput_by_machine_counts_items_time_and_long_share(tmp_path):
    fake = Fake(interrupt_at=IDS[4], chunks={IDS[0]: 3, IDS[5]: 2})
    with pytest.raises(KeyboardInterrupt):
        run(tmp_path, fake, host="m1max")
    res = run(tmp_path, fake, host="m4air")
    tp = json.loads((tmp_path / "work/throughput.json").read_text())
    assert tp == res.throughput
    m1, air = tp["by_host"]["m1max"], tp["by_host"]["m4air"]
    assert (m1["items_done"], m1["long_items"], m1["long_share"]) == (4, 1, 0.25)
    assert (air["items_done"], air["long_items"], air["long_share"]) == (2, 1, 0.5)
    for h in (m1, air):
        assert h["total_s"] >= 0 and "items_per_hour" in h and h["model_calls"] == h["items_done"]


def test_concurrent_writer_is_refused(tmp_path):
    with batch.exclusive(tmp_path / "work"):
        with pytest.raises(BatchError, match="another batch run"):
            run(tmp_path, Fake())
    run(tmp_path, Fake())                                          # lock released afterwards


def test_duplicate_input_ids_rejected(tmp_path):
    with pytest.raises(BatchError, match="duplicate"):
        run(tmp_path, Fake(), rows=[ROWS[0], ROWS[0]])


# ---------- CLI (replay backend, no model, no scorer) ----------
@pytest.fixture
def no_scorer(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError(f"prediction stage must not run subprocesses: {a}")
    monkeypatch.setattr(subprocess, "run", refuse)
    monkeypatch.setattr(subprocess, "Popen", refuse)


def write_items(tmp_path, ids):
    p = tmp_path / "items.jsonl"
    p.write_text("".join(json.dumps(r) + "\n" for r in DEV if r["item_id"] in ids))
    return p


def cli(tmp_path, items, *extra, config="config/default.json"):
    return batch.main(["--items", str(items), "--out", str(tmp_path / "pred.jsonl"), "--work-dir",
                       str(tmp_path / "work"), "--backend", "replay", "--recording", str(RECORDING),
                       "--config", str(config), *extra])


def test_cli_end_to_end_replay_resume_and_config_change(tmp_path, no_scorer):
    items = write_items(tmp_path, RECORDED)
    assert cli(tmp_path, items) == 0
    meta = json.loads((tmp_path / "work/meta.json").read_text())
    assert (meta["n_items"], meta["n_processed"], meta["n_failed"], meta["submittable"]) == (3, 3, 0, True)
    assert sorted(l["item_id"] for l in read_jsonl(tmp_path / "pred.jsonl")) == sorted(RECORDED)
    assert meta["keys"]["model_sha256"] and meta["keys"]["prompt_sha256"] and meta["throughput"]["by_host"]

    assert cli(tmp_path, items) == 0                               # resume: nothing re-run
    assert json.loads((tmp_path / "work/meta.json").read_text())["n_reused"] == 3

    cfg = json.loads((REPO / "config/default.json").read_text())
    cfg["decoding"]["max_tokens"] += 1
    alt = tmp_path / "cfg.json"
    alt.write_text(json.dumps(cfg))
    assert cli(tmp_path, items, config=alt) == 0                   # config change: not reused
    meta = json.loads((tmp_path / "work/meta.json").read_text())
    assert (meta["n_reused"], meta["n_processed"]) == (0, 3)


def test_cli_failure_over_fallback_cap_blocks_submission(tmp_path, no_scorer):
    unrecorded = next(r["item_id"] for r in DEV if r["item_id"] not in RECORDED)
    items = write_items(tmp_path, RECORDED + [unrecorded])           # no recording -> backend error each try
    assert cli(tmp_path, items) == 3
    meta = json.loads((tmp_path / "work/meta.json").read_text())
    assert meta["fallback_ids"] == [unrecorded] and meta["fallback_ratio"] == 0.25
    assert meta["submittable"] is False and meta["max_retries"] == 2
    fail = read_jsonl(tmp_path / "work/failures.jsonl")[0]
    assert fail["n_attempts"] == 3 and fail["error_state"].startswith("backend_error")
    assert len(read_jsonl(tmp_path / "pred.jsonl")) == 4           # ID-complete, EMPTY for the failure


def test_cli_requires_frozen_batch_config(tmp_path):
    cfg = json.loads((REPO / "config/default.json").read_text())
    cfg.pop("batch")
    alt = tmp_path / "cfg.json"
    alt.write_text(json.dumps(cfg))
    with pytest.raises(SystemExit):
        cli(tmp_path, write_items(tmp_path, RECORDED), config=alt)


def test_cli_model_file_hash_mismatch_refused(tmp_path):
    fake_gguf = tmp_path / "model.gguf"
    fake_gguf.write_bytes(b"not the model")
    items = write_items(tmp_path, RECORDED)
    rc = batch.main(["--items", str(items), "--out", str(tmp_path / "pred.jsonl"), "--work-dir",
                     str(tmp_path / "work"), "--backend", "llama", "--model-file", str(fake_gguf)])
    assert rc == 2 and not (tmp_path / "pred.jsonl").exists()


def test_frozen_values_match_decision():
    cfg = json.loads((REPO / "config/default.json").read_text())
    assert cfg["batch"]["max_retries"] == 2 and cfg["batch"]["fallback_max_ratio"] == 0.02
    assert "from pipeline.batch import main" in (REPO / "scripts/runs/predict.py").read_text()
