"""Ruling 5: company earnings releases naming our products: competitor_move, actionable no, no aspects."""
from __future__ import annotations

import re

from s2d.models import Item, Prediction

from . import ruling
from ._util import clear_aspects, with_

EARNINGS = re.compile(r"\b(Q[1-4]\s*(20\d\d)?|(first|second|third|fourth)[- ]quarter|full[- ]year|"
                      r"(first|second)[- ]half)\b.{0,40}\b(results|earnings|financial)|"
                      r"\b(reports?|announces?)\b.{0,40}\b(quarter|earnings|full[- ]year) (20\d\d )?"
                      r"(financial )?results|\bearnings\b", re.I)


def is_earnings(item: Item) -> bool:
    return item.source in ("press_release", "news") and bool(EARNINGS.search(item.title))


@ruling(5)
def earnings_release(item: Item, pred: Prediction) -> Prediction:
    if not is_earnings(item):
        return pred
    return with_(clear_aspects(pred), signal_type="competitor_move", actionable="no")
