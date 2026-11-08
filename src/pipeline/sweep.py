"""MR 14 aspect sweep: one follow-up call per item that re-asks ONLY the aspects the first answer left null.

Enabled by config `sweep.enabled` (off when the key is absent). The follow-up continues the same conversation
(system prompt, item, the model's first answer) and is constrained to a schema with exactly the empty aspects.
Filled aspects go through the same MR 07 citation check as the first pass; the sweep never changes an aspect the
first pass filled, nor signal_type / actionable / comment. A failed sweep keeps the first-pass result.
"""
from __future__ import annotations

import copy
from typing import Optional

import jsonschema

from pipeline.prompt import output_schema

SWEEP_NOTE = (
    "Check again. Your answer left these aspects null: {missing}. Read the text once more for each of them, "
    "using the aspect definitions and per-source rules above. Fill an aspect only if the text judges the product "
    "on it: polarity, speaker, sentence_id and a short span copied verbatim from that sentence. Otherwise keep it "
    "null. Return ONE JSON object with exactly these keys: {missing}."
)


def missing_aspects(pred, aspects) -> list[str]:
    return [a for a in aspects if getattr(pred, a) is None]


def schema(missing: list[str]) -> dict:
    """The output schema restricted to the missing aspect keys (same Aspect definition, sentence_id required)."""
    full = output_schema()
    return {"type": "object", "$defs": copy.deepcopy(full["$defs"]),
            "properties": {a: copy.deepcopy(full["properties"][a]) for a in missing},
            "required": list(missing), "additionalProperties": False}


FRESH_NOTE = (
    "Label ONLY these aspects of the item above: {missing}. For each, fill it if the text judges the product on "
    "it: polarity, speaker, sentence_id and a short span copied verbatim from that sentence. Otherwise null. "
    "Return ONE JSON object with exactly these keys: {missing}."
)


def messages(first: list[dict], first_raw: str, missing: list[str], show_first: bool = True) -> list[dict]:
    """show_first: continue the first conversation (model sees its own answer); False: a fresh question appended
    to the item message, so the first answer's nulls do not anchor the second."""
    if show_first:
        note = SWEEP_NOTE.format(missing=", ".join(missing))
        return [*first, {"role": "assistant", "content": first_raw}, {"role": "user", "content": note}]
    note = FRESH_NOTE.format(missing=", ".join(missing))
    return [*first[:-1], {**first[-1], "content": first[-1]["content"] + "\n\n" + note}]


def too_long(span: str, max_words: Optional[int]) -> bool:
    """Config `sweep.max_span_words`: a sweep span longer than this is discarded (None = no cap)."""
    return max_words is not None and len(span.split()) > max_words


def validate(d: dict, missing: list[str]) -> Optional[str]:
    """None if `d` matches the restricted schema, else a short error."""
    errs = sorted(jsonschema.Draft202012Validator(schema(missing)).iter_errors(d), key=lambda e: list(e.absolute_path))
    if not errs:
        return None
    e = errs[0]
    return f"{'/'.join(map(str, e.absolute_path)) or '<root>'}: {e.message[:200]}"


def backend_for(backend, missing: list[str], timeout_s: Optional[float] = None):
    """A shallow copy of the backend whose output constraint is the restricted schema and, when given, whose
    per-call timeout is `timeout_s` (replay ignores both)."""
    b = copy.copy(backend)
    if getattr(b, "schema", None) is not None:
        b.schema = schema(missing)
    if timeout_s is not None and hasattr(b, "timeout"):
        b.timeout = timeout_s
    b.last_call = {}
    return b
