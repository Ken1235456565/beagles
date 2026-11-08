"""MR 12: dev-side scoring stage, refusal of test/holdout input, body-text policy, diagnostics, cost, time plan.

No model. Gold and items come from the dev subset only; predictions are derived from that gold in tmp dirs.
"""
import copy
import datetime as dt
import json
import subprocess
import sys

import pytest

from s2d import evaluation as ev
from s2d.io import REPO, read_jsonl, sha256_text, write_jsonl
from s2d.models import ASPECTS, PREDICTION_FIELDS

GOLD = REPO / "data/dev_subset.jsonl"
GOLD_ROWS = read_jsonl(GOLD)
DEV_IDS = {r["item_id"] for r in GOLD_ROWS}
TEST_ROWS = read_jsonl(REPO / "data/official/data/test_inputs.jsonl")
SCORE_DEV = REPO / "scripts/runs/score_dev.py"


def as_pred(rows):
    return copy.deepcopy([{k: r[k] for k in PREDICTION_FIELDS if k in r} for r in rows])


def perfect():
    return as_pred(GOLD_ROWS)


def with_aspect(rows):
    return next(r for r in rows if any(r.get(a) for a in ASPECTS))


def cli(*args, env=None):
    return subprocess.run([sys.executable, str(SCORE_DEV), *map(str, args)], capture_output=True, text=True,
                          env=env)


# ---------- guards ----------
def test_dev_side_is_accepted():
    assert ev.guard(GOLD, DEV_IDS, DEV_IDS, DEV_IDS) == "dev"


@pytest.mark.parametrize("where", ["gold", "items", "pred"])
def test_test_ids_anywhere_are_refused(where):
    t = {TEST_ROWS[0]["item_id"]}
    ids = {"gold": DEV_IDS, "items": DEV_IDS, "pred": set()}
    ids[where] = ids[where] | t
    with pytest.raises(ev.ScoringRefused, match="test set has no gold"):
        ev.guard(GOLD, ids["gold"], ids["items"], ids["pred"])


def test_holdout_like_gold_refused_without_switch():
    with pytest.raises(ev.ScoringRefused, match="holdout"):
        ev.guard(GOLD, {"NW-9999"}, {"NW-9999"}, set())


def test_holdout_switch_without_env_is_refused(monkeypatch):
    monkeypatch.delenv(ev.ALLOW_ENV, raising=False)
    with pytest.raises(ev.ScoringRefused, match=ev.ALLOW_ENV):
        ev.guard(GOLD, {"NW-9999"}, {"NW-9999"}, set(), allow_holdout=True)


def test_holdout_gold_inside_repo_is_refused_even_with_both_switches(monkeypatch):
    monkeypatch.setenv(ev.ALLOW_ENV, "1")
    with pytest.raises(ev.ScoringRefused, match="outside the repository"):
        ev.guard(REPO / "outputs/scratch/h.jsonl", {"NW-9999"}, {"NW-9999"}, set(), allow_holdout=True)


def test_holdout_with_both_switches_outside_repo_is_allowed(monkeypatch, tmp_path):
    monkeypatch.setenv(ev.ALLOW_ENV, "1")
    assert ev.guard(tmp_path / "h.jsonl", {"NW-9999"}, {"NW-9999"}, set(), allow_holdout=True) == "holdout"


def test_predictions_outside_gold_are_refused():
    with pytest.raises(ev.ScoringRefused, match="not in the gold"):
        ev.guard(GOLD, DEV_IDS, DEV_IDS, DEV_IDS | {"NW-9999"})


def test_empty_gold_is_refused():
    with pytest.raises(ev.ScoringRefused):
        ev.guard(GOLD, set(), set(), set())


# ---------- body text coverage ----------
def test_mismatched_text_is_passed_as_null_and_listed():
    rows = copy.deepcopy(GOLD_ROWS[:3])
    rows[0]["text"] = rows[0]["text"] + " tampered"        # hash no longer matches
    rows[1]["text"] = None                                 # missing
    rows[2].pop("text_sha256")                             # cannot verify
    out, cov = ev.scoring_items(rows)
    assert [o["text"] is None for o in out] == [True, True, False]
    assert cov.hash_mismatch_ids == [rows[0]["item_id"]] and cov.missing_ids == [rows[1]["item_id"]]
    assert cov.unverified_ids == [rows[2]["item_id"]] and cov.checkable == 1 and cov.n_items == 3
    assert "mismatch 1" in cov.label() and "missing 1" in cov.label()


def test_matching_text_is_kept_verbatim():
    rows = [r for r in GOLD_ROWS if r.get("text")][:2]
    assert all(sha256_text(r["text"]) == r["text_sha256"] for r in rows)
    out, cov = ev.scoring_items(rows)
    assert [o["text"] for o in out] == [r["text"] for r in rows] and cov.hash_match == 2


def test_scoring_items_restricted_to_gold_ids():
    _, cov = ev.scoring_items(GOLD_ROWS, {GOLD_ROWS[0]["item_id"]})
    assert cov.n_items == 1


def test_missing_text_makes_citation_validity_null_and_composite_six_way(tmp_path):
    """score.py decides: with no checkable text, citation_validity is null and composite averages six parts."""
    pred = tmp_path / "p.jsonl"
    write_jsonl(pred, perfect())
    items = tmp_path / "i.jsonl"
    write_jsonl(items, [{"item_id": r["item_id"], "text": None} for r in GOLD_ROWS])
    raw = json.loads(ev.run_scorer(GOLD, pred, items))["all"]
    assert raw["citation_validity"] is None and raw["composite"] is not None


# ---------- official scorer: verbatim ----------
def test_score_raw_is_score_py_stdout_verbatim(tmp_path):
    pred = tmp_path / "p.jsonl"
    write_jsonl(pred, perfect())
    direct = subprocess.run([sys.executable, "-I", str(ev.SCORER), "--gold", str(GOLD), "--pred", str(pred),
                             "--items", str(GOLD)], capture_output=True, text=True, check=True).stdout
    assert ev.run_scorer(GOLD, pred, GOLD) == direct


# ---------- diagnostics ----------
def test_diagnostics_groups_errors_by_metric_and_counts_priorities():
    pred = perfect()
    texts = {r["item_id"]: r.get("text") for r in GOLD_ROWS}
    d0 = ev.diagnostics(GOLD_ROWS, pred, texts)
    assert all(v == 0 for v in d0["error_counts"].values()) and d0["aspect"]["recall"] == 1.0
    assert set(d0["error_counts"]) == set(ev.METRICS)

    target = with_aspect(pred)
    iid = target["item_id"]
    asp = [a for a in ASPECTS if target.get(a)]
    target["signal_type"] = "none" if target["signal_type"] != "none" else "efficacy"
    target["actionable"] = "yes" if target["actionable"] == "no" else "no"
    target[asp[0]] = None                                                  # missed aspect
    free = next(a for a in ASPECTS if not target.get(a) and a != asp[0])
    target[free] = {"polarity": 0, "speaker": "author", "span": "not in the text at all"}  # extra + invalid cite
    d = ev.diagnostics(GOLD_ROWS, pred, texts)
    assert d["error_counts"]["signal_macro_f1"] == 1 and d["error_counts"]["actionable_f1"] == 1
    assert d["priority"]["aspect_missed"] == 1
    assert {e["kind"] for e in d["errors"]["aspect_f1"]} == {"missed", "extra"}
    assert d["errors"]["citation_validity"] == [{"item_id": iid, "aspect": free,
                                                 "pred_span": "not in the text at all"}]
    assert d["aspect"]["fn"] == 1 and d["aspect"]["fp"] == 1 and d["aspect"]["precision"] < 1


def test_diagnostics_speaker_polarity_span_location():
    pred = perfect()
    target, a = next((r, x) for r in pred for x in ASPECTS if r.get(x) and len(r[x]["span"].split()) > 2)
    g = target[a]
    g["speaker"] = "regulator" if g["speaker"] != "regulator" else "author"
    g["polarity"] = 2 if g["polarity"] != 2 else -2
    g["span"] = g["span"].split()[0]                      # still in the text, but does not locate the quote
    texts = {r["item_id"]: r.get("text") for r in GOLD_ROWS}
    d = ev.diagnostics(GOLD_ROWS, pred, texts)
    assert d["error_counts"]["speaker_accuracy"] == 1 and d["error_counts"]["polarity_qwk"] == 1
    assert d["error_counts"]["span_f1"] == 1 and d["priority"]["citation_location"] == 1
    assert d["priority"]["speaker_attribution"] == 1


def test_missing_prediction_counts_like_score_py_empty():
    d = ev.diagnostics(GOLD_ROWS, [], {})
    n_gold_aspects = sum(bool(r.get(a)) for r in GOLD_ROWS for a in ASPECTS)
    assert d["aspect"]["fn"] == n_gold_aspects and d["aspect"]["recall"] == 0.0
    assert d["error_counts"]["signal_macro_f1"] == sum(r["signal_type"] != "none" for r in GOLD_ROWS)


# ---------- cost ----------
def test_cost_without_rate_is_not_computed_never_zero():
    tp = {"by_host": {"m1": {"items_done": 39, "total_s": 111.6}}}
    c = ev.cost_per_100(tp, None, 39, None, "m1")
    assert c["cost_per_100_items_usd"] == "未计算" and c["seconds_per_100_items"] == round(111.6 / 39 * 100, 1)
    assert ev.cost_per_100(None, None, 0, "1.0", "m1")["seconds_per_100_items"] == "未计算"


def test_cost_with_rate():
    tp = {"by_host": {"m1": {"items_done": 100, "total_s": 3600.0}}}
    assert ev.cost_per_100(tp, None, 100, "2.5", "m1")["cost_per_100_items_usd"] == 2.5


# ---------- time plan ----------
DEADLINE = dt.datetime(2026, 11, 8, 11, 0)
WL = [ev.Workload("scoring", 300), ev.Workload("trend", 1733), ev.Workload("reruns", 78)]


def test_plan_sums_machines_and_overhead():
    p = ev.plan_schedule(DEADLINE, {"m1": 1000.0, "air": 500.0}, WL, 1.0, dt.datetime(2026, 11, 8, 2, 0))
    assert p["items_per_hour_total"] == 1500.0
    assert p["estimated_total_h"] == round(2111 / 1500 + 1.0, 3) and p["ok"]


def test_plan_start_must_be_more_than_three_hours_before_deadline():
    late = ev.plan_schedule(DEADLINE, {"m1": 1e6}, WL, 0.1, dt.datetime(2026, 11, 8, 8, 0))   # exactly 3 h
    assert not late["ok"]
    early = ev.plan_schedule(DEADLINE, {"m1": 1e6}, WL, 0.1, dt.datetime(2026, 11, 8, 7, 59))
    assert early["ok"]


def test_plan_fails_when_batch_cannot_finish():
    p = ev.plan_schedule(DEADLINE, {"m1": 100.0}, WL, 1.0, dt.datetime(2026, 11, 8, 2, 0))
    assert not p["ok"] and p["buffer_after_end_h"] < 0


def test_plan_without_throughput_raises():
    with pytest.raises(ValueError):
        ev.plan_schedule(DEADLINE, {"m1": 0}, WL, 1.0, dt.datetime(2026, 11, 8, 2, 0))


# ---------- CLI ----------
def test_cli_scores_dev_and_writes_run_dir(tmp_path):
    pred = tmp_path / "p.jsonl"
    write_jsonl(pred, perfect())
    run_dir = tmp_path / "run"
    r = cli("--pred", pred, "--items", GOLD, "--run-dir", run_dir)
    assert r.returncode == 0, r.stderr
    raw = (run_dir / "score_raw.json").read_text()
    assert raw == ev.run_scorer(GOLD, pred, GOLD)                         # same input text -> same stdout
    rep = (run_dir / "evaluation.md").read_text()
    allm = json.loads(raw)["all"]
    for m in ev.METRICS:
        assert m in rep
    assert f"**{allm['composite']}**" in rep and "正文覆盖" in rep and "子集诊断" in rep
    e = json.loads((run_dir / "evaluation.json").read_text())
    assert e["side"] == "dev" and set(e["diagnostics"]["priority"]) == {
        "aspect_missed", "citation_location", "speaker_attribution"}
    m = json.loads((run_dir / "manifest.json").read_text())
    assert {"code_config", "model_runtime", "data_scoring", "time_cost"} <= set(m)
    assert m["time_cost"]["cost_per_100_items_usd"] == "未计算" or "COST_PER_HOUR_USD" in __import__("os").environ
    assert "/Users/" not in json.dumps(m) and "/home/" not in json.dumps(m)
    # never overwrite a scored run
    assert cli("--pred", pred, "--items", GOLD, "--run-dir", run_dir).returncode == 2


def test_cli_refuses_test_predictions(tmp_path):
    pred = tmp_path / "t.jsonl"
    write_jsonl(pred, [{"item_id": TEST_ROWS[0]["item_id"], "signal_type": "none", "actionable": "no",
                        **{a: None for a in ASPECTS}}])
    r = cli("--pred", pred, "--run-dir", tmp_path / "run")
    assert r.returncode == 2 and "test set has no gold" in r.stderr and not (tmp_path / "run").exists()


def test_cli_refuses_test_inputs_as_gold(tmp_path):
    pred = tmp_path / "p.jsonl"
    write_jsonl(pred, [])
    r = cli("--pred", pred, "--gold", "data/official/data/test_inputs.jsonl", "--run-dir", tmp_path / "run")
    assert r.returncode == 2 and "test" in r.stderr


def test_cli_refuses_holdout_without_switch(tmp_path):
    gold = tmp_path / "holdout.jsonl"
    row = {**GOLD_ROWS[0], "item_id": "NW-9999"}
    write_jsonl(gold, [row])
    pred = tmp_path / "p.jsonl"
    write_jsonl(pred, as_pred([row]))
    r = cli("--pred", pred, "--gold", gold, "--items", gold, "--run-dir", tmp_path / "run")
    assert r.returncode == 2 and "MR 24" in r.stderr and not (tmp_path / "run").exists()


def test_run_py_scores_only_through_the_stage_and_never_the_test_split():
    src = (REPO / "scripts/runs/run.py").read_text()
    assert "SCORE_DEV" in src and "--no-score" in src and 'spec["gold"] is not None' in src
    assert "str(SCORER)" not in src                         # no second direct scorer call
