"""Bind an unscored UI view to the acceptance run's actual dev/new batches."""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from pipeline.batch import atomic_write_text
from s2d.io import REPO, read_jsonl, sha256_file, write_jsonl
from s2d.provenance import ProvenanceError, inspect_run
from s2d.writer import write_submission


def build_view(repo: Path, out: Path) -> dict:
    """Copy pipeline results, preserving original input files and call receipts."""
    repo, out = repo.resolve(), out.resolve()
    if not out.is_relative_to(repo):
        raise ValueError("Acceptance output must remain inside the repository")
    run_id = f"offline-{out.name}-ui"
    predictions, inputs = out / f"{run_id}.jsonl", out / "ui_items.jsonl"
    manifest_path = repo / "runs" / run_id / "manifest.json"
    if any(p.exists() for p in (predictions, inputs, manifest_path)):
        raise ValueError("UI view already exists; use a fresh acceptance directory")

    def local(value):
        path = (repo / value).resolve()
        if not path.is_relative_to(repo):
            raise ValueError("Acceptance artifact path leaves the repository")
        return path

    sources, results, shards, timings, keys = {}, [], [], [], None
    for name in ("dev", "new"):
        work = out / f"{name}-work"
        meta = json.loads((work / "meta.json").read_text())
        if meta["backend"] != "llama" or meta.get("n_failed") or meta.get("fallback_ids"):
            raise ProvenanceError("Acceptance UI requires real model batches with no failed items")
        if keys is not None and meta["keys"] != keys:
            raise ProvenanceError("Acceptance batch model, prompt, config or rulings differ")
        keys = meta["keys"]
        timings.append({"work_dir": str(work.relative_to(repo)), "throughput": meta.get("throughput", {})})
        original = local(meta["items_file"])
        original_rows = read_jsonl(original)
        by_id = {r["item_id"]: r for r in original_rows}
        if len(by_id) != len(original_rows):
            raise ProvenanceError("Duplicate input IDs in acceptance batch")
        # inspect_run independently checks the saved hashes, cache keys, model
        # calls and exact equality between pipeline results and these receipts.
        for record in read_jsonl(work / "internal.jsonl"):
            iid = record["item_id"]
            if iid in sources or iid not in by_id:
                raise ProvenanceError("Duplicate or unknown acceptance inference ID")
            sources[iid] = by_id[iid]
        results.extend(read_jsonl(local(meta["out"])))
        shards.append({"work_dir": str(work.relative_to(repo)), "out": meta["out"],
                       "predictions_sha256": meta["predictions_sha256"],
                       "items_file": meta["items_file"], "items_sha256": meta["items_sha256"]})

    write_jsonl(inputs, sources.values())
    write_submission(predictions, results, expected_ids=sources, allow_fallback=False)
    cfg = json.loads((out / "config.json").read_text())
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()
    manifest = {"run_id": run_id, "stage": "offline acceptance UI view", "scored": False,
                "code_config": {"commit": commit, "backend": "llama", **keys,
                                "items_sha256": sha256_file(inputs)},
                "model_runtime": cfg["model"],
                "time_cost": {"batches": timings,
                              "note": "Original per-batch measurements; no cross-batch rate or score computed"},
                "data_scoring": {"items_file": str(inputs.relative_to(repo)),
                                 "items_sha256": sha256_file(inputs),
                                 "predictions_file": str(predictions.relative_to(repo)),
                                 "predictions_sha256": sha256_file(predictions), "n_items": len(sources)},
                "merge": {"shards": shards, "fallback_ids": []}}
    atomic_write_text(manifest_path, json.dumps(manifest, indent=1) + "\n")
    receipt = inspect_run(repo, predictions, inputs)
    return {"passed": True, "run_id": run_id,
            "manifest_file": str(manifest_path.relative_to(repo)),
            **{key: receipt[key] for key in ("manifest_sha256", "input_sha256", "predictions_sha256",
                                            "n_sources", "n_verified", "failed_ids")}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    out = (REPO / args.out).resolve()
    if not out.is_relative_to(REPO.resolve()):
        parser.error("--out must stay inside the repository")
    if (out / "ui_provenance.json").exists():
        parser.error("UI provenance receipt already exists; use a fresh acceptance directory")
    try:
        receipt = build_view(REPO, out)
    except (OSError, KeyError, TypeError, ValueError) as exc:
        receipt = {"passed": False, "error": str(exc)}
    atomic_write_text(out / "ui_provenance.json", json.dumps(receipt, indent=1) + "\n")
    print(json.dumps(receipt))
    return 0 if receipt["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
