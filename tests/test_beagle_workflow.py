"""Clickable Beagle trails and bounded questions over development source text.

Only temporary prediction files vary to exercise missing-card/quote paths. These
checks never start a model, touch a gold file, or edit a repository prediction.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
from html import unescape
import re
from pathlib import Path
import sys

import pytest

pytestmark = pytest.mark.usefixtures("ui_fixture_data")
from streamlit.testing.v1 import AppTest

from app import evidence_assistant as assistant
from app import review_ledger as ledger
from app import workbench
from s2d.models import ASPECTS, Item, Prediction

ROOT = Path(__file__).resolve().parents[1]
APP = str(ROOT / "src/app/streamlit_app.py")


def _prediction(raw, **overrides):
    return Prediction.model_validate({**{k: raw[k] for k in ("item_id", "signal_type", "actionable", *ASPECTS)}, **overrides})


def _one(elements, *, label=None, key=None):
    matches = [e for e in elements if (label is None or e.label == label) and (key is None or e.key == key)]
    assert len(matches) == 1, f"Ambiguous/missing element: {label=}, {key=}; actual={[getattr(e, 'key', None) for e in elements]}"
    return matches[0]


def _trail(app, target):
    matches = [e for e in app.button if e.key and e.key.startswith("library-source-NW-0031-") and e.key.endswith("-trail-" + target)]
    assert len(matches) == 1
    return matches[0]


def _text(app):
    plain = [e.value.replace("\\", "") for kind in ("markdown", "caption", "info", "warning", "text") for e in app.get(kind)]
    html = [unescape(re.sub(r"<[^>]+>", " ", e.value)) for e in app.get("html")]
    return "\n".join([*plain, *html])


@dataclass
class Workspace:
    app: AppTest
    path: Path
    predictions: Path
    raw: dict

    def run(self):
        self.app.run()
        assert not self.app.exception
        return self.app

    def notes(self):
        return ledger.load_reviews(self.path)

    def replace_prediction(self, **changes):
        self.predictions.write_text("".join(_prediction(row, **(changes if ident == "NW-0031" else {})).model_dump_json() + "\n"
            for ident, row in self.raw.items()))


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    raw = {r["item_id"]: r for line in (ROOT / "data/dev_subset.jsonl").read_text().splitlines()
           if (r := json.loads(line))["item_id"] in {"NW-0031", "CT-0023"}}
    items, predictions, reviews = (tmp_path / name for name in ("items.jsonl", "predictions.jsonl", "reviews.json"))
    items.write_text("".join(Item.model_validate(row).model_dump_json() + "\n" for row in raw.values()))
    predictions.write_text("".join(_prediction(row).model_dump_json() + "\n" for row in raw.values()))
    original_load, original_save = workbench.load_reviews, workbench.save_review
    monkeypatch.setattr(workbench, "load_reviews", lambda _path, **kwargs: original_load(reviews, **kwargs))
    monkeypatch.setattr(workbench, "save_review", lambda _path, key, note, **kwargs: original_save(reviews, key, note, **kwargs))
    monkeypatch.setattr(sys, "argv", ["streamlit_app.py", "--items", str(items), "--predictions", str(predictions)])
    monkeypatch.setattr(assistant, "local_model_status", lambda *_a, **_k: pytest.fail("No local model probe requested"))
    monkeypatch.setattr(assistant.ScopedLlamaBackend, "complete", lambda *_a, **_k: pytest.fail("No local model inference requested"))
    app = AppTest.from_file(APP, default_timeout=30)
    app.session_state["period_preset"] = "Full snapshot"
    app.session_state["reading_list"] = "all"
    app.session_state["workspace_tab"] = "Evidence library"
    app.session_state["library_target"] = "NW-0031"
    return Workspace(app, reviews, predictions, raw)


def test_four_trail_stops_open_the_actual_finding_quotes_source_and_review(workspace):
    h = workspace
    before = h.predictions.read_bytes()
    app = h.run()
    assert all(_trail(app, target) for target in ("finding", "citations", "source", "review"))
    _trail(app, "finding").click()
    app = h.run()
    assert h.raw["NW-0031"]["title"] in _text(app)
    assert "candidate materials in this selection" in _text(app)
    _trail(app, "citations").click()
    app = h.run()
    quote = h.raw["NW-0031"]["convenience"]["span"]
    assert quote in [e.value for e in app.code]
    assert "Exact source match · NW-0031" in _text(app)
    _trail(app, "source").click()
    app = h.run()
    assert _one(app.selectbox, label="Source on this evidence trail").value == "NW-0031"
    assert h.raw["NW-0031"]["text"] in [e.value for e in app.get("text")]
    assert "Independent event count is unknown" in _text(app)
    assert _one(app.expander, label="Source provenance")
    _trail(app, "review").click()
    app = h.run()
    assert _one(app.button, label="Start human review")
    assert "Waiting for human review" in _text(app)
    assert h.notes() == {}
    assert h.predictions.read_bytes() == before


def test_zero_quote_trail_still_opens_local_source_without_inventing_support(workspace):
    h = workspace
    h.replace_prediction(**{aspect: None for aspect in ASPECTS})
    before = h.predictions.read_bytes()
    app = h.run()
    assert _trail(app, "citations").label == "0 exact quotes"
    _trail(app, "citations").click()
    app = h.run()
    assert "No validated quotation yet" in _text(app)
    assert "insufficient to support this judgment" in _text(app)
    _trail(app, "source").click()
    app = h.run()
    assert h.raw["NW-0031"]["text"] in [e.value for e in app.get("text")]
    assert "Independent event count is unknown" in _text(app)
    _trail(app, "review").click()
    app = h.run()
    _one(app.button, label="Start human review").click()
    h.run()
    saved = next(iter(h.notes().values()))
    assert saved["status"] == "Needs review"
    assert saved["evidence"][0]["quotes"] == []
    assert all(check["status"] == "Unknown" for check in saved["applicability"].values())
    assert saved["frozen_original"]["NW-0031"] == _prediction(h.raw["NW-0031"], **{a: None for a in ASPECTS}).model_dump()
    assert h.predictions.read_bytes() == before


def test_review_node_opens_its_exact_record_even_when_another_note_is_newer(workspace):
    h = workspace
    before = h.predictions.read_bytes()
    app = h.run()
    _trail(app, "review").click()
    app = h.run()
    _one(app.button, label="Start human review").click()
    app = h.run()
    key, saved = next(iter(h.notes().items()))
    assert saved["status"] == "Needs review"
    original = _prediction(h.raw["NW-0031"]).model_dump()
    assert saved["frozen_original"] == {"NW-0031": original}
    assert saved["history"][0]["note"]["frozen_original"] == saved["frozen_original"]
    other = {**saved, "title": "A different review target", "question": "This is a separate analyst question",
             "frozen_original": {"CT-0023": _prediction(h.raw["CT-0023"]).model_dump()},
             "evidence": [], "candidate_ids": ["CT-0023"]}
    other_saved = ledger.save_review(h.path, "newer-other-note", other, expected_revision=0, actor="Other analyst (local)", role="analyst")
    assert other_saved["updated_at"] > saved["updated_at"]
    # Simulate the user's prior queue selection to ensure the trail callback
    # overrides it, rather than accidentally succeeding on a retained default.
    app = h.run()  # Refresh options after the other local note was saved.
    _one(app.selectbox, label="Review item").select("newer-other-note")
    app = h.run()
    assert _one(app.selectbox, label="Review item").value == "newer-other-note"
    _one(app.button, label="Open this review record").click()
    app = h.run()
    assert app.session_state["workspace_tab"] == "Review queue"
    assert _one(app.selectbox, label="Review item").value == key
    assert _one(app.text_area, label="Review question / analyst note").value == saved["question"]
    assert len(h.notes()) == 2 and h.notes()[key]["revision"] == 1
    assert h.notes()[key]["frozen_original"] == {"NW-0031": original}
    assert h.predictions.read_bytes() == before


def test_ask_beagle_returns_four_sections_and_challenge_opens_selected_source(workspace):
    h = workspace
    h.app.session_state["workspace_tab"] = "Overview"
    h.app.session_state["overview_mode"] = "All signals"
    h.app.session_state["overview-signal"] = "NW-0031"
    before = h.predictions.read_bytes()
    app = h.run()
    _one(app.button, key="overview-assistant-why").click()
    app = h.run()
    _one(app.button, key="overview-assistant-inspect").click()
    app = h.run()
    answer = app.session_state["overview-assistant-answer"]
    assert answer["model_status"] == "not_requested" and answer["excerpts"]
    assert {e["item_id"] for e in answer["excerpts"]} == {"NW-0031"}
    ask = _one(app.expander, label="Ask Beagle")
    headings = [e.value for e in ask.markdown]
    assert all("**" + title + "**" in headings for title in ("Assessment", "Citations", "Limits", "Next check"))
    assert "Evidence inspection · no model inference requested" in _text(app)
    _one(app.button, key="overview-assistant-challenge").click()
    app = h.run()
    assert app.session_state["workspace_tab"] == "Evidence library"
    assert _one(app.selectbox, label="Open a source material").value.startswith("NW-0031|")
    forms = [e for e in app.expander if e.label == "Challenge this judgment / add analyst opinion"
             and any(t.key == "library-challenge-suggested" for t in e.text_area)]
    assert len(forms) == 1
    form = forms[0]
    assert form.proto.expanded is True
    assert app.session_state["challenge_target"] == "NW-0031"
    assert _one(form.text_area, label="Suggested change")
    assert h.notes() == {}
    assert h.predictions.read_bytes() == before


def test_more_data_product_help_replaces_the_previous_clinical_answer_without_a_search(workspace):
    app = workspace.run()
    _one(app.button, key="library-assistant-why").click()
    app = workspace.run()
    _one(app.button, key="library-assistant-inspect").click()
    app = workspace.run()
    assert app.session_state["library-assistant-answer"]["excerpts"]
    _one(app.text_input, label="Ask Beagle").input("What if I have more data?")
    app = workspace.run()
    ask = _one(app.expander, label="Ask Beagle")
    text = "\n".join(e.value for e in [*ask.markdown, *ask.caption])
    assert "Product help" in text and "JSONL" in text
    assert "candidate quotation" not in text and "**Citations**" not in text
    assert not any(b.key in {"library-assistant-inspect", "library-assistant-model", "library-assistant-challenge"} for b in ask.button)
    assert not any(e.value == workspace.raw['NW-0031']['convenience']['span'] for e in ask.code)


def test_unmatched_free_question_disables_model_and_shows_no_citations(workspace):
    app = workspace.run()
    _one(app.text_input, label="Ask Beagle").input("weather tomorrow?")
    app = workspace.run()
    assert _one(app.button, key="library-assistant-model").disabled
    _one(app.button, key="library-assistant-inspect").click()
    app = workspace.run()
    answer = app.session_state["library-assistant-answer"]
    assert not answer["excerpts"] and answer["status"] == "insufficient"
    ask = _one(app.expander, label="Ask Beagle")
    assert not ask.code and not any(b.key == "library-assistant-challenge" for b in ask.button)
    assert "No matching evidence" in _text(app)


def test_source_without_summary_card_retains_its_valid_quotes_in_human_review(workspace):
    h = workspace
    h.replace_prediction(signal_type="none", actionable="no")
    before = h.predictions.read_bytes()
    app = h.run()
    assert _trail(app, "citations").label != "0 exact quotes"
    _trail(app, "citations").click()
    app = h.run()
    quote = h.raw["NW-0031"]["convenience"]["span"]
    assert quote in [e.value for e in app.code]
    _trail(app, "review").click()
    app = h.run()
    _one(app.button, label="Start human review").click()
    h.run()
    saved = next(iter(h.notes().values()))
    assert saved["status"] == "Needs review"
    evidence = saved["evidence"][0]
    assert quote in evidence["quotes"]
    records = evidence["quote_records"]
    record = next(record for record in records if record["quote"] == quote)
    assert record["kind"] == "frozen_aspect_quote"
    assert record["text_sha256"] == h.raw["NW-0031"]["text_sha256"]
    assert record["sentence_id"].startswith("NW-0031#")
    assert h.raw["NW-0031"]["text"][record["start"]:record["end"]] == quote
    assert saved["frozen_original"]["NW-0031"] == _prediction(h.raw["NW-0031"], signal_type="none", actionable="no").model_dump()
    assert h.predictions.read_bytes() == before


def test_edited_free_question_clears_previous_contrary_intent(workspace):
    h = workspace
    app = h.run()
    _one(app.button, key="library-assistant-contrary").click()
    app = h.run()
    assert _one(app.text_input, key="library-assistant-question").value.startswith("Which local evidence limits")
    _one(app.text_input, key="library-assistant-question").set_value("Which local materials mention administration time?")
    app = h.run()
    _one(app.button, key="library-assistant-inspect").click()
    app = h.run()
    answer = app.session_state["library-assistant-answer"]
    assert answer["packet"]["intent"] == "open"
    assert answer["model_status"] == "not_requested"
    assert "Read the surrounding source text, verify attribution and applicability, then record a human review decision." in _text(app)
    assert "Read limiting passages in context and inspect independent materials before calling them contradictory." not in _text(app)


def test_unsaved_objection_does_not_carry_into_a_different_source(workspace):
    h = workspace
    app = h.run()
    _one(app.selectbox, key="library-challenge-category").select("population")
    _one(app.text_area, key="library-challenge-suggested").set_value("Recheck the first source population")
    _one(app.text_area, key="library-challenge-reason").set_value("This reason belongs to NW-0031 only")
    _one(app.text_input, key="library-challenge-actor").set_value("Maya (local)")
    app = h.run()
    other_key = "CT-0023|" + str(list(h.raw).index("CT-0023"))
    _one(app.selectbox, label="Open a source material").select(other_key)
    app = h.run()
    assert _one(app.text_area, key="library-challenge-suggested").value == ""
    assert _one(app.text_area, key="library-challenge-reason").value == ""
    assert _one(app.selectbox, key="library-challenge-category").value == "speaker"
    assert _one(app.text_input, key="library-challenge-actor").value == "Maya (local)"
    _one(app.text_area, key="library-challenge-suggested").set_value("Review CT-0023 independently")
    _one(app.button, key="library-challenge-save").click()
    app = h.run()
    assert h.notes() == {}
    assert any("Proposal reason must be nonempty" in e.value for e in app.error)
