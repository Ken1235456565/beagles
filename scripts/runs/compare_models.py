"""MR 15: two-stage model selection on the dev subset (never test, never holdout).

  python scripts/runs/compare_models.py --models-dir DIR [--stage 1|2|f16|reasoning] [--models a,b]
                                         [--cap-minutes N] [--port 8091] [--dry-run]

Stage 1: every candidate in config/models.json runs the same STAGE1_IDS (10 dev-side items covering long press
releases, trial registry records, adverse-event reports, labels, news and PubMed). Stage 2: the top two by
stage-1 composite run the other 29 dev items; their stage-1 + stage-2 predictions are merged and scored on all 39.
Ranking key: score.py composite (desc), then format-failure rate (asc), then seconds (asc).
`f16`: the winner's F16 file against its Q8_0 on all 39 (needs the F16 entry in config/models.json and its file).
`reasoning`: SmolLM3 with --reasoning on, stage-1 IDs, recorded separately (optional experiment, never ranked).
`chunk`: MR 10 / CHUNK-001 re-check for the selected model: every in-repo item body (dev, test, unlabeled; rendered
sentence-ID lines) counted with that model's tokenizer, plus the templated system prompt; writes a JSON summary.

Each variant serves its own llama-server on --port with the model's chat-template args (-c 8192), writes a
variant config (model + server only; prompt, rulings, decoding and chunking are config/default.json's, frozen per
MR 13/14) and runs pipeline.run --ids, then scripts/runs/score_dev.py (official score.py, raw output verbatim) into
runs/<id>/. Work files (configs, gold subsets, predictions, internal records with abstracts) stay in
outputs/scratch/mr15/ (gitignored). A results row per variant is appended to --results (JSONL).
Stops starting new variants after --cap-minutes; the current best stays.
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from s2d import split
from s2d.io import REPO, read_jsonl, sha256_file, write_jsonl

DEV_GOLD = "data/dev_subset.jsonl"
DEV_ITEMS = ("data/rehydrated/dev_subset.full.jsonl", "data/dev_subset.jsonl")
MODELS = "config/models.json"
DEFAULT_CFG = "config/default.json"
WORK = REPO / "outputs/scratch/mr15"
RESULTS = "docs/reports/model-selection-results.jsonl"
METRICS = ("signal_macro_f1", "actionable_f1", "aspect_f1", "polarity_qwk", "speaker_accuracy", "span_f1",
           "citation_validity")
# 10 dev-side items: long press releases (>7k chars), trial registry, adverse-event reports, labels, news, PubMed.
STAGE1_IDS = ("CT-0003", "CT-0023", "FDA-0005", "FDA-0040", "FDA-0047", "NW-0007", "NW-0051", "NW-0010",
              "PM-0004", "PM-0119")
STAGE1_SOURCES = {"ctgov", "fda_event", "fda_label", "press_release", "news", "pubmed"}


class NotDevSide(ValueError):
    """An ID outside the frozen dev subset was asked for (test or holdout)."""


def dev_ids() -> set[str]:
    return set(split.frozen_split().dev_ids)


def check_dev_only(ids, dev: set[str] | None = None) -> list[str]:
    ids = list(ids)
    dev = dev_ids() if dev is None else dev
    bad = sorted(set(ids) - dev)
    if bad:
        raise NotDevSide(f"refused: {len(bad)} id(s) not on the dev side (e.g. {bad[0]}); model selection reads "
                         "dev-side IDs only (no test, no holdout)")
    if len(set(ids)) != len(ids):
        raise NotDevSide("refused: duplicate ids")
    return ids


def stage_ids(stage: str, dev: set[str] | None = None) -> list[str]:
    dev = dev_ids() if dev is None else dev
    s1 = check_dev_only(STAGE1_IDS, dev)
    if stage in ("1", "reasoning"):
        return s1
    if stage == "2":
        return sorted(dev - set(s1))
    if stage in ("all", "f16"):
        return sorted(dev)
    raise ValueError(stage)


def rank_key(row: dict):
    comp = row.get("composite")
    return (-(comp if comp is not None else -1.0), row.get("format_failure_rate") or 0.0, row.get("elapsed_s") or 0.0)


def rank(rows: list[dict]) -> list[dict]:
    return sorted(rows, key=rank_key)


def top_models(rows: list[dict], n: int = 2) -> list[str]:
    out = []
    for r in rank(rows):
        if r["model_id"] not in out:
            out.append(r["model_id"])
    return out[:n]


def variant_config(base: dict, model: dict, port: int, server_args: list[str] | None = None) -> dict:
    cfg = json.loads(json.dumps(base))
    cfg["model"] = {k: model[k] for k in ("id", "repo", "revision", "file", "sha256", "quant", "llama_cpp_commit")}
    args = model["chat_template"]["server_args"] if server_args is None else server_args
    cfg["model"]["chat_template"] = "embedded GGUF template; llama-server " + " ".join(args) + " -c 8192"
    cfg["server"] = {"url": f"http://127.0.0.1:{port}"}
    return cfg


def find_model(models: dict, model_id: str) -> dict:
    for m in models["models"] + models.get("quant_variants", []):
        if m["id"] == model_id:
            return m
    raise KeyError(model_id)


def _get(url: str, timeout: float = 2) -> dict:
    with urllib.request.urlopen(url, timeout=timeout) as r:   # 127.0.0.1 only
        return json.loads(r.read())


@contextlib.contextmanager
def serve(gguf: Path, args: list[str], port: int, log: Path):
    cmd = ["llama-server", "-m", str(gguf), "--host", "127.0.0.1", "--port", str(port), "-c", "8192", *args]
    with log.open("w") as fh:
        p = subprocess.Popen(cmd, stdout=fh, stderr=subprocess.STDOUT)
    try:
        t0 = time.time()
        while time.time() - t0 < 300:
            if p.poll() is not None:
                raise RuntimeError(f"llama-server exited {p.returncode}; see {log}")
            try:
                if _get(f"http://127.0.0.1:{port}/health").get("status") == "ok":
                    break
            except Exception:
                time.sleep(0.5)
        props = _get(f"http://127.0.0.1:{port}/props")
        yield {"load_s": round(time.time() - t0, 2), "n_ctx": (props.get("default_generation_settings") or {}).get("n_ctx")}
    finally:
        p.terminate()
        try:
            p.wait(timeout=20)
        except subprocess.TimeoutExpired:
            p.kill()


def _rel(p: Path) -> str:
    return str(p.relative_to(REPO))


def score(pred: Path, scored_ids, gold_rows: list[dict], items: str, work: Path, name: str) -> dict:
    """score.py counts every row of the items file, so gold AND items are cut to exactly the scored IDs."""
    ids = set(scored_ids)
    gold, sub_items = work / f"{name}.gold.jsonl", work / f"{name}.items.jsonl"
    write_jsonl(gold, [r for r in gold_rows if r["item_id"] in ids])
    write_jsonl(sub_items, [r for r in read_jsonl(REPO / items) if r["item_id"] in ids])
    time.sleep(1.1)   # run IDs have one-second resolution; never let two scorings share one
    out = subprocess.run([sys.executable, "scripts/runs/score_dev.py", "--pred", _rel(pred), "--gold", _rel(gold),
                          "--items", _rel(sub_items)], cwd=REPO, capture_output=True, text=True,
                         env={**os.environ, "PYTHONPATH": "src"})
    if out.returncode:
        raise RuntimeError(out.stderr)
    run_dir = out.stdout.splitlines()[0].split("run dir: ", 1)[1].strip()
    raw = json.loads((REPO / run_dir / "score_raw.json").read_text())["all"]   # score.py's own block, verbatim
    if raw["n_items"] != len(ids):
        raise RuntimeError(f"score.py scored {raw['n_items']} items, expected {len(ids)}")
    return {"run_dir": run_dir, "raw": raw}


def run_variant(name: str, model: dict, gguf: Path, server_args: list[str], ids: list[str], port: int,
                work: Path, base: dict, items: str, gold_rows: list[dict]) -> dict:
    cfg = variant_config(base, model, port, server_args)
    cfg_path = work / f"{name}.config.json"
    cfg_path.write_text(json.dumps(cfg, indent=1) + "\n")
    pred = work / f"{name}.jsonl"
    with serve(gguf, server_args, port, work / f"{name}.server.log") as srv:
        p = subprocess.run([sys.executable, "-m", "pipeline.run", "--items", items, "--out", _rel(pred),
                            "--backend", "llama", "--config", _rel(cfg_path), "--ids", ",".join(ids)],
                           cwd=REPO, env={**os.environ, "PYTHONPATH": "src"}, capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(p.stderr[-2000:])
    meta = json.loads(Path(str(pred) + ".meta.json").read_text())
    return {"pred": pred, "meta": meta, "load_s": srv["load_s"], "n_ctx": srv["n_ctx"]}


def row_for(name: str, stage: str, model: dict, quant: str, server_args: list[str], ids: list[str],
            parts: list[dict], scored: dict) -> dict:
    raw = scored["raw"]
    n_fail = sum(len(p["meta"]["failures"]) for p in parts)
    elapsed = round(sum(p["meta"]["elapsed_s"] for p in parts), 3)
    return {"variant": name, "stage": stage, "model_id": model["id"], "quant": quant, "server_args": server_args,
            "n_items": len(ids), "composite": raw.get("composite"), **{m: raw.get(m) for m in METRICS},
            "format_failures": n_fail, "format_failure_rate": round(n_fail / len(ids), 4),
            "failed_ids": sorted(f["item_id"] for p in parts for f in p["meta"]["failures"]),
            "elapsed_s": elapsed, "seconds_per_item": round(elapsed / len(ids), 2),
            "run_dir": scored["run_dir"], "prompt_sha256": parts[0]["meta"]["prompt_sha256"],
            "rulings": parts[0]["meta"]["rulings"],
            "predictions_sha256": [sha256_file(p["pred"]) for p in parts],
            "host": socket.gethostname().split(".")[0],
            "at": dt.datetime.now().astimezone().isoformat(timespec="seconds")}


CHUNK_ITEMS = ("data/rehydrated/dev_subset.full.jsonl", "data/rehydrated/test_inputs.full.jsonl",
               "data/rehydrated/unlabeled.full.jsonl")


def chunk_review(model: dict, gguf: Path, port: int, work: Path, base: dict) -> dict:
    from pipeline import chunking
    from pipeline.backends import LlamaServerBackend
    from pipeline.prompt import load_system, short_sid
    from s2d.ingest import to_record

    be = LlamaServerBackend(f"http://127.0.0.1:{port}", base["decoding"])
    system = load_system(base["prompt"]["system"])
    counts, n_items = {}, 0
    with serve(gguf, model["chat_template"]["server_args"], port, work / "chunk.server.log"):
        req = urllib.request.Request(f"http://127.0.0.1:{port}/apply-template", headers={"Content-Type": "application/json"},
                                     data=json.dumps({"messages": [{"role": "system", "content": system},
                                                                   {"role": "user", "content": ""}]}).encode())
        with urllib.request.urlopen(req, timeout=60) as r:
            sys_tokens = be.count_tokens(json.loads(r.read())["prompt"])
        for path in CHUNK_ITEMS:
            if not (REPO / path).exists():
                continue
            for row in read_jsonl(REPO / path):
                rec = to_record(row, "other")
                if not rec.sentences:
                    continue
                n_items += 1
                body = "\n".join(chunking.line(short_sid(s.sid), s.text) for s in rec.sentences)
                counts[row["item_id"]] = be.count_tokens(body)
    thr = base["chunking"]["threshold_tokens"]
    ctx, out_tokens = 8192, base["decoding"]["max_tokens"]
    top = sorted(counts.items(), key=lambda kv: -kv[1])[:5]
    return {"model_id": model["id"], "quant": model["quant"], "n_items_with_text": n_items,
            "templated_system_tokens": sys_tokens, "ctx": ctx, "max_tokens": out_tokens,
            "body_budget": ctx - sys_tokens - out_tokens, "threshold_tokens": thr,
            "n_over_threshold": sum(v > thr for v in counts.values()), "longest": top,
            "threshold_fits_budget": thr <= ctx - sys_tokens - out_tokens}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models-dir", required=True)
    ap.add_argument("--stage", choices=["1", "2", "f16", "reasoning", "chunk"], default="1")
    ap.add_argument("--models", help="comma-separated model ids (default: all for stage 1; top 2 for stage 2)")
    ap.add_argument("--port", type=int, default=8091)
    ap.add_argument("--cap-minutes", type=float, default=90)
    ap.add_argument("--results", default=RESULTS)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)

    dev = dev_ids()
    ids = stage_ids(a.stage, dev) if a.stage != "chunk" else []
    models = json.loads((REPO / MODELS).read_text())
    base = json.loads((REPO / DEFAULT_CFG).read_text())
    items = next(p for p in DEV_ITEMS if (REPO / p).exists())
    gold_rows = [r for r in read_jsonl(REPO / DEV_GOLD) if r["item_id"] in dev]
    results_path = REPO / a.results
    prior = read_jsonl(results_path) if results_path.exists() else []
    session = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    work = WORK / session
    work.mkdir(parents=True, exist_ok=True)

    if a.models:
        chosen = a.models.split(",")
    elif a.stage == "1":
        chosen = [m["id"] for m in models["models"] if m.get("quant") == "Q8_0"]
    elif a.stage == "2":
        chosen = top_models([r for r in prior if r["stage"] == "1"], 2)
    elif a.stage == "reasoning":
        chosen = ["smollm3-3b"]
    elif a.stage == "chunk":
        chosen = [m["id"] for m in models["models"] if m.get("final")]
    else:
        chosen = top_models([r for r in prior if r["stage"] == "1+2"], 1)
    if not chosen:
        ap.error(f"no models for stage {a.stage} (missing earlier-stage rows in {a.results}?)")

    if a.stage == "chunk":
        model = find_model(models, chosen[0])
        res = chunk_review(model, Path(a.models_dir) / model["file"], a.port, work, base)
        out = REPO / "docs/reports/model-selection-chunk-review.json"
        out.write_text(json.dumps(res, indent=1) + "\n")
        print(json.dumps(res))
        return 0
    t0 = time.time()
    for mid in chosen:
        if time.time() - t0 > a.cap_minutes * 60:
            print(f"time cap {a.cap_minutes} min reached; {mid} and later skipped (keep current best)")
            break
        model = find_model(models, mid)
        variants = []
        if a.stage == "f16":
            f16 = find_model(models, f"{mid}-f16")
            variants = [(f16, f16["chat_template"]["server_args"], "F16")]
        elif a.stage == "reasoning":
            args = [x for x in model["chat_template"]["server_args"]]
            if "--reasoning" in args:
                i = args.index("--reasoning")
                args[i + 1] = "on"
            variants = [(model, args, "Q8_0")]
        else:
            variants = [(model, model["chat_template"]["server_args"], model["quant"])]
        for m, sargs, quant in variants:
            name = f"s{a.stage}-{m['id']}"
            print(f"[{name}] {len(ids)} dev items, server args {' '.join(sargs)}", flush=True)
            if a.dry_run:
                continue
            gguf = Path(a.models_dir) / m["file"]
            if sha256_file(gguf) != m["sha256"]:
                raise SystemExit(f"{gguf.name}: sha256 differs from {MODELS}")
            part = run_variant(name, m, gguf, sargs, ids, a.port, work, base, items, gold_rows)
            parts, stage_label, all_ids = [part], a.stage, ids
            if a.stage == "2":   # merge with this model's stage-1 predictions and score all 39
                s1 = [r for r in prior if r["stage"] == "1" and r["model_id"] == mid]
                s1_pred = WORK / s1[-1]["work_session"] / f"s1-{mid}.jsonl"
                merged = work / f"s12-{mid}.jsonl"
                rows = read_jsonl(s1_pred) + read_jsonl(part["pred"])
                write_jsonl(merged, rows)
                s1_meta = json.loads(Path(str(s1_pred) + ".meta.json").read_text())
                stage2_scored = score(part["pred"], ids, gold_rows, items, work, name)
                r2 = row_for(name, "2", m, quant, sargs, ids, [part], stage2_scored)
                r2["work_session"] = session
                with results_path.open("a") as fh:
                    fh.write(json.dumps(r2) + "\n")
                parts = [{"pred": s1_pred, "meta": s1_meta}, part]
                part = {"pred": merged, "meta": part["meta"]}
                stage_label, all_ids = "1+2", sorted(set(ids) | set(STAGE1_IDS))
                name = f"s12-{mid}"
            scored = score(part["pred"], all_ids, gold_rows, items, work, name)
            row = row_for(name, stage_label, m, quant, sargs, all_ids, parts, scored)
            row["work_session"] = session
            with results_path.open("a") as fh:
                fh.write(json.dumps(row) + "\n")
            print(json.dumps({k: row[k] for k in ("variant", "composite", "format_failure_rate", "elapsed_s",
                                                  "run_dir")}), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
