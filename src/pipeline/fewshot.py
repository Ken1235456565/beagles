"""Few-shot example selection (MR 19): none / fixed / BM25-retrieved examples, all from the dev subset.

Boundary (SPEC "few-shot 示例来源", NEARDUP-001):
- The pool is the frozen dev side only: gold labels from data/dev_subset.jsonl, text from its rehydrated copy, both
  loaded through `split.load_dev`, which refuses any row not on the dev side (so holdout rows cannot enter).
- For every item, the example set excludes the item itself and every member of its `split.NEAR_DUP_GROUPS` group.
  `select` re-checks this (and dev-side membership) on every call and raises instead of returning a leaking set.

An example is the pipeline's own user message (prompt.item_block) for a sentence-subset view of the dev item
(sentence IDs, text and offsets unchanged; every gold-span sentence kept, leading sentences added up to
`max_input_chars`) plus the gold label as the model-output JSON (sentence_id located by exact span, comment null).
Items whose gold span cannot be located, or whose gold sentences alone exceed the budget, are not in the pool.

BM25 is a plain-Python Okapi BM25 (k1 1.5, b 0.75, non-negative idf as in rank_bm25's BM25Okapi variant without
epsilon flooring), so no new dependency or download is needed. Retrieved examples are ordered least to most similar,
so the closest example sits next to the item.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from cite import validate_quote
from pipeline.prompt import item_block, short_sid
from s2d import split
from s2d.ingest import to_record
from s2d.io import REPO, sha256_text
from s2d.models import ASPECTS

MODES = ("fixed", "bm25")
DEV_GOLD = "data/dev_subset.jsonl"
DEV_TEXT = "data/rehydrated/dev_subset.full.jsonl"
# Fixed examples in priority order; the first k not excluded for the item are used (the rest are reserves).
# Chosen for the main MR 12/14 error (missed efficacy aspects) and source coverage: short PubMed abstract with
# efficacy + evidence_quality, a news efficacy report, an FDA label with convenience; then reserves.
FIXED_ORDER = ("PM-0123", "NW-0010", "FDA-0047", "PM-0096", "NW-0019", "CT-0003")
K1, B = 1.5, 0.75
_STOP = frozenset("""a an and are as at be by for from has have in is it its of on or that the this to was were
with which who will not no than then there their these those been but can may also into per vs""".split())


class FewshotLeak(RuntimeError):
    """A selected example is the item itself, in its near-duplicate group, or not on the dev side."""


def tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if len(t) > 1 and t not in _STOP]


def excluded_ids(item_id: str, groups=split.NEAR_DUP_GROUPS) -> frozenset[str]:
    """The item itself plus every member of its near-duplicate group (NEARDUP-001)."""
    out = {item_id}
    for g in groups:
        if item_id in g:
            out |= set(g)
    return frozenset(out)


def gold_output(rec, gold: dict) -> tuple[dict, set[int]]:
    """Gold label as model-output JSON (+ indices of the sentences its spans sit in). Raises ValueError."""
    out: dict = {"signal_type": gold["signal_type"], "actionable": gold["actionable"]}
    need: set[int] = set()
    for a in ASPECTS:
        g = gold.get(a)
        if g is None:
            out[a] = None
            continue
        chk = validate_quote(rec, g["span"])
        if not chk.ok:
            raise ValueError(f"{a}: gold span not located ({chk.reason})")
        idx = next(i for i, s in enumerate(rec.sentences) if s.sid == chk.sentence_id)
        need.add(idx)
        out[a] = {"polarity": g["polarity"], "speaker": g["speaker"], "sentence_id": short_sid(chk.sentence_id),
                  "span": g["span"]}
    out["comment"] = None
    return out, need


def make_example(text_row: dict, gold: dict, max_input_chars: int) -> dict:
    """One pool example (see module doc). Raises ValueError when the item cannot be an example."""
    rec = to_record(text_row, "dev_subset")
    if rec.body_status == "missing" or not rec.sentences:
        raise ValueError("body missing")
    out, need = gold_output(rec, gold)
    keep = set(need)

    def render(idx: set[int]) -> str:
        return item_block(rec.model_copy(update={"sentences": [rec.sentences[i] for i in sorted(idx)]}))

    if len(render(keep)) > max_input_chars:
        raise ValueError(f"gold sentences alone exceed {max_input_chars} chars")
    for i in range(len(rec.sentences)):
        if i in keep:
            continue
        if len(render(keep | {i})) > max_input_chars:
            break
        keep.add(i)
    return {"item_id": rec.item_id, "input": render(keep), "output": json.dumps(out, ensure_ascii=False),
            "doc": tokens(f"{rec.title} {rec.text or ''}")}


def load_pool(max_input_chars: int, gold_path: str = DEV_GOLD, text_path: Optional[str] = DEV_TEXT,
              root: Path = REPO) -> tuple[list[dict], dict[str, str]]:
    """(pool, skipped item_id -> reason). Both files go through split.load_dev (dev side only)."""
    gold = {r["item_id"]: r for r in split.load_dev(root / gold_path, root=root)}
    texts = gold
    if text_path and (root / text_path).exists():
        texts = {r["item_id"]: r for r in split.load_dev(root / text_path, root=root)}
    pool, skipped = [], {}
    for iid in sorted(gold):
        try:
            pool.append(make_example(texts[iid], gold[iid], max_input_chars))
        except ValueError as e:
            skipped[iid] = str(e)
    return pool, skipped


@dataclass
class Selector:
    """Per-item few-shot selection. `select(row)` returns the examples for that item (prompt order)."""
    mode: str
    k: int
    pool: list[dict]
    dev_ids: frozenset[str]
    max_input_chars: int
    fixed_order: tuple[str, ...] = FIXED_ORDER
    skipped: dict[str, str] = field(default_factory=dict)

    def __post_init__(self):
        if self.mode not in MODES:
            raise ValueError(f"fewshot mode {self.mode!r} not in {MODES}")
        if self.k < 1:
            raise ValueError("fewshot k must be >= 1")
        bad = sorted({e["item_id"] for e in self.pool} - self.dev_ids)
        if bad:
            raise FewshotLeak(f"pool holds non-dev-side IDs {bad}")
        self._by_id = {e["item_id"]: e for e in self.pool}
        n = len(self.pool)
        self._avgdl = sum(len(e["doc"]) for e in self.pool) / max(n, 1)
        self._tf = [Counter(e["doc"]) for e in self.pool]
        df = Counter(t for tf in self._tf for t in tf)
        self._idf = {t: math.log((n - c + 0.5) / (c + 0.5) + 1.0) for t, c in df.items()}

    def bm25(self, query: list[str]) -> list[float]:
        q = Counter(query)
        scores = []
        for e, tf in zip(self.pool, self._tf):
            dl, s = len(e["doc"]), 0.0
            for t in q:
                f = tf.get(t, 0)
                if f:
                    s += self._idf[t] * f * (K1 + 1) / (f + K1 * (1 - B + B * dl / self._avgdl))
            scores.append(s)
        return scores

    def candidates(self, row: dict) -> list[str]:
        """Pool IDs in preference order for this item, exclusions already removed."""
        ex = excluded_ids(row["item_id"])
        if self.mode == "fixed":
            return [i for i in self.fixed_order if i in self._by_id and i not in ex]
        scores = self.bm25(tokens(f"{row.get('title') or ''} {row.get('text') or ''}"))
        ranked = sorted(zip(scores, (e["item_id"] for e in self.pool)), key=lambda p: (-p[0], p[1]))
        return [i for _, i in ranked if i not in ex]

    def select(self, row: dict) -> list[dict]:
        ids = self.candidates(row)[: self.k]
        if self.mode == "bm25":
            ids = ids[::-1]   # most similar last, next to the item
        ex = excluded_ids(row["item_id"])
        leak = [i for i in ids if i in ex or i not in self.dev_ids]
        if leak:
            raise FewshotLeak(f"{row['item_id']}: example(s) {leak} excluded or off the dev side")
        return [{"item_id": i, "input": self._by_id[i]["input"], "output": self._by_id[i]["output"]} for i in ids]

    def fingerprint(self) -> dict:
        """What the prompt hash covers: mode, k, budget, fixed order and every pool example's text."""
        return {"mode": self.mode, "k": self.k, "max_input_chars": self.max_input_chars,
                "fixed_order": list(self.fixed_order) if self.mode == "fixed" else None,
                "bm25": {"k1": K1, "b": B} if self.mode == "bm25" else None,
                "pool_sha256": sha256_text(json.dumps([[e["item_id"], e["input"], e["output"]] for e in self.pool],
                                                      ensure_ascii=False))}


def from_config(prompt_cfg: dict, root: Path = REPO) -> Optional[Selector]:
    """`prompt.fewshot_mode` (null | fixed | bm25), `fewshot_k` (default 3), `fewshot_max_input_chars` (1800)."""
    mode = prompt_cfg.get("fewshot_mode")
    if not mode:
        return None
    budget = int(prompt_cfg.get("fewshot_max_input_chars", 1800))
    pool, skipped = load_pool(budget, root=root)
    return Selector(mode, int(prompt_cfg.get("fewshot_k", 3)), pool, frozenset(split.frozen_split(root).dev_ids),
                    budget, skipped=skipped)


def resolve(fewshot, row: dict) -> list[dict]:
    """A static example list passes through; a Selector picks the examples for this item."""
    return fewshot.select(row) if isinstance(fewshot, Selector) else fewshot
