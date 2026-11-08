"""Authenticity failures must block production; UI fixtures are test-only."""
import copy
import json
from pathlib import Path
import sys

import pytest
from streamlit.testing.v1 import AppTest

from pipeline.batch import RunKeys
from pipeline.verified_view import export_view
from pipeline.offline_view import build_view
from s2d.io import sha256_file, write_jsonl
from s2d.provenance import ProvenanceError, inspect_run
from s2d import checks
from s2d.writer import fallback_record

ROOT = Path(__file__).resolve().parents[1]


def _json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


@pytest.fixture
def run_files(tmp_path):
    # Source text/identity comes from the committed development-only fixture.
    sources = [json.loads(line) for line in (ROOT / "tests/fixtures/ui/items.jsonl").read_text().splitlines()][:2]
    inputs = tmp_path / "inputs.jsonl"
    write_jsonl(inputs, sources)
    keys = RunKeys("prompt", "chunk", "weights", "config", ())
    model = {"file": "test.gguf", "sha256": "weights"}
    records = []
    for row in sources:
        pred = fallback_record(row["item_id"])
        records.append({"item_id": row["item_id"], "status": "ok", "official": pred,
                        "cache_key": keys.cache_key(row), "raw_output": json.dumps(pred),
                        "calls": [{"backend": "llama", "model": model, "served_model": model["file"],
                                   "usage": {"completion_tokens": 1}}]})
    work = tmp_path / "batch"
    work.mkdir()
    internal, shard = work / "internal.jsonl", work / "predictions.jsonl"
    write_jsonl(internal, records)
    write_jsonl(shard, [r["official"] for r in records])
    meta = {"backend": "llama", "items_sha256": sha256_file(inputs), "keys": keys.view(),
            "out": "batch/predictions.jsonl", "predictions_sha256": sha256_file(shard),
            "internal_sha256": sha256_file(internal)}
    _json(work / "meta.json", meta)
    predictions = tmp_path / "historical.jsonl"
    write_jsonl(predictions, [r["official"] for r in records])
    manifest = {"run_id": "historical", "code_config": {"backend": "llama", **keys.view(),
                "items_sha256": sha256_file(inputs)}, "model_runtime": model,
                "data_scoring": {"items_file": "inputs.jsonl", "items_sha256": sha256_file(inputs),
                    "predictions_sha256": sha256_file(predictions)},
                "merge": {"shards": [{"work_dir": "batch", "predictions_sha256": sha256_file(shard)}],
                          "fallback_ids": []}}
    manifest_path = tmp_path / "runs/historical/manifest.json"
    _json(manifest_path, manifest)
    return tmp_path, inputs, predictions, manifest_path, manifest, internal, records, meta


def test_real_none_result_is_not_mistaken_for_a_placeholder(run_files):
    root, inputs, preds, *_ = run_files
    receipt = inspect_run(root, preds, inputs)
    assert receipt["n_verified"] == 2 and not receipt["fallback_ids"]


@pytest.mark.parametrize("damage", ["manifest_missing", "prediction_edit", "source_edit", "receipt_edit", "replay", "missing_calls", "wrong_model", "wrong_input", "unaccounted_missing"])
def test_rejects_unverifiable_or_changed_results(run_files, damage):
    root, inputs, preds, mp, manifest, internal, records, meta = run_files
    if damage == "manifest_missing":
        mp.unlink()
    elif damage == "prediction_edit":
        changed = copy.deepcopy(records[0]["official"])
        changed["actionable"] = "yes"
        write_jsonl(preds, [changed, records[1]["official"]])
        manifest["data_scoring"]["predictions_sha256"] = sha256_file(preds)
        _json(mp, manifest)  # Updating a top-level hash must not bypass receipts.
    elif damage == "source_edit":
        inputs.write_text(inputs.read_text().replace('"title":', '"title": "changed", "old_title":', 1))
    elif damage == "receipt_edit":
        internal.write_text(internal.read_text() + " ")
    elif damage in {"missing_calls", "wrong_model", "wrong_input"}:
        if damage == "missing_calls":
            records[0]["calls"] = []
        elif damage == "wrong_input":
            records[0]["cache_key"] = "other input"
        else:
            records[0]["calls"][0]["served_model"] = "different.gguf"
        write_jsonl(internal, records)
        meta["internal_sha256"] = sha256_file(internal)
        _json(internal.parent / "meta.json", meta)
    elif damage == "replay":
        manifest["code_config"]["backend"] = "replay"
        _json(mp, manifest)
    else:
        write_jsonl(preds, [records[0]["official"]])
        manifest["data_scoring"]["predictions_sha256"] = sha256_file(preds)
        _json(mp, manifest)
    with pytest.raises(ProvenanceError):
        inspect_run(root, preds, inputs)


def test_export_removes_failed_fallback_but_preserves_genuine_none(run_files):
    root, inputs, preds, mp, manifest, internal, records, meta = run_files
    failed = records[1]["item_id"]
    records[1].update(status="error", official=None)
    write_jsonl(internal, records)
    meta["internal_sha256"] = sha256_file(internal)
    _json(internal.parent / "meta.json", meta)
    manifest["merge"]["fallback_ids"] = [failed]
    _json(mp, manifest)
    before = preds.read_bytes()
    with pytest.raises(ProvenanceError, match="Placeholder"):
        inspect_run(root, preds, inputs)
    view = root / "verified.jsonl"
    receipt = export_view(root, preds, inputs, view)
    assert receipt["n_verified"] == 1 and receipt["failed_ids"] == [failed]
    assert receipt["fallback_ids"] == []
    assert [json.loads(line) for line in view.read_text().splitlines()] == [records[0]["official"]]
    assert preds.read_bytes() == before


def test_default_startup_never_uses_ui_fixtures():
    from app.workspace_ui import parse_paths
    items, predictions = parse_paths([])
    assert items == ROOT / "data/official/data/test_inputs.jsonl"
    assert predictions is None or "fixtures" not in str(predictions)


def test_production_rejects_fixture_predictions_without_model_receipts(monkeypatch):
    fixtures = ROOT / "tests/fixtures/ui"
    monkeypatch.setattr(sys, "argv", ["streamlit_app.py", "--items", str(fixtures / "items.jsonl"),
                                    "--predictions", str(fixtures / "predictions.jsonl")])
    app = AppTest.from_file(str(ROOT / "src/app/streamlit_app.py")).run()
    assert not app.exception
    assert any("model data could not be loaded" in error.value for error in app.error)
    assert not app.tabs


@pytest.fixture
def acceptance_files(run_files):
    root, inputs, _, _, manifest, _, records, meta = run_files
    sources = [json.loads(line) for line in inputs.read_text().splitlines()]
    out = root / "outputs/scratch/offline/attempt"
    for name, source, record in zip(("dev", "new"), sources, records):
        work = out / f"{name}-work"
        source_file, prediction = out / f"{name}-inputs.jsonl", out / f"{name}.jsonl"
        write_jsonl(source_file, [source])
        write_jsonl(prediction, [record["official"]])
        write_jsonl(work / "internal.jsonl", [record])
        _json(work / "meta.json", {**meta, "items_file": str(source_file.relative_to(root)),
              "items_sha256": sha256_file(source_file), "out": str(prediction.relative_to(root)),
              "predictions_sha256": sha256_file(prediction), "n_failed": 0, "fallback_ids": [],
              "internal_sha256": sha256_file(work / "internal.jsonl")})
    _json(out / "config.json", {"model": manifest["model_runtime"]})
    return root, out


def test_acceptance_view_binds_both_original_batches_without_rewriting_them(acceptance_files):
    root, out = acceptance_files
    original = {p: p.read_bytes() for p in out.rglob("*") if p.is_file()}
    receipt = build_view(root, out)
    assert receipt["passed"] and receipt["n_sources"] == receipt["n_verified"] == 2
    assert all(p.read_bytes() == content for p, content in original.items())
    manifest = json.loads((root / receipt["manifest_file"]).read_text())
    assert checks.RUN_KEYS <= manifest.keys()
    assert manifest["scored"] is False
    assert len(manifest["merge"]["shards"]) == 2
    assert len({s["items_sha256"] for s in manifest["merge"]["shards"]}) == 2
    with pytest.raises(ValueError, match="already exists"):
        build_view(root, out)


def test_incomplete_run_manifest_reports_missing_sections(monkeypatch, tmp_path):
    _json(tmp_path / "runs/incomplete/manifest.json", {})
    monkeypatch.setattr(checks, "REPO", tmp_path)
    problems = checks.check_runs()
    assert len(problems) == 1 and "missing sections" in problems[0]


@pytest.mark.parametrize("damage", ["replay", "prediction", "internal", "source", "missing_receipt", "keys", "failed"])
def test_acceptance_view_rejects_unverifiable_batches(acceptance_files, damage):
    root, out = acceptance_files
    mp = out / "new-work/meta.json"
    meta = json.loads(mp.read_text())
    if damage == "replay":
        meta["backend"] = "replay"
    elif damage == "prediction":
        (out / "new.jsonl").write_text((out / "new.jsonl").read_text() + " ")
    elif damage == "internal":
        (out / "new-work/internal.jsonl").write_text((out / "new-work/internal.jsonl").read_text() + " ")
    elif damage == "source":
        (out / "new-inputs.jsonl").write_text((out / "new-inputs.jsonl").read_text() + " ")
    elif damage == "missing_receipt":
        (out / "new-work/internal.jsonl").unlink()
    elif damage == "failed":
        meta["n_failed"] = 1
    else:
        meta["keys"]["config_sha256"] = "changed"
    _json(mp, meta)
    with pytest.raises((ProvenanceError, OSError)):
        build_view(root, out)


def test_mixed_batch_source_cannot_differ_from_displayed_source(acceptance_files):
    root, out = acceptance_files
    receipt = build_view(root, out)
    source = out / "new-inputs.jsonl"
    rows = [json.loads(line) for line in source.read_text().splitlines()]
    rows[0]["title"] = "Changed after inference"
    write_jsonl(source, rows)
    mp = out / "new-work/meta.json"
    meta = json.loads(mp.read_text())
    meta["items_sha256"] = sha256_file(source)
    _json(mp, meta)
    manifest_path = root / receipt["manifest_file"]
    manifest = json.loads(manifest_path.read_text())
    manifest["merge"]["shards"][1]["items_sha256"] = sha256_file(source)
    _json(manifest_path, manifest)
    with pytest.raises(ProvenanceError, match="differs from displayed input"):
        inspect_run(root, out / f"{receipt['run_id']}.jsonl", out / "ui_items.jsonl")
