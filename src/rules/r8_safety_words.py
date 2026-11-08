"""Ruling 8: "no new safety signals" / "consistent with the known safety profile" = safety 0;
"manageable" / "well tolerated" = safety +1."""
from __future__ import annotations

import re

from s2d.models import Item, Prediction

from . import ruling
from ._util import with_

ZERO = re.compile(r"no new safety (signals?|concerns?|findings?)|consistent with the known safety profile|"
                  r"safety profile (was |is )?consistent with", re.I)
PLUS = re.compile(r"\bmanageable\b|well[- ]tolerated", re.I)


@ruling(8)
def safety_wording(item: Item, pred: Prediction) -> Prediction:
    s = pred.safety
    if s is None or item.source == "fda_event":   # single reports stay under ruling 7
        return pred
    if ZERO.search(s.span):
        return with_(pred, safety=s.model_copy(update={"polarity": 0}))
    if PLUS.search(s.span) and s.polarity != 1:
        return with_(pred, safety=s.model_copy(update={"polarity": 1}))
    return pred
