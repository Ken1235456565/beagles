"""Ruling 4: publications describing a trial's design or protocol are signal trial_update."""
from __future__ import annotations

import re

from s2d.models import Item, Prediction

from . import ruling
from ._util import with_

DESIGN = re.compile(r"study protocol|trial protocol|protocol (for|of)|design and rationale|"
                    r"rationale and design|trial design|study design and|\bis an? (ongoing )?(multicent\w+ )?"
                    r"(randomi[sz]ed )?(open-label )?phase [123I]+ (trial|study) (designed|that will)|"
                    r"\bwill (randomi[sz]e|enrol)", re.I)


@ruling(4)
def trial_design_publication(item: Item, pred: Prediction) -> Prediction:
    if item.source != "pubmed":
        return pred
    if DESIGN.search(item.title) or DESIGN.search((item.text or "")[:600]):
        return with_(pred, signal_type="trial_update")
    return pred
