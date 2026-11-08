"""Verify saved llama.cpp results against source bodies and per-item receipts.

This checks local provenance, not the clinical truth of a publisher's claims.
Recorded failed items can be exported as missing results, never EMPTY labels.
"""
from __future__ import annotations

from collections import Counter
import json
from pathlib import Path

from pipeline.batch import RunKeys
from s2d.checks import check_prediction_rows
from s2d.io import read_jsonl, sha256_file, sha256_text
from s2d.models import Item
from s2d.writer import fallback_record


class ProvenanceError(ValueError):
    pass


def _require(condition, message):
    if not condition:
        raise ProvenanceError(message)


def _local(repo, value):
    path = (repo / value).resolve()
    _require(path.is_relative_to(repo.resolve()), "Provenance path leaves the repository")
    return path


def _index(rows, label):
    result = {row["item_id"]: row for row in rows}
    _require(len(result) == len(rows), f"Duplicate IDs in {label}")
    return result


def inspect_run(repo: Path, predictions: Path, inputs: Path, *, allow_recorded_fallback=False):
    """Fail closed on missing, replayed, altered or unaccounted-for model results.

Only the export command may opt into reading a historical fallback batch. The
normal UI requires failed IDs to be absent from the prediction file entirely.
"""
    try:
        return _inspect(repo, predictions, inputs, allow_recorded_fallback)
    except ProvenanceError:
        raise
    except (OSError, KeyError, TypeError, ValueError) as exc:
        raise ProvenanceError(f"Incomplete or unreadable model provenance: {exc}") from exc


def _inspect(repo, predictions, inputs, allow_fallback):
    manifest_path = repo / "runs" / predictions.stem / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    scoring, keys = manifest["data_scoring"], manifest["code_config"]
    _require(keys["backend"] == "llama", "Only real llama.cpp batches may supply displayed results")
    _require(scoring["predictions_sha256"] == sha256_file(predictions), "Prediction hash mismatch")
    _require(keys["items_sha256"] == sha256_file(inputs), "Inference input hash mismatch")
    original_path = _local(repo, scoring["items_file"])
    _require(scoring["items_sha256"] == sha256_file(original_path), "Original source file hash mismatch")
    sources = _index(read_jsonl(inputs), "inference inputs")
    original = _index(read_jsonl(original_path), "original inputs")
    _require(sources.keys() == original.keys(), "Original and inference source IDs differ")
    for iid, row in sources.items():
        item = Item.model_validate(row)
        source = Item.model_validate(original[iid])
        _require(item.model_dump(exclude={"text"}) == source.model_dump(exclude={"text"}), f"Source metadata changed: {iid}")
        _require(source.text is None or source.text == item.text, f"Original source text changed: {iid}")
        _require(item.text is not None and sha256_text(item.text) == item.text_sha256, f"Source body missing or hash mismatch: {iid}")

    predictions_by_id = _index(read_jsonl(predictions), "predictions")
    _require(set(predictions_by_id) <= set(sources), "Predictions contain foreign source IDs")
    records = {}
    shards = manifest["merge"]["shards"]
    _require(bool(shards), "No per-item inference receipts")
    model = manifest["model_runtime"]
    _require(bool(model["sha256"]) and model["sha256"] == keys["model_sha256"], "Model identity is not bound to the run")
    cache_keys = RunKeys(**{k: keys[k] for k in ("prompt_sha256", "chunk_prompt_sha256", "model_sha256", "config_sha256")},
                         rulings=tuple(sorted(keys["rulings"].items())))
    for shard in shards:
        work = _local(repo, shard["work_dir"])
        meta = json.loads((work / "meta.json").read_text())
        _require(meta["backend"] == "llama", "Replay shard rejected")
        shard_inputs = sources
        if "items_file" in shard:
            # Acceptance combines independently inferred dev/new documents. Bind
            # each original input file without rewriting batch meta or receipts.
            shard_input = _local(repo, shard["items_file"])
            _require(meta["items_file"] == shard["items_file"], "Shard input path mismatch")
            _require(meta["items_sha256"] == shard["items_sha256"] == sha256_file(shard_input),
                     "Shard input hash mismatch")
            shard_inputs = _index(read_jsonl(shard_input), "shard inputs")
        else:
            _require(meta["items_sha256"] == keys["items_sha256"], "Shard input hash mismatch")
        _require(all(meta["keys"][key] == keys[key] for key in cache_keys.view()), "Shard model, prompt, configuration or rulings mismatch")
        _require(meta["predictions_sha256"] == shard["predictions_sha256"] == sha256_file(_local(repo, meta["out"])), "Historical shard prediction hash mismatch")
        _require(meta["internal_sha256"] == sha256_file(work / "internal.jsonl"), "Per-item receipt hash mismatch")
        for record in read_jsonl(work / "internal.jsonl"):
            iid = record["item_id"]
            _require(iid in sources and iid not in records, f"Foreign or duplicate inference receipt: {iid}")
            _require(shard_inputs.get(iid) == sources[iid], f"Shard source differs from displayed input: {iid}")
            _require(record["cache_key"] == cache_keys.cache_key(sources[iid]), f"Receipt is not bound to this input: {iid}")
            records[iid] = record
    _require(records.keys() == sources.keys(), "Missing per-item inference receipts")
    failed = {iid for iid, record in records.items() if record["status"] == "error"}
    fallback = set(manifest["merge"].get("fallback_ids", []))
    excluded = set(manifest.get("excluded_failure_ids", []))
    _require(not (fallback & excluded) and fallback | excluded == failed, "Failed item accounting mismatch")
    _require(allow_fallback or not fallback, "Placeholder fallback predictions rejected; export a verified results view")
    _require(set(predictions_by_id) == set(sources) - excluded, "Missing or unaccounted-for predictions")
    for iid, record in records.items():
        if iid in failed:
            _require(record.get("official") is None, f"Failed receipt has an official result: {iid}")
            if iid in fallback:
                _require(predictions_by_id[iid] == fallback_record(iid), f"Changed historical fallback: {iid}")
            continue
        _require(record["status"] in {"ok", "partial"}, f"Invalid inference status: {iid}")
        _require(record["official"] == predictions_by_id[iid], f"Prediction differs from saved model result: {iid}")
        calls = record.get("calls")
        _require(bool(calls), f"No model calls recorded: {iid}")
        for call in calls:
            _require(call.get("backend") == "llama" and call.get("model", {}).get("sha256") == model["sha256"], f"Non-llama or wrong-model call: {iid}")
            _require(call.get("served_model") == model["file"] and (call.get("usage") or {}).get("completion_tokens", 0) > 0, f"No completed model response: {iid}")
        _require(record.get("n_chunks", 1) > 1 or bool(record.get("raw_output")), f"Raw model output missing: {iid}")
    problems = check_prediction_rows(list(predictions_by_id.values()), {i: row["text"] for i, row in sources.items()}, set(predictions_by_id))
    _require(not problems, "Prediction schema/citation check failed: " + "; ".join(problems[:3]))
    return {"manifest": manifest, "manifest_sha256": sha256_file(manifest_path),
            "input_sha256": sha256_file(inputs), "predictions_sha256": sha256_file(predictions),
            "n_sources": len(sources), "n_verified": len(sources) - len(failed),
            "failed_ids": sorted(failed), "fallback_ids": sorted(fallback),
            "statuses": dict(Counter(record["status"] for record in records.values())),
            "model": model, "source_types": dict(Counter(row["source"] for row in sources.values()))}
