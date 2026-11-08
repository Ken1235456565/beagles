"""MR 21: check and merge prediction shards produced by MR 11's predict.py on one or more machines.

  python scripts/runs/merge_predictions.py --shard outputs/batch/<w>-<host> [--shard ...] --expect test
                                           [--plan outputs/shards/<w>/plan.json] [--out REL] [--run-dir DIR]

Refuses to merge (exit 2, nothing written) when:
- a shard's predictions file no longer matches the predictions_sha256 its meta.json recorded;
- shards differ in model hash, prompt hash, chunk-prompt hash, config hash, ruling switches, backend or input file;
- an item_id appears twice (inside one shard or across shards), is missing from the expected set, or is not in it;
- any merged line fails the schema / official-field / citation checks (s2d.checks.check_prediction_rows).
Exit 3 when the merged fallback (EMPTY) ratio exceeds batch.fallback_max_ratio (FALLBACK-001); the file is written
but marked not submittable, as predict.py does.

Writes the merged file in the expected set's order (default outputs/predictions/<expect>/<run_id>.jsonl) and
runs/<run_id>/manifest.json (scored: false) with every shard's hashes and throughput. Multi-machine shard throughput
and a single-machine final run are recorded under different `throughput_kind` labels and never summed together.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import socket
import subprocess
import sys
from pathlib import Path

from s2d import checks
from s2d.io import REPO, read_jsonl, sha256_file
from s2d.writer import SubmissionError, write_submission

KEY_FIELDS = ("prompt_sha256", "chunk_prompt_sha256", "model_sha256", "config_sha256", "rulings")
EXPECT = {"test": "data/official/data/test_inputs.jsonl", "dev_subset": "data/dev_subset.jsonl",
          "unlabeled": "data/official/data/unlabeled.jsonl"}


class MergeRefused(ValueError):
    pass


def resolve(p: str | Path) -> Path:
    p = Path(p)
    return p if p.is_absolute() else REPO / p


def rel(p: Path) -> str:
    for a, b in ((p.absolute(), REPO.absolute()), (p.resolve(), REPO.resolve())):
        try:
            return str(a.relative_to(b))
        except ValueError:
            pass
    return p.name


def git(*a: str) -> str:
    try:
        return subprocess.run(["git", *a], cwd=REPO, capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def load_shard(work_dir: Path) -> dict:
    meta_p = work_dir / "meta.json"
    if not meta_p.exists():
        raise MergeRefused(f"{rel(work_dir)}: no meta.json (not a finished predict.py shard)")
    meta = json.loads(meta_p.read_text())
    pred = resolve(meta["out"])
    if not pred.exists():
        raise MergeRefused(f"{rel(work_dir)}: predictions file {meta['out']} is missing")
    if sha256_file(pred) != meta["predictions_sha256"]:
        raise MergeRefused(f"{rel(work_dir)}: {meta['out']} changed after the run (sha256 differs from meta.json)")
    return {"work_dir": rel(work_dir), "meta": meta, "rows": read_jsonl(pred)}


def check_consistent(shards: list[dict]) -> dict:
    """All shards must share model, prompts, config, rulings, backend and input file. Returns the shared keys."""
    first = shards[0]["meta"]
    for s in shards[1:]:
        m = s["meta"]
        for f in KEY_FIELDS:
            if m["keys"].get(f) != first["keys"].get(f):
                raise MergeRefused(f"{s['work_dir']}: {f} differs from {shards[0]['work_dir']} "
                                   f"({str(m['keys'].get(f))[:12]} vs {str(first['keys'].get(f))[:12]})")
        for f in ("backend", "items_sha256"):
            if m.get(f) != first.get(f):
                raise MergeRefused(f"{s['work_dir']}: {f} differs from {shards[0]['work_dir']}")
    return {**{f: first["keys"].get(f) for f in KEY_FIELDS}, "backend": first.get("backend"),
            "items_sha256": first.get("items_sha256")}


def merge_rows(shards: list[dict], expected_order: list[str]) -> tuple[list[dict], dict[str, str]]:
    """Union of shard lines with duplicate / missing / unexpected ID checks. Returns (rows, item_id -> shard)."""
    owner: dict[str, str] = {}
    rows = []
    for s in shards:
        for r in s["rows"]:
            iid = r["item_id"]
            if iid in owner:
                where = "twice in" if owner[iid] == s["work_dir"] else f"in both {owner[iid]} and"
                raise MergeRefused(f"duplicate item_id {iid} {where} {s['work_dir']}")
            owner[iid] = s["work_dir"]
            rows.append(r)
    want = set(expected_order)
    missing = [i for i in expected_order if i not in owner]
    extra = sorted(set(owner) - want)
    if extra:
        raise MergeRefused(f"{len(extra)} item_id(s) not in the expected set, e.g. {extra[:3]}")
    if missing:
        raise MergeRefused(f"{len(missing)} expected item_id(s) missing from all shards, e.g. {missing[:3]}")
    return rows, owner


def throughput_record(shards: list[dict]) -> dict:
    by_host: dict[str, dict] = {}
    for s in shards:
        for h, v in ((s["meta"].get("throughput") or {}).get("by_host") or {}).items():
            by_host.setdefault(h, []).append({"shard": s["work_dir"], **v})
    kind = "multi_machine_shards" if len(by_host) > 1 else "single_machine"
    return {"throughput_kind": kind, "by_host": by_host,
            "note": "multi-machine shard throughput and single-machine final runs are recorded separately; "
                    "never add one kind to the other"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Check and merge prediction shards.")
    ap.add_argument("--shard", action="append", required=True, help="predict.py work dir (has meta.json)")
    ap.add_argument("--expect", choices=list(EXPECT), required=True)
    ap.add_argument("--plan", help="shard.py plan.json, recorded in the manifest")
    ap.add_argument("--out")
    ap.add_argument("--run-dir")
    ap.add_argument("--config", default="config/default.json")
    args = ap.parse_args(argv)

    expected_order = [r["item_id"] for r in read_jsonl(REPO / EXPECT[args.expect])]
    try:
        shards = [load_shard(resolve(w)) for w in args.shard]
        keys = check_consistent(shards)
        rows, owner = merge_rows(shards, expected_order)
        texts = {**checks.item_texts()}
        problems = checks.check_prediction_rows(rows, texts, set(expected_order))
        if problems:
            raise MergeRefused("schema/citation problems:\n  " + "\n  ".join(problems[:20]))
    except MergeRefused as e:
        print(f"merge: refused: {e}", file=sys.stderr)
        return 2

    commit = git("rev-parse", "--short", "HEAD") or "nogit"
    host = socket.gethostname().split(".")[0]
    run_id = f"{dt.datetime.now().strftime('%Y%m%d-%H%M%S')}-{host}-{commit}"
    out = resolve(args.out) if args.out else REPO / "outputs/predictions" / args.expect / f"{run_id}.jsonl"
    try:
        write_submission(out, rows, expected_ids=expected_order, allow_fallback=False)
    except SubmissionError as e:
        print(f"merge: refused: {e}", file=sys.stderr)
        return 2
    final = read_jsonl(out)
    problems = checks.check_prediction_rows(final, texts, set(expected_order))

    cfg = json.loads(resolve(args.config).read_text())
    cap = float((cfg.get("batch") or {}).get("fallback_max_ratio", 0))
    fallback = sorted({i for s in shards for i in (s["meta"].get("fallback_ids") or [])})
    ratio = len(fallback) / len(expected_order) if expected_order else 0.0
    submittable = not problems and ratio <= cap
    run_dir = resolve(args.run_dir) if args.run_dir else REPO / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    manifest = {
        "run_id": run_id, "split": args.expect, "scored": False, "stage": "merge_predictions (MR 21)",
        "code_config": {"commit": commit, "dirty": bool(git("status", "--porcelain")), **keys,
                        "decoding": cfg.get("decoding")},
        "model_runtime": cfg.get("model"),
        "data_scoring": {"items_file": EXPECT[args.expect], "items_sha256": sha256_file(REPO / EXPECT[args.expect]),
                         "split_manifest_sha256": sha256_file(REPO / "splits/split_manifest.json"),
                         "scorer_sha256": sha256_file(REPO / "data/official/scoring/score.py"),
                         "text_coverage": "n/a (not scored)", "predictions_file": rel(out),
                         "predictions_sha256": sha256_file(out), "n_items": len(final),
                         "n_failures": len(fallback)},
        "time_cost": throughput_record(shards),
        "merge": {"shards": [{"work_dir": s["work_dir"], "out": s["meta"]["out"],
                              "predictions_sha256": s["meta"]["predictions_sha256"], "n_items": len(s["rows"]),
                              "hosts": sorted(((s["meta"].get("throughput") or {}).get("by_host") or {}))}
                             for s in shards],
                  "plan": json.loads(resolve(args.plan).read_text()) if args.plan else None,
                  "ids_equal_expected": [r["item_id"] for r in final] == expected_order,
                  "validation_problems": problems, "fallback_ids": fallback, "fallback_ratio": round(ratio, 4),
                  "fallback_max_ratio": cap, "submittable": submittable},
    }
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    print(json.dumps({"run_dir": rel(run_dir), "out": rel(out), "n_items": len(final),
                      "n_shards": len(shards), "fallback_ratio": round(ratio, 4), "submittable": submittable}))
    if problems:
        return 1
    return 0 if ratio <= cap else 3


if __name__ == "__main__":
    raise SystemExit(main())
