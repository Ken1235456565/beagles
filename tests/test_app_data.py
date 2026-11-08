from __future__ import annotations

import tomllib
from pathlib import Path

from streamlit.testing.v1 import AppTest
import pytest

pytestmark = pytest.mark.usefixtures("ui_fixture_data")


REPO = Path(__file__).resolve().parents[1]


def test_streamlit_config_is_local_and_disables_telemetry() -> None:
    config = tomllib.loads((REPO / ".streamlit/config.toml").read_text(encoding="utf-8"))
    assert config["server"]["address"] == "127.0.0.1"
    assert config["server"]["enableCORS"] is True
    assert config["server"]["enableXsrfProtection"] is True
    assert config["browser"]["gatherUsageStats"] is False


def test_app_loads_committed_fixture_without_exception() -> None:
    app = AppTest.from_file(str(REPO / "src/app/streamlit_app.py")).run(timeout=20)
    assert not app.exception
    assert app.title[0].value == "Beagle"
    assert [tab.label for tab in app.tabs] == ["Overview", "Trends", "Evidence library", "Review queue", "Method & quality"]
    assert len(app.expander) >= 4


def test_app_source_has_no_remote_assets_or_unsafe_html() -> None:
    source = "\n".join((REPO / path).read_text(encoding="utf-8") for path in
                       ("src/app/streamlit_app.py", "src/app/workspace_ui.py"))
    assert "unsafe_allow_html" not in source
    for remote_asset in ("fonts.googleapis", "fonts.gstatic", "cdn.", "<script", "<img"):
        assert remote_asset not in source


def test_app_lists_no_signal_materials_separately(tmp_path, monkeypatch) -> None:
    # CARDS-NONE-001: none items leave the card list and the insufficient-evidence
    # count, and are shown as their own count + IDs below the cards.
    import json
    import sys

    fixtures = REPO / "tests/fixtures/ui"
    rows = [json.loads(line) for line in (fixtures / "predictions.jsonl").read_text().splitlines()]
    for row in rows:
        if row["item_id"] in {"CT-0003", "FDA-0005"}:
            row["signal_type"] = "none"
    predictions = tmp_path / "predictions.jsonl"
    predictions.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    monkeypatch.setattr(
        sys,
        "argv",
        ["streamlit_app.py", "--items", str(fixtures / "items.jsonl"), "--predictions", str(predictions)],
    )

    app = AppTest.from_file(str(REPO / "src/app/streamlit_app.py")).run(timeout=20)

    assert not app.exception
    summary = " ".join(m.value for m in app.markdown)
    assert "No-signal materials: 2" in summary
    # The source remains inspectable without becoming an insight card.
    control = next(s for s in app.selectbox if s.label == "Evidence status")
    control.select("No signal").run()
    assert not app.exception
    assert any("2 materials in this view" in c.value for c in app.caption)


def test_app_with_committed_fixture_reports_insufficient_but_no_no_signal() -> None:
    app = AppTest.from_file(str(REPO / "src/app/streamlit_app.py")).run(timeout=20)
    summary = " ".join(m.value for m in app.markdown)
    assert "No validated aspect quotation: 1 materials" in summary
    assert "No-signal materials: 0" in summary
