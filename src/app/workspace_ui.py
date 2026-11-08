"""A source-backed launch briefing workspace over immutable extraction artifacts."""
from __future__ import annotations

import argparse
from dataclasses import replace
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
from types import SimpleNamespace
from urllib.parse import urlsplit

import streamlit as st

from app import workbench as W
from app.data import UIDataError, analysis_inputs, load_ui_data
from app.decision_views import (EVENT_LABELS, MATCH_BOUNDARY, compact_card, coverage_rows,
    coverage_spec, judgment_basis, publication_timeline_spec, source_provenance,
    speaker_faceted_spec, time_window, topic_basis)
from app import review_ledger as R
from app import evidence_assistant as E
from app.assistant_queries import route_question
from app.branding import (LOGO_PATH, render_brand_header, render_assistant_identity,
                          render_empty_state, searching_trail)
from app.evidence_path import evidence_path
from cards.cards import generate_cards
from cards.trends import aggregate_trends
from cite import validate_quote
from s2d.models import ASPECTS, SPEAKERS
from s2d.provenance import ProvenanceError, inspect_run

REPO = Path(__file__).resolve().parents[2]
PAGES = ["Overview", "Trends", "Evidence library", "Review queue", "Method & quality"]
ASSISTANT_URL = os.environ.get("S2D_ASSISTANT_URL", "http://127.0.0.1:8092")


def parse_paths(argv=None):
    defaults = json.loads((REPO / "config/ui_data.json").read_text())
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--items", default=str(REPO / defaults["items"]))
    parser.add_argument("--predictions", default=None)
    args, _ = parser.parse_known_args(argv)
    predictions = Path(args.predictions) if args.predictions else None
    if args.predictions is None and Path(args.items).resolve() == (REPO / defaults["items"]).resolve():
        configured = REPO / defaults["predictions"]
        predictions = configured if configured.is_file() else None
    return Path(args.items), predictions


def verify_loaded_predictions(data, predictions, inputs):
    if predictions is None:
        return {"n_sources": len(data.records), "n_verified": 0, "failed_ids": []}
    return inspect_run(REPO, predictions, inputs)


def _snapshot_path(path):
    known = {REPO / "data/official/data/test_inputs.jsonl": "test_inputs.full.jsonl",
             REPO / "data/dev_subset.jsonl": "dev_subset.full.jsonl",
             REPO / "data/official/data/unlabeled.jsonl": "unlabeled.full.jsonl"}
    name = known.get(path.resolve())
    snapshot = REPO / "data/rehydrated" / name if name else None
    return snapshot if snapshot and snapshot.is_file() else None


def _escape(value):
    return re.sub(r"([\\`*_{}\[\]()#+.!|>~-])", r"\\\1", str(value))


def _short(value, n=115):
    value = " ".join(str(value).split())
    return value if len(value) <= n else value[:n - 1].rsplit(" ", 1)[0] + "…"


def _window(rows):
    dates = sorted(r.item.published for r in rows if r.item.published)
    return f"{dates[0]} – {dates[-1]}" if dates else "No dated materials"


def _link(url):
    if urlsplit(url).scheme in {"https", "http"}:
        st.link_button("Open original source ↗", url)


def _go(page, topic=None):
    st.session_state["workspace_tab"] = page
    if topic:
        st.session_state["reading_list"] = topic
        st.session_state["trend_aspect"] = W.TOPICS[topic]["aspect"]


def _browse_all():
    st.session_state.update(workspace_tab="Overview", reading_list="all", overview_mode="All signals")


def _open_source(item_id):
    st.session_state.update(workspace_tab="Evidence library", library_target=item_id,
                            evidence_status="All materials")


def _question_source(item_id):
    _open_source(item_id)
    st.session_state["challenge_target"] = item_id


def _receipt():
    paths = sorted((REPO / "outputs/scratch/offline").glob("*/evidence.json"),
                   key=lambda p: p.stat().st_mtime, reverse=True)
    for path in paths:
        try:
            receipt = json.loads(path.read_text())
            receipt["recorded_at"] = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).strftime("%d %b %Y %H:%M UTC")
            hashes = receipt.get("source_hashes", {})
            required = {"src/app/workspace_ui.py", "src/app/review_ledger.py",
                        "src/app/decision_views.py", "src/app/evidence_assistant.py",
                        "src/app/branding.py", "src/app/evidence_path.py", "src/app/assets/beagle.png",
                        "src/app/assistant_queries.py", "src/s2d/provenance.py",
                        "src/s2d/checks.py", "src/pipeline/offline_view.py", "config/ui_data.json"}
            receipt["current_build"] = required.issubset(hashes) and all(
                (REPO / name).is_file() and W.file_sha(REPO / name) == sha for name, sha in hashes.items())
            return receipt
        except (ValueError, OSError, TypeError):
            continue
    return {}


def _filters(data):
    task, period, runtime = st.columns([2.2, 1.25, 1.55], vertical_alignment="bottom")
    with task:
        topic = st.selectbox("Briefing task", ["all", *W.TOPICS], key="reading_list",
            format_func=lambda k: "Browse all launch signals" if k == "all" else W.TOPICS[k]["question"])
    with period:
        preset = st.selectbox("Publication window", ["Last 52 weeks", "Last 26 weeks", "Last 12 weeks", "Full snapshot", "Custom"], key="period_preset")
    with runtime:
        status = st.session_state.get("local_model_status", {})
        state = "Ready" if status.get("ready") else ("Unavailable" if status.get("reachable") is False else "Not checked")
        st.caption("Ask Beagle · " + str(state))
        if st.button("Check local model", key="check-local-model", width="stretch"):
            try:
                st.session_state["local_model_status"] = E.local_model_status(ASSISTANT_URL)
            except ValueError as exc:
                st.session_state["local_model_status"] = {"reachable":False,"ready":False,"error":str(exc)}
            st.rerun()
    start, end = time_window(data.records, "Full snapshot" if preset == "Custom" else preset)
    with st.sidebar:
        st.subheader("Evidence scope")
        st.button("Browse all signals", on_click=_browse_all, width="stretch")
        st.caption("Task reading lists find candidates; geography and clinical eligibility require review.")
        grain = st.selectbox("Time grain", ["week", "month"], key="time_grain",
            format_func=lambda k: "Weekly · Monday–Sunday" if k == "week" else "Monthly")
        products = st.multiselect("Products", list(W.PRODUCTS), default=list(W.PRODUCTS), key="products", format_func=W.PRODUCTS.get)
        sources = st.multiselect("Source types", list(W.SOURCE_LABELS), default=list(W.SOURCE_LABELS), format_func=W.SOURCE_LABELS.get)
        speakers = st.multiselect("Speakers", list(SPEAKERS), default=list(SPEAKERS), format_func=W.speaker_label)
        if preset == "Custom" and start and end:
            selected = st.date_input("Publication range", value=(start, end), min_value=start, max_value=end)
        else:
            selected = (start, end) if start else ()
        st.caption("Window: " + (" – ".join(d.isoformat() for d in selected) if selected else "Undated snapshot"))
        undated = st.checkbox("Include undated evidence", True)
        search = st.text_input("Search title or source text", placeholder="e.g. PALOMA-3, skin, survival")
        st.caption("Presets end at the snapshot cutoff, not today. A publication date is not a discovery or event date.")
    rows = []
    for row in data.records:
        if row.item.product not in products or row.item.source not in sources:
            continue
        if row.item.published:
            if len(selected) == 2 and not (selected[0].isoformat() <= row.item.published[:10] <= selected[1].isoformat()):
                continue
        elif not undated:
            continue
        if topic != "all" and not W.matched_topic(row, topic):
            continue
        if search and search.casefold() not in (row.item.title + " " + (row.item.text or "")).casefold():
            continue
        if set(speakers) != set(SPEAKERS):
            values = [getattr(row.prediction, a) for a in ASPECTS if row.prediction and getattr(row.prediction, a)]
            if not any(a.speaker in speakers for a in values):
                continue
        rows.append(row)
    scope = {"reading_list": topic, "products": products, "sources": sources, "speakers": speakers,
             "dates": [d.isoformat() for d in selected], "include_undated": undated,
             "search": search, "time_grain": grain, "window_preset": preset}
    return replace(data, records=tuple(rows)), speakers, topic, scope


def _scope_id(scope):
    return hashlib.sha256(json.dumps(scope, sort_keys=True).encode()).hexdigest()[:12]


def _open_review(review_key):
    st.session_state.update(workspace_tab="Review queue", review_target=review_key)


def _scoped_path_cards(rows, cards, scope):
    """Use one validated quote subset for both navigation and saved references."""
    speakers = scope.get("speakers", SPEAKERS)
    aspects = scope.get("aspects", ASPECTS)
    if cards is not None:
        return [SimpleNamespace(item_id=card.item_id, citations=[c for c in card.citations
            if c.aspect in aspects and c.speaker in speakers]) for card in cards]
    result = []
    for row in rows:
        citations = [SimpleNamespace(item_id=row.item_id, **j) for j in judgment_basis(row)["aspect_judgments"]
                     if j["match_status"] == "valid" and j["aspect"] in aspects and j["speaker"] in speakers]
        result.append(SimpleNamespace(item_id=row.item_id, citations=citations))
    return result


def _evidence_trail(rows, cards, review_path, scope, artifacts, *, key, page,
                    review_key, title, summary="", topic_key=None):
    """Four real, scope-bound stops between a candidate and its human record."""
    if st.session_state.get("workspace_tab", "Overview") != page:
        return
    rows = list(rows)
    try:
        notes = W.load_reviews(review_path)
    except (OSError, ValueError) as exc:
        st.error("Review records could not be read: " + str(exc))
        notes = {}
    try:
        trail = evidence_path(rows, cards=_scoped_path_cards(rows,cards,scope), reviews=notes, review_key=review_key)
    except ValueError as exc:
        st.info("Evidence trail unavailable: " + str(exc) + ". Resolve ambiguous input IDs before using this selection.")
        return
    with st.container(key="beagle-trail-" + key):
        st.caption("Evidence trail")
        st.html('<div class="beagle-trail-line" aria-hidden="true"><span></span><span></span><span></span><span></span></div>')
        for column, node in zip(st.columns(4), trail["nodes"]):
            if column.button(node["label"], key=key+"-trail-"+node["target"], width="stretch",
                             help={"finding":"Read the finding and its scope.",
                                   "citations":"Inspect exact source quotations; zero means no validated quotation.",
                                   "source":"Inspect local source materials. Independent event identity has not been established.",
                                   "review":"Inspect the human review record for this finding and scope."}[node["target"]]):
                st.session_state[key+"-trail-panel"] = node["target"]
    selected = st.session_state.get(key+"-trail-panel")
    if not selected:
        return
    by_id = {row.item_id:row for row in rows}
    with st.container(border=True):
        if selected == "finding":
            st.write("**"+_escape(title)+"**")
            st.write(summary or "Review the source, attribution and briefing applicability before reusing this model candidate.")
            st.caption(f"{trail['candidate_material_count']} candidate materials in this selection · " + MATCH_BOUNDARY)
        elif selected == "citations":
            if not trail["quotes"]:
                render_empty_state("No validated quotation yet", "Current local materials are insufficient to support this judgment. Inspect the source or add a review question.")
            for quote in trail["quotes"]:
                row = by_id[quote["item_id"]]
                st.write("**"+_escape(row.item.title)+"**")
                st.code(quote["quote"], language=None, wrap_lines=True)
                st.caption(f"Exact source match · {row.item_id} · interpretation and applicability need review")
                st.button("Open source material", key=key+"-quote-source-"+str(quote["start"])+"-"+str(quote["end"])+"-"+row.item_id,
                          on_click=_open_source, args=(row.item_id,))
        elif selected == "source":
            st.caption(trail["event_boundary"])
            ids = trail["cited_item_ids"] or trail["material_ids"]
            if not ids:
                render_empty_state("No local sources in this selection", "Broaden the evidence filters to follow another clue.")
            else:
                source_key = key+"-trail-source-material"
                if st.session_state.get(source_key) not in ids:
                    st.session_state[source_key] = ids[0]
                ident = st.selectbox("Source on this evidence trail", ids, key=source_key,
                    format_func=lambda item_id:item_id+" · "+_short(by_id[item_id].item.title,100))
                row = by_id[ident]
                st.caption(f"{W.SOURCE_LABELS[row.item.source]} · Published {row.item.published or 'Unknown'}")
                _link(row.item.url)
                if row.internal_record.body_status == "ok":
                    st.text(row.item.text)
                else:
                    st.info("A hash-verified local body is unavailable for this source.")
                with st.expander("Source provenance"):
                    st.json(_provenance(row))
        elif selected == "review":
            note = notes.get(review_key)
            if note and review_key in trail["review_keys"]:
                st.write("**"+note["status"]+" · v"+str(note["revision"])+"**")
                st.write(note.get("review_reason") or "A human review decision is still pending.")
                st.caption(R.IDENTITY_NOTICE)
                with st.expander("Follow the review history"):
                    for entry in reversed(note["history"]):
                        st.write(f"v{entry['revision']} · {entry['timestamp']} · {entry['actor']} ({entry['role']})")
                        st.write(entry["note"].get("review_reason") or entry["note"].get("question", ""))
            elif note:
                st.warning("A saved record exists, but its material membership or frozen classification does not match this selection. Inspect that record's own scope before using its decision.")
            else:
                render_empty_state("Waiting for human review", "Save this finding with its source references and open questions. Beagle keeps the original extraction intact.", state="review")
                if st.button("Start human review", key=key+"-trail-start-review"):
                    try:
                        note = _note_from_rows(title, rows, cards, scope, artifacts,
                            topic_key=topic_key, question="Check the source, attribution and applicability before reusing this finding.")
                        W.save_review(review_path, review_key, note, expected_revision=0)
                        st.rerun()
                    except (OSError, ValueError) as exc:
                        st.error(str(exc))
            if note:
                st.button("Open this review record", key=key+"-trail-open-review",
                          on_click=_open_review, args=(review_key,))


def _matches_saved_scope(row, scope):
    """Keep later attachments inside the filters actually saved with this brief."""
    if not isinstance(scope, dict) or not {"products", "sources", "speakers", "dates"}.issubset(scope):
        return False
    if row.item.product not in scope["products"] or row.item.source not in scope["sources"]:
        return False
    dates = scope["dates"]
    if row.item.published:
        if len(dates) == 2 and not dates[0] <= row.item.published[:10] <= dates[1]:
            return False
    elif not scope.get("include_undated", True):
        return False
    topic = scope.get("reading_list", "all")
    if topic != "all" and (topic not in W.TOPICS or not W.matched_topic(row, topic)):
        return False
    search = scope.get("search", "")
    if search and search.casefold() not in (row.item.title + " " + (row.item.text or "")).casefold():
        return False
    if set(scope["speakers"]) != set(SPEAKERS):
        return any(getattr(row.prediction, a) is not None and getattr(row.prediction, a).speaker in scope["speakers"]
                   for a in ASPECTS if row.prediction)
    return True


def _citation(row, citation, *, expanded=False, key="", speaker=None, aspect=None):
    st.code(citation.quote, language=None, wrap_lines=True)
    voice = speaker or getattr(citation, "speaker", None)
    if not voice and row.prediction:
        voice = next((getattr(row.prediction, a).speaker for a in ASPECTS if getattr(row.prediction, a)
                      and getattr(row.prediction, a).span == citation.quote), None)
    state, basis = W.speaker_basis(row, voice) if voice else ("Unknown / unverified", "No attributed aspect available")
    st.caption(f"Original text: exact match · Attribution: {state} · Briefing applicability: unconfirmed")
    st.caption(f"Source: {W.SOURCE_LABELS[row.item.source]} · Published {row.item.published or 'unknown'} · {row.item_id}")
    with st.expander("Read surrounding context", expanded=expanded):
        body = row.item.text or ""
        before, after = max(0, citation.start - 220), min(len(body), citation.end + 220)
        st.markdown(_escape(body[before:citation.start]) + "**" + _escape(body[citation.start:citation.end]) + "**" + _escape(body[citation.end:after]))
        st.caption("Attribution basis: " + basis)
        st.caption("Exact highlighting verifies the source slice, not the interpretation.")
        _link(row.item.url)
    with st.expander("Technical citation details"):
        st.write({"material": row.item_id, "sentence": citation.sentence_id, "start": citation.start, "end": citation.end})


def _source_evidence(row, card, *, expanded=False, key=""):
    info = compact_card(row, card)
    st.caption(f"Event: {info['event_type']} | Source: {info['source_type']} | Voice: {info['speaker_status']}")
    st.caption("Single material · Attribution requires interpretation review · Applicability unconfirmed")
    if card:
        for citation in card.citations:
            _citation(row, citation, expanded=expanded, key=key)
        with st.expander("Meaning and evidence limits"):
            st.write(card.why_it_matters)
            for limit in card.limitations:
                st.write(limit)
            st.caption(card.confidence)
    else:
        basis = judgment_basis(row)
        if basis["aspect_quote_count"]:
            st.info("Exact aspect quotations exist on this material, but no summary card was retained in this view. Check duplicate, signal and speaker filters separately.")
            for item in basis["aspect_judgments"]:
                if item["match_status"] == "valid":
                    _citation(row, SimpleNamespace(**item), expanded=expanded, key=key,
                              speaker=item["speaker"], aspect=item["aspect"])
        else:
            st.info("Model candidate · needs review. No valid aspect quotation; event-level support was not separately captured.")


def _provenance(row):
    effective = st.session_state.get("effective_snapshot")
    acquired_at, basis = None, None
    receipt_path = REPO / "data/rehydrated/PROVENANCE.json"
    if row.item.source == "pubmed" and effective and receipt_path.is_file():
        try:
            raw = json.loads(receipt_path.read_text())
            effective_path = Path(effective)
            if raw.get("files", {}).get(effective_path.name, {}).get("sha256") == W.file_sha(effective_path):
                acquired_at = raw.get("date")
                basis = "Hash-bound local PubMed rehydration receipt; timestamp timezone was not recorded"
        except (OSError, ValueError):
            pass
    return source_provenance(row, snapshot_path=effective, acquired_at=acquired_at, acquisition_basis=basis)


def _judgment_panel(row, card, *, key, scope):
    basis = judgment_basis(row, card)
    st.write("**Evidence and judgment**")
    checks = st.columns(3)
    checks[0].caption("TEXT MATCH")
    checks[0].write(basis["aspect_quote_status"])
    checks[1].caption("ATTRIBUTION")
    checks[1].write(compact_card(row, card)["speaker_status"])
    checks[2].caption("APPLICABILITY")
    checks[2].write("Unconfirmed")
    st.caption(MATCH_BOUNDARY)
    st.write("**" + basis["actionability_status"] + "**")
    st.caption("Event-level support: " + basis["event_support"] + ". Aspect quotations alone do not establish actionability.")
    for col, label in zip(st.columns(4), ["Region ?", "Population ?", "Treatment line ?", "Route ?"]):
        col.caption(label)
    with st.container(key="beagle-clue-"+key):
        if st.button("Worth checking · view basis", key=key+"-worth-checking", type="tertiary",
                     help="A clue for review. Source matching does not establish a correct clinical judgment."):
            st.session_state[key+"-basis-open"] = not st.session_state.get(key+"-basis-open",False)
    with st.expander("View judgment basis", expanded=st.session_state.get(key+"-basis-open",False)):
        pred = row.prediction
        if pred:
            st.write(f"Frozen event type: {EVENT_LABELS[pred.signal_type]} · actionable flag: {pred.actionable}")
            if pred.comment:
                st.write("Original saved comment: " + pred.comment)
        st.caption("Original event/actionability rationale: not separately saved. The explanation below is assembled now from frozen fields and current rules.")
        for item in basis["aspect_judgments"]:
            st.write(f"{item['aspect_label']} · score {item['polarity']:+d} · model speaker {item['speaker_label']}")
            st.write("Match: " + item["match_status"] + " · " + (item["match_reason"] or "Verbatim source slice"))
            st.write("Attribution: " + item["attribution_basis"])
            st.caption("Classification correctness requires reviewer judgment; a matched quote is not proof of the assigned score.")
        provenance = _provenance(row)
        st.write("Input form: " + provenance["body_type"])
        st.write("Publication: " + str(provenance["published_at"] or "Unknown"))
        st.write("Acquisition: " + str(provenance["acquired_at"] or "Unknown"))
        st.caption(provenance["acquisition_basis"])
        _link(row.item.url)
        with st.expander("Advanced · immutable extraction and snapshot provenance"):
            st.json(basis["original_classification"])
            st.json(provenance)
    _source_evidence(row, card, expanded=False, key=key)


def _note_from_rows(title, rows, cards, scope, artifacts, *, topic_key=None, question=""):
    rows = list(rows)
    trail = evidence_path(rows, cards=_scoped_path_cards(rows,cards,scope))
    cited = [r for r in rows if r.item_id in trail["cited_item_ids"]]
    selected = cited or list(rows)[:1]
    evidence = []
    for row in selected:
        quotes = [q for q in trail["quotes"] if row.item_id in q["item_ids"]]
        records = []
        for quote in quotes:
            check = validate_quote(row.internal_record,quote["quote"])
            records.append({"quote":quote["quote"],"start":check.start,"end":check.end,
                "sentence_id":check.sentence_id,"kind":"frozen_aspect_quote","text_sha256":row.item.text_sha256,
                "aspects":sorted({j["aspect"] for j in quote["judgments"] if j["item_id"] == row.item_id})})
        evidence.append({"item_id":row.item_id,"title":row.item.title,"url":row.item.url,
            "source":W.SOURCE_LABELS[row.item.source],"date":row.item.published or "Unknown",
            "quotes":[q["quote"] for q in quotes],"quote_records":records,
            "quote_origin":"Frozen aspect quotation from original prediction" if quotes else "No original aspect quotation retained"})
    return {"title": title, "topic_key": topic_key, "status": "Needs review", "question": question,
        "window": _window(rows), "scope": scope, "artifacts": artifacts,
        "limitations": W.TOPICS[topic_key]["limit"] if topic_key in W.TOPICS else MATCH_BOUNDARY,
        "frozen_original": {r.item_id: r.prediction.model_dump() if r.prediction else None for r in selected},
        "candidate_ids": [r.item_id for r in rows if r not in selected],
        "evidence": evidence}


def _save_topic(review_path, topic, summary, question, scope, artifacts):
    note = _note_from_rows(W.TOPICS[topic]["title"], summary["rows"], summary["cards"], scope,
                          artifacts, topic_key=topic, question=question)
    key = topic + "-" + _scope_id(scope)
    old = W.load_reviews(review_path).get(key)
    if old:
        st.info("This task and scope already have a review item. Open Review queue to revise it; the prior judgment was retained.")
        return
    W.save_review(review_path, key, note, expected_revision=0)
    render_empty_state("Brief prepared", "Citations and open questions have been retained for human review.", state="complete")


def _challenge(row, card, review_path, scope, artifacts, *, key):
    binding = (row.item_id, _scope_id(scope))
    if st.session_state.get(key+"-binding") != binding:
        for field in ("category","suggested","reason"):
            st.session_state.pop(key+"-"+field,None)
        st.session_state[key+"-binding"] = binding
    with st.expander("Challenge this judgment / add analyst opinion",
                     expanded=key == "library-challenge" and st.session_state.get("challenge_target") == row.item_id):
        st.caption("Proposals go to the local review queue. The frozen judgment remains intact.")
        category = st.selectbox("Reason category", R.PROPOSAL_CATEGORIES, key=key + "-category",
            format_func=lambda s: {"speaker":"Speaker attribution", "score":"Sentiment score", "population":"Population / setting", "citation":"Insufficient citation", "other":"Other analysis issue"}[s])
        suggested = st.text_area("Suggested change", key=key + "-suggested", max_chars=1500)
        reason = st.text_area("Reason and evidence", key=key + "-reason", max_chars=2000)
        actor = st.text_input("Local analyst label", key=key + "-actor", max_chars=100)
        if st.button("Save analysis objection", key=key + "-save"):
            try:
                if not actor.strip():
                    raise ValueError("Enter an analyst label for this local record.")
                note_key = "signal-" + row.item_id + "-" + _scope_id(scope)
                old = W.load_reviews(review_path).get(note_key)
                note = old or _note_from_rows(row.item.title, [row], [card] if card else None, scope, artifacts,
                                              question="Review this model classification before using it in a brief.")
                note = {**note, "status": "Needs review", "review_reason":"", "unresolved_acknowledged":False,
                    "proposals": [*note.get("proposals", []),
                    {"category": category, "suggested_change": suggested, "reason": reason,
                     "status": "Open", "evidence_refs": [row.item_id]}]}
                W.save_review(review_path, note_key, note, expected_revision=old["revision"] if old else 0,
                              actor=actor, role="analyst")
                st.success("Your observation is saved and waiting for review. The original judgment and revision history are retained.")
            except (OSError, ValueError) as exc:
                st.error(str(exc))


def _free_question_changed(key):
    st.session_state[key+"-intent"] = "open"


def _assistant(data, cards, points, scope, selected_ids, *, key, page):
    if st.session_state.get("workspace_tab", "Overview") != page:
        return
    with st.expander("Ask Beagle"):
        render_assistant_identity()
        st.caption(f"{len(data.records)} filtered materials · cutoff {_window(data.records).split(' – ')[-1]} · selected: {', '.join(selected_ids) or 'current view'}")
        st.caption("Source-bound evidence assistance. Source matching, correct interpretation and applicability are separate checks.")
        qkey = key + "-question"
        options = [("What supports this?", "why", "Why was this material assigned this event, score and speaker?"),
                   ("Any inconsistent evidence?", "contrary", "Which local evidence limits or contradicts the selected claim?"),
                   ("What needs human review?", "applicability", "What supports the geography, population, treatment line and administration route?")]
        with st.container(key="beagle-prompts-"+key):
            for col, (label, intent, question) in zip(st.columns(3), options):
                if col.button(label, key=key + "-" + intent, width="stretch"):
                    st.session_state[qkey] = question
                    st.session_state[key + "-intent"] = intent
        question = st.text_input("Ask Beagle", key=qkey, max_chars=2000,
                                 placeholder="Ask about the selected evidence…",on_change=_free_question_changed,args=(key,))
        if not question.strip():
            st.caption("Choose a shortcut or enter a question to inspect local evidence.")
            return
        route = route_question(question)
        if route["kind"] == "capability":
            st.caption("Product help · built-in guidance · no clinical search or model inference")
            st.write("**" + route["title"] + "**")
            st.write(route["message"])
            for number, step in enumerate(route["steps"], 1):
                st.write(f"{number}. {step}")
            st.write("**Current limits**")
            for limit in route["limits"]:
                st.write("- " + limit)
            with st.expander("Local documentation"):
                for path in route["documentation"]:
                    st.code(path, language=None)
            return
        intent = st.session_state.get(key + "-intent", "open")
        try:
            packet = E.build_packet(data.records, question, intent=intent, selected_item_ids=selected_ids,
                                    cards=cards, points=points, scope=scope, max_excerpts=4)
        except ValueError as exc:
            st.info("Evidence scope cannot be queried: " + str(exc))
            return
        with st.container(key="beagle-actions-"+key):
            evidence, model = st.columns(2)
            run_evidence = evidence.button("Inspect matching evidence", key=key + "-inspect", disabled=not question.strip(), width="stretch")
            run_model = model.button("Run local 3B evidence check", key=key + "-model", disabled=not packet.excerpts, width="stretch")
        if not packet.excerpts and packet.status == "insufficient":
            st.caption("No candidates passed question matching. The local model will not run. Name a product and a concrete claim, or use a selected-material review shortcut.")
        if run_evidence or run_model:
            with searching_trail("Searching local evidence…"):
                try:
                    backend = E.ScopedLlamaBackend(ASSISTANT_URL) if run_model else None
                    answer = E.answer_question(packet, backend=backend)
                    st.session_state[key + "-answer"] = answer.to_dict()
                except ValueError as exc:
                    st.error("Local assistant configuration: " + str(exc))
        answer = st.session_state.get(key + "-answer")
        if answer:
            if answer["packet"]["scope_hash"] != packet.scope_hash:
                st.info("The question, selection or evidence scope changed. Run the check again to refresh this answer.")
                return
            st.write("**Assessment**")
            st.write(answer["message"])
            count = len({(e["item_id"],e["start"],e["end"],e["quote"]) for e in answer["excerpts"]})
            materials = len({e["item_id"] for e in answer["excerpts"]})
            if count:
                st.caption(f"{count} candidate quotation{'s' if count != 1 else ''} from {materials} material{'s' if materials != 1 else ''} selected for review.")
            st.caption({"not_requested":"Evidence inspection · no model inference requested",
                        "completed":"Local 3B selection completed · relevance still needs review",
                        "unavailable_or_rejected":"Local model unavailable or output rejected · showing retrieved candidates"}.get(answer["model_status"], answer["model_status"]))
            st.write("**Citations**")
            if not answer["excerpts"]:
                render_empty_state("No matching evidence", "No candidate extracts met the question-matching rules in this local scope. Try a specific product, event or source ID.")
            for excerpt in answer["excerpts"]:
                st.write("**"+_escape(excerpt['item_id']+" · "+excerpt['title'])+"**")
                st.code(excerpt["quote"], language=None, wrap_lines=True)
                kind = {"scored_aspect_quote":"Original scored quotation", "source_context":"Later retrieved source context"}.get(excerpt["kind"], "Source excerpt")
                source = W.SOURCE_LABELS.get(excerpt["source_type"], excerpt["source_type"])
                st.caption(f"{kind} · {source} · {excerpt['published'] or 'Date unknown'}")
                st.caption("Attribution: " + excerpt["attribution_status"])
                st.caption("Selection basis: " + excerpt.get("retrieval_basis", "Not saved for this older answer."))
                if excerpt.get("matched_terms"):
                    st.caption("Matched terms: " + ", ".join(excerpt["matched_terms"]))
                if excerpt.get("matching_context"):
                    st.caption("Route terms found only in context: " + ", ".join(excerpt["context_match_terms"]))
                    with st.expander("Read the context used for route matching"):
                        st.text(excerpt["matching_context"])
            st.write("**Limits**")
            st.caption("An exact quotation does not establish correct classification, verified attribution or applicability to this brief.")
            with st.expander(f"Evidence boundaries · {len(answer['unknowns'])} unresolved checks"):
                for excerpt in answer["excerpts"]:
                    st.write(excerpt["item_id"] + " · Attribution basis: " + excerpt["attribution_basis"])
                for unknown in answer["unknowns"]:
                    st.write(unknown)
            st.write("**Next check**")
            if not answer["excerpts"]:
                st.write("Ask one concrete evidence question, for example: Which materials describe shorter administration time? Check the selected product and time window, or ask how to add more data for product help.")
            else:
                st.write({"why":"Check the original attribution and whether the quote supports the assigned aspect and score.",
                      "contrary":"Read limiting passages in context and inspect independent materials before calling them contradictory.",
                      "applicability":"Verify region, population, treatment line and route against local primary sources. Keep unknown checks open."}.get(intent,
                          "Read the surrounding source text, verify attribution and applicability, then record a human review decision."))
            targets = list(dict.fromkeys(e["item_id"] for e in answer["excerpts"]))
            if targets:
                target = targets[0] if len(targets) == 1 else st.selectbox("Material to question", targets, key=key+"-question-target")
                st.button("Challenge this judgment", key=key+"-challenge", on_click=_question_source, args=(target,))
            with st.expander("Assistant record · scope, saved fields and model metadata"):
                st.json({"scope": answer["packet"]["scope"], "scope_hash": packet.scope_hash,
                         "generated_at": answer["packet"]["generated_at"], "model": answer["model_meta"],
                         "explanation_origin":answer["explanation_origin"],
                         "original_predictions": answer["packet"]["candidate_predictions"]})


def _coverage(data, scope):
    event = st.vega_lite_chart(spec=coverage_spec(coverage_rows(data.records, speakers=scope["speakers"])), width="stretch",
        key="coverage-matrix-"+_scope_id(scope), on_select="rerun", selection_mode="coverage_pick",
        alt="Evidence coverage by product and aspect. Color represents material counts, not drug benefit.")
    picks = event.get("selection", {}).get("coverage_pick", [])
    cell = picks[0].get("cell_id") if picks else None
    signature = (cell, _scope_id(scope))
    if cell and st.session_state.get("last_coverage_pick") != signature:
        product, aspect = cell.split("|", 1)
        if product in W.PRODUCTS and aspect in ASPECTS:
            st.session_state["last_coverage_pick"] = signature
            st.session_state["pending_coverage"] = (product, aspect)
            st.rerun()
    st.caption("Click a cell to inspect its trend. Zero is an evidence gap, not neutral sentiment. Both-product materials remain separate.")


def _overview(data, report, review_path, scope, artifacts, trends):
    summaries = {k: W.topic_summary(data.records, report.cards, k, time_grain=scope["time_grain"]) for k in W.TOPICS}
    available = [k for k, summary in summaries.items() if summary["rows"]]
    unverified = sum(any(W.speaker_basis(r, c.speaker)[0] == "Unknown / unverified" for c in card.citations)
        for card in report.cards for r in data.records if r.item_id == card.item_id)
    st.write(f"**{len(available)} briefing priorities** · **{unverified} attributions to verify** · {len(data.records)} materials in scope")
    mode = st.radio("Workspace view", ["Briefing priorities", "All signals"], key="overview_mode", horizontal=True, label_visibility="collapsed")
    left, right = st.columns([1, 1.65], gap="large")
    with left:
        if mode == "Briefing priorities":
            for topic in available:
                info, summary = W.TOPICS[topic], summaries[topic]
                if st.button(info["title"], key="inspect-priority-" + topic, width="stretch"):
                    st.session_state["priority_selected"] = topic
                st.caption(f"{summary['validated_count']} cited / {summary['candidate_count']} candidates · Applicability unconfirmed")
        else:
            st.caption("Frozen model candidates in the current filters. These are not automatically eligible clinical findings.")
            by_card = {c.item_id: c for c in report.cards}
            candidates = [r for r in data.records if r.prediction and r.prediction.signal_type != "none"]
            choices = {r.item_id: r for r in candidates}
            if choices:
                selected = st.selectbox("Select a signal", list(choices), key="overview-signal",
                    format_func=lambda k: _short(choices[k].item.title, 90))
                st.dataframe([{"Material": r.item_id, "Event": EVENT_LABELS[r.prediction.signal_type],
                    "Source": W.SOURCE_LABELS[r.item.source], "Quote support": "Matched aspect" if judgment_basis(r)["aspect_quote_count"] else "Not captured"}
                    for r in candidates], hide_index=True, height=240, width="stretch")
            else:
                selected = None
                render_empty_state("No clues in this selection", "Broaden the time window or browse another aspect to inspect more local materials.")
    with right:
        if mode == "All signals":
            if selected:
                row, card = choices[selected], by_card.get(selected)
                st.write("**" + _escape(row.item.title) + "**")
                _judgment_panel(row, card, key="overview-source", scope=scope)
                _evidence_trail([row], [card] if card else None, review_path, scope, artifacts,
                    key="overview-source-"+row.item_id+"-"+_scope_id(scope), page="Overview",
                    review_key="signal-"+row.item_id+"-"+_scope_id(scope), title=row.item.title,
                    summary=compact_card(row,card)["summary"])
                if st.button("Add signal to brief", key="include-signal"):
                    try:
                        note_key = "signal-" + row.item_id + "-" + _scope_id(scope)
                        if note_key in W.load_reviews(review_path):
                            st.info("This signal is already in the local review queue.")
                        else:
                            W.save_review(review_path, note_key, _note_from_rows(row.item.title, [row], [card] if card else None, scope, artifacts,
                                question="Confirm evidence, attribution and briefing applicability before reuse."), expected_revision=0)
                            st.success("Saved for human review, with its source references and open checks.")
                    except (OSError, ValueError) as exc:
                        st.error(str(exc))
                _challenge(row, card, review_path, scope, artifacts, key="overview-challenge")
                _assistant(data, report.cards, trends.points, scope, [row.item_id], key="overview-assistant", page="Overview")
        elif available:
            if st.session_state.get("priority_selected") not in available:
                st.session_state["priority_selected"] = available[0]
            topic = st.selectbox("Selected briefing priority", available, key="priority_selected", format_func=lambda k: W.TOPICS[k]["question"])
            info, summary = W.TOPICS[topic], summaries[topic]
            st.write("**Selected priority · evidence and judgment**")
            st.write(info["why"])
            st.button("Trend & voices", key="explore-" + topic, on_click=_go, args=("Trends", topic), width="stretch")
            if summary["points"]:
                point = max(summary["points"], key=lambda p: p.period)
                delta = W.adjacent_change(summary["points"], point, scope["time_grain"])
                st.caption(f"Latest quote {point.period} · n={point.sample_count} · " + (f"change {delta[0]:+.2f}" if delta else "Change unavailable ⓘ"),
                    help="A change needs the same product, aspect and speaker in the immediately previous calendar period. Older observations are not substituted.")
            st.caption("Scope: US first-line advanced NSCLC, EGFR exon19del/L858R — a briefing question, not verified eligibility of every material.")
            st.caption("Region ? · Population ? · Treatment line ? · Route ?")
            by_id = {r.item_id: r for r in data.records}
            for card in summary["cards"][:2]:
                row = by_id[card.item_id]
                st.write("**" + _escape(card.headline) + "**")
                _source_evidence(row, card, key="priority-" + row.item_id)
                st.button("View judgment basis", key="basis-" + row.item_id, on_click=_open_source, args=(row.item_id,))
            if not summary["cards"]:
                st.info("Candidate sources exist, but no topical aspect quotation was retained. Inspect the source before drawing a conclusion.")
            _evidence_trail(summary["rows"], summary["cards"], review_path, scope, artifacts,
                key="priority-"+topic+"-"+_scope_id(scope), page="Overview",
                review_key=topic+"-"+_scope_id(scope), title=info["title"], summary=info["why"], topic_key=topic)
            with st.expander("Applicability limits and topic inclusion rules"):
                st.write(info["limit"])
                basis = topic_basis(data.records, topic, cards=report.cards)
                st.caption(basis["candidate_rule"])
                st.write(basis["topic_quote_gate"])
                st.caption(basis["deduplication_limit"])
                st.dataframe(basis["membership"], hide_index=True, width="stretch")
                with st.expander("Advanced · keyword rules and retained IDs"):
                    st.json(basis)
                primary = [r for r in summary["rows"] if r.item.source in {"fda_notice", "fda_label", "pubmed"}]
                for row in primary[:4]:
                    st.write(_escape(row.item.title))
                    st.button("Inspect primary-source context", key="primary-" + row.item_id, on_click=_open_source, args=(row.item_id,))
            question = st.text_area("Question for the medical lead", info["next"], key="question-" + topic, max_chars=1500)
            if st.button("Add topic to reviewable brief", key="queue-" + topic, type="primary"):
                try:
                    _save_topic(review_path, topic, summary, question, scope, artifacts)
                except (OSError, ValueError) as exc:
                    st.error(str(exc))
            st.button("Open review queue", on_click=_go, args=("Review queue",), key="overview-queue")
            _assistant(data, report.cards, trends.points, {**scope, "aspects":[info["aspect"]]}, [c.item_id for c in summary["cards"]], key="priority-assistant", page="Overview")
        else:
            render_empty_state("A fresh trail starts here", "No priority candidates match this scope. Browse all signals or broaden the publication window.")
    with st.expander("Product × five-aspect evidence coverage", expanded=False):
        _coverage(data, scope)
    with st.expander("Who uses this brief?"):
        st.write("Analyst: find a change and trace its evidence. Medical lead: approve locally or request changes with a reason. MSL: read a concise reviewed brief and follow its sources.")
        st.write("Maya is a fictional lung-cancer Medical Affairs analyst preparing a 15-minute update. She must distinguish injection time from total visit burden and verify the setting before proposing an MSL Q&A update.")


def _trends(data, report, speakers, scope, review_path, artifacts):
    st.write("**Where did source sentiment change, and who expressed it?**")
    aspect = st.selectbox("Aspect", list(ASPECTS), format_func=W.ASPECT_LABELS.get, key="trend_aspect")
    before = [p for p in report.points if p.aspect == aspect and p.speaker in speakers]
    preview = st.checkbox("Temporary analysis · exclude company announcements", key="exclude-company")
    active = report
    if preview:
        remaining = [r for r in data.records if r.item.source != "press_release"]
        records, predictions = analysis_inputs(replace(data, records=tuple(remaining)))
        active = aggregate_trends(records, W.speaker_view(predictions, speakers), time_grain=scope["time_grain"])
        after = [p for p in active.points if p.aspect == aspect and p.speaker in speakers]
        st.info(f"Temporary result · aspect contributions {sum(p.sample_count for p in before)} → {sum(p.sample_count for p in after)}. Only company announcements are excluded; frozen predictions and the saved brief are unchanged.")
        with st.expander("Compare original and temporary groups"):
            original = {(p.product,p.speaker,p.period):p for p in before}
            changed = {(p.product,p.speaker,p.period):p for p in after}
            st.dataframe([{"Period": k[2], "Product": W.PRODUCTS[k[0]], "Speaker": W.speaker_label(k[1]),
                "Original mean": original[k].mean_polarity if k in original else None,
                "Original n": original[k].sample_count if k in original else 0,
                "Temporary mean": changed[k].mean_polarity if k in changed else None,
                "Temporary n": changed[k].sample_count if k in changed else 0} for k in sorted(original.keys() | changed.keys())], hide_index=True)
    points = [p for p in active.points if p.aspect == aspect and p.speaker in speakers]
    if not points:
        render_empty_state("Not enough evidence to draw a trend", "No validated trend points match these filters. Missing evidence is not a zero sentiment score.")
        return
    grain = scope["time_grain"]
    view = st.radio("Trend view", ["By speaker", "Mean sentiment", "Positive / neutral / negative"], horizontal=True)
    if view == "By speaker":
        spec, width = speaker_faceted_spec(points, grain, panel_width=400), "content"
    else:
        spec = W.chart_spec(W.chart_rows(points), grain) if view == "Mean sentiment" else W.distribution_spec(points, grain)
        width = "stretch"
    event = st.vega_lite_chart(spec=spec, width=width, key="sentiment-chart", on_select="rerun", selection_mode="evidence_pick",
        alt="Source sentiment by speaker on a fixed minus two to plus two scale. Click a point for evidence.")
    st.caption("Fixed −2…+2 · hollow markers: n<3 · missing periods stay empty · publication dates, not opinion prevalence.")
    st.vega_lite_chart(spec=W.sample_count_spec(points, grain), width="stretch", key="sample-chart", alt="Validated material counts by publication period.")
    rows = W.chart_rows(points)
    by_point = {r["point_id"]: p for r,p in zip(rows, points)}
    picked = W.selected_point_id(event)
    signature = (tuple(by_point), picked, preview)
    if picked in by_point and st.session_state.get("last_chart_pick") != signature:
        st.session_state["evidence-point"] = picked
    st.session_state["last_chart_pick"] = signature
    if st.session_state.get("evidence-point") not in by_point:
        st.session_state["evidence-point"] = next(iter(by_point))
    selected = st.selectbox("Selected trend point (keyboard alternative)", list(by_point), key="evidence-point",
        format_func=lambda k: f"{by_point[k].period} · {W.PRODUCTS[by_point[k].product]} · {W.speaker_label(by_point[k].speaker)} · n={by_point[k].sample_count}")
    point = by_point[selected]
    with st.container(border=True):
        st.write(f"**{point.period} · {W.PRODUCTS[point.product]} · {W.speaker_label(point.speaker)}**")
        change = W.adjacent_change(points, point, grain)
        st.caption(f"Mean {point.mean_polarity:+.2f} · n={point.sample_count} · " +
            (f"change {change[0]:+.2f} vs previous {grain}" if change else "Change unavailable ⓘ"),
            help="Only the immediately preceding calendar period with the same product, aspect and speaker is used. No older point is substituted.")
        if point.sample_count < 3:
            st.caption("Limited sample · no broader opinion shift established")
        st.caption("Score distribution: " + " · ".join(f"{s:+d}: {n}" for s,n in point.score_counts.items()))
        by_id = {r.item_id:r for r in data.records}
        for citation in point.citations:
            row = by_id[citation.item_id]
            st.write("**" + _escape(row.item.title) + "**")
            _citation(row, citation, expanded=True, key="trend-" + row.item_id, speaker=point.speaker, aspect=point.aspect)
            st.button("View judgment basis", key="trend-basis-" + row.item_id, on_click=_open_source, args=(row.item_id,))
        assistant_scope = {**scope, "aspects":[aspect], "temporary_exclude_company_announcements": preview}
        assistant_data = replace(data, records=tuple(r for r in data.records if not preview or r.item.source != "press_release"))
        _assistant(assistant_data, [], points, assistant_scope, [c.item_id for c in point.citations], key="trend-assistant", page="Trends")
    with st.expander("Publication timeline · event candidates, not verified event dates"):
        timeline = st.vega_lite_chart(spec=publication_timeline_spec(data.records), width="stretch", key="publication-chart",
            on_select="rerun", selection_mode="publication_pick", alt="Source publication timeline. Event dates and causal relationships are not inferred.")
        st.caption("Shown alongside sentiment for context. Timing alone does not establish that an event caused a sentiment change.")
        selected_publications = timeline.get("selection", {}).get("publication_pick", [])
        if selected_publications:
            ident = selected_publications[0].get("publication_id")
            if ident in by_id:
                st.write(by_id[ident].item.title)
                st.button("Inspect selected publication", key="timeline-inspect", on_click=_open_source, args=(ident,))
    with st.expander("Aggregation and retained material IDs"):
        st.dataframe(rows, hide_index=True, width="stretch")
        st.caption("Arithmetic mean of validated aspect scores after source-key deduplication. Multiple reports of one event may remain. No neutral values are filled for missing aspects.")


def _evidence(data, report, trends, scope, review_path, artifacts):
    st.write("**Verify the material, the classification and the briefing fit separately**")
    if not data.records:
        render_empty_state("No local materials in this selection", "Broaden the evidence filters to follow another clue.")
        return
    cards = {c.item_id:c for c in report.cards}
    issues = {i.item_id for i in report.issues}
    quoted_ids = {r.item_id for r in data.records if judgment_basis(r)["aspect_quote_count"]}
    mode = st.selectbox("Evidence status", ["All materials", "Validated quotations", "Excluded duplicate from summaries", "Needs contextual review", "Attribution unverified", "No validated aspect quotation", "No signal", "Inference failed", "Missing body", "Citation check issue"], key="evidence_status")
    rows = [r for r in data.records if mode == "All materials"
        or mode == "Validated quotations" and r.item_id in quoted_ids
        or mode == "Excluded duplicate from summaries" and r.item_id in report.ignored_duplicate_item_ids
        or mode == "Needs contextual review" and r.item_id in cards and cards[r.item_id].review_required
        or mode == "Attribution unverified" and r.item_id in cards and any(W.speaker_basis(r,c.speaker)[0] == "Unknown / unverified" for c in cards[r.item_id].citations)
        or mode == "No validated aspect quotation" and r.item_id not in quoted_ids
        or mode == "No signal" and r.prediction is not None and r.prediction.signal_type == "none"
        or mode == "Inference failed" and r.prediction_status == "推理失败"
        or mode == "Missing body" and r.item.text is None
        or mode == "Citation check issue" and r.item_id in issues]
    if not rows:
        render_empty_state("No materials in this evidence status", "Choose another evidence status or broaden the current filters.")
        return
    st.caption(f"{len(rows)} materials in this view. Event type, source channel and attributed voice are separate fields.")
    target = st.session_state.pop("library_target", None)
    options = {f"{r.item_id}|{i}":r for i,r in enumerate(rows)}
    if target and any(r.item_id == target for r in rows):
        st.session_state["library-source"] = next(k for k,r in options.items() if r.item_id == target)
    if st.session_state.get("library-source") not in options:
        st.session_state["library-source"] = next(iter(options))
    selected = st.selectbox("Open a source material", list(options), key="library-source",
        format_func=lambda k:f"{options[k].item_id} · {options[k].item.title}")
    row = options[selected]
    left, right = st.columns([1,1.6], gap="large")
    with left:
        st.write("**" + _escape(row.item.title) + "**")
        st.caption(f"{W.SOURCE_LABELS[row.item.source]} · {row.item.published or 'Unknown date'} · {W.PRODUCTS[row.item.product]}")
        _link(row.item.url)
        _challenge(row, cards.get(row.item_id), review_path, scope, artifacts, key="library-challenge")
        with st.expander(f"Browse the {len(rows)} source materials in this view"):
            st.dataframe([{"ID":r.item_id,"Title":r.item.title,"Source":W.SOURCE_LABELS[r.item.source],
                "Aspect support":"Matched" if r.item_id in quoted_ids else "Not captured",
                "Summary membership":"Duplicate excluded" if r.item_id in report.ignored_duplicate_item_ids else "No candidate signal" if r.item_id in report.no_signal_ids else "Card retained" if r.item_id in cards else "No card retained"} for r in rows], hide_index=True, width="stretch")
    with right:
        _judgment_panel(row, cards.get(row.item_id), key="library", scope=scope)
        with st.expander("Complete local source text"):
            if row.item.text is None:
                st.warning("Body unavailable; quotation support cannot be established.")
            else:
                st.text(row.item.text)
        _evidence_trail([row], [cards[row.item_id]] if row.item_id in cards else None, review_path, scope, artifacts,
            key="library-source-"+row.item_id+"-"+_scope_id(scope), page="Evidence library",
            review_key="signal-"+row.item_id+"-"+_scope_id(scope), title=row.item.title,
            summary=compact_card(row,cards.get(row.item_id))["summary"])
        _assistant(data, report.cards, trends.points, scope, [row.item_id], key="library-assistant", page="Evidence library")


def _queue(review_path, data, cards):
    st.write("**Review decisions, resolve objections, then preview the brief**")
    st.caption(R.IDENTITY_NOTICE)
    try:
        notes = W.load_reviews(review_path)
    except (OSError, ValueError) as exc:
        st.error(str(exc)); return
    if not notes:
        render_empty_state("Ready for your first review", "Add a priority or signal from Overview. Beagle will retain the source references and unresolved questions.", state="review")
        return
    duplicates = R.duplicate_candidates(notes)
    if duplicates:
        st.warning(f"{len(duplicates)} possible duplicate pair(s). Compare the evidence and scope before including both; nothing is merged automatically.")
        with st.expander("Possible duplicates"):
            st.json(duplicates)
    ordered = sorted(notes, key=lambda k:notes[k].get("updated_at", ""), reverse=True)
    st.dataframe([{"Title":_short(notes[k]["title"],75),"Window":notes[k].get("window","Unknown"),"Status":notes[k]["status"],
        "Revision":notes[k]["revision"],"Cited materials":len({e.get("item_id") for e in notes[k].get("evidence",[]) if e.get("quotes")}),
        "Open checks":len(R.review_gaps(notes[k]))} for k in ordered], hide_index=True, height=190, width="stretch")
    chosen = st.multiselect("Include in the briefing export", ordered, default=ordered[:1],
        format_func=lambda k: _short(notes[k]["title"],65)+" · "+notes[k]["status"]+" · v"+str(notes[k]["revision"])+" · "+notes[k].get("window","Unknown window"))
    approved_only = st.checkbox("Export only locally approved items", value=False)
    export_notes = {k:notes[k] for k in chosen}
    markdown = R.briefing_markdown(export_notes, approved_only=approved_only)
    printed = R.briefing_html(export_notes, approved_only=approved_only)
    md, html = st.columns(2)
    md.download_button("Export selected briefing (.md)", markdown, file_name="beagle-briefing.md", mime="text/markdown", disabled=not chosen, on_click="ignore", width="stretch")
    html.download_button("Download print-ready brief (.html)", printed, file_name="beagle-briefing.html", mime="text/html", disabled=not chosen, on_click="ignore", width="stretch")
    with st.expander("Briefing preview · draft and review status retained"):
        st.markdown(R.briefing_markdown(export_notes, approved_only=approved_only, include_audit=False))
        st.caption("For printing or saving as PDF, open the downloaded HTML in a browser and use Print. It contains local styles only.")
    target = st.session_state.pop("review_target", None)
    if target in notes:
        st.session_state["review-item"] = target
    if st.session_state.get("review-item") not in ordered:
        st.session_state["review-item"] = ordered[0]
    selected = st.selectbox("Review item", ordered, key="review-item", format_func=lambda k: _short(notes[k]["title"],65)+" · "+notes[k]["status"]+" · v"+str(notes[k]["revision"])+" · "+notes[k].get("window","Unknown window"))
    note = notes[selected]
    version = selected + "-v" + str(note["revision"])
    st.write("**" + _escape(note["title"]) + "**")
    st.caption(f"Version {note['revision']} · {note.get('updated_at','Legacy date unknown')} · {note['status']}")
    role, actor = st.columns(2)
    local_role = role.selectbox("Local role", R.ROLES, format_func=str.title, key=version+"-role")
    local_actor = actor.text_input("Reviewer / analyst label", key=version+"-actor", max_chars=100)
    question = st.text_area("Review question / analyst note", note["question"], key=version+"-question", max_chars=3000)
    status = st.selectbox("Review status", R.STATUSES, index=R.STATUSES.index(note["status"]), key=version+"-status")
    with st.expander("Attach an exact source excerpt to this review"):
        st.caption("Attachments must match both the current filters and this review's saved scope. Legacy reviews without recorded filters need a new scoped review item.")
        attachable = {r.item_id:r for r in data.records if _matches_saved_scope(r, note.get("scope"))
                      and r.internal_record.body_status == "ok" and r.internal_record.sentences}
        if attachable:
            if st.session_state.get(version+"-attach-source") not in attachable:
                st.session_state[version+"-attach-source"] = next(iter(attachable))
            source_id = st.selectbox("Source material to attach", list(attachable), key=version+"-attach-source",
                format_func=lambda k:k+" · "+_short(attachable[k].item.title,100))
            row = attachable[source_id]
            sentences = {s.sid:s for s in row.internal_record.sentences}
            sentence_id = st.selectbox("Exact source sentence", list(sentences), key=version+"-attach-sentence-"+source_id,
                format_func=lambda k:_short(sentences[k].text,160))
            sentence = sentences[sentence_id]
            st.code(sentence.text,language=None,wrap_lines=True)
            st.caption("Later analyst-selected source context; attaching it does not change any original event, score or speaker label.")
            if st.button("Attach excerpt and reopen review", key=version+"-attach"):
                try:
                    if not local_actor.strip():
                        raise ValueError("Enter a local analyst or reviewer label before attaching evidence.")
                    check = validate_quote(row.internal_record,sentence.text)
                    if not check.ok:
                        raise ValueError("The selected sentence no longer matches the verified source snapshot.")
                    evidence = [dict(e) for e in note.get("evidence",[])]
                    existing = next((e for e in evidence if e.get("item_id") == source_id),None)
                    if existing and sentence.text in existing.get("quotes",[]):
                        raise ValueError("This exact excerpt is already attached.")
                    if existing:
                        existing["quotes"] = [*existing.get("quotes",[]),sentence.text]
                        existing["quote_origin"] = "Mixed saved quotations and later analyst-selected source context; consult revision history"
                    else:
                        existing = {"item_id":source_id,"title":row.item.title,"url":row.item.url,
                            "source":W.SOURCE_LABELS[row.item.source],"date":row.item.published or "Unknown",
                            "quotes":[sentence.text],"quote_origin":"Analyst-selected source context after original run"}
                        evidence.append(existing)
                    existing["quote_records"] = [*existing.get("quote_records",[]),{"quote":sentence.text,
                        "start":check.start,"end":check.end,"sentence_id":check.sentence_id,
                        "kind":"analyst_selected_source_context","text_sha256":row.item.text_sha256}]
                    W.save_review(review_path,selected,{**note,"status":"Needs review","evidence":evidence,
                        "review_reason":"", "unresolved_acknowledged":False,
                        "applicability":{field:{"status":"Unknown","evidence_refs":[]} for field in R.APPLICABILITY_FIELDS}},
                        expected_revision=note["revision"],actor=local_actor,role=local_role)
                    st.rerun()
                except (OSError,ValueError) as exc:
                    st.error(str(exc))
        else:
            st.info("No hash-verified local source sentences match both this review's saved scope and the current filters.")
    applicability = {}
    with st.expander("Four applicability checks · Unknown is allowed"):
        for field, label in [("region","Region"),("population","Population"),("line","Treatment line"),("route","Administration route")]:
            check = note["applicability"][field]
            state = st.selectbox(label, R.APPLICABILITY_STATUSES, index=R.APPLICABILITY_STATUSES.index(check["status"]), key=version+"-"+field)
            refs = st.text_input(label+" · evidence IDs", ", ".join(check["evidence_refs"]), key=version+"-"+field+"-refs")
            why = st.text_input(label+" · assessment reason", check.get("reason",""), key=version+"-"+field+"-why")
            applicability[field] = {"status":state,"evidence_refs":[s.strip() for s in refs.split(",") if s.strip()],"reason":why}
    proposals = []
    for proposal in note["proposals"]:
        with st.expander(f"Objection · {proposal['category']} · {proposal['status']}"):
            st.write("Suggested change: "+proposal["suggested_change"])
            st.write("Reason: "+proposal["reason"])
            state = st.selectbox("Objection disposition", ["Open","Accepted","Rejected"], index=["Open","Accepted","Rejected"].index(proposal["status"]) if proposal["status"] in {"Open","Accepted","Rejected"} else 0, key=version+proposal["id"])
            resolution = st.text_area("Reviewer resolution reason", proposal.get("resolution_reason",""), key=version+proposal["id"]+"-resolution")
            proposals.append({**proposal,"status":state,"resolution_reason":resolution})
    reason = st.text_area("Review decision / change reason", note.get("review_reason",""), key=version+"-decision", max_chars=2000)
    acknowledge = st.checkbox("I acknowledge the remaining evidence and applicability gaps", value=note.get("unresolved_acknowledged",False), key=version+"-ack")
    st.caption("Acknowledgment records responsibility for a gap; it does not validate the evidence or authorize clinical use.")
    if st.button("Save review update", key="save-"+selected, type="primary"):
        try:
            W.save_review(review_path, selected, {**note,"question":question,"status":status,"review_reason":reason,
                "applicability":applicability,"proposals":proposals,"unresolved_acknowledged":acknowledge},
                expected_revision=note["revision"], actor=local_actor, role=local_role)
            st.rerun()
        except (OSError, ValueError) as exc:
            st.error(str(exc))
    with st.expander("Saved source references and quotations"):
        for evidence in note.get("evidence",[]):
            st.write(evidence["item_id"]+" · "+evidence["title"])
            for quote in evidence.get("quotes",[]):
                st.code(quote,language=None,wrap_lines=True)
            if not evidence.get("quotes"):
                st.caption("Candidate only; no validated aspect quotation retained.")
        st.caption(note.get("limitations",""))
    with st.expander("Original judgment and version history"):
        st.caption("Proposed changes and accepted objections never overwrite these frozen original fields.")
        st.json(note["frozen_original"])
        for entry in reversed(note["history"]):
            st.write(f"v{entry['revision']} · {entry['timestamp']} · {entry['actor']} ({entry['role']}) · {entry['action']}")
            with st.expander("Snapshot · v"+str(entry["revision"])):
                st.json(entry["note"])


def _methods(data, cards, trends, manifest, original, effective, predictions, provenance):
    st.write("**Understand what was checked — and what still needs judgment**")
    with st.expander("About Beagle"):
        st.write("**Beagle · Launch locally. Follow the evidence.**")
        st.write("Built for the Signal-to-Dose competition track. Beagle helps analysts find clues, inspect local source evidence and retain human review decisions.")
    for col, label, value in zip(st.columns(4), ["Materials analyzed","Source bodies missing","Citation check issues","Materials with cited aspects"],
        [data.generated_count,data.missing_text_count,len(cards.issues),len(cards.cards)]):
        col.metric(label,value)
    st.caption("These counts cover the complete loaded snapshot, before the task filters.")
    st.write("**Source match ≠ correct classification ≠ valid clinical conclusion ≠ applicability to this brief.**")
    st.write("A matched quotation is an exact, single-sentence slice of hash-verified local text. Failed quotations do not contribute to cards or trends. Confidence describes evidence sufficiency, not a calibrated probability of correctness.")
    st.write("The original run saved event type, an actionable candidate flag, five optional aspect scores, speaker labels, spans and a short comment. It did not save an event/actionability support span or a verifiable reasoning narrative. Current rule summaries and assistant selections are labeled as later explanations.")
    st.write("Weekly groups run Monday–Sunday by source publication date. Means exclude missing aspects. No prior week is substituted when the adjacent week is empty. Both-product records stay separate. The source-key deduplication does not establish independent trials or independent events.")
    st.write("Briefing tasks are candidate reading lists. Region, population, treatment line and route begin Unknown. Human assessments require attached evidence, a reason and a versioned local record. Local roles are unauthenticated.")
    if data.snapshot_status == "accepted":
        st.caption(f"{data.snapshot_restored_count} existing abstracts restored after snapshot identity, metadata and SHA-256 checks. The source text and official prediction artifact remain intact.")
    with st.expander("Coverage and exceptions"):
        st.write(f"No validated aspect quotation: {len(cards.insufficient_evidence_ids)} materials")
        st.write(f"No-signal materials: {len(cards.no_signal_ids)} · contextual review: {sum(c.review_required for c in cards.cards)}")
        st.caption("Missing extraction is not proof that the source lacks useful evidence. Inspect affected materials in Evidence library.")
        st.write(f"Source-key duplicates excluded: {len(trends.ignored_duplicate_item_ids)}; undated materials excluded from timeline: {trends.unknown_date_material_count}.")
        if cards.issues:
            st.dataframe([{"Material":i.item_id,"Aspect":i.aspect,"Issue":i.reason} for i in cards.issues],hide_index=True)
    st.write("**Frozen batch provenance**")
    st.caption(f"Verified real model results: {provenance['n_verified']} / {provenance['n_sources']} materials. No placeholder predictions are displayed.")
    if provenance["failed_ids"]:
        st.warning("Inference failed; no result assigned: " + ", ".join(provenance["failed_ids"]))
    if manifest:
        model = manifest.get("model_runtime",{})
        st.write(f"{model.get('id','Unknown model')} · {model.get('quant','Unknown quantization')} · local llama.cpp")
        st.caption(f"Batch {manifest.get('run_id','Unknown')} · code {manifest.get('code_config',{}).get('commit','Unknown')}")
        st.caption("Prediction hash: "+("verified" if manifest["prediction_hash_verified"] else "mismatch")+
                   " · Input hash: "+("verified" if manifest["input_hash_verified"] else "not matched"))
        st.caption(f"Recorded inference failures: {manifest.get('data_scoring',{}).get('n_failures','Unknown')}. Missing scores are retained as missing; placeholder labels are excluded.")
    else:
        st.info("No matching batch manifest found. Model identity and time are not inferred from a filename.")
    receipt = _receipt()
    if receipt:
        st.write(f"**Latest recorded validation · {receipt.get('recorded_at')}**")
        st.caption(f"Mode: {receipt.get('mode','Unknown')} · code {receipt.get('commit','Unknown')[:8]} · current UI source bundle: {'matched' if receipt.get('current_build') else 'not matched'}")
        st.caption(f"Development items: {receipt.get('dev',{}).get('n_items','Unknown')} · {receipt.get('dev',{}).get('seconds','Unknown')} seconds · failed {receipt.get('dev',{}).get('n_failed','Unknown')}")
    if receipt.get("mode") == "offline" and receipt.get("passed") and receipt.get("current_build"):
        st.info("Operator-attested network-off validation is recorded for these source files. Inspect the network evidence and recording before reuse.")
    else:
        st.warning("System-level offline verification is not yet recorded for this build. A working local endpoint or an online rehearsal does not prove network isolation.")
    with st.expander("Run the operator-controlled offline check"):
        st.write("The operator manually disconnects external network paths while retaining localhost, then runs the command in the repository terminal. The script checks real weights, new inference, exact citations and the live local UI. Do not run another inference client at the same time.")
        st.code('PYTHONDONTWRITEBYTECODE=1 scripts/check/run_offline.sh all --isolation-note "Describe the network isolation actually performed"',language="bash")
        st.caption("See docs/OFFLINE_DEMO.md. The tool never changes network or firewall settings.")
    st.write("**Bounded local evidence assistant**")
    st.write("The evidence navigator retrieves exact local excerpts. The optional local 3B model can select only supplied excerpt IDs and unchanged quotations. It cannot add medical claims or supply missing event-level rationale. Invalid model output is rejected; source context is distinct from an original scored quotation.")
    st.caption("A question is limited to the current task, filters and selection; changing them invalidates the previous answer. Patient-specific treatment recommendations are outside this assistant's task.")
    with st.expander("Advanced · artifacts, runtime and aggregation record"):
        st.write({"configured_input":str(original),"effective_snapshot":str(effective),"predictions":str(predictions) if predictions else None})
        st.json(trends.methodology)
        st.json(manifest)
        st.json(receipt)
        st.json(st.session_state.get("local_model_status",{}))
    with st.expander("Clinical background for the administration briefing"):
        st.write("Editorial background, separate from the scored corpus: the US subcutaneous approval and PALOMA-3's previously treated population must be checked separately from first-line survival evidence. Injection duration is not total visit duration.")
        st.link_button("FDA approval background","https://www.fda.gov/drugs/cancer-approvals/fda-approves-amivantamab-and-hyaluronidase-lpuj-subcutaneous-injection")
        st.link_button("PALOMA-3 original publication","https://pmc.ncbi.nlm.nih.gov/articles/PMC11469630/")


def render(items_path, predictions_path):
    st.set_page_config(page_title="Beagle · Launch intelligence",page_icon=str(LOGO_PATH),layout="wide")
    render_brand_header()
    snapshot = _snapshot_path(items_path)
    effective = snapshot or items_path
    try:
        data = load_ui_data(items_path,predictions_path,snapshot_path=snapshot)
        if data.snapshot_status == "rejected":
            effective = items_path
        provenance = verify_loaded_predictions(data, predictions_path, effective)
    except (UIDataError, ProvenanceError) as exc:
        st.error("Verified source/model data could not be loaded: " + str(exc)); st.stop()
    failed_ids = set(provenance["failed_ids"])
    if failed_ids:
        data = replace(data, records=tuple(replace(row, prediction_status="推理失败")
                       if row.item_id in failed_ids else row for row in data.records))
        st.warning("No model result for " + ", ".join(sorted(failed_ids)) + ". Inference failed; placeholder labels are excluded.")
    st.caption(f"Verified llama.cpp results · {provenance['n_verified']} / {provenance['n_sources']} materials · no placeholder predictions")
    st.session_state["effective_snapshot"] = str(effective)
    for issue in data.issues:
        st.warning(f"Data loading or join issue · {issue.kind}: {issue.message}")
    if data.extra_prediction_ids:
        st.warning("Predictions without source material: "+", ".join(data.extra_prediction_ids))
    if "pending_coverage" in st.session_state:
        product,aspect = st.session_state.pop("pending_coverage")
        st.session_state.update(products=[product],trend_aspect=aspect,workspace_tab="Trends")
    receipt = _receipt()
    offline = "Offline record matched" if receipt.get("mode") == "offline" and receipt.get("passed") and receipt.get("current_build") else "Offline unverified"
    st.caption(f"Historical snapshot · data through {_window(data.records).split(' – ')[-1]} · {offline}" +
        (f" · last record {receipt['recorded_at']}" if receipt else " · no validation receipt"))
    filtered,speakers,topic,scope = _filters(data)
    st.caption(f"Current scope: {len(filtered.records)} materials · {_window(filtered.records)} · " +
               ("All candidate signals; clinical setting unconfirmed" if topic == "all" else W.TOPICS[topic]["question"]))
    records,predictions = analysis_inputs(filtered)
    predictions = W.speaker_view(predictions,speakers)
    cards = generate_cards(records,predictions)
    trends = aggregate_trends(records,predictions,time_grain=scope["time_grain"])
    artifacts = {"input_sha256":W.file_sha(effective),"predictions_sha256":W.file_sha(predictions_path) if predictions_path and predictions_path.is_file() else None}
    fingerprint = artifacts["input_sha256"][:12]+"-"+(artifacts["predictions_sha256"][:12] if artifacts["predictions_sha256"] else "no-results")
    review_path = REPO / "outputs/review" / (fingerprint+".json")
    manifest = W.read_manifest(REPO,predictions_path,effective)
    overview,trending,library,queue,methods = st.tabs(PAGES,key="workspace_tab",on_change="rerun")
    with overview:
        _overview(filtered,cards,review_path,scope,artifacts,trends)
    with trending:
        _trends(filtered,trends,speakers,scope,review_path,artifacts)
    with library:
        _evidence(filtered,cards,trends,scope,review_path,artifacts)
    with queue:
        _queue(review_path,filtered,cards)
    with methods:
        all_records,all_predictions = analysis_inputs(data)
        _methods(data,generate_cards(all_records,all_predictions),aggregate_trends(all_records,all_predictions,time_grain=scope["time_grain"]),manifest,items_path,effective,predictions_path,provenance)

