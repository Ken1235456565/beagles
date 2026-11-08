"""Local review transactions and safe briefs; source fixtures use development data."""
import copy
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from html.parser import HTMLParser
import json
from pathlib import Path
from threading import Barrier

import pytest

from app.review_ledger import (APPLICABILITY_FIELDS, IDENTITY_NOTICE, RevisionConflict,
    briefing_html, briefing_markdown, duplicate_candidates, load_reviews,
    migrate_note, review_gaps, save_review)


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def note():
    raw = next(json.loads(line) for line in (ROOT / "data/dev_subset.jsonl").read_text().splitlines()
               if json.loads(line)["item_id"] == "NW-0031")
    return {"title": "Administration briefing question", "question": "Check formulation and population",
            "status": "Needs review", "scope": {"reading_list": "delivery", "time_grain": "week", "speakers": ["company"]},
            "window": "Historical source window", "limitations": "One source; applicability requires review",
            "artifacts": {"input_sha256": "fixture-hash"},
            "frozen_original": {"item_id": raw["item_id"], "actionable": raw["actionable"]},
            "evidence": [{"item_id": raw["item_id"], "source": raw["source"], "date": raw["published"],
                          "title": "Development source", "url": raw["url"],
                          "quotes": [raw["convenience"]["span"]]}]}


def _save(path, key, note, expected_revision=0, actor="Maya (local)", role="analyst"):
    return save_review(path, key, note, expected_revision=expected_revision, actor=actor, role=role)


def test_legacy_migration_preserves_content_without_fabricating_review(note, tmp_path):
    legacy = {**note, "status": "Reviewed", "updated_at": "2026-11-08T00:00:00+00:00", "legacy_extra": {"untouched": True}}
    path = tmp_path / "review.json"
    original = json.dumps({"delivery": legacy})
    path.write_text(original)
    migrated = load_reviews(path)["delivery"]
    assert migrated["status"] == "Reviewed"
    assert migrated["question"] == legacy["question"]
    assert migrated["legacy_extra"] == {"untouched": True}
    assert migrated["revision"] == 0
    assert migrated["history"][0]["actor"] == "Unknown (legacy import)"
    assert migrated["history"][0]["action"] == "legacy_import"
    assert all(check["status"] == "Unknown" for check in migrated["applicability"].values())
    assert path.read_text() == original  # Read migration is not a silent write.
    assert "No notes meet" in briefing_markdown({"delivery": migrated}, approved_only=True)
    assert migrate_note(migrated) == migrated


def test_revision_history_is_independent_and_original_cannot_be_replaced(note, tmp_path):
    path = tmp_path / "notes.json"
    first = _save(path, "delivery", note)
    earlier = copy.deepcopy(first["history"])
    edited = {**first, "question": "Check the treatment line", "status": "In review", "history": []}
    second = _save(path, "delivery", edited, 1)
    assert second["revision"] == 2
    assert second["history"][:1] == earlier
    assert second["history"][1]["note"]["question"] == "Check the treatment line"
    assert second["history"][0]["note"]["question"] == note["question"]
    assert second["history"][1]["action"] == "status_changed"
    first["history"][0]["note"]["question"] = "mutated caller"
    assert load_reviews(path)["delivery"]["history"][0]["note"]["question"] == note["question"]
    with pytest.raises(ValueError, match="Frozen original"):
        _save(path, "delivery", {**second, "frozen_original": {"actionable": "no"}}, 2)


def test_stale_edits_are_rejected_and_other_notes_survive(note, tmp_path):
    path = tmp_path / "notes.json"
    first = _save(path, "a", note)
    _save(path, "b", {**note, "question": "Another scope"})
    _save(path, "a", {**first, "question": "Current version"}, 1)
    with pytest.raises(RevisionConflict, match="reload"):
        _save(path, "a", {**first, "question": "Stale overwrite"}, 1)
    actual = load_reviews(path)
    assert actual["a"]["question"] == "Current version"
    assert actual["b"]["question"] == "Another scope"


def test_simultaneous_updates_have_one_winner_and_one_conflict(note, tmp_path):
    path = tmp_path / "notes.json"
    initial = _save(path, "delivery", note)
    barrier = Barrier(2)
    def edit(question):
        barrier.wait()
        try:
            return _save(path, "delivery", {**initial, "question": question}, 1)["revision"]
        except RevisionConflict:
            return "conflict"
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(edit, ["Editor A", "Editor B"]))
    assert set(results) == {2, "conflict"}
    actual = load_reviews(path)["delivery"]
    assert len(actual["history"]) == 2
    assert actual["question"] in {"Editor A", "Editor B"}
    assert not list(tmp_path.glob(".review-*"))


def test_atomic_write_failure_keeps_prior_document_and_removes_temporary(note, tmp_path, monkeypatch):
    import app.review_ledger as ledger
    path = tmp_path / "notes.json"
    first = _save(path, "delivery", note)
    before = path.read_bytes()
    def fail_replace(*_):
        raise OSError("simulated full disk")
    monkeypatch.setattr(ledger.os, "replace", fail_replace)
    with pytest.raises(OSError, match="full disk"):
        _save(path, "delivery", {**first, "question": "Unsaved"}, 1)
    assert path.read_bytes() == before
    assert not list(tmp_path.glob(".review-*"))


@pytest.mark.parametrize("role,actor,reason,ack,error", [
    ("analyst", "Maya", "Reviewed", True, "reviewer role"),
    ("reviewer", "", "Reviewed", True, "Actor label"),
    ("reviewer", "Medical lead (local)", "", True, "decision reason"),
    ("reviewer", "Medical lead (local)", "Reviewed", False, "acknowledgement"),
])
def test_approval_requires_explicit_local_reviewer_and_acknowledgement(note, tmp_path, role, actor, reason, ack, error):
    with pytest.raises(ValueError, match=error):
        _save(tmp_path / "notes.json", "delivery", {**note, "status": "Approved", "review_reason": reason,
              "unresolved_acknowledged": ack}, actor=actor, role=role)


def test_approval_records_gaps_and_does_not_make_unknown_applicability_supported(note, tmp_path):
    approved = _save(tmp_path / "notes.json", "delivery", {**note, "status": "Approved", "review_reason": "Approved as a scoped internal review draft; confirm line before Q&A reuse",
        "unresolved_acknowledged": True}, actor="Medical lead (local)", role="reviewer")
    assert approved["status"] == "Approved"
    assert len(review_gaps(approved)) == 4
    assert all(check["status"] == "Unknown" for check in approved["applicability"].values())
    assert approved["history"][0]["actor"] == "Medical lead (local)"
    assert IDENTITY_NOTICE in briefing_markdown({"a": approved}, approved_only=True)


def test_changes_requested_records_reviewer_reason_and_keeps_prior_question(note, tmp_path):
    path = tmp_path / "notes.json"
    first = _save(path, "a", note)
    returned = {**first, "status": "Changes requested", "review_reason": "Check the population before reusing this brief"}
    with pytest.raises(ValueError, match="reviewer role"):
        _save(path, "a", returned, 1)
    saved = _save(path, "a", returned, 1, role="reviewer", actor="Lead (local)")
    assert saved["review_reason"] == returned["review_reason"]
    assert saved["history"][0]["note"]["question"] == note["question"]
    assert saved["status"] == "Changes requested"


@pytest.mark.parametrize("status,refs,reason,error", [
    ("Supported", [], "Explicit source", "references"),
    ("Not applicable", ["NW-0031"], "", "analyst reason"),
    ("True", ["NW-0031"], "Explicit source", "status"),
])
def test_applicability_requires_evidence_and_reason_without_inference(note, tmp_path, status, refs, reason, error):
    with pytest.raises(ValueError, match=error):
        _save(tmp_path / "notes.json", "a", {**note, "applicability": {"route": {"status": status, "evidence_refs": refs, "reason": reason}}})


def test_partial_applicability_keeps_three_unknown_checks(note, tmp_path):
    saved = _save(tmp_path / "notes.json", "a", {**note, "applicability": {
        "route": {"status": "Supported", "evidence_refs": ["NW-0031"], "reason": "Analyst reviewed the administration wording"}}})
    assert saved["applicability"]["route"]["status"] == "Supported"
    assert [field for field, check in saved["applicability"].items() if check["status"] == "Unknown"] == ["region", "population", "line"]


@pytest.mark.parametrize("field", ["applicability", "proposals"])
def test_new_references_must_belong_to_saved_materials(note, tmp_path, field):
    change = ({"applicability": {"region": {"status": "Supported", "evidence_refs": ["OUTSIDE-SCOPE"], "reason": "Needs an attached source"}}}
              if field == "applicability" else {"proposals": [{"category": "speaker", "suggested_change": "Review source",
                  "reason": "Attribution unclear", "evidence_refs": ["OUTSIDE-SCOPE"]}]})
    with pytest.raises(ValueError, match="not in this note's saved materials"):
        _save(tmp_path / "notes.json", "a", {**note, **change})


def test_saved_material_membership_does_not_verify_applicability_without_quote(note, tmp_path):
    saved = _save(tmp_path / "notes.json", "a", {**note,
        "evidence": [*note["evidence"], {"item_id": "candidate-without-quote", "quotes": []}],
        "applicability": {"route": {"status": "Supported", "evidence_refs": ["candidate-without-quote"],
                                     "reason": "Analyst proposed route match; source context still needed"}}})
    assert any("referenced material lacks a saved quotation" in gap for gap in review_gaps(saved))


def test_legacy_assessment_without_support_is_preserved_as_a_gap(note, tmp_path):
    path = tmp_path / "notes.json"
    legacy = {**note, "applicability": {"region": {"status": "Supported", "evidence_refs": []}}}
    path.write_text(json.dumps({"a": legacy}))
    loaded = load_reviews(path)["a"]
    assert loaded["applicability"]["region"]["status"] == "Supported"
    assert any("imported assessment lacks" in gap for gap in review_gaps(loaded))
    updated = _save(path, "a", {**loaded, "question": "Review imported scope claim"}, 0)
    assert any("imported assessment lacks" in gap for gap in review_gaps(updated))
    with pytest.raises(ValueError, match="references"):
        _save(tmp_path / "fresh.json", "a", legacy)


def test_proposals_record_original_and_require_reviewer_to_resolve(note, tmp_path):
    path = tmp_path / "notes.json"
    proposal = {"category": "speaker", "suggested_change": "Keep the attribution unverified", "reason": "Snippet lacks a named speaker", "evidence_refs": ["NW-0031"]}
    first = _save(path, "delivery", {**note, "proposals": [proposal]})
    assert first["proposals"][0]["status"] == "Open"
    assert first["proposals"][0]["created_by"] == "Maya (local)"
    resolved = {**first, "proposals": [{**first["proposals"][0], "status": "Accepted", "resolution_reason": "Keep the frozen prediction; mark attribution for source review"}]}
    with pytest.raises(ValueError, match="reviewer role"):
        _save(path, "delivery", resolved, 1)
    second = _save(path, "delivery", resolved, 1, actor="Lead (local)", role="reviewer")
    assert second["proposals"][0]["resolved_by"] == "Lead (local)"
    assert second["frozen_original"] == note["frozen_original"]
    assert second["history"][0]["note"]["proposals"][0]["status"] == "Open"
    assert second["history"][1]["note"]["proposals"][0]["status"] == "Accepted"
    with pytest.raises(ValueError, match="Keep existing"):
        _save(path, "delivery", {**second, "proposals": []}, 2)


@pytest.mark.parametrize("category", ["speaker", "score", "population", "citation", "other"])
def test_all_requested_dispute_categories_are_supported(note, tmp_path, category):
    saved = _save(tmp_path / "notes.json", "a", {**note, "proposals": [{"category": category,
        "suggested_change": "Check the saved source", "reason": "Analyst review is needed"}]})
    assert saved["proposals"][0]["category"] == category


def test_accepted_proposal_requires_a_resolution_reason(note, tmp_path):
    with pytest.raises(ValueError, match="resolution reason"):
        _save(tmp_path / "notes.json", "a", {**note, "proposals": [{"category": "citation", "status": "Rejected",
            "suggested_change": "Review quotation", "reason": "Insufficient context"}]}, role="reviewer")


@pytest.mark.parametrize("status", ["Resolved", "Withdrawn"])
def test_new_legacy_terminal_state_cannot_bypass_reviewer_resolution(note, tmp_path, status):
    proposal = {"category": "speaker", "status": "Open", "suggested_change": "Check attribution", "reason": "Snippet lacks speaker"}
    first = _save(tmp_path / "notes.json", "a", {**note, "proposals": [proposal]})
    with pytest.raises(ValueError, match="imported legacy states"):
        _save(tmp_path / "notes.json", "a", {**first, "proposals": [{**first["proposals"][0], "status": status}]}, 1)
    legacy = migrate_note({**note, "proposals": [{**proposal, "status": status}]})
    assert any("has no current reviewer resolution" in gap for gap in review_gaps(legacy))


def test_duplicate_candidates_use_topic_or_shared_sources_without_merging(note):
    other = {**note, "topic_key": "survival", "scope": {}, "evidence": [{"item_id": "NW-0031"}]}
    unrelated = {**note, "topic_key": "management", "scope": {}, "evidence": []}
    notes = {"a": {**note, "topic_key": "delivery"}, "b": {**note, "topic_key": "delivery", "evidence": []}, "c": other, "d": unrelated}
    before = copy.deepcopy(notes)
    suggestions = duplicate_candidates(notes)
    assert {(p["left"], p["right"]) for p in suggestions} == {("a", "b"), ("a", "c")}
    assert all(p["automatic_merge"] is False for p in suggestions)
    assert notes == before


class _HTMLAudit(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
        self.urls = []
        self.handlers = []
    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.urls.extend(value for name, value in attrs if name in {"href", "src"})
        self.handlers.extend(name for name, _ in attrs if name.startswith("on"))


def test_briefs_escape_source_and_user_content_and_keep_candidates_advanced(note, tmp_path):
    hostile = '<script>alert("source")</script> [click](javascript:alert(1))'
    evidence = [*note["evidence"], {"item_id": "candidate-only", "title": "Uncited candidate title", "url": "javascript:alert(1)", "quotes": []}]
    evidence[0] = {**evidence[0], "title": hostile, "quotes": [hostile], "url": 'https://example.org/"onmouseover="alert(1)'}
    saved = _save(tmp_path / "notes.json", "<img src=x onerror=alert(1)>", {**note, "title": hostile, "question": hostile, "evidence": evidence})
    html = briefing_html({"<img src=x onerror=alert(1)>": saved})
    audit = _HTMLAudit(); audit.feed(html)
    assert not {"script", "iframe", "img", "form"} & set(audit.tags)
    assert not audit.handlers
    assert not audit.urls
    assert "&lt;script&gt;" in html
    assert "<title>Beagle · Medical Affairs brief</title>" in html
    assert html.count("Launch locally. Follow the evidence.") == 1
    assert "Local launch intelligence, backed by evidence." not in html
    html_main, html_audit = html.split('<details class="audit">', 1)
    assert "Advanced audit:" in html_audit
    assert "Uncited candidate title" not in html_main
    assert "Uncited candidate title" in html_audit  # Original version retained.
    assert "Reading list: Which administration claims apply to the US first-line setting?; Time grouping: Weekly · Monday–Sunday; Speakers: Company" in html
    assert "@media print" in html and "Content-Security-Policy" in html
    markdown = briefing_markdown({"a": saved})
    assert "<script>" not in markdown
    assert markdown.startswith("# Beagle · Medical Affairs brief\n")
    assert markdown.count("Launch locally. Follow the evidence.") == 1
    assert "Local launch intelligence, backed by evidence." not in markdown
    assert "\\[click\\]\\(javascript:alert\\(1\\)\\)" in markdown
    md_main, md_audit = markdown.split('<details class="audit">', 1)
    assert "Uncited candidate title" not in md_main
    assert "Uncited candidate title" in md_audit
    assert "Advanced audit:" in markdown
    assert "fixture-hash" in markdown
    assert "input_sha256" in markdown


def test_quote_origin_is_visible_and_escaped_in_printable_body(note, tmp_path):
    origin = 'Analyst-selected source context after original run <script>untrusted</script>'
    saved = _save(tmp_path / "notes.json", "a", {**note, "evidence": [{**note["evidence"][0], "quote_origin": origin}]})
    for render in (briefing_html, briefing_markdown):
        main = render({"a": saved}).split('<details class="audit">', 1)[0]
        assert "Quote origin:" in main
        assert "Analyst-selected source context after original run" in main
        assert "<script>" not in main and "&lt;script&gt;" in main


def test_brief_audit_is_closed_hidden_from_print_and_contains_full_records(note, tmp_path):
    path = tmp_path / "notes.json"
    first = _save(path, "local-id-audit-only", {**note, "question": "Earlier question audit only",
        "candidate_ids": ["candidate-a", "candidate-a", "candidate-b"],
        "evidence": [*note["evidence"], {"item_id": "candidate-b", "quotes": []}, {"item_id": "candidate-c", "quotes": []}]})
    saved = _save(path, "local-id-audit-only", {**first, "question": "Current compact question", "status": "Changes requested",
        "review_reason": "Confirm applicability before brief reuse"}, 1, actor="Lead (local)", role="reviewer")
    for render in (briefing_html, briefing_markdown):
        draft = render({"local-id-audit-only": saved})
        main, audit = draft.split('<details class="audit">', 1)
        assert "Current compact question" in main
        assert "Confirm applicability before brief reuse" in main
        assert "Local reviewer: Lead" in main and "Review date:" in main
        assert "Changes requested" in main and "Revision" in main
        assert "Earlier question audit only" not in main
        assert "fixture-hash" not in main
        assert "Frozen original judgment" not in main
        assert "local-id-audit-only" not in main
        assert "candidate-a" not in main
        assert "fixture-hash" in audit
        assert "Earlier question audit only" in audit
        assert "Full version history" in audit
        assert "local-id-audit-only" in audit
        assert "<details" not in audit  # A single, closed appendix.
        candidates = audit.split("Uncited reading-list candidate IDs</h4><pre>", 1)[1].split("</pre>", 1)[0]
        assert json.loads(unescape(candidates)) == ["candidate-a", "candidate-b", "candidate-c"]
        if render == briefing_html:
            assert ".audit{display:none!important}" in main.split("@media print", 1)[1]
            assert '<details class="audit" open' not in draft
            # Full, untruncated stored quote remains in the printable body.
            assert note["evidence"][0]["quotes"][0] in unescape(main)
        for field in APPLICABILITY_FIELDS:
            assert field.title() in main


def test_approved_only_excludes_reviewed_legacy_and_retains_citations(note, tmp_path):
    path = tmp_path / "notes.json"
    approved = _save(path, "a", {**note, "title": "Locally approved draft", "status": "Approved",
        "review_reason": "Scoped review completed with recorded gaps", "unresolved_acknowledged": True}, role="reviewer")
    legacy = {**note, "title": "Old reviewed draft", "status": "Reviewed"}
    for render in (briefing_markdown, briefing_html):
        draft = render({"a": approved, "b": legacy}, approved_only=True)
        assert "Locally approved draft" in draft
        assert "Old reviewed draft" not in draft
        assert "NW-0031" in draft
        assert "Local roles are unauthenticated" in draft
        assert "not authenticated medical signoff" in draft


def test_legacy_cannot_claim_approval_without_ledger_event(note):
    with pytest.raises(ValueError, match="legacy note"):
        migrate_note({**note, "status": "Approved"})


def test_bad_revision_and_unknown_fields_are_rejected(note, tmp_path):
    with pytest.raises(ValueError, match="Expected revision"):
        _save(tmp_path / "notes.json", "a", note, expected_revision=True)
    saved = _save(tmp_path / "notes.json", "a", note)
    saved["history"][0]["revision"] = 6
    with pytest.raises(ValueError, match="sequential"):
        migrate_note(saved)
    with pytest.raises(ValueError, match="Unknown applicability"):
        _save(tmp_path / "other.json", "a", {**note, "applicability": {"clinical_truth": {"status": "Supported"}}})
    assert set(migrate_note(note)["applicability"]) == set(APPLICABILITY_FIELDS)


def test_export_scope_uses_product_source_and_speaker_labels_without_changing_audit(note, tmp_path):
    raw_scope = {"reading_list": "all", "products": ["A", "B", "both"],
        "sources": ["pubmed", "fda_event", "press_release"], "speakers": ["hcp", "patient"],
        "aspects": ["convenience"], "search": "", "time_grain": "week"}
    saved = _save(tmp_path / "notes.json", "a", {**note, "scope": raw_scope})
    for render in (briefing_html, briefing_markdown):
        main, audit = render({"a": saved}).split('<details class="audit">', 1)
        for phrase in ("Browse all launch signals", "Tagrisso", "Rybrevant / Lazcluze", "Both product groups",
                       "Research abstract", "Spontaneous event report", "Company announcement", "HCP, Patient",
                       "Administration &amp; convenience", "Search: None", "Weekly · Monday–Sunday"):
            assert phrase in main
        assert '"reading_list": "all"' in unescape(audit)
        assert '"pubmed"' in unescape(audit)
        assert '"hcp"' in unescape(audit)
    assert saved["scope"] == raw_scope
    assert load_reviews(tmp_path / "notes.json")["a"]["scope"] == raw_scope


@pytest.mark.parametrize("topic", ["delivery", "survival", "management"])
def test_briefing_task_scope_uses_the_selected_question(note, tmp_path, topic):
    from app.workbench import TOPICS
    saved = _save(tmp_path / "notes.json", "a", {**note, "scope": {"reading_list": topic}})
    main = briefing_html({"a": saved}).split('<details class="audit">', 1)[0]
    assert TOPICS[topic]["question"] in unescape(main)


def test_empty_scope_filters_are_none_selected_and_unknown_legacy_values_are_preserved(note, tmp_path):
    saved = _save(tmp_path / "notes.json", "a", {**note, "scope": {
        "products": [], "sources": [], "speakers": [], "search": "   ",
        "reading_list": "legacy-task", "source_types": ["legacy-source"], "product": "legacy-product",
        "speaker": "legacy-speaker", "time_grain": "legacy-period"}})
    for render in (briefing_html, briefing_markdown):
        main = render({"a": saved}).split('<details class="audit">', 1)[0]
        for phrase in ("Products: None selected", "Source types: None selected", "Speakers: None selected",
                       "Search: None", "legacy-task", "legacy-source", "legacy-product", "legacy-speaker", "legacy-period"):
            assert phrase in main
        assert "All / not restricted" not in main


def test_markdown_preview_omits_only_technical_audit_and_keeps_full_evidence(note, tmp_path):
    saved = _save(tmp_path / "notes.json", "a", {**note, "question": "Visible review question",
        "review_reason": "Visible decision reason", "candidate_ids": ["audit-only-candidate"],
        "proposals": [{"category": "speaker", "suggested_change": "Verify who is speaking", "reason": "Speaker unclear"}]})
    complete = briefing_markdown({"a": saved})
    preview = briefing_markdown({"a": saved}, include_audit=False)
    assert preview.rstrip() == complete.split('<details class="audit">', 1)[0].rstrip()
    for value in ("Visible review question", "Visible decision reason", "Needs review", "Revision: 1",
                  "Verify who is speaking", "Speaker unclear", "NW-0031", note["evidence"][0]["quotes"][0]):
        assert value in preview
    assert "<details" not in preview
    assert "fixture-hash" not in preview and "input_sha256" not in preview
    assert "Frozen original judgment" not in preview and "audit-only-candidate" not in preview
    assert "fixture-hash" in complete and "audit-only-candidate" in complete
