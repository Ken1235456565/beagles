"""Citation spans are sliced from the source text by character offsets, never re-typed.

Rules (LABELING_GUIDE + ruling 10): exact characters and case, one sentence, no ellipsis, no normalization.

MR 07 adds validation against MR 05 internal records (sentence IDs + offsets):
  validate_citation(record, sentence_id, quote)  -- quote must occur verbatim, contiguously, inside that sentence
  validate_quote(record, quote)                  -- same, sentence found by search (predictions carry no IDs)
  check_prediction(record, pred)                 -- failed/unverifiable aspects -> null (official empty value);
                                                    reasons go to the internal error state only
A string match only proves the quote exists in the source; whether it supports the label is a human check (MR 12).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal, Optional

ELLIPSES = ("…", "...")
# Sentence end: . ! ? followed by whitespace and an uppercase letter/digit/quote/bracket.
_SENT_END = re.compile(r"(?<=[.!?])\s+(?=[\"'(\[A-Z0-9])")
# A-002: a period ending one of these tokens is not a sentence end (case-sensitive, compared after stripping
# leading brackets/quotes). "No." only counts before a digit ("No. 3"), "al." only after "et".
ABBREVIATIONS = frozenset({
    "vs.", "U.S.", "Dr.", "Drs.", "e.g.", "i.e.", "Inc.", "Ltd.", "Co.", "Corp.", "Fig.", "Figs.",
    "Mr.", "Ms.", "Mrs.", "Prof.", "approx.", "cf.", "Ref.", "Vol.",
})


class CitationError(ValueError):
    pass


def _is_abbreviation(text: str, end: int, next_char: str) -> bool:
    """True if the period at text[end-1] closes a known abbreviation."""
    ws = max(text.rfind(c, 0, end) for c in " \t\n\r")
    tok = text[ws + 1:end].lstrip("([\"'")
    if tok in ABBREVIATIONS:
        return True
    if tok == "No.":
        return next_char.isdigit()
    if tok == "al.":
        return text[:ws].rstrip().endswith("et")
    return False


def sentence_bounds(text: str) -> list[tuple[int, int]]:
    out, start = [], 0
    for m in _SENT_END.finditer(text):
        if _is_abbreviation(text, m.start(), text[m.end()]):
            continue
        out.append((start, m.start()))
        start = m.end()
    out.append((start, len(text)))
    return out


def slice_span(text: str, start: int, end: int) -> str:
    if not (0 <= start < end <= len(text)):
        raise CitationError(f"offsets out of range: {start}:{end} (len {len(text)})")
    span = text[start:end]
    _check_sliced(text, start, end, span)
    return span


def locate(text: str, candidate: str) -> tuple[int, int] | None:
    """Exact, case-sensitive search. Returns offsets of the first match inside a single sentence."""
    if not candidate:
        return None
    i = text.find(candidate)
    while i != -1:
        j = i + len(candidate)
        try:
            _check_sliced(text, i, j, candidate)
            return i, j
        except CitationError:
            i = text.find(candidate, i + 1)
    return None


def check_span(text: str, span: str) -> None:
    """Raise CitationError unless `span` is a valid citation of `text`."""
    if locate(text, span) is None:
        if span not in text:
            raise CitationError("span is not an exact substring of the text")
        raise CitationError("span crosses a sentence boundary or contains an ellipsis")


def _check_sliced(text: str, start: int, end: int, span: str) -> None:
    if span != span.strip():
        raise CitationError("span has leading/trailing whitespace")
    if any(e in span for e in ELLIPSES):
        raise CitationError("span contains an ellipsis")
    for s, e in sentence_bounds(text):
        if s <= start and end <= e:
            return
    raise CitationError("span crosses a sentence boundary")


# ---------------------------------------------------------------- MR 07: validation against internal records

Status = Literal["valid", "invalid", "unverifiable"]


@dataclass(frozen=True)
class CitationCheck:
    """Internal result. `span` (when valid) is the original-text slice text[start:end], never the input string.

    reason -- invalid: empty | ellipsis | edge_whitespace | unknown_sentence_id | outside_sentence | not_verbatim |
              stale_sentences;  unverifiable: body_missing | body_hash_mismatch
    """
    status: Status
    reason: Optional[str] = None
    sentence_id: Optional[str] = None
    start: Optional[int] = None
    end: Optional[int] = None
    span: Optional[str] = None

    @property
    def ok(self) -> bool:
        return self.status == "valid"


def _unverifiable(record) -> Optional[CitationCheck]:
    # Only a body matching the official hash can make a citation valid (no text / hash_mismatch never pass).
    if record.body_status != "ok" or not record.text:
        reason = "body_hash_mismatch" if record.body_status == "hash_mismatch" else "body_missing"
        return CitationCheck("unverifiable", reason)
    return None


def _quote_problem(quote: Optional[str]) -> Optional[str]:
    if not quote:
        return "empty"
    if any(e in quote for e in ELLIPSES):
        return "ellipsis"
    if quote != quote.strip():
        return "edge_whitespace"
    return None


def _in_sentence(record, sent, quote: str) -> Optional[CitationCheck]:
    i = sent.text.find(quote)
    if i == -1:
        return None
    start, end = sent.start + i, sent.start + i + len(quote)
    try:
        span = slice_span(record.text, start, end)
    except CitationError:                 # record sentences were built with a different splitter
        return CitationCheck("invalid", "stale_sentences", sent.sid)
    return CitationCheck("valid", None, sent.sid, start, end, span)


def validate_citation(record, sentence_id: str, quote: str) -> CitationCheck:
    """`record`: an s2d.records.InternalRecord (text, body_status, sentences)."""
    if (u := _unverifiable(record)) is not None:
        return u
    if (p := _quote_problem(quote)) is not None:
        return CitationCheck("invalid", p, sentence_id)
    sent = next((s for s in record.sentences if s.sid == sentence_id), None)
    if sent is None:
        return CitationCheck("invalid", "unknown_sentence_id", sentence_id)
    hit = _in_sentence(record, sent, quote)
    if hit is not None:
        return hit
    return CitationCheck("invalid", "outside_sentence" if quote in record.text else "not_verbatim", sentence_id)


def validate_quote(record, quote: str) -> CitationCheck:
    """Like validate_citation, but the sentence is the first one (text order) containing the quote verbatim."""
    if (u := _unverifiable(record)) is not None:
        return u
    if (p := _quote_problem(quote)) is not None:
        return CitationCheck("invalid", p)
    for sent in record.sentences:
        hit = _in_sentence(record, sent, quote)
        if hit is not None:
            return hit
    return CitationCheck("invalid", "outside_sentence" if quote in record.text else "not_verbatim")


def check_prediction(record, pred):
    """Validate every aspect span of an official Prediction against its internal record.

    Returns (prediction, checks): aspects whose span is not valid become null (the only official empty value);
    valid spans are re-set to the original-text slice (identical by construction). `checks`: aspect -> result.
    """
    from s2d.models import ASPECTS
    if pred.item_id != record.item_id:
        raise ValueError(f"prediction {pred.item_id} checked against record {record.item_id}")
    checks, update = {}, {}
    for a in ASPECTS:
        v = getattr(pred, a)
        if v is None:
            continue
        c = validate_quote(record, v.span)
        checks[a] = c
        update[a] = v.model_copy(update={"span": c.span}) if c.ok else None
    return pred.model_copy(update=update), checks


def citation_error_state(checks: dict) -> Optional[str]:
    """Internal error state (e.g. 'citation:safety=invalid/not_verbatim'); None when every check is valid."""
    bad = [f"{a}={c.status}/{c.reason}" for a, c in sorted(checks.items()) if not c.ok]
    return "citation:" + ",".join(bad) if bad else None


def citation_display(record, page: Optional[str] = None) -> dict:
    """Source title / URL / page for the UI only, and only those the source provides (nothing guessed)."""
    return {k: v for k, v in (("title", record.title), ("url", record.url), ("page", page)) if v}


def scorer_normalize(s: Optional[str]) -> str:
    """score.py's lowercase/whitespace normalization -- for reproducing span_f1 locally, never for submitted spans."""
    return " ".join((s or "").lower().split())
