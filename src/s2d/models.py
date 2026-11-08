"""Pydantic contracts shared by every module (import -> infer -> validate -> aggregate -> UI).

Mirrors data/official/schema/prediction.schema.json. Change both together, and only via review.
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator

ASPECTS = ("efficacy", "safety", "convenience", "access_cost", "evidence_quality")
SIGNAL_TYPES = ("efficacy", "safety", "regulatory", "trial_update", "competitor_move", "access_pricing",
                "guideline", "expert_opinion", "none")
SPEAKERS = ("researcher", "hcp", "patient", "company", "regulator", "payer", "media")
SOURCES = ("pubmed", "ctgov", "fda_event", "fda_label", "fda_notice", "press_release", "news")
PREDICTION_FIELDS = ("item_id", "signal_type", "actionable", *ASPECTS, "comment")

SignalType = Literal["efficacy", "safety", "regulatory", "trial_update", "competitor_move", "access_pricing",
                     "guideline", "expert_opinion", "none"]
Speaker = Literal["researcher", "hcp", "patient", "company", "regulator", "payer", "media"]


class Item(BaseModel):
    """One input item. `text` is None for PubMed until rehydrated."""
    model_config = ConfigDict(extra="ignore")
    item_id: str
    source: Literal["pubmed", "ctgov", "fda_event", "fda_label", "fda_notice", "press_release", "news"]
    source_id: str
    url: str
    published: Optional[str] = None
    product: Literal["A", "B", "both"]
    title: str
    text: Optional[str] = None
    text_sha256: str


class Aspect(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # StrictInt: the official schema rejects "1" and true; lax int would coerce them.
    polarity: StrictInt = Field(ge=-2, le=2)
    speaker: Speaker
    span: str = Field(min_length=1)

    @field_validator("span")
    @classmethod
    def no_ellipsis(cls, v: str) -> str:
        if "…" in v:
            raise ValueError("span must not contain the ellipsis character")
        return v


class Prediction(BaseModel):
    """One scored JSONL line. Only official fields; extra keys are rejected."""
    model_config = ConfigDict(extra="forbid")
    item_id: str = Field(min_length=1)
    signal_type: SignalType
    actionable: Literal["yes", "no"]
    efficacy: Optional[Aspect]
    safety: Optional[Aspect]
    convenience: Optional[Aspect]
    access_cost: Optional[Aspect]
    evidence_quality: Optional[Aspect]
    comment: Optional[str] = None

    @field_validator("comment")
    @classmethod
    def comment_len(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and len(v.split()) > 20:
            raise ValueError("comment must be <= 20 words")
        return v

    def to_line(self) -> dict:
        d = self.model_dump()
        if d.get("comment") is None:
            d.pop("comment", None)
        return d
