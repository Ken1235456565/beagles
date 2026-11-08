"""Raw model text -> official Prediction (MR 09). Invalid output is an explicit error state, never a silent default.

Order: extract JSON -> model-output schema (derived from MR 06) -> Prediction (MR 06) -> citations (MR 07).
Error states (OutputError.state): empty_output | refusal | invalid_json | schema_invalid.
"""
from __future__ import annotations

import copy
import json
import re
from typing import Optional

import jsonschema
from pydantic import ValidationError

from cite import CitationCheck, validate_citation, validate_quote
from pipeline.prompt import output_schema
from s2d.models import ASPECTS, Prediction
from s2d.records import InternalRecord

_JSON = re.compile(r"\{.*\}", re.S)
_REFUSAL = re.compile(r"^\W*(I'?m sorry|I am sorry|sorry,|I can(?:'|no)?t|I am unable|I'?m unable|"
                      r"I won'?t|As an AI)", re.I)
MAX_COMMENT_WORDS = 20


class OutputError(ValueError):
    def __init__(self, state: str, detail: str = ""):
        super().__init__(f"{state}: {detail}" if detail else state)
        self.state = state
        self.detail = detail


def _lenient_schema() -> dict:
    """The constraint schema, except sentence_id is optional (recordings made before MR 09 have none;
    those spans are checked by quote search instead)."""
    s = copy.deepcopy(output_schema())
    s["$defs"]["Aspect"]["required"] = ["polarity", "speaker", "span"]
    return s


_VALIDATOR = jsonschema.Draft202012Validator(_lenient_schema())


def extract_json(raw: Optional[str]) -> dict:
    if raw is None or not raw.strip():
        raise OutputError("empty_output")
    m = _JSON.search(raw)
    if not m:
        raise OutputError("refusal" if _REFUSAL.search(raw) else "invalid_json", "no JSON object in model output")
    try:
        d = json.loads(m.group(0))
    except json.JSONDecodeError as e:
        raise OutputError("invalid_json", str(e)) from None
    if not isinstance(d, dict):
        raise OutputError("invalid_json", "top-level value is not an object")
    return d


def to_prediction(item_id: str, d: dict) -> tuple[Prediction, dict[str, Optional[str]], list[str]]:
    """Returns (prediction, sentence ids per non-null aspect, notes). Raises OutputError('schema_invalid')."""
    errs = sorted(_VALIDATOR.iter_errors(d), key=lambda e: list(e.absolute_path))
    if errs:
        e = errs[0]
        where = "/".join(map(str, e.absolute_path)) or "<root>"
        raise OutputError("schema_invalid", f"{where}: {e.message[:200]}")
    notes: list[str] = []
    out = {"item_id": item_id, "signal_type": d["signal_type"], "actionable": d["actionable"]}
    sids: dict[str, Optional[str]] = {}
    for a in ASPECTS:
        v = d[a]
        if v is None:
            out[a] = None
            continue
        out[a] = {"polarity": v["polarity"], "speaker": v["speaker"], "span": v["span"]}
        sids[a] = v.get("sentence_id")
    comment = d.get("comment")
    if comment is not None and comment.strip():
        words = comment.split()
        if len(words) > MAX_COMMENT_WORDS:
            notes.append(f"comment truncated from {len(words)} to {MAX_COMMENT_WORDS} words")
        out["comment"] = " ".join(words[:MAX_COMMENT_WORDS])
    try:
        return Prediction.model_validate(out), sids, notes
    except ValidationError as e:
        raise OutputError("schema_invalid", str(e).splitlines()[0]) from None


# MR 14: re-locate a quote that failed only because of typing noise, inside its own sentence. The result is always
# validated again by MR 07 (validate_citation) and is the original-text slice; anything not unique fails.
# Every quote mark (straight or curly, single or double) folds to one: models swap ' and " freely.
_FOLD = {"\u2018": "'", "\u2019": "'", "\u201c": "'", "\u201d": "'", '"': "'", "\u2013": "-", "\u2014": "-",
         "\u00a0": " "}
_DROP = {"\u00ae", "\u2122", "\u00a9"}          # (R) (TM) (C): models routinely leave them out


def _fold(s: str) -> tuple[str, list[int]]:
    """Normalized string and, per normalized char, its index in `s` (runs of whitespace -> one space)."""
    out, idx = [], []
    for i, ch in enumerate(s):
        if ch in _DROP:
            continue
        ch = _FOLD.get(ch, ch)
        if ch.isspace():
            if out and out[-1] == " ":
                continue
            ch = " "
        out.append(ch)
        idx.append(i)
    return "".join(out), idx


def _all(hay: str, needle: str) -> list[int]:
    hits, i = [], hay.find(needle)
    while i != -1:
        hits.append(i)
        i = hay.find(needle, i + 1)
    return hits


def relocate(rec: InternalRecord, sentence_id: Optional[str], quote: str) -> Optional[CitationCheck]:
    """Inside the sentence the model named only: a unique match after folding quotes/dashes/whitespace and dropping
    (R)/(TM)/(C), mapped back to original offsets and re-checked by MR 07. A quote found in another sentence stays
    outside_sentence (MR 09). Returns a valid check with reason 'relocated', or None (the failure stands)."""
    sent = next((s for s in rec.sentences if s.sid == sentence_id), None) if quote else None
    if sent is None:
        return None
    hay, idx = _fold(sent.text)
    needle = _fold(quote)[0].strip()
    hits = _all(hay, needle) if needle else []
    if len(hits) != 1:
        return None
    a, b = idx[hits[0]], idx[hits[0] + len(needle) - 1] + 1
    c = validate_citation(rec, sent.sid, sent.text[a:b])
    return CitationCheck("valid", "relocated", c.sentence_id, c.start, c.end, c.span) if c.ok else None


def cite_aspects(rec: InternalRecord, pred: Prediction,
                 sids: dict[str, Optional[str]]) -> tuple[Prediction, dict[str, CitationCheck]]:
    """MR 07 citation check per aspect, by the model's sentence ID when given. Aspects whose citation is not
    valid become null (the official empty value); valid spans are reset to the original-text slice."""
    if pred.item_id != rec.item_id:
        raise ValueError(f"prediction {pred.item_id} checked against record {rec.item_id}")
    checks, update = {}, {}
    for a in ASPECTS:
        v = getattr(pred, a)
        if v is None:
            continue
        sid = sids.get(a)
        c = validate_citation(rec, f"{rec.item_id}#{sid}", v.span) if sid else validate_quote(rec, v.span)
        if not c.ok and c.reason == "not_verbatim" and sid:
            c = relocate(rec, c.sentence_id, v.span) or c
        checks[a] = c
        update[a] = v.model_copy(update={"span": c.span}) if c.ok else None
    return pred.model_copy(update=update), checks


# ---------------------------------------------------------------- MR 14: source conventions of the labeling guide
# Applied after the citation check and before the rulings (run._finish). Only fields the guide fixes by source
# are touched; news keeps the model's speaker. Every change is listed in the item's notes.

SPEAKER_BY_SOURCE = {"pubmed": "researcher", "ctgov": "company", "fda_label": "regulator",
                     "fda_notice": "regulator", "press_release": "company"}
_REPORTER = re.compile(r"Reporter: ([^.]+)\.")
_REACTIONS = re.compile(r"Reactions: (.+?)\. Serious:")
HCP_REPORTERS = {"physician", "pharmacist", "other health professional", "health professional"}
# fda_event reactions that are not a safety judgment (LABELING_GUIDE, ruling 7 module rules.r7_ae_cap).
SPECIAL_REACTIONS = {"off label use", "off-label use", "product use issue", "no adverse event",
                     "drug ineffective", "disease progression", "malignant neoplasm progression",
                     "inability to afford medication", "product unavailable"}


def source_speaker(source: str, text: Optional[str]) -> Optional[str]:
    """The speaker the guide fixes for this source; None = decided per aspect (news) or unknown reporter."""
    if source in SPEAKER_BY_SOURCE:
        return SPEAKER_BY_SOURCE[source]
    if source == "fda_event" and text and (m := _REPORTER.search(text)):
        rep = m.group(1).strip().lower()
        return "patient" if rep == "consumer" else "hcp" if rep in HCP_REPORTERS else None
    return None


def reaction_span(text: Optional[str]) -> Optional[tuple[int, int]]:
    """Offsets of the first contiguous run of safety reactions in an fda_event text (guide: span = the reaction
    words), stopping before a special reaction; None if there is no such run."""
    if not text or not (m := _REACTIONS.search(text)):
        return None
    run, pos = None, m.start(1)
    for part in m.group(1).split(", "):
        s, e = pos, pos + len(part)
        pos = e + 2
        if part.strip().lower() in SPECIAL_REACTIONS:
            if run:
                break
            continue
        run = (run[0], e) if run else (s, e)
    return run


def apply_source_conventions(item, pred: Prediction) -> tuple[Prediction, list[str]]:
    """Speaker by source (all sources but news); fda_event safety span = the reaction words (sliced by offset)."""
    from cite import slice_span
    notes, update = [], {}
    spk = source_speaker(item.source, item.text)
    span_off = reaction_span(item.text) if item.source == "fda_event" else None
    for a in ASPECTS:
        v = getattr(pred, a)
        if v is None:
            continue
        new = {}
        if spk and v.speaker != spk:
            new["speaker"] = spk
            notes.append(f"source_convention:{a}.speaker {v.speaker}->{spk}")
        if a == "safety" and span_off:
            span = slice_span(item.text, *span_off)
            if span != v.span:
                new["span"] = span
                notes.append("source_convention:safety.span=reactions")
        if new:
            update[a] = v.model_copy(update=new)
    return (pred.model_copy(update=update) if update else pred), notes
