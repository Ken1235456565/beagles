"""MR 19 few-shot comparison driver (dev subset only, one model/quant/decoding, needs a running llama-server).

  python scripts/runs/compare_fewshot.py [--cap-minutes N] [--dry-run] [--only none,fixed,bm25]

Variants: `none` (config/default.json, no examples), `fixed` (config/mr19-fixed.json), `bm25`
(config/mr19-bm25.json). Examples come from the dev subset only; each evaluated item excludes itself and its
NEAR_DUP_GROUPS group (pipeline.fewshot). Each variant is one scripts/runs/run.py --split dev_subset call (its own
runs/<id>/, score_raw.json verbatim). Stops starting new variants after the time cap (set when the experiment starts);
the current best stays. Rulings and model are config/default.json's (MR 13 / MR 15), unchanged.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time

from s2d.io import REPO

VARIANTS = {"none": "config/default.json", "fixed": "config/mr19-fixed.json", "bm25": "config/mr19-bm25.json"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cap-minutes", type=float, default=60)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", help="comma-separated variant names")
    a = ap.parse_args(argv)
    chosen = a.only.split(",") if a.only else list(VARIANTS)
    t0 = time.time()
    for name in chosen:
        cmd = [sys.executable, "scripts/runs/run.py", "--split", "dev_subset", "--backend", "llama",
               "--config", VARIANTS[name]]
        print(f"[{name}] {' '.join(cmd[1:])}", flush=True)
        if a.dry_run:
            continue
        if time.time() - t0 > a.cap_minutes * 60:
            print(f"time cap {a.cap_minutes} min reached; remaining variants skipped (keep current best)")
            break
        subprocess.run(cmd, cwd=REPO, env={**os.environ, "PYTHONPATH": "src"}, check=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
