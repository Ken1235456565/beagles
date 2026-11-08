"""MR 12 scoring stage: score a dev-side prediction file with the official score.py and write runs/<run_id>/.

  python scripts/runs/score_dev.py --pred REL [--work-dir REL] [--gold data/dev_subset.jsonl] [--items REL]
                                   [--run-dir DIR] [--allow-holdout]

Separate from prediction (scripts/runs/predict.py never scores). Refuses the test set, and refuses holdout gold
unless --allow-holdout, S2D_ALLOW_HOLDOUT=1 and a gold file outside the repository (MR 24, human only).

Writes to the run dir:
  score_raw.json     score.py stdout, verbatim
  evaluation.json    coverage, internal diagnostics (error lists by metric), cost per 100 items, sources
  evaluation.md      the report (official numbers copied from score_raw.json)
  manifest.json      the sections `make check` / `make runs-summary` read
Exit codes: 0 scored, 2 refused.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import platform
import socket
import subprocess
import sys
import tempfile
from pathlib import Path

from s2d import evaluation as ev
from s2d.io import REPO, read_jsonl, sha256_file, write_jsonl

DEFAULT_ITEMS = ("data/rehydrated/dev_subset.full.jsonl", "data/dev_subset.jsonl")


def resolve(p: str | Path) -> Path:
    p = Path(p)
    return p if p.is_absolute() else REPO / p


def rel(p: Path) -> str:
    for a, b in ((p.absolute(), REPO.absolute()), (p.resolve(), REPO.resolve())):   # keep symlinked data/ paths
        try:
            return str(a.relative_to(b))
        except ValueError:
            pass
    return p.name   # never record a dev-machine absolute path


def git(*a: str) -> str:
    try:
        return subprocess.run(["git", *a], cwd=REPO, capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def hardware() -> str:
    chip = ""
    if platform.system() == "Darwin":
        try:
            chip = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True,
                                  timeout=5).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            chip = ""
    return f"{socket.gethostname().split('.')[0]} ({chip or platform.machine()}, {platform.system()})"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Score dev-side predictions with the official score.py.")
    ap.add_argument("--pred", required=True, help="scored predictions JSONL")
    ap.add_argument("--work-dir", help="predict.py work dir (meta.json, internal.jsonl, throughput.json)")
    ap.add_argument("--gold", default="data/dev_subset.jsonl")
    ap.add_argument("--items", help="item text file; default: rehydrated dev subset if present")
    ap.add_argument("--run-dir", help="default runs/<time>-<host>-<commit>/")
    ap.add_argument("--allow-holdout", action="store_true", help="MR 24 only, by a human; needs S2D_ALLOW_HOLDOUT=1")
    args = ap.parse_args(argv)

    pred, gold = resolve(args.pred), resolve(args.gold)
    items = resolve(args.items) if args.items else next((REPO / p for p in DEFAULT_ITEMS if (REPO / p).exists()))
    gold_rows, pred_rows, item_rows = read_jsonl(gold), read_jsonl(pred), read_jsonl(items)
    gold_ids = {r["item_id"] for r in gold_rows}
    try:
        side = ev.guard(gold, gold_ids, {r["item_id"] for r in item_rows}, {r["item_id"] for r in pred_rows},
                        allow_holdout=args.allow_holdout)
    except ev.ScoringRefused as e:
        print(f"score_dev: {e}", file=sys.stderr)
        return 2

    commit = git("rev-parse", "--short", "HEAD") or "nogit"
    host = socket.gethostname().split(".")[0]
    run_id = f"{dt.datetime.now().strftime('%Y%m%d-%H%M%S')}-{host}-{commit}"
    run_dir = resolve(args.run_dir) if args.run_dir else REPO / "runs" / run_id
    if side == "holdout" and ev._inside_repo(run_dir):
        print("score_dev: refused: holdout results go to --run-dir outside the repository (MR 24)", file=sys.stderr)
        return 2
    run_id = run_dir.name
    if (run_dir / "score_raw.json").exists():
        print(f"score_dev: refused: {run_id} already has score_raw.json (runs are never overwritten)",
              file=sys.stderr)
        return 2
    run_dir.mkdir(parents=True, exist_ok=True)

    score_items, cov = ev.scoring_items(item_rows, gold_ids)
    with tempfile.TemporaryDirectory() as td:          # nulled-text copy may hold abstracts: never kept
        tmp_items = Path(td) / "items.jsonl"
        write_jsonl(tmp_items, score_items)
        raw = ev.run_scorer(gold, pred, tmp_items)
        scoring_items_sha = sha256_file(tmp_items)
    (run_dir / "score_raw.json").write_text(raw)
    score_raw = json.loads(raw)

    meta = internal = throughput = None
    if args.work_dir:
        wd = resolve(args.work_dir)
        meta = json.loads((wd / "meta.json").read_text()) if (wd / "meta.json").exists() else None
        internal = read_jsonl(wd / "internal.jsonl") if (wd / "internal.jsonl").exists() else None
        throughput = json.loads((wd / "throughput.json").read_text()) if (wd / "throughput.json").exists() else None
    elif Path(str(pred) + ".meta.json").exists():
        meta = json.loads(Path(str(pred) + ".meta.json").read_text())

    texts = {r["item_id"]: r["text"] for r in score_items}
    diag = ev.diagnostics(gold_rows, pred_rows, texts)
    elapsed = (meta or {}).get("elapsed_s")
    cost = ev.cost_per_100(throughput, elapsed, len(pred_rows), os.environ.get("COST_PER_HOUR_USD"), hardware())
    keys = (meta or {}).get("keys") or {}
    sources = {"predictions_file": rel(pred), "predictions_sha256": sha256_file(pred),
               "gold_file": rel(gold), "gold_sha256": sha256_file(gold),
               "items_file": rel(items), "items_sha256": sha256_file(items),
               "scoring_items_sha256": scoring_items_sha, "scorer_sha256": sha256_file(ev.SCORER),
               "split_manifest_sha256": sha256_file(REPO / "splits/split_manifest.json"),
               "commit": commit, "work_dir": rel(resolve(args.work_dir)) if args.work_dir else None}
    n_fail = len((meta or {}).get("fallback_ids") or (meta or {}).get("failures") or [])
    evaluation = {"run_id": run_id, "side": side, "coverage": cov.view(), "composite_note": ev.COMPOSITE_NOTE,
                  "diagnostics": diag, "cost": cost, "sources": sources,
                  "format_failures": {"n": n_fail, "n_items": len(pred_rows),
                                      "rate": round(n_fail / len(pred_rows), 4) if pred_rows else None},
                  "throughput": throughput}
    (run_dir / "evaluation.json").write_text(json.dumps(evaluation, indent=1, ensure_ascii=False) + "\n")
    (run_dir / "evaluation.md").write_text(ev.render_report(run_id, side, score_raw, cov, diag, cost, sources))

    cfg_path = REPO / ((meta or {}).get("config") or "config/default.json")
    cfg = json.loads(cfg_path.read_text()) if cfg_path.exists() else {}
    manifest = {
        "run_id": run_id, "split": "dev_subset" if side == "dev" else "holdout", "scored": True,
        "stage": "score_dev (MR 12)",
        "code_config": {"commit": commit, "dirty": bool(git("status", "--porcelain")),
                        "prompt_sha256": keys.get("prompt_sha256") or (meta or {}).get("prompt_sha256"),
                        "config_sha256": keys.get("config_sha256") or (meta or {}).get("config_sha256"),
                        "rulings": keys.get("rulings") or (meta or {}).get("rulings") or {},
                        "decoding": cfg.get("decoding"), "backend": (meta or {}).get("backend")},
        "model_runtime": cfg.get("model"),
        "data_scoring": {"items_file": sources["items_file"], "items_sha256": sources["items_sha256"],
                         "split_manifest_sha256": sources["split_manifest_sha256"],
                         "scorer_sha256": sources["scorer_sha256"], "text_coverage": cov.label(),
                         "predictions_file": sources["predictions_file"],
                         "predictions_sha256": sources["predictions_sha256"], "n_failures": n_fail},
        "time_cost": {**cost, "host": host},
    }
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n")
    print(f"run dir: {rel(run_dir) if ev._inside_repo(run_dir) else run_dir.name}")
    print(raw)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
