"""Export only authentic successful results from an audited historical batch."""
from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

from s2d.io import REPO, read_jsonl, sha256_file
from s2d.provenance import inspect_run
from s2d.writer import write_submission


def export_view(repo: Path, source: Path, inputs: Path, out: Path):
    receipt = inspect_run(repo, source, inputs, allow_recorded_fallback=True)
    manifest = copy.deepcopy(receipt["manifest"])
    failed = set(receipt["failed_ids"])
    rows = [row for row in read_jsonl(source) if row["item_id"] not in failed]
    target_manifest = repo / "runs" / out.stem / "manifest.json"
    if out.exists() or target_manifest.exists():
        raise ValueError("Verified view already exists; choose a new output path")
    write_submission(out, rows, expected_ids=[r["item_id"] for r in rows], allow_fallback=False)
    manifest.update(run_id=out.stem, stage="verified model results view; failures have no prediction",
                    excluded_failure_ids=sorted(failed),
                    parent_run={"run_id": receipt["manifest"]["run_id"],
                                "manifest_sha256": receipt["manifest_sha256"],
                                "predictions_sha256": receipt["predictions_sha256"]})
    manifest["data_scoring"].update(predictions_file=str(out.relative_to(repo)),
                                    predictions_sha256=sha256_file(out), n_items=len(rows))
    manifest["merge"].update(fallback_ids=[], fallback_ratio=0, submittable=not failed,
                            ids_equal_expected=not failed)
    target_manifest.parent.mkdir(parents=True)
    target_manifest.write_text(json.dumps(manifest, indent=2) + "\n")
    verified = inspect_run(repo, out, inputs)
    return {k: v for k, v in verified.items() if k != "manifest"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--items", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    print(json.dumps(export_view(REPO, REPO / args.source, REPO / args.items, REPO / args.out), indent=2))


if __name__ == "__main__":
    main()
