"""Ruling 7: single adverse-event reports are capped at safety -1 (incl. deaths); span = reaction words.
Also the fda_event special reactions of the labeling guide."""
from __future__ import annotations

from s2d.models import Aspect, Item, Prediction

from . import ruling
from ._util import with_

NO_SAFETY = {"off label use", "off-label use", "product use issue", "no adverse event"}
EFFICACY = {"drug ineffective", "disease progression", "malignant neoplasm progression"}
ACCESS = {"inability to afford medication", "product unavailable"}
CAP = -1


def cap(p: int) -> int:
    """Safety of one report is -1 at most (never below -1, never positive)."""
    return max(CAP, min(0, p))


@ruling(7)
def adverse_event_report(item: Item, pred: Prediction) -> Prediction:
    if item.source != "fda_event":
        return pred
    pred = with_(pred, signal_type="safety", actionable="no")
    s = pred.safety
    if s is None:
        return pred
    key = s.span.strip().lower().rstrip(".")
    moved = Aspect(polarity=-1, speaker=s.speaker, span=s.span)
    if key in NO_SAFETY:
        return with_(pred, safety=None)
    if key in EFFICACY:
        return with_(pred, safety=None, efficacy=pred.efficacy or moved)
    if key in ACCESS:
        return with_(pred, safety=None, access_cost=pred.access_cost or moved)
    return with_(pred, safety=s.model_copy(update={"polarity": cap(s.polarity)}))
