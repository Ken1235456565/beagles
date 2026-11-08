"""Internal record (MR 05): one per input item, never part of the scored JSONL.

Raw text is kept unmodified; sentences are character-offset slices of it, using the same splitter as the citation
check (cite.sentence_bounds), so a sentence ID always names a span the citation validator accepts as one sentence.
`score_text` is score.py's normalization (lowercase, whitespace-split) for local diagnostics only.
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from s2d.models import SOURCES

Collection = Literal["dev_subset", "test_inputs", "unlabeled", "other"]
BodyStatus = Literal["ok", "hash_mismatch", "missing"]


class Sentence(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    sid: str                  # "<item_id>#s<index>", index from 0 in text order
    start: int = Field(ge=0)
    end: int
    text: str


class InternalRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    item_id: str
    collection: Collection
    source: Literal["pubmed", "ctgov", "fda_event", "fda_label", "fda_notice", "press_release", "news"]
    source_id: str
    url: str
    title: str
    product: Literal["A", "B", "both"]
    published: Optional[str]                    # None = unknown; never guessed
    date_known: bool
    text: Optional[str]                         # raw, as given (rehydrated snapshot over null original)
    text_sha256: str
    body_status: BodyStatus
    score_text: Optional[str]                   # " ".join(text.lower().split()); diagnostics only
    sentences: list[Sentence]
    dedupe_key: str
    error_state: Optional[str] = None

    @model_validator(mode="after")
    def _sentences_slice_text(self):
        if self.body_status == "missing" and self.sentences:
            raise ValueError("missing body must have no sentences")
        for s in self.sentences:
            if self.text is None or self.text[s.start:s.end] != s.text:
                raise ValueError(f"sentence {s.sid} is not a slice of the text")
        return self


assert set(SOURCES) == set(InternalRecord.model_fields["source"].annotation.__args__)
