"""MR 13 ruling ablation driver (dev subset only, one model/quant/decoding, needs a running llama-server).

  python scripts/runs/ablate_rulings.py [--cap-minutes N] [--dry-run] [--only baseline,R7,examples]

Variants: `all_on` (final config), `all_off` (diagnostic baseline only), `R<n>_off` for each coded ruling,
`examples` (all code rulings on + prompts/examples/rulings.jsonl few-shot via config/mr13-examples.json).
Each variant is one scripts/runs/run.py --split dev_subset call (its own runs/<id>/, score_raw.json verbatim).
Stops starting new variants after the time cap (MR 01 cap, set when the experiment starts); then the best-so-far
implementation stays. The final configuration is always all rulings on: the table informs HOW, never WHETHER.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time

from s2d.io import REPO

CODED = (1, 2, 3, 4, 5, 7, 8, 9)


def variants() -> dict[str, tuple[dict[str, str], str]]:
    base = "config/default.json"
    v = {"all_on": ({}, base), "all_off": ({f"RULING_{n}": "0" for n in range(1, 11) if n != 10}, base)}
    v |= {f"R{n}_off": ({f"RULING_{n}": "0"}, base) for n in CODED}
    v["examples"] = ({}, "config/mr13-examples.json")
    return v


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cap-minutes", type=float, default=60)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", help="comma-separated variant names")
    a = ap.parse_args(argv)
    chosen = a.only.split(",") if a.only else list(variants())
    t0 = time.time()
    for name in chosen:
        env_over, cfg = variants()[name]
        cmd = [sys.executable, "scripts/runs/run.py", "--split", "dev_subset", "--backend", "llama", "--config", cfg]
        print(f"[{name}] {' '.join(f'{k}={v}' for k, v in env_over.items()) or 'default'} {' '.join(cmd[1:])}")
        if a.dry_run:
            continue
        if time.time() - t0 > a.cap_minutes * 60:
            print(f"time cap {a.cap_minutes} min reached; remaining variants skipped (keep current best)")
            break
        subprocess.run(cmd, cwd=REPO, env={**os.environ, **env_over, "PYTHONPATH": "src"}, check=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
