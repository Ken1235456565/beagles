"""Regenerate prompts/examples/rulings.jsonl from data/dev_subset.jsonl gold (MR 13). Dev-subset items only.

Each example = the pipeline's own user message (item_block) + the gold label as the model-output JSON
(sentence_id located by exact span). Long items are shown as a sentence subset ("view"; text, offsets and sentence IDs
unchanged). Run: PYTHONPATH=src python scripts/examples/build_ruling_examples.py
"""
from __future__ import annotations

import json

from cite import validate_quote
from pipeline.prompt import item_block, short_sid
from s2d.ingest import to_record
from s2d.io import REPO, read_jsonl, write_jsonl
from s2d.models import ASPECTS

# (item_id, ruling, first N sentences shown or None for all)
PICKS = [("CT-0003", 1, None), ("NW-0008", 3, 12), ("NW-0011", 5, 8), ("FDA-0005", 7, None), ("FDA-0047", 9, None)]


def build() -> list[dict]:
    rows = {r["item_id"]: r for r in read_jsonl(REPO / "data/dev_subset.jsonl")}
    out = []
    for iid, n, keep in PICKS:
        row = rows[iid]
        rec = to_record(row, "dev_subset")
        out_obj = {"signal_type": row["signal_type"], "actionable": row["actionable"]}
        for a in ASPECTS:
            g = row[a]
            if g is None:
                out_obj[a] = None
                continue
            chk = validate_quote(rec, g["span"])
            assert chk.ok, (iid, a, chk.reason)
            out_obj[a] = {"polarity": g["polarity"], "speaker": g["speaker"],
                          "sentence_id": short_sid(chk.sentence_id), "span": g["span"]}
        out_obj["comment"] = None
        if keep:
            shown = rec.sentences[:keep]
            assert all(o is None or int(o["sentence_id"][1:]) < keep for o in
                       (out_obj[a] for a in ASPECTS)), iid
            rec = rec.model_copy(update={"sentences": shown})
        out.append({"item_id": iid, "ruling": n, "input": item_block(rec),
                    "output": json.dumps({k: v for k, v in out_obj.items() if k != "comment"} | {"comment": "ruling example"},
                                         ensure_ascii=False)})
    return out


if __name__ == "__main__":
    write_jsonl(REPO / "prompts/examples/rulings.jsonl", build())
