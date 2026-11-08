"""MR 11: resumable batch runner with retries, a result cache and a per-machine throughput log.

  python scripts/runs/predict.py --items REL --out REL [--work-dir REL] [--backend llama|replay] [--recording F]
                                 [--config config/default.json] [--ids A,B] [--limit N] [--retry-failed]
                                 [--expect test|dev_subset] [--model-file F]

Prediction only: never calls score.py. Each item goes through pipeline.run.extract_one (MR 09 / MR 10 logic,
unchanged), retried up to config `batch.max_retries` times while its status is "error" (RETRY-001).

Resume: every finished item (ok, partial, or error after the last retry) is appended to <work-dir>/journal.jsonl,
one fsync'd line per item. On start the journal is recovered: a trailing line without newline or that does not
parse (interrupted write) is truncated away and that item re-runs. An entry is reused only when its cache key
matches: sha256 over the item's input row, prompt, chunk prompt, model file hash, config and ruling switches.

Outputs (all written atomically, temp file + rename):
  --out                          scored JSONL via the MR 06 writer, one line per input ID in input order; items that
                                 failed after the last retry get score.py's EMPTY record (MR-REVIEW-001 R2)
  <work-dir>/internal.jsonl      internal records (attempts, elapsed, n_chunks, host, cache key)
  <work-dir>/failures.jsonl      items that failed after the last retry (error state per attempt)
  <work-dir>/throughput.json     per machine: items done, total seconds, items/hour, long-material share, retries
  <work-dir>/meta.json           hashes, counts, fallback ratio vs `batch.fallback_max_ratio` (FALLBACK-001)
One writer per work dir (<work-dir>/lock, flock); a second concurrent run is refused.
The default work dir is outputs/batch/<out stem>/, outside outputs/predictions/ (every *.jsonl there is a
scored file for `make check`).
"""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import json
import os
import socket
import sys
import tempfile
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Optional

from s2d import checks
from s2d.io import REPO, read_jsonl, sha256_file, sha256_text
from s2d.writer import write_submission

JOURNAL_VERSION = 1


class BatchError(RuntimeError):
    pass


def resolve(p: str | Path) -> Path:
    """Paths are passed as arguments; relative ones are relative to the repository root."""
    p = Path(p)
    return p if p.is_absolute() else REPO / p


def host_name() -> str:
    return socket.gethostname().split(".")[0]


# ---------- cache key ----------
def input_sha256(row: dict) -> str:
    return sha256_text(json.dumps(row, sort_keys=True, ensure_ascii=False))


@dataclass(frozen=True)
class RunKeys:
    """Everything besides the item that decides its result. Any change -> no reuse of old results."""
    prompt_sha256: str
    chunk_prompt_sha256: str
    model_sha256: Optional[str]
    config_sha256: str
    rulings: tuple = ()

    def cache_key(self, row: dict) -> str:
        return sha256_text(json.dumps({"input_sha256": input_sha256(row), **asdict(self)}, sort_keys=True))

    def view(self) -> dict:
        return {**asdict(self), "rulings": dict(self.rulings)}


# ---------- safe writes ----------
def atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def atomic_write_jsonl(path: Path, rows: Iterable[dict]) -> None:
    atomic_write_text(path, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))


@contextlib.contextmanager
def exclusive(work_dir: Path):
    """One writer per work dir; a concurrent second writer is refused, not interleaved."""
    work_dir.mkdir(parents=True, exist_ok=True)
    with open(work_dir / "lock", "w") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise BatchError(f"another batch run holds {work_dir / 'lock'}") from None
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


class Journal:
    """Append-only, one complete JSON line per finished item; a torn last line is dropped on open."""

    def __init__(self, path: Path):
        self.path = path
        self.dropped_bytes = 0
        self.entries: list[dict] = []
        if path.exists():
            self._recover()

    def _recover(self) -> None:
        data = self.path.read_bytes()
        good = 0
        for line in data.splitlines(keepends=True):
            if not line.endswith(b"\n"):
                break
            try:
                e = json.loads(line)
            except ValueError:
                break
            if not isinstance(e, dict) or e.get("v") != JOURNAL_VERSION or "record" not in e:
                break
            self.entries.append(e)
            good += len(line)
        if good < len(data):
            self.dropped_bytes = len(data) - good
            with open(self.path, "r+b") as f:
                f.truncate(good)
                f.flush()
                os.fsync(f.fileno())

    def append(self, entry: dict) -> None:
        entry = {"v": JOURNAL_VERSION, **entry}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
            f.flush()
            os.fsync(f.fileno())
        self.entries.append(entry)


# ---------- retries ----------
def extract_with_retries(row: dict, extract: Callable[[dict], dict], max_retries: int,
                         clock: Callable[[], float] = time.monotonic) -> dict:
    """Attempt 1 plus up to max_retries retries while the item's status is "error". Elapsed covers every
    attempt (chunking, calls, validation). The returned record is the last attempt's, plus the attempt log."""
    if max_retries < 0:
        raise ValueError("max_retries must be >= 0")
    attempts, calls, t_item = [], 0, clock()
    for n in range(1, max_retries + 2):
        t0 = clock()
        rec = extract(row)
        calls += len(rec.get("calls") or [])
        attempts.append({"attempt": n, "status": rec["status"], "error_state": rec.get("error_state")
                         if rec["status"] == "error" else None, "elapsed_s": round(clock() - t0, 3)})
        if rec["status"] != "error":
            break
    rec = dict(rec)
    rec.update({"attempts": attempts, "n_attempts": len(attempts), "retries": len(attempts) - 1,
                "retry_exhausted": rec["status"] == "error", "n_model_calls": calls,
                "elapsed_s": round(clock() - t_item, 3)})
    return rec


# ---------- batch ----------
@dataclass
class BatchResult:
    records: list[dict]
    officials: list[dict]
    fallback_ids: list[str]
    failures: list[dict]
    throughput: dict
    n_reused: int
    n_processed: int
    journal_dropped_bytes: int
    meta: dict = field(default_factory=dict)


def _throughput(entries: list[dict], wall_s: float, host: str) -> dict:
    by: dict[str, dict] = {}
    for e in entries:
        r = e["record"]
        h = by.setdefault(e["host"], {"items_done": 0, "total_s": 0.0, "long_items": 0, "retried_items": 0,
                                      "failed_items": 0, "model_calls": 0})
        h["items_done"] += 1
        h["total_s"] += r.get("elapsed_s") or 0.0
        h["long_items"] += (r.get("n_chunks") or 1) > 1
        h["retried_items"] += (r.get("retries") or 0) > 0
        h["failed_items"] += r["status"] == "error"
        h["model_calls"] += r.get("n_model_calls") or 0
    for h in by.values():
        h["total_s"] = round(h["total_s"], 3)
        h["items_per_hour"] = round(h["items_done"] / h["total_s"] * 3600, 1) if h["total_s"] else None
        h["long_share"] = round(h["long_items"] / h["items_done"], 4) if h["items_done"] else 0.0
    return {"by_host": dict(sorted(by.items())), "this_invocation": {"host": host, "wall_s": round(wall_s, 3)},
            "basis": "per-item wall clock of the full flow (chunking, all attempts, validation); long = n_chunks > 1"}


def run_batch(rows: list[dict], extract: Callable[[dict], dict], keys: RunKeys, out: Path, work_dir: Path,
              max_retries: int, host: Optional[str] = None, retry_failed: bool = False) -> BatchResult:
    """Process rows (resuming from work_dir/journal.jsonl), then write the scored and internal outputs."""
    host = host or host_name()
    ids = [r["item_id"] for r in rows]
    if len(set(ids)) != len(ids):
        raise BatchError("duplicate item_id in the input set")
    t0 = time.monotonic()
    with exclusive(work_dir):
        journal = Journal(work_dir / "journal.jsonl")
        want = {r["item_id"]: keys.cache_key(r) for r in rows}
        done: dict[str, dict] = {}
        for e in journal.entries:                       # latest matching entry wins
            if want.get(e["item_id"]) == e["cache_key"]:
                done[e["item_id"]] = e
        if retry_failed:
            done = {i: e for i, e in done.items() if e["record"]["status"] != "error"}
        n_reused = len([i for i in ids if i in done])
        n_processed = 0
        for row in rows:
            iid = row["item_id"]
            if iid in done:
                continue
            rec = extract_with_retries(row, extract, max_retries)
            entry = {"item_id": iid, "cache_key": want[iid], "host": host,
                     "finished_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "record": rec}
            journal.append(entry)
            done[iid] = entry
            n_processed += 1

        entries = [done[i] for i in ids]
        records = [{**e["record"], "host": e["host"], "cache_key": e["cache_key"]} for e in entries]
        officials = [r["official"] for r in records if r["status"] != "error" and r.get("official") is not None]
        fallback_ids = write_submission(out, officials, expected_ids=ids, allow_fallback=True)
        failures = [{"item_id": r["item_id"], "error_state": r.get("error_state"), "n_attempts": r["n_attempts"],
                     "attempts": r["attempts"], "host": r["host"], "submitted_as": "score.py EMPTY record"}
                    for r in records if r["item_id"] in set(fallback_ids)]
        atomic_write_jsonl(work_dir / "internal.jsonl", records)
        atomic_write_jsonl(work_dir / "failures.jsonl", failures)
        tp = _throughput(entries, time.monotonic() - t0, host)
        atomic_write_text(work_dir / "throughput.json", json.dumps(tp, indent=1) + "\n")
    return BatchResult(records, officials, fallback_ids, failures, tp, n_reused, n_processed,
                       journal.dropped_bytes)


# ---------- CLI ----------
def main(argv=None) -> int:
    from pipeline import run as pipeline_run
    from rules import switches

    ap = argparse.ArgumentParser(description="Resumable batch prediction (no scoring).")
    ap.add_argument("--items", required=True, help="input JSONL (relative to the repo root)")
    ap.add_argument("--out", required=True, help="scored predictions JSONL (relative to the repo root)")
    ap.add_argument("--work-dir", help="resume/internal/failure/throughput dir; default outputs/batch/<out stem>")
    ap.add_argument("--backend", choices=["replay", "llama"], default="llama")
    ap.add_argument("--recording")
    ap.add_argument("--config", default="config/default.json")
    ap.add_argument("--ids", help="comma-separated item_ids to run")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--retry-failed", action="store_true", help="re-run items that failed after the last retry")
    ap.add_argument("--expect", choices=["test", "dev_subset"], help="also require this exact ID set")
    ap.add_argument("--model-file", help="GGUF to hash and compare with config model.sha256")
    args = ap.parse_args(argv)

    try:
        cfg, backend, system, fewshot, info = pipeline_run.setup(args.config, args.backend, args.recording)
    except ValueError as e:
        ap.error(str(e))
    bcfg = cfg.get("batch") or {}
    if "max_retries" not in bcfg or "fallback_max_ratio" not in bcfg:
        ap.error("config has no frozen batch.max_retries / batch.fallback_max_ratio (RETRY-001, FALLBACK-001)")

    if args.backend == "replay":
        model_sha = sha256_file(args.recording)
    else:
        model_sha = cfg["model"].get("sha256")
        if args.model_file:
            got = sha256_file(resolve(args.model_file))
            if got != model_sha:
                print(f"model file sha256 {got} != config model.sha256 {model_sha}", file=sys.stderr)
                return 2
    keys = RunKeys(prompt_sha256=pipeline_run.prompt_hash(system, fewshot),
                   chunk_prompt_sha256=pipeline_run.chunk_prompt_sha256(), model_sha256=model_sha,
                   config_sha256=sha256_text(json.dumps(cfg, sort_keys=True)),
                   rulings=tuple(sorted(switches().items())))

    items = resolve(args.items)
    out = resolve(args.out)
    work_dir = resolve(args.work_dir) if args.work_dir else REPO / "outputs/batch" / out.stem
    rows = read_jsonl(items)
    if args.ids:
        keep = set(args.ids.split(","))
        rows = [r for r in rows if r["item_id"] in keep]
    if args.limit:
        rows = rows[: args.limit]

    ccfg = cfg.get("chunking")
    scfg = cfg.get("sweep")   # MR 14 aspect sweep; absent = off
    extract = lambda row: pipeline_run.extract_one(row, backend, system, fewshot, info, chunk_cfg=ccfg,  # noqa: E731
                                                   sweep_cfg=scfg, vote_cfg=cfg.get("voting"))  # MR 20
    try:
        res = run_batch(rows, extract, keys, out, work_dir, int(bcfg["max_retries"]),
                        retry_failed=args.retry_failed)
    except BatchError as e:
        print(f"batch: {e}", file=sys.stderr)
        return 2

    # Validate what was written (schema, official fields, spans, ID set). No scoring here.
    expected = {r["item_id"] for r in rows}
    if args.expect == "test":
        expected = {r["item_id"] for r in read_jsonl(checks.TEST_INPUTS)}
    elif args.expect == "dev_subset":
        expected = checks.dev_subset_ids()
    written = read_jsonl(out)
    problems = checks.check_prediction_rows(written, {**checks.item_texts(), **{r["item_id"]: r.get("text")
                                                                                 for r in rows if r.get("text")}},
                                            expected)
    n = len(rows)
    ratio = len(res.fallback_ids) / n if n else 0.0
    cap = float(bcfg["fallback_max_ratio"])
    meta = {"items_file": args.items, "items_sha256": sha256_file(items), "n_items": n,
            "out": args.out, "predictions_sha256": sha256_file(out), "work_dir": str(work_dir.relative_to(REPO))
            if work_dir.is_relative_to(REPO) else work_dir.name,
            "n_reused": res.n_reused, "n_processed": res.n_processed,
            "journal_dropped_bytes": res.journal_dropped_bytes,
            "n_ok": sum(r["status"] == "ok" for r in res.records),
            "n_partial": sum(r["status"] == "partial" for r in res.records),
            "n_failed": len(res.failures), "fallback_ids": res.fallback_ids, "fallback_ratio": round(ratio, 4),
            "fallback_max_ratio": cap, "max_retries": int(bcfg["max_retries"]),
            "within_fallback_cap": ratio <= cap, "validation_problems": problems,
            "submittable": ratio <= cap and not problems, "keys": keys.view(), "backend": args.backend,
            "run_info": info, "config": args.config, "chunking": ccfg, "sweep": scfg, "voting": cfg.get("voting"), "throughput": res.throughput,
            "internal_sha256": sha256_file(work_dir / "internal.jsonl")}
    atomic_write_text(work_dir / "meta.json", json.dumps(meta, indent=1) + "\n")
    summary = {k: meta[k] for k in ("n_items", "n_reused", "n_processed", "n_failed", "fallback_ratio",
                                    "submittable")}
    print(json.dumps(summary), file=sys.stderr)
    if problems:
        print("validation problems:\n" + "\n".join(problems[:20]), file=sys.stderr)
        return 1
    if ratio > cap:
        print(f"fallback ratio {ratio:.2%} > cap {cap:.2%}: fix or --retry-failed before submitting "
              f"(see {meta['work_dir']}/failures.jsonl)", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
