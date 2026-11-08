"""MR 15: model-selection driver reads dev-side IDs only; ranking and variant configs."""
import importlib.util
import json

import pytest

from s2d import checks
from s2d.io import REPO, read_jsonl

spec = importlib.util.spec_from_file_location("compare_models", REPO / "scripts/runs/compare_models.py")
cm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cm)


def test_stage_ids_are_dev_side_and_partition_the_subset():
    dev = cm.dev_ids()
    s1, s2 = cm.stage_ids("1", dev), cm.stage_ids("2", dev)
    assert 8 <= len(s1) <= 10
    assert not set(s1) & set(s2)
    assert set(s1) | set(s2) == dev == checks.dev_subset_ids()
    assert set(cm.stage_ids("f16", dev)) == dev


def test_stage1_covers_required_source_types():
    rows = {r["item_id"]: r for r in read_jsonl(REPO / cm.DEV_GOLD)}
    sources = {rows[i]["source"] for i in cm.STAGE1_IDS}
    assert cm.STAGE1_SOURCES <= sources
    assert {"ctgov", "fda_event"} <= sources   # trial registry records, adverse-event reports


def test_test_ids_refused():
    test_id = next(iter(read_jsonl(checks.TEST_INPUTS)))["item_id"]
    with pytest.raises(cm.NotDevSide):
        cm.check_dev_only([cm.STAGE1_IDS[0], test_id])


def test_holdout_ids_refused():
    # any labelled ID outside the frozen dev list counts as holdout; simulate with a shrunken dev set
    dev = cm.dev_ids()
    with pytest.raises(cm.NotDevSide):
        cm.check_dev_only(cm.STAGE1_IDS, dev - {cm.STAGE1_IDS[0]})
    with pytest.raises(cm.NotDevSide):
        cm.stage_ids("1", dev - {cm.STAGE1_IDS[-1]})


def test_duplicate_ids_refused():
    with pytest.raises(cm.NotDevSide):
        cm.check_dev_only([cm.STAGE1_IDS[0]] * 2)


def test_rank_by_composite_then_failures_then_time():
    rows = [{"model_id": "a", "composite": 0.5, "format_failure_rate": 0.0, "elapsed_s": 10},
            {"model_id": "b", "composite": 0.6, "format_failure_rate": 0.1, "elapsed_s": 50},
            {"model_id": "c", "composite": 0.6, "format_failure_rate": 0.0, "elapsed_s": 60},
            {"model_id": "d", "composite": None, "format_failure_rate": 0.0, "elapsed_s": 1}]
    assert [r["model_id"] for r in cm.rank(rows)] == ["c", "b", "a", "d"]
    assert cm.top_models(rows, 2) == ["c", "b"]


def test_variant_config_changes_only_model_and_server():
    base = json.loads((REPO / cm.DEFAULT_CFG).read_text())
    models = json.loads((REPO / cm.MODELS).read_text())
    m = models["models"][0]
    cfg = cm.variant_config(base, m, 8099)
    assert cfg["server"]["url"] == "http://127.0.0.1:8099"
    assert cfg["model"]["sha256"] == m["sha256"]
    for k in ("prompt", "decoding", "chunking", "batch"):
        assert cfg[k] == base[k]   # prompt/rulings frozen during selection (MR 13/14)
    assert base["server"]["url"] != cfg["server"]["url"]   # base config untouched



def test_variant_config_records_actual_server_args():
    base = json.loads((REPO / cm.DEFAULT_CFG).read_text())
    m = cm.find_model(json.loads((REPO / cm.MODELS).read_text()), "smollm3-3b")
    cfg = cm.variant_config(base, m, 8099, ["--jinja", "--reasoning", "on"])
    assert "--reasoning on" in cfg["model"]["chat_template"]


def test_find_model_includes_quant_variants():
    models = {"models": [{"id": "a"}], "quant_variants": [{"id": "a-f16"}]}
    assert cm.find_model(models, "a-f16")["id"] == "a-f16"
    with pytest.raises(KeyError):
        cm.find_model(models, "b")


def test_exactly_one_final_model_matches_default():
    models = json.loads((REPO / cm.MODELS).read_text())["models"]
    final = [m for m in models if m.get("final")]
    assert len(final) == 1
    d = json.loads((REPO / cm.DEFAULT_CFG).read_text())["model"]
    for k in ("id", "repo", "revision", "file", "sha256", "quant", "llama_cpp_commit"):
        assert d[k] == final[0][k], k


def test_final_model_matches_load_test_record():
    final = next(m for m in json.loads((REPO / cm.MODELS).read_text())["models"] if m.get("final"))
    recs = [r for r in read_jsonl(REPO / "docs/reports/load-test-results.jsonl") if r["id"] == final["id"]]
    assert recs and recs[-1]["load_ok"] and recs[-1]["structured_ok"]
    r = recs[-1]
    assert (r["revision"], r["sha256"], r["file"], r["quant"]) == (final["revision"], final["sha256"],
                                                                    final["file"], final["quant"])
    assert f"commit {final['llama_cpp_commit']}" in r["llama_cpp_version"]
