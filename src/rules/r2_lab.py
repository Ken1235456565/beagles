"""Ruling 2: lab / preclinical studies are signal efficacy, actionable no; efficacy aspect only if it judges OUR product."""
from __future__ import annotations

import re

from s2d.models import Item, Prediction

from . import ruling
from ._util import haystack, mentions_ours, with_

LAB = re.compile(r"cell lines?|organoids?|xenografts?|in vitro|preclinical|pre-clinical|in vivo mouse|mouse model|"
                 r"PDX|patient-derived (xenograft|model)", re.I)
CLINICAL = re.compile(r"\bpatients?\b.{0,80}\b(treated|received|enrolled)|randomi[sz]ed|phase [123I]|case report|"
                      r"retrospective|cohort|clinical (patients|samples|cohorts?)|prognostic", re.I)


def is_lab(item: Item) -> bool:
    text = haystack(item)
    return item.source == "pubmed" and bool(LAB.search(text)) and not CLINICAL.search(item.title)


@ruling(2)
def lab_preclinical(item: Item, pred: Prediction) -> Prediction:
    if not is_lab(item):
        return pred
    eff = pred.efficacy
    if eff is not None and not mentions_ours(item, eff.span):
        eff = None  # the subject is another agent / mechanism, not our product
    return with_(pred, signal_type="efficacy", actionable="no", efficacy=eff)
