#!/usr/bin/env python3
"""MR 02: verify the local competition package and write the data-integrity report (part 1).

    uv run python scripts/check/check_package.py                # write docs/reports/data-integrity.md
    uv run python scripts/check/check_package.py --check        # fail if the committed report is stale

Exit status: 0 when every in-repo check passes, 1 on any count/ID/field/hash problem (problems are also listed
in the report), 2 when --check finds the report out of date. Reads only files inside this repo.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from s2d.integrity import build_report, load_repo
from s2d.io import REPO

DEFAULT_OUT = "docs/reports/data-integrity.md"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=DEFAULT_OUT, help="report path, repo-relative or absolute")
    ap.add_argument("--check", action="store_true", help="compare with the existing report instead of writing")
    args = ap.parse_args(argv)

    result = load_repo()
    report = build_report(result) + "\n"
    out = Path(args.out) if Path(args.out).is_absolute() else REPO / args.out

    for p in result.problems:
        print(f"PROBLEM: {p}", file=sys.stderr)
    print("collections: " + ", ".join(f"{c.name}={c.count}" for c in result.collections)
          + f"; missing text in repo={result.missing_text_in_repo} + holdout receipt="
          f"{result.expected_holdout_missing_text}; problems={len(result.problems)}")

    if args.check:
        if not out.exists() or out.read_text(encoding="utf-8") != report:
            print(f"{args.out} is stale; rerun scripts/check/check_package.py", file=sys.stderr)
            return 2
    else:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(report, encoding="utf-8")
        print(f"wrote {args.out}")
    return 1 if result.problems else 0


if __name__ == "__main__":
    sys.exit(main())
