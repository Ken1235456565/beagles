#!/usr/bin/env python3
"""MR 03: classify rehydrated PubMed abstracts and write the data-integrity report part 2.

    uv run python scripts/prepare/rehydrate_and_classify.py            # classify the existing snapshot, write report
    uv run python scripts/prepare/rehydrate_and_classify.py --fetch    # PREPARE PHASE (network): run rehydrate.sh first
    uv run python scripts/prepare/rehydrate_and_classify.py --check    # fail if the committed report is stale

The snapshot lives in data/rehydrated/ (gitignored; abstracts are not redistributable). Originals are never
modified. Also writes data/rehydrated/BODY_STATUS.json (item_id -> ok / hash_mismatch / missing) for later MRs.
Exit: 0 when the three classes add up to 1,026 and the snapshot only filled text; 1 otherwise; 2 when --check
finds the report stale.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from s2d.io import REPO
from s2d.rehydration import (EXPECTED_MISSING_TOTAL, HOLDOUT_MISSING_TEXT_RECEIPT, body_status_map, build_report,
                             classify_repo, snapshot_hashes, write_body_status)

DEFAULT_OUT = "docs/reports/data-integrity-rehydration.md"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rehydrated-dir", default="data/rehydrated", help="snapshot directory, repo-relative or absolute")
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--fetch", action="store_true", help="run scripts/prepare/rehydrate.sh first (needs network)")
    ap.add_argument("--check", action="store_true", help="compare with the committed report instead of writing")
    args = ap.parse_args(argv)

    if args.fetch:
        subprocess.run(["bash", str(REPO / "scripts/prepare/rehydrate.sh")], check=True)
    rdir = Path(args.rehydrated_dir) if Path(args.rehydrated_dir).is_absolute() else REPO / args.rehydrated_dir
    classes = classify_repo(rdir)
    report = build_report(classes, snapshot_hashes(rdir))
    out = Path(args.out) if Path(args.out).is_absolute() else REPO / args.out

    problems = [p for c in classes for p in c.problems]
    total = sum(len(c.needed) for c in classes) + HOLDOUT_MISSING_TEXT_RECEIPT
    if total != EXPECTED_MISSING_TOTAL:
        problems.append(f"missing-text total {total} != {EXPECTED_MISSING_TOTAL}")
    for p in problems:
        print(f"PROBLEM: {p}", file=sys.stderr)
    for c in classes:
        print(f"{c.name}: needed={len(c.needed)} " + " ".join(f"{s}={len(v)}" for s, v in c.by_status.items()))

    if args.check:
        if not out.exists() or out.read_text(encoding="utf-8") != report:
            print(f"{args.out} is stale; rerun scripts/prepare/rehydrate_and_classify.py", file=sys.stderr)
            return 2
    else:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(report, encoding="utf-8")
        if rdir.exists():
            write_body_status(rdir / "BODY_STATUS.json", body_status_map(rdir))
        print(f"wrote {args.out}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
