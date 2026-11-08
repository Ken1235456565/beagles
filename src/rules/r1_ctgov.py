"""Ruling 1: ClinicalTrials.gov records get no aspect unless a stop reason judges the drug."""
from __future__ import annotations

import re

from s2d.models import Item, Prediction

from . import ruling
from ._util import clear_aspects, haystack, with_

# A stated reason that judges the product (guide: futility/insufficient efficacy, toxicity).
JUDGING = {
    "efficacy": re.compile(r"futil|insufficient efficacy|lack of (clinical )?(efficacy|benefit)|did not meet", re.I),
    "safety": re.compile(r"toxicit|safety (concern|reason|signal)|adverse (event|safety)", re.I),
}
STOPPED = re.compile(r"why[ _]stopped|terminat|withdrawn|suspended|stopped", re.I)


@ruling(1)
def ctgov_no_aspect_unless_stop_reason(item: Item, pred: Prediction) -> Prediction:
    if item.source != "ctgov":
        return pred
    text = haystack(item)
    keep = tuple(a for a, rx in JUDGING.items()
                 if STOPPED.search(text) and rx.search(text) and getattr(pred, a) is not None)
    return with_(clear_aspects(pred, keep), signal_type="trial_update")
