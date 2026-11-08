"""Ruling 9: approval of a new schedule / formulation that keeps established efficacy and safety:
efficacy 0 and safety 0 (regulator), plus convenience where the text says so.
Code part: re-scores aspects the model already cited. Creating them (needs a span) is left to the prompt example."""
from __future__ import annotations

import re

from s2d.models import Item, Prediction

from . import ruling
from ._util import with_

NEW_FORM = re.compile(r"(new|subcutaneous|fixed-dose|alternative) (formulation|dosing (schedule|regimen)|dosage form|"
                      r"administration)|(formulation|schedule|regimen) (approval|approved)|"
                      r"subcutaneous (formulation|amivantamab|injection)|\bFaspro\b|hyaluronidase", re.I)
APPROVAL = re.compile(r"\bapprov\w+", re.I)


@ruling(9)
def new_schedule_or_formulation(item: Item, pred: Prediction) -> Prediction:
    if item.source not in ("fda_notice", "fda_label"):   # regulator-spoken; company PRs keep the company speaker
        return pred
    if not (NEW_FORM.search(item.title) and APPROVAL.search(item.title)):
        return pred
    upd = {a: getattr(pred, a).model_copy(update={"polarity": 0, "speaker": "regulator"})
           for a in ("efficacy", "safety") if getattr(pred, a) is not None}
    return with_(pred, signal_type="regulatory", **upd)
