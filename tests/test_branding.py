"""Beagle's local mark, safe display text and work-only animation boundary."""
import base64
import hashlib

import pytest

pytestmark = pytest.mark.usefixtures("ui_fixture_data")
from streamlit.testing.v1 import AppTest

from app import branding


def test_brand_uses_the_unchanged_supplied_local_png():
    raw = branding.LOGO_PATH.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "307e37cc6acdd73a22108c4d44bfc2e8bc89bfaba110738c59c48622e13cde6f"
    assert base64.b64decode(branding._logo_uri().split(",", 1)[1]) == raw


def test_brand_header_keeps_an_accessible_app_title():
    def render():
        from app.branding import render_brand_header, render_assistant_identity
        render_brand_header()
        render_assistant_identity()

    at = AppTest.from_function(render).run()
    assert not at.exception
    assert at.title[0].value == "Beagle"


def test_empty_state_escapes_material_text_and_rejects_unknown_states(monkeypatch):
    rendered = []
    monkeypatch.setattr(branding.st, "html", rendered.append)
    branding.render_empty_state('<source title>', '<script>alert("x")</script>', state="review")
    assert "&lt;source title&gt;" in rendered[0]
    assert "&lt;script&gt;" in rendered[0]
    assert '<script>' not in rendered[0]
    with pytest.raises(ValueError, match="display state"):
        branding.render_empty_state("Title", "Message", state="clinically proven")


@pytest.mark.parametrize("raises", [False, True])
def test_searching_trail_is_removed_on_success_and_failure(monkeypatch, raises):
    class Placeholder:
        displayed = False
        removed = False
        html_value = ""

        def html(self, value):
            self.displayed = True
            self.html_value = value

        def empty(self):
            self.removed = True

    placeholder = Placeholder()
    monkeypatch.setattr(branding.st, "empty", lambda: placeholder)
    try:
        with branding.searching_trail("Searching <local> evidence…"):
            assert placeholder.displayed and not placeholder.removed
            if raises:
                raise RuntimeError("Model unavailable")
    except RuntimeError:
        assert raises
    assert placeholder.removed
    assert "Searching &lt;local&gt; evidence…" in placeholder.html_value
    assert placeholder.html_value.count('class="beagle-node"') == 4
    assert "prefers-reduced-motion:reduce" in branding._styles()
