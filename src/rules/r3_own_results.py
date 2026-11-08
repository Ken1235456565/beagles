"""Ruling 3: news / press releases whose main content is our product's own trial results are signal efficacy."""
from __future__ import annotations

import re

from s2d.models import Item, Prediction

from . import ruling
from ._util import mentions_ours, with_
from .r5_earnings import is_earnings

RESULTS = re.compile(r"\b(PFS|progression-free survival|overall survival|OS|ORR|response rate|hazard ratio|"
                     r"phase 3|phase III|primary endpoint|topline|data from|results (from|of|show))", re.I)
RIVAL_VERB = re.compile(r"\b(rival|competitor|beats?|outperforms?|tops|surpasses)\b", re.I)


def rival_led(item: Item) -> bool:
    """Our product only appears AFTER the beating verb (it is the one beaten), so a rival leads the headline."""
    m = RIVAL_VERB.search(item.title)
    return bool(m) and not mentions_ours(item, item.title[:m.start()])


@ruling(3)
def own_trial_results_are_efficacy(item: Item, pred: Prediction) -> Prediction:
    if item.source not in ("press_release", "news") or pred.signal_type != "competitor_move":
        return pred
    if is_earnings(item) or rival_led(item) or not mentions_ours(item, item.title):
        return pred
    # News led by our product's title, with trial-result language in the title or an efficacy aspect: efficacy.
    if pred.efficacy is not None or RESULTS.search(item.title):
        return with_(pred, signal_type="efficacy")
    return pred
