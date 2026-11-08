"""Run the pipeline on a split, save predictions, optionally score them, write runs/<run_id>/.

  python scripts/runs/run.py --split dev_subset|test [--backend llama|replay] [--recording F] [--limit N]
                             [--no-score]

Scoring is a separate, optional stage (MR 12): for dev_subset it runs scripts/runs/score_dev.py, which calls the
official score.py and saves its raw stdout verbatim to score_raw.json (plus evaluation.md/json). The test split has
no gold and is never scored. Nothing here recomputes a metric.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import socket
import subprocess
import sys
from pathlib import Path

from pipeline import run as pipeline_run
from s2d.io import REPO, read_jsonl, sha256_file, sha256_text

SCORER = REPO / "data/official/scoring/score.py"
SCORE_DEV = REPO / "scripts/runs/score_dev.py"
SPLITS = {
    "dev_subset": {"items": ["data/rehydrated/dev_subset.full.jsonl", "data/dev_subset.jsonl"],
                   "gold": "data/dev_subset.jsonl"},
    "test": {"items": ["data/rehydrated/test_inputs.full.jsonl", "data/official/data/test_inputs.jsonl"],
             "gold": None},
}


def git(*a: str) -> str:
    try:
        return subprocess.run(["git", *a], cwd=REPO, capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def first_existing(paths: list[str]) -> str:
    for p in paths:
        if (REPO / p).exists():
            return p
    raise FileNotFoundError(paths)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=list(SPLITS), required=True)
    ap.add_argument("--backend", choices=["llama", "replay"], default="llama")
    ap.add_argument("--recording")
    ap.add_argument("--config", default="config/default.json")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--no-score", action="store_true", help="skip the optional scoring stage")
    args = ap.parse_args()

    commit = git("rev-parse", "--short", "HEAD") or "nogit"
    run_id = f"{dt.datetime.now().strftime('%Y%m%d-%H%M%S')}-{socket.gethostname().split('.')[0]}-{commit}"
    run_dir = REPO / "runs" / run_id
    run_dir.mkdir(parents=True)
    spec = SPLITS[args.split]
    items = first_existing(spec["items"])
    pred = f"outputs/predictions/{args.split}/{run_id}.jsonl"

    argv = ["--items", str(REPO / items), "--out", str(REPO / pred), "--backend", args.backend,
            "--config", args.config]
    if args.recording:
        argv += ["--recording", args.recording]
    if args.limit:
        argv += ["--limit", str(args.limit)]
    pipeline_run.main(argv)
    meta = json.loads((REPO / (pred + ".meta.json")).read_text())

    scored = spec["gold"] is not None and not args.no_score
    if scored:   # separate stage; refuses anything that is not dev-side gold (MR 12)
        subprocess.run([sys.executable, str(SCORE_DEV), "--pred", str(REPO / pred), "--gold",
                        str(REPO / spec["gold"]), "--items", str(REPO / items), "--run-dir", str(run_dir)],
                       capture_output=True, text=True, check=True)
        evaluation = json.loads((run_dir / "evaluation.json").read_text())
    (REPO / (pred + ".meta.json")).rename(run_dir / "pipeline_meta.json")

    rows = read_jsonl(REPO / items)
    n_text = sum(bool(r.get("text")) for r in rows)
    text_coverage = evaluation["coverage"]["label"] if scored else f"{n_text}/{len(rows)}"
    cfg = json.loads((REPO / args.config).read_text())
    elapsed = meta["elapsed_s"]
    cost_per_hour = os.environ.get("COST_PER_HOUR_USD")
    per100_s = elapsed / max(meta["n_items"], 1) * 100
    manifest = {
        "run_id": run_id, "split": args.split, "scored": scored,
        "code_config": {"commit": commit, "dirty": bool(git("status", "--porcelain")),
                        "prompt_sha256": meta["prompt_sha256"], "config_sha256": meta["config_sha256"],
                        "rulings": meta["rulings"], "decoding": cfg["decoding"], "backend": args.backend,
                        "recording": args.recording},
        "model_runtime": cfg["model"],
        "data_scoring": {"items_file": items, "items_sha256": sha256_file(REPO / items),
                         "split_manifest_sha256": sha256_file(REPO / "splits/split_manifest.json"),
                         "scorer_sha256": sha256_file(SCORER),
                         "sample_scope": {"n_items": meta["n_items"], "limit": args.limit},
                         "text_coverage": text_coverage,
                         "predictions_file": pred, "predictions_sha256": sha256_file(REPO / pred),
                         "n_failures": len(meta["failures"])},
        "time_cost": {"elapsed_s": elapsed, "seconds_per_100_items": round(per100_s, 2),
                      "cost_per_100_items_usd": round(per100_s / 3600 * float(cost_per_hour), 4) if cost_per_hour else None,
                      "basis": "wall-clock of the full pipeline on this machine x COST_PER_HOUR_USD (unset = not computed)",
                      "host": socket.gethostname().split(".")[0]},
    }
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    print(f"run dir: runs/{run_id}")
    if scored:
        print((run_dir / "score_raw.json").read_text())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
