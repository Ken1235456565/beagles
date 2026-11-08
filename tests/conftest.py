"""Explicit test-only isolation for UI state tests using development fixtures."""
from pathlib import Path
import sys

import pytest


@pytest.fixture
def ui_fixture_data(monkeypatch, tmp_path):
    from app import workspace_ui, workbench
    root = Path(__file__).resolve().parents[1]
    fixtures = root / "tests/fixtures/ui"
    monkeypatch.setattr(sys, "argv", ["streamlit_app.py", "--items", str(fixtures / "items.jsonl"),
                                    "--predictions", str(fixtures / "predictions.jsonl")])
    # These tests exercise UI state, not authenticity. Production has no bypass
    # flag or test environment switch; provenance rejection has separate tests.
    monkeypatch.setattr(workspace_ui, "verify_loaded_predictions", lambda data, *_: {
        "n_sources": len(data.records), "n_verified": data.generated_count, "failed_ids": []})
    original_load, original_save = workbench.load_reviews, workbench.save_review
    review = tmp_path / "ui-reviews.json"
    def isolated(path):
        return review if Path(path).is_relative_to(root / "outputs/review") else path
    monkeypatch.setattr(workbench, "load_reviews", lambda path: original_load(isolated(path)))
    monkeypatch.setattr(workbench, "save_review", lambda path, *args, **kw: original_save(isolated(path), *args, **kw))
