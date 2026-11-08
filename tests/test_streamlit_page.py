"""MR 18: the page renders in each state, incl. duplicate IDs (Streamlit's headless AppTest; no browser, no network)."""
import json
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.usefixtures("ui_fixture_data")

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
APP = str(ROOT / "src/app/streamlit_app.py")
ITEMS, PREDS = ROOT / "tests/fixtures/ui/items.jsonl", ROOT / "tests/fixtures/ui/predictions.jsonl"


def run(monkeypatch, items=ITEMS, preds=PREDS):
    monkeypatch.setattr(sys, "argv", ["streamlit_app.py", "--items", str(items), "--predictions", str(preds)])
    at = AppTest.from_file(APP, default_timeout=30)
    at.run()
    return at


def test_loaded_state_renders_all_tabs_without_exception(monkeypatch):
    at = run(monkeypatch)
    assert not at.exception
    assert [t.label for t in at.tabs] == ["Overview", "Trends", "Evidence library", "Review queue", "Method & quality"]
    assert any("calibrated probability" in m.value for m in at.markdown)


def test_missing_file_shows_error_state(monkeypatch, tmp_path):
    at = run(monkeypatch, items=tmp_path / "nope.jsonl")
    assert not at.exception and at.error


def test_empty_items_and_no_predictions_states(monkeypatch, tmp_path):
    empty = tmp_path / "e.jsonl"
    empty.write_text("")
    at = run(monkeypatch, items=empty, preds=empty)
    assert not at.exception
    assert any("No local materials in this selection" in e.proto.body for e in at.get("html"))
    at = run(monkeypatch, preds=empty)
    assert not at.exception and any(m.label == "Materials analyzed" and m.value == "0" for m in at.metric)


def test_duplicate_item_and_prediction_ids_warn_instead_of_crashing(monkeypatch, tmp_path):
    items = [json.loads(l) for l in ITEMS.read_text().splitlines()]
    preds = [json.loads(l) for l in PREDS.read_text().splitlines()]
    (tmp_path / "i.jsonl").write_text("\n".join(json.dumps(r) for r in items + items[:1]) + "\n")
    (tmp_path / "p.jsonl").write_text("\n".join(json.dumps(r) for r in preds + preds[:1]) + "\n")
    at = run(monkeypatch, items=tmp_path / "i.jsonl", preds=tmp_path / "p.jsonl")
    assert not at.exception                      # MR 16/17 raise on duplicate IDs; the page must not pass them
    assert any("Data loading or join issue" in w.value for w in at.warning)
