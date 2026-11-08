"""Shared helpers for ruling modules (MR 13). Rulings only clear, clamp or re-label what the model already
cited; they never invent a span, so MR 07 citation validity is preserved."""
from __future__ import annotations

import re

from s2d.models import ASPECTS, Item, Prediction

OURS = {
    "A": r"osimertinib|tagrisso|azd9291",
    "B": r"amivantamab|lazertinib|rybrevant|lazcluze|jnj-61186372|yh25448",
}


def haystack(item: Item) -> str:
    return f"{item.title}\n{item.text or ''}"


def mentions_ours(item: Item, s: str) -> bool:
    keys = [OURS["A"], OURS["B"]] if item.product == "both" else [OURS[item.product]]
    return any(re.search(k, s, re.I) for k in keys)


def clear_aspects(pred: Prediction, keep: tuple[str, ...] = ()) -> Prediction:
    return pred.model_copy(update={a: getattr(pred, a) for a in keep} | {
        a: None for a in ASPECTS if a not in keep})


def with_(pred: Prediction, **kw) -> Prediction:
    return pred.model_copy(update=kw)
