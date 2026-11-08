"""MR 16: deterministic sentiment trends over validated evidence.

The official prediction JSONL remains unchanged. This module joins those
predictions to MR 05 internal records in memory and returns an internal report
for the local UI. It performs no file or network I/O.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from typing import Iterable

from cite import validate_quote
from s2d.models import ASPECTS, Prediction
from s2d.records import InternalRecord

TIME_GRAIN = "month"
PRODUCT_BOTH_POLICY = "separate_both_group"
DEDUPE_POLICY = "MR05 dedupe_key; lexicographically smallest item_id is the representative"
_MONTH = re.compile(r"^\d{4}-\d{2}")


@dataclass(frozen=True, slots=True)
class TrendCitation:
    item_id: str
    sentence_id: str
    quote: str
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class TrendPoint:
    product: str
    aspect: str
    speaker: str
    period: str | None
    mean_polarity: float
    score_counts: dict[int, int]
    sample_count: int
    citations: tuple[TrendCitation, ...]


@dataclass(frozen=True, slots=True)
class TrendIssue:
    item_id: str
    aspect: str
    reason: str


@dataclass(frozen=True, slots=True)
class TrendReport:
    points: tuple[TrendPoint, ...]
    unknown_date_points: tuple[TrendPoint, ...]
    unknown_date_material_count: int
    unassigned_product_count: int
    input_material_count: int
    deduplicated_material_count: int
    ignored_duplicate_item_ids: tuple[str, ...]
    issues: tuple[TrendIssue, ...]
    methodology: dict[str, str]

    def to_dict(self) -> dict:
        """Return a JSON-serializable internal representation."""

        return asdict(self)


@dataclass
class _Accumulator:
    polarities: list[int]
    citations: list[TrendCitation]


def _unique_by_id(rows: Iterable, label: str) -> dict[str, object]:
    result: dict[str, object] = {}
    duplicates: set[str] = set()
    for row in rows:
        if row.item_id in result:
            duplicates.add(row.item_id)
        result[row.item_id] = row
    if duplicates:
        raise ValueError(f"duplicate {label} item_ids: {sorted(duplicates)}")
    return result


def _representatives(
    records: dict[str, InternalRecord], predictions: dict[str, Prediction]
) -> tuple[list[tuple[InternalRecord, Prediction]], tuple[str, ...]]:
    extra = sorted(set(predictions) - set(records))
    if extra:
        raise ValueError(f"predictions without internal records: {extra}")

    chosen: dict[str, tuple[InternalRecord, Prediction]] = {}
    ignored: list[str] = []
    for item_id in sorted(set(records) & set(predictions)):
        pair = (records[item_id], predictions[item_id])
        key = pair[0].dedupe_key
        if key in chosen:
            ignored.append(item_id)
        else:
            chosen[key] = pair
    return list(chosen.values()), tuple(ignored)


def _period(record: InternalRecord, time_grain: str = "month") -> str | None:
    if not record.date_known or not record.published:
        return None
    if not _MONTH.match(record.published):
        raise ValueError(f"date_known record has invalid published date: {record.item_id}")
    if time_grain == "week":
        published = date.fromisoformat(record.published[:10])
        return (published - timedelta(days=published.weekday())).isoformat()
    return record.published[:7]


def _point(key: tuple[str, str, str, str | None], acc: _Accumulator) -> TrendPoint:
    product, aspect, speaker, period = key
    counts = Counter(acc.polarities)
    citations = tuple(sorted(acc.citations, key=lambda c: c.item_id))
    return TrendPoint(
        product=product,
        aspect=aspect,
        speaker=speaker,
        period=period,
        mean_polarity=sum(acc.polarities) / len(acc.polarities),
        score_counts={score: counts.get(score, 0) for score in range(-2, 3)},
        sample_count=len(citations),
        citations=citations,
    )


def aggregate_trends(
    records: Iterable[InternalRecord], predictions: Iterable[Prediction], *, time_grain: str = "month"
) -> TrendReport:
    """Aggregate one prediction per deduplicated material.

    ``product=both`` is its own group and is never copied into A and B. Known
    dates use monthly ``YYYY-MM`` buckets. Unknown dates are excluded from
    ``points`` and returned in ``unknown_date_points`` instead.
    """

    if time_grain not in {"week", "month"}:
        raise ValueError("time_grain must be week or month")
    record_by_id = _unique_by_id(records, "record")
    prediction_by_id = _unique_by_id(predictions, "prediction")
    pairs, ignored = _representatives(record_by_id, prediction_by_id)

    dated: dict[tuple[str, str, str, str | None], _Accumulator] = defaultdict(
        lambda: _Accumulator([], [])
    )
    unknown: dict[tuple[str, str, str, str | None], _Accumulator] = defaultdict(
        lambda: _Accumulator([], [])
    )
    issues: list[TrendIssue] = []
    unknown_materials: set[str] = set()

    for record, prediction in pairs:
        period = _period(record, time_grain)
        if period is None:
            unknown_materials.add(record.item_id)
        for aspect_name in ASPECTS:
            aspect = getattr(prediction, aspect_name)
            if aspect is None:
                continue
            check = validate_quote(record, aspect.span)
            if not check.ok:
                issues.append(
                    TrendIssue(record.item_id, aspect_name, f"{check.status}/{check.reason}")
                )
                continue
            citation = TrendCitation(
                item_id=record.item_id,
                sentence_id=check.sentence_id or "",
                quote=check.span or aspect.span,
                start=check.start if check.start is not None else -1,
                end=check.end if check.end is not None else -1,
            )
            key = (record.product, aspect_name, aspect.speaker, period)
            target = unknown if period is None else dated
            target[key].polarities.append(aspect.polarity)
            target[key].citations.append(citation)

    point_key = lambda item: (item[0][3] or "", item[0][0], item[0][1], item[0][2])
    points = tuple(_point(key, acc) for key, acc in sorted(dated.items(), key=point_key))
    unknown_points = tuple(_point(key, acc) for key, acc in sorted(unknown.items(), key=point_key))
    return TrendReport(
        points=points,
        unknown_date_points=unknown_points,
        unknown_date_material_count=len(unknown_materials),
        unassigned_product_count=0,
        input_material_count=len(pairs) + len(ignored),
        deduplicated_material_count=len(pairs),
        ignored_duplicate_item_ids=ignored,
        issues=tuple(sorted(issues, key=lambda issue: (issue.item_id, issue.aspect))),
        methodology={
            "grouping": f"product × aspect × speaker × {time_grain}",
            "time_grain": time_grain,
            "week_definition": "Monday through Sunday, using the source publication date",
            "aggregation": "arithmetic mean over non-null aspect polarities; missing aspects are excluded",
            "score_counts": "counts for every integer polarity from -2 through +2",
            "product_both": PRODUCT_BOTH_POLICY,
            "deduplication": DEDUPE_POLICY,
            "unknown_dates": "excluded from the timeline and reported separately",
            "boundary": "source statements only; not a verified comparison of clinical benefit",
        },
    )
