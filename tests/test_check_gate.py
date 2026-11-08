"""CI score gate and replay recorder (docs/agent/CI.md). No model, synthetic run directories."""
import copy
import importlib.util
import json

import pytest

from pipeline import fewshot as fewshot_mod
from pipeline.prompt import load_fewshot, load_system, prompt_hash
from pipeline.run import load_config
from s2d.io import REPO, read_jsonl


def _load(rel):
    spec = importlib.util.spec_from_file_location(rel.replace("/", "_"), REPO / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


G = _load("scripts/check/check_gate.py")
R = _load("scripts/ci/record_replay.py")
BASE = json.loads((REPO / "ci/baseline.json").read_text())
V39 = BASE["composite_min"]["39/39 text"]["value"]
V22 = BASE["composite_min"]["22/39 text"]["value"]


def _run(tmp_path, composite=V39, cov="39/39 text (hash ok 39, mismatch 0, unverified 0, missing 0)",
         failures=0, n=39, prompt=None, model=None, decoding=None):
    d = tmp_path / "run"
    d.mkdir(exist_ok=True)
    (d / "score_raw.json").write_text(json.dumps({"all": {"n_items": n, "composite": composite}}))
    (d / "manifest.json").write_text(json.dumps({
        "code_config": {"prompt_sha256": prompt or G.expected_prompt(BASE, G.coverage_key(cov)), "decoding": decoding or BASE["decoding"]},
        "model_runtime": {"sha256": model or BASE["model_sha256"]},
        "sample_scope": {"n_items": n},
        "data_scoring": {"text_coverage": cov, "n_failures": failures}}))
    return d


def test_gate_passes_at_baseline_for_both_coverages(tmp_path):
    assert G.gate(_run(tmp_path), BASE)[0] == []
    assert G.gate(_run(tmp_path, V22, "22/39 text (hash ok 22, missing 17)"), BASE)[0] == []
    assert G.main([str(_run(tmp_path)), str(REPO / "ci/baseline.json")]) == 0


def test_gate_tolerance_is_tiny(tmp_path):
    assert G.gate(_run(tmp_path, V39 - 0.0004), BASE)[0] == []
    errs = G.gate(_run(tmp_path, round(V39 - 0.0006, 4)), BASE)[0]
    assert len(errs) == 1 and errs[0].startswith("composite ") and f"< {V39}" in errs[0]


def test_gate_fails_on_score_drop_with_nonzero_exit(tmp_path):
    d = _run(tmp_path, V39 - 0.02)
    assert G.main([str(d), str(REPO / "ci/baseline.json")]) == 1


def test_gate_fails_on_failure_rate(tmp_path):
    assert G.gate(_run(tmp_path, failures=0), BASE)[0] == []
    errs = G.gate(_run(tmp_path, failures=1), BASE)[0]          # 1/39 = 2.56% > 2%
    assert len(errs) == 1 and "FALLBACK-001" in errs[0]


@pytest.mark.parametrize("kw", [{"prompt": "0" * 64}, {"model": "f" * 64}, {"decoding": {"temperature": 0.7}}])
def test_gate_reports_stale_replay(tmp_path, kw):
    errs = G.gate(_run(tmp_path, **kw), BASE)[0]
    assert len(errs) == 1 and "replay is stale" in errs[0]


def test_gate_refuses_unknown_coverage(tmp_path):
    errs = G.gate(_run(tmp_path, cov="30/39 text (hash ok 30, missing 9)"), BASE)[0]
    assert len(errs) == 1 and errs[0].startswith("no baseline for text coverage '30/39 text'")


def _local_prompt() -> str:
    """Expected prompt hash on this machine: full dev text present (39/39) or not (GitHub runner, 22/39)."""
    full = (REPO / fewshot_mod.DEV_TEXT).exists()
    return BASE["prompt_sha256"] if full else BASE["prompt_sha256_by_coverage"]["22/39 text"]


def test_gate_uses_per_coverage_prompt(tmp_path):
    no_text = "22/39 text (hash ok 22, mismatch 0, unverified 0, missing 17)"
    assert G.gate(_run(tmp_path, V22, prompt=BASE["prompt_sha256_by_coverage"]["22/39 text"], cov=no_text),
                  BASE)[0] == []
    errs = G.gate(_run(tmp_path, V22, prompt=BASE["prompt_sha256"], cov=no_text), BASE)[0]
    assert errs == [G.STALE]


def test_coverage_key():
    assert G.coverage_key("22/39 text (hash ok 22, mismatch 0, unverified 0, missing 17)") == "22/39 text"


def test_baseline_matches_recording_and_current_config():
    """A prompt / schema / model / decoding change without re-recording fails here, not only in replay-check."""
    rec = json.loads((REPO / BASE["recording"]).read_text())
    cfg = load_config(BASE["config"])
    current = prompt_hash(load_system(cfg["prompt"]["system"]),
                          fewshot_mod.from_config(cfg["prompt"]) or load_fewshot(cfg["prompt"].get("fewshot")))
    assert rec["meta"]["prompt_sha256"] == BASE["prompt_sha256"], G.STALE
    assert current == _local_prompt(), G.STALE
    assert rec["meta"]["model"]["sha256"] == BASE["model_sha256"] == cfg["model"]["sha256"]
    assert rec["meta"]["decoding"] == BASE["decoding"] == cfg["decoding"]
    dev_ids = {r["item_id"] for r in read_jsonl(REPO / "data/dev_subset.jsonl")}
    assert set(rec["responses"]) == dev_ids and "sweep" not in cfg


# ---------- recorder ----------
def _work(tmp_path, rows):
    w = tmp_path / "work"
    w.mkdir(exist_ok=True)
    (w / "internal.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    return w


CALL = {"backend": "llama", "model": {"sha256": BASE["model_sha256"]}, "quant": "Q8_0", "decoding": BASE["decoding"]}
ROW = {"item_id": "CT-0003", "status": "ok", "n_chunks": 1, "raw_output": "{}", "calls": [CALL]}


def test_recorder_keeps_only_raw_outputs(tmp_path):
    rec = R.build(_work(tmp_path, [ROW]), "config/default.json", "runs/x")
    assert rec["responses"] == {"CT-0003": "{}"} and rec["meta"]["prompt_sha256"] == _local_prompt()
    assert "text" not in json.dumps(rec["responses"])


@pytest.mark.parametrize("change", [{"status": "error"}, {"n_chunks": 2}, {"sweep": {"asked": ["safety"]}},
                                    {"raw_output": ["a", "b"]}, {"calls": [{**CALL, "backend": "replay"}]}])
def test_recorder_refuses_unrecordable_work(tmp_path, change):
    with pytest.raises(SystemExit):
        R.build(_work(tmp_path, [copy.deepcopy(ROW) | change]), "config/default.json", None)
