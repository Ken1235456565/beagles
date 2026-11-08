"""Prompt assembly (MR 09): one item per call, full text given as sentence-ID lines from the MR 05 internal record.

The model-output JSON Schema is derived from the MR 06 schema (Prediction.model_json_schema()): item_id is set by
the pipeline, and each aspect also carries the sentence_id its span is copied from (checked by MR 07).
"""
from __future__ import annotations

import copy
import json

from s2d.io import REPO, read_jsonl, sha256_text
from s2d.models import ASPECTS, Prediction
from s2d.records import InternalRecord

SID_PATTERN = r"^s[0-9]{3,}$"


def load_system(path: str) -> str:
    return (REPO / path).read_text(encoding="utf-8")


def load_fewshot(path: str | None) -> list[dict]:
    """Few-shot examples must come from data/dev_subset.jsonl (checked by make check)."""
    if not path:
        return []
    from rules import enabled   # MR 13: an example tied to ruling N is skipped when RULING_N is off
    return [r for r in read_jsonl(REPO / path) if r.get("ruling") is None or enabled(r["ruling"])]


def short_sid(sid: str) -> str:
    """'CT-0003#s012' -> 's012' (the label shown to the model)."""
    return sid.rsplit("#", 1)[-1]


def item_block(rec: InternalRecord) -> str:
    head = json.dumps({"item_id": rec.item_id, "source": rec.source, "product": rec.product,
                       "published": rec.published, "title": rec.title}, ensure_ascii=False)
    if rec.body_status == "missing" or not rec.sentences:
        body = "(text unavailable)"
    else:
        body = "\n".join(f"[{short_sid(s.sid)}] {s.text}" for s in rec.sentences)
    return f"Item: {head}\nText:\n{body}"


def build_messages(rec: InternalRecord, system: str, fewshot: list[dict]) -> list[dict]:
    msgs = [{"role": "system", "content": system}]
    for ex in fewshot:
        msgs.append({"role": "user", "content": ex["input"]})
        msgs.append({"role": "assistant", "content": ex["output"]})
    msgs.append({"role": "user", "content": item_block(rec)})
    return msgs


def output_schema() -> dict:
    """JSON Schema that constrains llama-server output (grammar), derived from the MR 06 Prediction schema."""
    s = copy.deepcopy(Prediction.model_json_schema())
    s.pop("description", None)
    s.pop("title", None)
    s["properties"].pop("item_id")
    s["required"] = [r for r in s["required"] if r != "item_id"]
    assert set(ASPECTS) <= set(s["required"]), "all five aspect keys must be required"
    asp = s["$defs"]["Aspect"]
    asp["properties"]["sentence_id"] = {"type": "string", "pattern": SID_PATTERN}
    asp["required"] = ["polarity", "speaker", "sentence_id", "span"]
    return s


def prompt_hash(system: str, fewshot) -> str:
    """`fewshot`: a static example list, or an MR 19 pipeline.fewshot.Selector (hashed by its fingerprint)."""
    shots = fewshot.fingerprint() if hasattr(fewshot, "fingerprint") else fewshot
    return sha256_text(system + "\n" + json.dumps(shots, sort_keys=True, ensure_ascii=False)
                       + "\n" + json.dumps(output_schema(), sort_keys=True))
