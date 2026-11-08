"""Write the CI replay recording from a live predict.py work dir (docs/agent/CI.md, "re-record").

  python scripts/ci/record_replay.py --work <predict work-dir> [--out ci/replay/default.json] [--source-run runs/<id>]

Keeps only the raw model output per item (no item text). Refuses work dirs with failed, chunked or swept items,
or a replay backend (a recording must come from a live model).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from pipeline import fewshot as fewshot_mod
from pipeline.prompt import load_fewshot, load_system, prompt_hash
from pipeline.run import load_config
from s2d.io import REPO, read_jsonl


def build(work: Path, config: str, source_run: str | None) -> dict:
    rows = read_jsonl(work / "internal.jsonl")
    bad = [r["item_id"] for r in rows if r["status"] == "error" or r.get("n_chunks", 1) > 1 or r.get("sweep")
           or not isinstance(r.get("raw_output"), str)]
    if bad:
        raise SystemExit(f"record_replay: refused, items not recordable (failed/chunked/swept): {', '.join(bad)}")
    calls = [r["calls"][0] for r in rows]
    if any(c.get("backend") != "llama" for c in calls):
        raise SystemExit("record_replay: refused, recordings come from a live (llama) run only")
    cfg = load_config(config)
    c0 = calls[0]
    return {"meta": {"kind": "CI replay: raw outputs of a live dev-subset run (docs/agent/CI.md)",
                     "source_run": source_run, "config": config,
                     "prompt_sha256": prompt_hash(load_system(cfg["prompt"]["system"]),
                                                  fewshot_mod.from_config(cfg["prompt"])   # MR 19
                                                  or load_fewshot(cfg["prompt"].get("fewshot"))),
                     "model": {**c0["model"], "quant": c0["quant"]}, "decoding": c0["decoding"]},
            "responses": {r["item_id"]: r["raw_output"] for r in sorted(rows, key=lambda r: r["item_id"])}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--out", default="ci/replay/default.json")
    ap.add_argument("--config", default="config/default.json")
    ap.add_argument("--source-run")
    a = ap.parse_args(argv)
    work = Path(a.work) if Path(a.work).is_absolute() else REPO / a.work
    rec = build(work, a.config, a.source_run)
    out = REPO / a.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {a.out}: {len(rec['responses'])} responses, prompt_sha256 {rec['meta']['prompt_sha256'][:12]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
