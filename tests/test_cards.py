from __future__ import annotations

import json
from pathlib import Path

import pytest

from cards.cards import CONFIDENCE_DISCLAIMER, InsightCard, generate_cards
from s2d.ingest import to_record
from s2d.models import PREDICTION_FIELDS, SIGNAL_TYPES, Prediction

# Clinical source fixtures and verbatim quotations come only from the development
# subset. Mutations below exercise validation and UI behavior, not scored files.
_DEV = {
    row["item_id"]: row
    for row in (
        json.loads(line)
        for line in (Path(__file__).parents[1] / "data/dev_subset.jsonl").read_text().splitlines()
    )
}


def _record(fixture_id: str, *, item_id: str | None = None):
    row = dict(_DEV[fixture_id])
    if item_id is not None:
        row["item_id"] = item_id
    return to_record(row, "dev_subset")


def _prediction(fixture_id: str, *, item_id: str | None = None, **changes) -> Prediction:
    row = {field: value for field, value in _DEV[fixture_id].items() if field in PREDICTION_FIELDS}
    if item_id is not None:
        row["item_id"] = item_id
    row.update(changes)
    return Prediction.model_validate(row)


def test_card_has_complete_attributed_headline_and_traceable_citation() -> None:
    record = _record("NW-0010")
    report = generate_cards([record], [_prediction("NW-0010")])

    (card,) = report.cards
    assert card.headline == "News coverage reports an efficacy finding in Tagrisso (osimertinib) material; verify the regimen"
    assert card.signal_type in SIGNAL_TYPES
    assert "mutation subtype" in card.why_it_matters
    assert "treatment line" in card.why_it_matters
    assert card.source_type == "news"
    assert "secondary reporting" in " ".join(card.limitations)
    assert card.interpretation == card.why_it_matters
    (citation,) = card.citations
    assert (citation.item_id, citation.sentence_id, citation.quote) == (
        "NW-0010",
        "NW-0010#s000",
        _DEV["NW-0010"]["efficacy"]["span"],
    )
    assert record.text[citation.start : citation.end] == citation.quote
    assert citation.quote in card.source_statement
    assert citation.source == {"title": record.title, "url": record.url}


def test_multiple_quotes_from_one_material_are_not_independent_corroboration() -> None:
    record = _record("NW-0007")
    one = _prediction("NW-0007", safety=None, convenience=None)
    three = _prediction("NW-0007")

    limited = generate_cards([record], [one]).cards[0].confidence
    multiple = generate_cards([record], [three]).cards[0].confidence

    assert limited.startswith("Single source (1 validated citation;")
    assert multiple.startswith("Single source (3 validated citations;")
    assert "independent corroboration not established" in limited + multiple
    assert CONFIDENCE_DISCLAIMER in limited and CONFIDENCE_DISCLAIMER in multiple
    assert "%" not in limited + multiple


def test_primary_citation_uses_strongest_polarity_and_separates_source_from_interpretation() -> None:
    record = _record("NW-0031")
    prediction = _prediction("NW-0031", efficacy=None)

    card = generate_cards([record], [prediction]).cards[0]

    assert card.citations[0].aspect == "convenience"
    assert card.citations[0].polarity == 2
    assert card.headline == "Company release reports shorter administration time; verify the formulation and regimen"
    assert card.citations[0].quote in card.source_statement
    assert "Administration time alone is not total visit time" in card.interpretation
    assert "company statement" in " ".join(card.limitations)
    assert "Verify the underlying study" in " ".join(card.limitations)
    assert not card.review_required


def test_faspro_announcement_does_not_assign_recalled_survival_claim_to_subcutaneous_formulation() -> None:
    card = generate_cards([_record("NW-0031")], [_prediction("NW-0031")]).cards[0]

    assert card.citations[0].quote == "unmatched overall survival benefit"
    assert card.headline == (
        "Company release reports an overall-survival finding in Tagrisso and "
        "Rybrevant / Lazcluze material; verify the regimen"
    )
    assert "Faspro" not in card.headline
    assert "Faspro" not in card.interpretation
    assert "Verify the original study, regimen and administration route" in " ".join(card.limitations)


def test_both_product_survival_material_does_not_claim_benefit_for_both_treatments() -> None:
    card = generate_cards([_record("NW-0008")], [_prediction("NW-0008")]).cards[0]
    assert "overall-survival finding" in card.headline
    assert "verify the regimen" in card.headline
    assert "benefit for" not in card.headline


def test_safety_quote_in_faspro_announcement_keeps_regimen_unassigned() -> None:
    card = generate_cards(
        [_record("NW-0031")], [_prediction("NW-0031", efficacy=None, convenience=None)]
    ).cards[0]
    assert card.citations[0].aspect == "safety"
    assert "Faspro" not in card.headline
    assert "Faspro" not in card.interpretation
    assert "verify the regimen" in card.headline


def test_spontaneous_report_preserves_safety_information_with_explicit_boundaries() -> None:
    record = _record("FDA-0005")
    card = generate_cards([record], [_prediction("FDA-0005")]).cards[0]

    assert card.headline == (
        'A single adverse event report lists "Hepatotoxicity" with osimertinib; review required'
    )
    assert card.review_required
    assert card.source_type == "fda_event"
    assert "Hepatotoxicity" in card.source_statement
    assert "full report" in card.interpretation
    assert "does not establish causality, incidence, or comparative safety" in " ".join(card.limitations)
    assert card.citations[0].speaker == "hcp"


def test_adverse_event_report_does_not_attribute_a_single_drug_to_entire_combination() -> None:
    card = generate_cards([_record("FDA-0014")], [_prediction("FDA-0014")]).cards[0]
    assert "with amivantamab" in card.headline
    assert "lazertinib" not in card.headline.lower()
    assert "Rash, Ocular toxicity" in card.headline
    assert card.review_required


def test_label_table_header_is_reviewable_evidence_rather_than_a_featured_conclusion() -> None:
    # This header is present verbatim in a development label excerpt. An aspect
    # mutation tests a low-quality extractor result without altering any prediction file.
    fragment = "Select Laboratory Abnormalities (≥ 20%) That Worsened from Baseline"
    prediction = _prediction(
        "FDA-0032",
        signal_type="safety",
        safety={"polarity": -1, "speaker": "regulator", "span": fragment},
    )
    record = _record("FDA-0032")
    card = generate_cards([record], [prediction]).cards[0]

    assert card.review_required
    assert "table fragment" in card.quality_reason
    assert "needs review" in card.headline
    assert card.citations[0].quote == fragment
    assert record.text[card.citations[0].start : card.citations[0].end] == fragment
    assert "full section and eligible population" in " ".join(card.limitations)


def test_dosing_label_keeps_useful_context_without_claiming_less_monitoring() -> None:
    card = generate_cards([_record("FDA-0047")], [_prediction("FDA-0047")]).cards[0]
    assert card.headline == "FDA label extract describes dosing schedule options; verify the eligible formulation and population"
    assert "may switch to an every 4-week dosing regimen" in card.source_statement
    assert "on or after Week 5" in card.source_statement
    assert "observation" in card.interpretation
    assert not card.review_required


def test_access_claim_preserves_jurisdiction_question_for_us_workflow() -> None:
    card = generate_cards([_record("NW-0051")], [_prediction("NW-0051")]).cards[0]
    assert "US patients" in card.why_it_matters
    assert "jurisdiction, eligibility and reimbursement" in card.why_it_matters
    assert "Pharmaceutical Benefits Scheme" in card.citations[0].quote
    assert "company statement" in " ".join(card.limitations)


def test_no_valid_citation_yields_insufficient_evidence_not_a_card() -> None:
    record = _record("NW-0010")
    prediction = _prediction(
        "NW-0010", efficacy={"polarity": 2, "speaker": "media", "span": "invented benefit"}
    )
    report = generate_cards([record], [prediction])
    assert report.cards == ()
    assert report.insufficient_evidence_ids == ("NW-0010",)
    assert report.issues[0].reason == "invalid/not_verbatim"


def test_prediction_with_no_aspects_is_insufficient() -> None:
    report = generate_cards([_record("CT-0003")], [_prediction("CT-0003")])
    assert report.cards == ()
    assert report.insufficient_evidence_ids == ("CT-0003",)


def test_duplicate_material_generates_only_one_card() -> None:
    records = [_record("NW-0010", item_id=item_id) for item_id in ("D-2", "D-1")]
    predictions = [_prediction("NW-0010", item_id=item_id) for item_id in ("D-2", "D-1")]
    report = generate_cards(records, predictions)
    assert [card.item_id for card in report.cards] == ["D-1"]
    assert report.ignored_duplicate_item_ids == ("D-2",)


def test_card_structure_stays_separate_from_scored_schema_and_old_constructors_work() -> None:
    card = generate_cards([_record("NW-0010")], [_prediction("NW-0010")]).cards[0].to_dict()
    required = {"headline", "signal_type", "why_it_matters", "citations", "confidence"}
    assert required <= set(card)
    assert set(PREDICTION_FIELDS) != set(card)
    assert "actionable" not in card and "efficacy" not in card
    legacy = {name: card[name] for name in (
        "item_id", "product", "published", "headline", "signal_type", "why_it_matters", "citations", "confidence"
    )}
    assert InsightCard(**legacy).review_required is False


def test_rejects_duplicate_ids_and_predictions_without_records() -> None:
    record = _record("NW-0010")
    prediction = _prediction("NW-0010")
    with pytest.raises(ValueError, match="duplicate record item_ids"):
        generate_cards([record, record], [prediction])
    with pytest.raises(ValueError, match="duplicate prediction item_ids"):
        generate_cards([record], [prediction, prediction])
    with pytest.raises(ValueError, match="without internal records"):
        generate_cards([], [prediction])


def test_duplicate_group_prefers_member_with_valid_citation() -> None:
    records = [_record("NW-0010", item_id=item_id) for item_id in ("D-1", "D-2")]
    predictions = [
        _prediction("NW-0010", item_id="D-1", efficacy={"polarity": 1, "speaker": "media", "span": "not in text"}),
        _prediction("NW-0010", item_id="D-2"),
    ]
    report = generate_cards(records, predictions)
    assert [card.item_id for card in report.cards] == ["D-2"]
    assert report.insufficient_evidence_ids == ()
    assert report.ignored_duplicate_item_ids == ("D-1",)


def test_duplicate_group_without_valid_citation_falls_back_to_smallest_id() -> None:
    records = [_record("NW-0010", item_id=item_id) for item_id in ("D-2", "D-1")]
    predictions = [
        _prediction("NW-0010", item_id=item_id, efficacy={"polarity": 1, "speaker": "media", "span": "not in text"})
        for item_id in ("D-2", "D-1")
    ]
    report = generate_cards(records, predictions)
    assert report.cards == ()
    assert report.insufficient_evidence_ids == ("D-1",)
    assert report.ignored_duplicate_item_ids == ("D-2",)


def test_no_signal_material_is_listed_separately_not_carded() -> None:
    report = generate_cards(
        [_record("NW-0010")], [_prediction("NW-0010", signal_type="none")]
    )
    assert report.cards == ()
    assert report.no_signal_ids == ("NW-0010",)
    assert "NW-0010" not in report.insufficient_evidence_ids


def test_no_signal_without_aspects_is_not_counted_as_insufficient() -> None:
    report = generate_cards(
        [_record("FDA-0032"), _record("CT-0003")],
        [_prediction("FDA-0032"), _prediction("CT-0003", signal_type="none")],
    )
    assert report.no_signal_ids == ("CT-0003", "FDA-0032")
    assert report.insufficient_evidence_ids == ()
    assert "no_signal_ids" in report.to_dict()
