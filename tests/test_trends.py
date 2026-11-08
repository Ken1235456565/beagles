from __future__ import annotations

import hashlib

import pytest

from cards.trends import aggregate_trends
from s2d.ingest import to_record
from s2d.models import Prediction


def _record(
    item_id: str,
    text: str,
    *,
    product: str = "A",
    published: str | None = "2025-03-04",
):
    row = {
        "item_id": item_id,
        "source": "news",
        "source_id": item_id,
        "url": f"https://example.invalid/{item_id}",
        "published": published,
        "product": product,
        "title": f"Source {item_id}",
        "text": text,
        "text_sha256": hashlib.sha256(text.encode()).hexdigest(),
    }
    return to_record(row, "dev_subset")


def _prediction(item_id: str, **aspects) -> Prediction:
    return Prediction.model_validate(
        {
            "item_id": item_id,
            "signal_type": "efficacy",
            "actionable": "yes",
            "efficacy": None,
            "safety": None,
            "convenience": None,
            "access_cost": None,
            "evidence_quality": None,
            **aspects,
        }
    )


def _aspect(polarity: int, span: str, speaker: str = "researcher") -> dict:
    return {"polarity": polarity, "speaker": speaker, "span": span}


def test_groups_average_counts_samples_and_citations() -> None:
    records = [
        _record("N-1", "Treatment improved survival."),
        _record("N-2", "Treatment reduced progression."),
        _record("N-3", "No scored efficacy statement."),
    ]
    predictions = [
        _prediction("N-1", efficacy=_aspect(2, "improved survival")),
        _prediction("N-2", efficacy=_aspect(0, "reduced progression")),
        _prediction("N-3"),
    ]

    report = aggregate_trends(records, predictions)

    assert len(report.points) == 1
    point = report.points[0]
    assert (point.product, point.aspect, point.speaker, point.period) == (
        "A",
        "efficacy",
        "researcher",
        "2025-03",
    )
    assert point.mean_polarity == 1
    assert point.score_counts == {-2: 0, -1: 0, 0: 1, 1: 0, 2: 1}
    assert point.sample_count == len(point.citations) == 2
    assert {citation.item_id for citation in point.citations} == {"N-1", "N-2"}
    assert all(citation.sentence_id.endswith("#s000") for citation in point.citations)


def test_missing_aspect_is_not_counted_as_neutral() -> None:
    records = [_record("N-1", "Safety was manageable."), _record("N-2", "No safety statement.")]
    predictions = [
        _prediction("N-1", safety=_aspect(1, "Safety was manageable")),
        _prediction("N-2"),
    ]

    (point,) = aggregate_trends(records, predictions).points

    assert point.sample_count == 1
    assert point.score_counts[0] == 0
    assert point.mean_polarity == 1


def test_deduplicates_material_with_deterministic_representative() -> None:
    first = _record("N-1", "The same syndicated report.")
    second = _record("N-2", "The same syndicated report.")
    predictions = [
        _prediction("N-2", efficacy=_aspect(-1, "same syndicated report")),
        _prediction("N-1", efficacy=_aspect(1, "same syndicated report")),
    ]

    report = aggregate_trends([second, first], predictions)

    assert report.input_material_count == 2
    assert report.deduplicated_material_count == 1
    assert report.ignored_duplicate_item_ids == ("N-2",)
    assert report.points[0].mean_polarity == 1
    assert report.points[0].sample_count == 1


def test_product_both_is_never_copied_into_a_or_b() -> None:
    record = _record("N-1", "Both products were discussed.", product="both")
    prediction = _prediction("N-1", efficacy=_aspect(1, "Both products were discussed"))

    report = aggregate_trends([record], [prediction])

    assert [point.product for point in report.points] == ["both"]
    assert report.unassigned_product_count == 0


def test_unknown_date_is_excluded_from_timeline_and_counted_separately() -> None:
    record = _record("N-1", "Evidence was limited.", published=None)
    prediction = _prediction("N-1", evidence_quality=_aspect(-1, "Evidence was limited"))

    report = aggregate_trends([record], [prediction])

    assert report.points == ()
    assert report.unknown_date_material_count == 1
    assert len(report.unknown_date_points) == 1
    assert report.unknown_date_points[0].period is None
    assert report.unknown_date_points[0].sample_count == 1


def test_invalid_citation_is_reported_and_not_aggregated() -> None:
    record = _record("N-1", "The source says something else.")
    prediction = _prediction("N-1", efficacy=_aspect(2, "invented benefit"))

    report = aggregate_trends([record], [prediction])

    assert report.points == ()
    assert report.issues[0].item_id == "N-1"
    assert report.issues[0].reason == "invalid/not_verbatim"


def test_rejects_duplicate_ids_and_predictions_without_records() -> None:
    record = _record("N-1", "Evidence was positive.")
    prediction = _prediction("N-1", efficacy=_aspect(1, "Evidence was positive"))
    with pytest.raises(ValueError, match="duplicate record item_ids"):
        aggregate_trends([record, record], [prediction])
    with pytest.raises(ValueError, match="duplicate prediction item_ids"):
        aggregate_trends([record], [prediction, prediction])
    with pytest.raises(ValueError, match="without internal records"):
        aggregate_trends([], [prediction])


def test_week_buckets_follow_monday_sunday_across_calendar_years():
    # Synthetic dates exercise the calendar rule, not a medical judgment.
    dates = ['2025-12-28', '2025-12-29', '2026-01-04', '2026-01-05']
    records = [_record(f'CAL-{i}', f'Report {i} improved survival.', published=d) for i,d in enumerate(dates)]
    predictions = [_prediction(f'CAL-{i}', efficacy=_aspect(2 if i != 2 else -2, 'improved survival')) for i in range(4)]
    report = aggregate_trends(records,predictions,time_grain='week')
    assert [(p.period,p.sample_count) for p in report.points] == [
        ('2025-12-22',1),('2025-12-29',2),('2026-01-05',1)]
    middle = report.points[1]
    assert middle.mean_polarity == 0
    assert middle.score_counts[-2] == middle.score_counts[2] == 1
    assert {c.item_id for c in middle.citations} == {'CAL-1','CAL-2'}
    assert report.methodology['time_grain'] == 'week'
    assert aggregate_trends(records,predictions).methodology['time_grain'] == 'month'


def test_week_view_excludes_unknown_dates_and_rejects_unsupported_grain():
    record = _record('CAL-UNKNOWN','Evidence was limited.', published=None)
    pred = _prediction('CAL-UNKNOWN', evidence_quality=_aspect(-1,'Evidence was limited'))
    report = aggregate_trends([record],[pred],time_grain='week')
    assert not report.points and report.unknown_date_material_count == 1
    assert report.unknown_date_points[0].citations[0].item_id == 'CAL-UNKNOWN'
    with pytest.raises(ValueError,match='time_grain'):
        aggregate_trends([record],[pred],time_grain='day')
