"""Long-material chunking and per-item merge (MR 10). Pure functions: no model, no I/O.

Threshold and overlap are frozen in config/default.json `chunking` (decision CHUNK-001, DECISION_QUEUE.md), counted
in model-tokenizer tokens over the rendered sentence-ID body (the `[s000] text` lines the model sees).

- plan_chunks: body tokens <= threshold -> one chunk (the MR 09 single-call path, unchanged). Above it: consecutive
  sentence windows of at most `threshold` tokens; each window after the first starts with whole sentences from the
  end of the previous one covering >= `overlap` tokens. Sentences are never split (a span must lie in one sentence),
  so every sentence is in at least one chunk and an overlapped sentence keeps its MR 05 sentence ID.
- merge_chunks: per official output unit (one item: signal_type, actionable, five aspects). Agreeing chunks merge;
  an aspect only one chunk saw is kept (a chunk not seeing an aspect is not a conflict). Conflicts are returned for
  adjudication on the relevant original sentences; scores are never averaged and quotes never concatenated: a
  merged aspect is always one chunk's (or the adjudication's) single-sentence citation.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional

from s2d.models import ASPECTS

TokenCounter = Callable[[str], int]

# Text added to chunk / adjudication user messages (hashed into the run meta as chunk_prompt_sha256).
CHUNK_NOTE = ("Note: this material is long and is given in parts. This is part {k} of {n} (sentences {first}-{last} "
              "of {total}); parts overlap by a few sentences. Judge only from the sentences shown and cite their "
              "sentence IDs.")
ADJUDICATION_NOTE = ("Note: separate parts of this long material gave conflicting judgments for: {fields}. Only the "
                     "relevant sentences are shown, with their original sentence IDs. Re-judge from these sentences.")


def estimate_tokens(text: str) -> int:
    """Fallback when the backend has no tokenizer (replay / fixed responses): UTF-8 bytes / 3, rounded up. English
    BPE averages ~4 bytes per token, so this over-counts and can only route to chunking early, never late."""
    return (len(text.encode("utf-8")) + 2) // 3


def line(sid_label: str, text: str) -> str:
    """One rendered body line, as pipeline.prompt.item_block shows it."""
    return f"[{sid_label}] {text}"


@dataclass(frozen=True)
class Chunk:
    index: int
    start: int            # first sentence index (inclusive)
    end: int              # last sentence index (exclusive)
    tokens: int


def plan_chunks(lines: list[str], count: TokenCounter, threshold: int, overlap: int,
                total_tokens: Optional[int] = None) -> list[Chunk]:
    """`lines`: rendered body lines in text order. Returns chunks covering every line, in order.

    `total_tokens` (optional): the whole body's count, if already known (avoids a per-line count when <= threshold).
    """
    if threshold <= 0 or overlap < 0 or overlap >= threshold:
        raise ValueError(f"bad chunking parameters: threshold={threshold}, overlap={overlap}")
    n = len(lines)
    total = count("\n".join(lines)) if total_tokens is None else total_tokens
    if total <= threshold or n <= 1:
        return [Chunk(0, 0, n, total)]
    sizes = [count(x) + 1 for x in lines]          # +1: the newline joining lines (an upper bound)
    chunks: list[Chunk] = []
    start = 0
    while True:
        end, used = start, 0
        while end < n and (end == start or used + sizes[end] <= threshold):
            used += sizes[end]
            end += 1                                  # a single over-threshold sentence still gets its own chunk
        chunks.append(Chunk(len(chunks), start, end, used))
        if end >= n:
            return chunks
        back, nxt = 0, end
        while nxt - 1 > start and back < overlap:
            nxt -= 1
            back += sizes[nxt]
        if back + sizes[end] > threshold:             # overlap must leave room for at least one new sentence
            while nxt < end and back + sizes[end] > threshold:
                back -= sizes[nxt]
                nxt += 1
        start = max(nxt, start + 1)


# ---- merge -------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Candidate:
    """One chunk's (citation-checked) judgment for one item."""
    chunk: int
    signal_type: str
    actionable: str
    aspects: dict            # aspect -> None | {"polarity", "speaker", "span", "sentence_id"} (full sentence ID)
    comment: Optional[str] = None


@dataclass
class Merge:
    signal_type: Optional[str]            # None = conflict, needs adjudication
    actionable: Optional[str]
    aspects: dict                          # aspect -> merged value (None = null); conflicting aspects absent
    conflicts: list[str] = field(default_factory=list)   # field names to adjudicate
    relevant_sids: list[str] = field(default_factory=list)
    comment: Optional[str] = None


def _judgment(v: dict) -> tuple:
    return (v["polarity"], v["speaker"])


def merge_chunks(cands: list[Candidate]) -> Merge:
    if not cands:
        raise ValueError("no chunk results to merge")
    conflicts: list[str] = []
    relevant: list[str] = []
    out_aspects: dict = {}
    for a in ASPECTS:
        seen = [c.aspects.get(a) for c in cands if c.aspects.get(a) is not None]
        if not seen:
            out_aspects[a] = None
        elif len({_judgment(v) for v in seen}) == 1:
            out_aspects[a] = dict(seen[0])            # first (text-order) chunk's own single-sentence citation
        else:
            conflicts.append(a)
            relevant += [v["sentence_id"] for v in seen]
    sig = {c.signal_type for c in cands}
    act = {c.actionable for c in cands}
    signal = next(iter(sig)) if len(sig) == 1 else None
    actionable = next(iter(act)) if len(act) == 1 else None
    if signal is None:
        conflicts.append("signal_type")
    if actionable is None:
        conflicts.append("actionable")
    if signal is None or actionable is None:   # item-level judgment: every cited sentence is relevant evidence
        relevant += [v["sentence_id"] for c in cands for v in c.aspects.values() if v is not None]
    comment = next((c.comment for c in cands if c.comment), None)
    return Merge(signal, actionable, out_aspects, conflicts, sorted(set(relevant)), comment)


def relevant_window(sids: list[str], cited: list[str], lines: list[str], count: TokenCounter,
                    threshold: int, context: int = 1) -> list[int]:
    """Sentence indexes to show the adjudicator: each cited sentence plus `context` neighbours on each side, in text
    order, within `threshold` tokens (cited sentences first, then neighbours, nearest first). No cited sentence
    (e.g. a signal_type conflict with no aspects): the opening sentences that fit."""
    pos = {s: i for i, s in enumerate(sids)}
    core = sorted({pos[s] for s in cited if s in pos})
    order = core + sorted({j for i in core for j in range(i - context, i + context + 1)
                           if 0 <= j < len(sids)} - set(core), key=lambda j: min(abs(j - i) for i in core))
    if not core:
        order = list(range(len(sids)))
    keep, used = [], 0
    for j in order:
        t = count(lines[j]) + 1
        if keep and used + t > threshold:
            continue
        keep.append(j)
        used += t
    return sorted(keep)
