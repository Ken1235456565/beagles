"""Evidence paths are navigation, not inferred corroboration or review approval."""
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path

import pytest

from app.data import assemble_ui_data
from app.evidence_path import evidence_path
from cards.cards import generate_cards
from cite import validate_quote
from s2d.models import ASPECTS, Item, Prediction

ROOT = Path(__file__).resolve().parents[1]


def dev_rows():
    raw = [json.loads(line) for line in (ROOT / "data/dev_subset.jsonl").read_text().splitlines()]
    return list(assemble_ui_data([Item.model_validate(value) for value in raw],
        [Prediction.model_validate({key: value[key] for key in ("item_id", "signal_type", "actionable", *ASPECTS)})
         for value in raw]).records)


def cited_row():
    return next(row for row in dev_rows() if any(
        (value := getattr(row.prediction, aspect)) is not None
        and validate_quote(row.internal_record, value.span).ok for aspect in ASPECTS))


def row_copy(row, *, item_updates=None, prediction_updates=None):
    item = row.item.model_copy(update=item_updates or {})
    prediction = row.prediction.model_copy(update={"item_id": item.item_id, **(prediction_updates or {})})
    return assemble_ui_data([item], [prediction]).records[0]


def cards_for(rows):
    return generate_cards([row.internal_record for row in rows], [row.prediction for row in rows]).cards


def saved_review(row, status="Approved"):
    return {"status": status, "revision": 2, "frozen_original": {row.item_id: row.prediction.model_dump()},
            "evidence": [{"item_id": row.item_id, "quotes": []}]}


def test_repeated_aspects_count_one_exact_quote_but_keep_their_frozen_judgments():
    row = cited_row()
    value = next(getattr(row.prediction, aspect) for aspect in ASPECTS if getattr(row.prediction, aspect)
                 and validate_quote(row.internal_record, getattr(row.prediction, aspect).span).ok)
    changes = {aspect: None for aspect in ASPECTS}
    changes.update(safety=value, convenience=value.model_copy(update={"speaker": "patient", "polarity": -1}))
    row = row_copy(row, prediction_updates=changes)
    before = row.prediction.model_dump()
    path = evidence_path([row])
    assert path["quote_count"] == path["cited_material_count"] == 1
    assert path["quotes"][0]["aspects"] == ["safety", "convenience"]
    assert len(path["quotes"][0]["judgments"]) == 2
    quote = path["quotes"][0]
    assert row.item.text[quote["start"]:quote["end"]] == quote["quote"]
    assert path["frozen_classifications"][row.item_id] == before == row.prediction.model_dump()
    assert path["independent_event_count"] is None
    assert "same event" in path["event_boundary"]


def test_explicit_cards_only_narrow_exact_frozen_quotation_scope():
    row = cited_row()
    cards = cards_for([row])
    assert cards
    card = cards[0]
    scoped = replace(card, citations=card.citations[:1])
    path = evidence_path([row], cards=[scoped])
    assert path["quote_count"] == 1
    assert path["quotes"][0]["quote"] == scoped.citations[0].quote
    assert path["quotes"][0]["aspects"] == [scoped.citations[0].aspect]
    forged = replace(scoped, citations=(replace(scoped.citations[0], quote="No such exact quotation"),))
    assert evidence_path([row], cards=[forged])["quote_count"] == 0
    moved = replace(scoped, citations=(replace(scoped.citations[0], start=scoped.citations[0].start + 1),))
    assert evidence_path([row], cards=[moved])["quote_count"] == 0
    assert evidence_path([row], cards=[])["quote_count"] == 0
    assert evidence_path([row])["quote_count"] >= 1


def test_candidate_without_quotes_still_opens_original_source_and_local_review():
    row = cited_row()
    row = row_copy(row, prediction_updates={**{aspect: None for aspect in ASPECTS}, "actionable": "yes"})
    path = evidence_path([row])
    nodes = {node["target"]: node for node in path["nodes"]}
    assert path["candidate_material_count"] == path["source_material_count"] == 1
    assert path["quote_count"] == path["cited_material_count"] == 0
    assert not nodes["citations"]["available"]
    assert nodes["source"]["available"] and nodes["source"]["label"] == "1 source material"
    assert nodes["review"]["available"] and nodes["review"]["label"] == "Needs review"


def test_missing_and_changed_source_bodies_cannot_supply_quotes_even_with_a_card():
    row = cited_row()
    cards = cards_for([row])
    for changed in (row_copy(row, item_updates={"text": None}),
                    row_copy(row, item_updates={"text_sha256": "0" * 64})):
        path = evidence_path([changed], cards=cards)
        assert path["quote_count"] == path["cited_material_count"] == 0
        assert path["source_material_count"] == 1


def test_exact_material_duplicates_are_not_independent_event_or_quote_counts():
    row = next(row for row in dev_rows() if row.item.source != "fda_event" and any(
        getattr(row.prediction, aspect) and validate_quote(row.internal_record, getattr(row.prediction, aspect).span).ok
        for aspect in ASPECTS))
    copy = row_copy(row, item_updates={"item_id": row.item_id + "-COPY"})
    original = evidence_path([row])
    path = evidence_path([copy, row])
    assert path["candidate_material_count"] == path["source_item_count"] == 2
    assert path["source_material_count"] == path["cited_material_count"] == 1
    assert path["quote_count"] == original["quote_count"]
    assert all(set(quote["item_ids"]) == {row.item_id, copy.item_id} for quote in path["quotes"])
    assert path["independent_event_count"] is None


def test_cited_material_and_url_counts_do_not_claim_independent_sources():
    row = cited_row()
    no_quote = next(other for other in dev_rows() if other.item_id != row.item_id)
    no_quote = row_copy(no_quote, prediction_updates={aspect: None for aspect in ASPECTS})
    path = evidence_path([row, no_quote], cards=cards_for([row]))
    assert path["candidate_material_count"] == 2
    assert path["cited_material_count"] == path["distinct_url_count"] == 1
    assert path["nodes"][2]["item_ids"] == [row.item_id]
    assert path["nodes"][2]["label"] == "1 cited material"
    assert path["all_source_url_count"] >= path["distinct_url_count"]


def test_review_state_requires_exact_key_membership_and_unchanged_saved_prediction():
    row = cited_row()
    reviews = {"exact": saved_review(row)}
    before = deepcopy(reviews)
    assert evidence_path([row], reviews=reviews, review_key="exact")["review_status"] == "Approved"
    missing = evidence_path([row], reviews=reviews, review_key="other-scope")
    assert missing["review_status"] == "Needs review" and missing["review_keys"] == []
    other = next(other for other in dev_rows() if other.item_id != row.item_id)
    assert evidence_path([row, other], reviews=reviews, review_key="exact")["review_status"] == "Needs review"
    subset = {"exact": {**saved_review(row), "candidate_ids": [other.item_id]}}
    assert evidence_path([row], reviews=subset, review_key="exact")["review_status"] == "Needs review"
    changed = row_copy(row, prediction_updates={"actionable": "no" if row.prediction.actionable == "yes" else "yes"})
    assert evidence_path([changed], reviews=reviews, review_key="exact")["review_status"] == "Needs review"
    assert reviews == before


def test_topic_review_includes_uncited_candidates_and_mixed_states_are_visible():
    row = cited_row()
    candidate = next(other for other in dev_rows() if other.item_id != row.item_id)
    note = {**saved_review(row), "candidate_ids": [candidate.item_id]}
    reviews = {"one": note, "two": {**note, "status": "Changes requested"}}
    path = evidence_path([row, candidate], reviews=reviews)
    assert path["review_status"] == "Mixed review states"
    assert path["review_keys"] == ["one", "two"]
    assert "caller must also constrain briefing scope" in " ".join(path["review_reasons"])
    legacy = {"legacy": {"status": "Approved", "evidence": [{"item_id": row.item_id}]}}
    assert evidence_path([row], reviews=legacy)["review_status"] == "Needs review"


def test_empty_path_and_duplicate_ids_do_not_fabricate_a_finding():
    path = evidence_path([])
    assert path["finding_count"] == path["quote_count"] == path["source_material_count"] == 0
    assert all(not node["available"] for node in path["nodes"])
    assert path["review_status"] == "Needs review"
    row = cited_row()
    with pytest.raises(ValueError, match="unique selected item IDs"):
        evidence_path([row, row])
