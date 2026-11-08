"""Local Beagle identity and small, evidence-led workspace states.

The supplied mark is embedded without alteration. These helpers contain no
clinical statuses and do not change chart palettes or analytical artifacts.
"""
from __future__ import annotations

import base64
from contextlib import contextmanager
from functools import lru_cache
from html import escape
from pathlib import Path
from typing import Iterator

import streamlit as st


LOGO_PATH = Path(__file__).parent / "assets" / "beagle.png"
BRAND_NAME = "Beagle"
TAGLINE = "Launch locally. Follow the evidence."


@lru_cache(maxsize=1)
def _logo_uri() -> str:
    """Read only the bundled, exact supplied PNG; no request or remote asset."""
    return "data:image/png;base64," + base64.b64encode(LOGO_PATH.read_bytes()).decode("ascii")


def _styles() -> str:
    return """<style>
:root { --beagle-paper:#fbf8f2; --beagle-ink:#302b27; --beagle-tan:#986440; --beagle-line:#ddd1c1; }
[data-testid="stAppViewContainer"] { background:var(--beagle-paper); color:var(--beagle-ink); }
[data-testid="stSidebar"] { background:#f3eee5; }
.block-container { padding-top:3.1rem; padding-bottom:2rem; }
div[data-testid="stVerticalBlock"] { gap:.65rem; }
div[data-testid="stMetricValue"] { font-size:1.45rem; }
h3 { margin-top:0; }
.st-key-beagle-brand-header h1 {
  position:relative; padding:0 0 0 64px; margin:0; min-height:42px;
  font-size:1.9rem!important; line-height:1.25; color:var(--beagle-ink);
}
.st-key-beagle-brand-header h1::before {
  content:""; position:absolute; left:0; top:-5px; width:53px; height:53px;
  background:center/contain no-repeat url(""" + _logo_uri() + """);
}
.st-key-beagle-brand-header [data-testid="stVerticalBlock"] { gap:0; }
.beagle-tagline { margin:0 0 .3rem 64px; font-size:.88rem; line-height:1.45; color:#65594f; }
.beagle-tagline strong { font-weight:600; color:var(--beagle-tan); white-space:normal; }
.beagle-tagline span { display:inline; }
.beagle-assistant { display:flex; align-items:center; gap:.6rem; padding:.2rem 0; }
.beagle-assistant img { width:32px; height:32px; object-fit:contain; flex:none; }
.beagle-assistant h3 { margin:0; padding:0; font-size:1.15rem; color:var(--beagle-ink); }
.beagle-empty { display:flex; gap:.75rem; align-items:center; border:1px solid var(--beagle-line);
  border-radius:.55rem; background:#fffcf7; padding:.8rem 1rem; margin:.2rem 0; }
.beagle-empty img { width:42px; height:42px; object-fit:contain; flex:none; }
.beagle-empty strong { font-size:.95rem; color:var(--beagle-ink); }
.beagle-empty p { font-size:.87rem; line-height:1.45; margin:.2rem 0 0; color:#65594f; }
.beagle-empty .beagle-state { display:inline-block; font-size:.73rem; margin-left:.4rem; color:var(--beagle-tan); }
[class*="st-key-beagle-trail-"] [data-testid="stHorizontalBlock"] { flex-wrap:nowrap!important; gap:.4rem!important; }
[class*="st-key-beagle-trail-"] [data-testid="stColumn"] { min-width:0!important; flex:1 1 0!important; width:0!important; }
[class*="st-key-beagle-trail-"] button { border-color:var(--beagle-line); background:#fffcf7;
  padding:.4rem .2rem; min-height:3rem; width:100%; color:var(--beagle-ink); }
[class*="st-key-beagle-trail-"] button:hover { border-color:var(--beagle-tan); background:#f4eee4; }
[class*="st-key-beagle-trail-"] button p { font-size:.8rem; line-height:1.2; overflow-wrap:anywhere; }
[class*="st-key-beagle-prompts-"] [data-testid="stHorizontalBlock"],
[class*="st-key-beagle-actions-"] [data-testid="stHorizontalBlock"] { flex-wrap:nowrap!important; gap:.4rem!important; }
[class*="st-key-beagle-prompts-"] [data-testid="stColumn"],
[class*="st-key-beagle-actions-"] [data-testid="stColumn"] { min-width:0!important; flex:1 1 0!important; width:0!important; }
[class*="st-key-beagle-prompts-"] button { min-height:3.1rem; }
[class*="st-key-beagle-prompts-"] button p { font-size:.8rem; line-height:1.25; }
[class*="st-key-beagle-prompts-"] button .stMarkdownEllipsis,
[class*="st-key-beagle-prompts-"] button p { white-space:normal!important; overflow:visible!important; text-overflow:clip!important; }
.beagle-trail-line { display:flex; justify-content:space-between; align-items:center; margin:.25rem 12.5% .05rem;
  position:relative; height:9px; }
.beagle-trail-line::before { content:""; position:absolute; left:0; right:0; top:4px;
  border-top:1px dotted var(--beagle-tan); }
.beagle-trail-line span { position:relative; width:7px; height:7px; border:1px solid var(--beagle-tan);
  border-radius:50%; background:var(--beagle-paper); }
.beagle-nose { display:inline-block; width:10px; height:8px; margin-right:.3rem;
  border-radius:45% 45% 65% 65%; background:var(--beagle-ink); vertical-align:baseline; }
[class*="st-key-beagle-clue-"] button p::before { content:""; display:inline-block;
  width:10px; height:8px; margin-right:.4rem; background:var(--beagle-ink);
  border-radius:45% 45% 65% 65%; }
.beagle-search { display:flex; align-items:center; gap:.75rem; padding:.6rem .75rem;
  border-left:2px solid var(--beagle-tan); background:#f4eee4; color:var(--beagle-ink); font-size:.88rem; }
.beagle-search .beagle-dots { display:flex; align-items:center; flex:none; }
.beagle-search .beagle-node { width:7px; height:7px; border-radius:50%; background:#cfc2b3;
  animation:beagle-follow 1.6s ease-in-out infinite; }
.beagle-search .beagle-node:nth-child(3) { animation-delay:.2s; }
.beagle-search .beagle-node:nth-child(5) { animation-delay:.4s; }
.beagle-search .beagle-node:nth-child(7) { animation-delay:.6s; }
.beagle-search .beagle-link { width:12px; height:1px; background:#cfc2b3; }
@keyframes beagle-follow { 0%,70%,100% { background:#cfc2b3; } 25% { background:var(--beagle-tan); } }
@media (prefers-reduced-motion:reduce) { .beagle-search .beagle-node { animation:none; background:var(--beagle-tan); } }
@media (max-width:640px) {
  .st-key-beagle-brand-header h1 { font-size:1.7rem!important; min-height:38px; padding-left:57px; }
  .st-key-beagle-brand-header h1::before { width:47px; height:47px; top:-3px; }
  .beagle-tagline { margin-left:57px; font-size:.8rem; }
  .beagle-tagline span { display:block; }
  [class*="st-key-beagle-trail-"] [data-testid="stHorizontalBlock"] { gap:.2rem!important; }
  [class*="st-key-beagle-trail-"] button p { font-size:.72rem; }
}
</style>"""


def render_brand_header() -> None:
    """Compact title, exact logo and product promise; call once per page run."""
    st.html(_styles())
    with st.container(key="beagle-brand-header"):
        st.title(BRAND_NAME)
        st.html('<p class="beagle-tagline"><strong>' + TAGLINE + '</strong></p>')


def render_assistant_identity() -> None:
    """A restrained identity next to the selected-evidence assistant."""
    st.html('<div class="beagle-assistant"><img src="' + _logo_uri()
            + '" alt="Beagle"><h3>Ask Beagle</h3></div>')


def render_empty_state(title: str, message: str, *, state: str = "search") -> None:
    """Show a friendly state without implying anything about medical evidence."""
    labels = {"search": "Local evidence", "review": "Human review", "complete": "Brief prepared"}
    if state not in labels:
        raise ValueError("Unknown Beagle display state")
    st.html('<div class="beagle-empty"><img src="' + _logo_uri()
            + '" alt=""><div><strong>' + escape(title) + '</strong><span class="beagle-state">'
            + labels[state] + '</span><p>' + escape(message) + '</p></div></div>')


@contextmanager
def searching_trail(label: str = "Searching local evidence…") -> Iterator[None]:
    """Animate four evidence nodes only for the wrapped, synchronous work.

    The caller wraps the actual retrieval or model request. The placeholder is
    removed on success and failure, so the trail cannot imply background work.
    """
    placeholder = st.empty()
    nodes = '<i class="beagle-node"></i>'
    links = '<i class="beagle-link"></i>'
    placeholder.html('<div class="beagle-search" role="status" aria-live="polite">'
                     + '<span class="beagle-dots" aria-hidden="true">'
                     + links.join([nodes] * 4) + '</span><span>' + escape(label) + '</span></div>')
    try:
        yield
    finally:
        placeholder.empty()
