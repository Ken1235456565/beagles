"""Record fresh model responses for regression fixtures. Never replaces existing recordings.

  python scripts/record.py [--ids CT-0003,FDA-0005,NW-0007]

Writes tests/recordings/_new/replay_basic.json and a diff report. Check the diff, then move it into place
(and regenerate tests/fixtures/replay_expected.jsonl) in a separate commit that states the reason.
"""
import argparse
import difflib
import json

from pipeline import fewshot as fewshot_mod
from pipeline.backends import LlamaServerBackend
from pipeline.prompt import build_messages, load_fewshot, load_system, output_schema, prompt_hash
from s2d.ingest import to_record
from s2d.io import REPO, read_jsonl, sha256_text

ap = argparse.ArgumentParser()
ap.add_argument("--items", default="tests/fixtures/replay_items.jsonl")
ap.add_argument("--config", default="config/default.json")
args = ap.parse_args()
cfg = json.loads((REPO / args.config).read_text())
system, fewshot = load_system(cfg["prompt"]["system"]), load_fewshot(cfg["prompt"].get("fewshot"))
fewshot = fewshot_mod.from_config(cfg["prompt"]) or fewshot   # MR 19: per-item examples, as in pipeline.run
be = LlamaServerBackend(cfg["server"]["url"], cfg["decoding"], schema=output_schema())
rows = read_jsonl(REPO / args.items)
resp = {r["item_id"]: be.complete(r["item_id"], build_messages(to_record(r, "other"), system, fewshot_mod.resolve(fewshot, r)))
        for r in rows}
rec = {"meta": {"kind": "model recording", "model": cfg["model"], "decoding": cfg["decoding"],
                "prompt_sha256": prompt_hash(system, fewshot), "config": args.config,
                "input_sha256": {r["item_id"]: sha256_text(json.dumps(r, sort_keys=True, ensure_ascii=False)) for r in rows}},
       "responses": resp}
new = REPO / "tests/recordings/_new/replay_basic.json"
new.parent.mkdir(parents=True, exist_ok=True)
new.write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n")
old = REPO / "tests/recordings/replay_basic.json"
diff = difflib.unified_diff(old.read_text().splitlines(), new.read_text().splitlines(), str(old.name), "_new", lineterm="")
report = REPO / "tests/recordings/_new/DIFF.txt"
report.write_text("\n".join(diff) + "\n")
print(f"wrote {new.relative_to(REPO)} and {report.relative_to(REPO)}; review before replacing anything")
