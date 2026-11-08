"""Official rulings (LABELING_GUIDE "Rulings and clarifications", 1-10).

Each ruling implemented in code gets a module here and a switch RULING_<N> (default on; set RULING_<N>=0 to
ablate). Use the /add-ruling skill. Status of each ruling lives in docs/rule_checklist.md.
"""
from __future__ import annotations

import os
from typing import Callable

from s2d.models import Item, Prediction

RuleFn = Callable[[Item, Prediction], Prediction]
REGISTRY: dict[int, RuleFn] = {}


def ruling(n: int):
    def deco(fn: RuleFn) -> RuleFn:
        REGISTRY[n] = fn
        return fn
    return deco


def enabled(n: int, overrides: dict[int, bool] | None = None) -> bool:
    if overrides and n in overrides:
        return overrides[n]
    return os.environ.get(f"RULING_{n}", "1") not in ("0", "false", "off")


def switches(overrides: dict[int, bool] | None = None) -> dict[str, bool]:
    return {f"RULING_{n}": enabled(n, overrides) for n in range(1, 11)}


def apply_rulings(item: Item, pred: Prediction, overrides: dict[int, bool] | None = None) -> Prediction:
    for n in sorted(REGISTRY):
        if enabled(n, overrides):
            pred = REGISTRY[n](item, pred)
    return pred


# Register the code-implemented rulings (import side effect). 6 is example-only; 10 is the hard citation check.
from . import (r1_ctgov, r2_lab, r3_own_results, r4_design, r5_earnings, r7_ae_cap,  # noqa: E402,F401
               r8_safety_words, r9_schedule)
