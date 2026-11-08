"""Local, unauthenticated human review; never changes a scored prediction.

This ledger records evidence, proposals and revision history. ``Approved`` means
that a person using the local reviewer role recorded a decision; it is neither
an authenticated medical signoff nor permission to send or publish a brief.
"""
from __future__ import annotations

import copy
from datetime import datetime, timezone
import fcntl
import hashlib
from html import escape
import json
import os
from pathlib import Path
import re
import tempfile
from typing import Any
from urllib.parse import urlsplit


STATUSES = ("Needs review", "In review", "Changes requested", "Approved", "Reviewed")
ROLES = ("analyst", "reviewer")
PROPOSAL_CATEGORIES = ("speaker", "score", "population", "citation", "other")
APPLICABILITY_FIELDS = ("region", "population", "line", "route")
APPLICABILITY_STATUSES = ("Unknown", "Supported", "Not applicable")
IDENTITY_NOTICE = ("Local roles are unauthenticated; approval is a recorded review decision, not authenticated medical signoff. "
                   "Acknowledging a gap does not validate evidence or clinical applicability.")
SCHEMA_VERSION = 1


class RevisionConflict(ValueError):
    """The note changed after it was loaded. Reload before saving."""


def _json_copy(value: Any) -> Any:
    try:
        return json.loads(json.dumps(value, ensure_ascii=False, allow_nan=False))
    except (TypeError, ValueError) as exc:
        raise ValueError("Review values must be finite JSON data") from exc


def _required_text(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be nonempty text")
    return value.strip()


def _references(value: Any, label: str) -> list[str]:
    if not isinstance(value, (list, tuple)) or any(not isinstance(ref, str) or not ref.strip() for ref in value):
        raise ValueError(f"{label} must be a list of nonempty evidence references")
    return list(dict.fromkeys(ref.strip() for ref in value))


def _normalise_applicability(value: Any, *, require_support: bool = True) -> dict:
    if not isinstance(value, dict):
        raise ValueError("Applicability must be an object")
    if set(value) - set(APPLICABILITY_FIELDS):
        raise ValueError("Unknown applicability field")
    result = {}
    for field in APPLICABILITY_FIELDS:
        check = value.get(field, {"status": "Unknown", "evidence_refs": []})
        if not isinstance(check, dict) or check.get("status") not in APPLICABILITY_STATUSES:
            raise ValueError(f"Invalid applicability status: {field}")
        refs = _references(check.get("evidence_refs", []), f"{field} evidence")
        if require_support and check["status"] != "Unknown" and not refs:
            raise ValueError(f"{field} requires evidence references")
        if "reason" in check and not isinstance(check["reason"], str):
            raise ValueError(f"{field} reason must be text")
        if require_support and check["status"] != "Unknown":
            _required_text(check.get("reason"), f"{field} analyst reason")
        result[field] = {**check, "evidence_refs": refs}
    return result


def _normalise_proposals(value: Any) -> list[dict]:
    if not isinstance(value, list):
        raise ValueError("Proposals must be a list")
    result = []
    for index, proposal in enumerate(value):
        if not isinstance(proposal, dict) or proposal.get("category") not in PROPOSAL_CATEGORIES:
            raise ValueError("Invalid proposal category")
        change = _required_text(proposal.get("suggested_change"), "Suggested change")
        reason = _required_text(proposal.get("reason"), "Proposal reason")
        state = proposal.get("status", "Open")
        if state not in {"Open", "Accepted", "Rejected", "Resolved", "Withdrawn"}:
            raise ValueError("Invalid proposal status")
        if state in {"Accepted", "Rejected"}:
            _required_text(proposal.get("resolution_reason"), "Proposal resolution reason")
        if "id" in proposal:
            _required_text(proposal["id"], "Proposal ID")
        # Stable IDs make proposals editable after loading legacy notes.
        ident = proposal.get("id") or "legacy-" + hashlib.sha256(
            json.dumps([index, proposal], sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
        result.append({**proposal, "id": ident, "suggested_change": change, "reason": reason,
                       "status": state, "evidence_refs": _references(proposal.get("evidence_refs", []), "Proposal evidence")})
    return result


def _validate_note(note: dict) -> None:
    if not isinstance(note, dict) or not all(isinstance(note.get(field), str) for field in ("title", "question", "status")):
        raise ValueError("Review note needs title, question and status text")
    if note["status"] not in STATUSES:
        raise ValueError("Invalid review status")
    if not isinstance(note.get("evidence", []), list) or any(not isinstance(e, dict) for e in note.get("evidence", [])):
        raise ValueError("Evidence must be a list of source objects")
    if not isinstance(note.get("frozen_original", {}), dict):
        raise ValueError("Frozen original judgment must be an object")
    if "review_reason" in note and not isinstance(note["review_reason"], str):
        raise ValueError("Review reason must be text")
    if "unresolved_acknowledged" in note and not isinstance(note["unresolved_acknowledged"], bool):
        raise ValueError("Unresolved issue acknowledgement must be true or false")


def _snapshot(note: dict, *, actor: str, role: str, timestamp: str, action: str) -> dict:
    return {"revision": note["revision"], "actor": actor, "role": role,
            "timestamp": timestamp, "action": action,
            "note": _json_copy({k: v for k, v in note.items() if k != "history"})}


def migrate_note(note: dict) -> dict:
    """Read legacy notes without inventing earlier reviewers or applicability.

    A legacy ``Reviewed`` status remains ``Reviewed``. Its imported snapshot has
    revision zero and explicitly unknown authorship. Loading never writes a file.
    """
    migrated = _json_copy(note)
    _validate_note(migrated)
    migrated["applicability"] = _normalise_applicability(migrated.get("applicability", {}), require_support=False)
    migrated["proposals"] = _normalise_proposals(migrated.get("proposals", []))
    migrated.setdefault("frozen_original", {})
    migrated.setdefault("review_reason", "")
    migrated.setdefault("unresolved_acknowledged", False)
    migrated["identity_notice"] = IDENTITY_NOTICE
    if "ledger_schema_version" not in migrated:
        if migrated["status"] == "Approved":
            raise ValueError("A legacy note cannot establish a local approval")
        migrated["ledger_schema_version"] = SCHEMA_VERSION
        migrated["revision"] = 0
        stamp = migrated.get("updated_at") if isinstance(migrated.get("updated_at"), str) else "Unknown (legacy note)"
        migrated["history"] = [_snapshot(migrated, actor="Unknown (legacy import)", role="unknown",
                                         timestamp=stamp, action="legacy_import")]
    elif migrated["ledger_schema_version"] != SCHEMA_VERSION:
        raise ValueError("Unsupported review ledger schema")
    revision, history = migrated.get("revision"), migrated.get("history")
    if type(revision) is not int or revision < 0 or not isinstance(history, list) or not history:
        raise ValueError("Invalid review revision history")
    revisions = []
    for entry in history:
        if not isinstance(entry, dict) or type(entry.get("revision")) is not int or not isinstance(entry.get("note"), dict):
            raise ValueError("Malformed review history entry")
        if not all(isinstance(entry.get(field), str) for field in ("actor", "role", "timestamp", "action")):
            raise ValueError("Malformed review history metadata")
        revisions.append(entry["revision"])
    if revisions != list(range(revisions[0], revision + 1)) or revisions[0] not in {0, 1}:
        raise ValueError("Review history revisions are not sequential")
    return migrated


def load_reviews(path: Path) -> dict[str, dict]:
    """Load independent notes; atomic replacement prevents partial JSON reads."""
    if not path.exists():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or any(not isinstance(key, str) or not isinstance(note, dict) for key, note in raw.items()):
        raise ValueError("Review notes must be an object keyed by note ID")
    return {key: migrate_note(note) for key, note in raw.items()}


def review_gaps(note: dict) -> list[str]:
    """Describe unresolved scope/proposal checks; never infer clinical eligibility."""
    result = []
    material_ids = {e.get("item_id") for e in note.get("evidence", []) if isinstance(e.get("item_id"), str)}
    quoted_ids = {e.get("item_id") for e in note.get("evidence", []) if e.get("quotes") and isinstance(e.get("item_id"), str)}
    for field, check in _normalise_applicability(note.get("applicability", {}), require_support=False).items():
        if check["status"] == "Unknown":
            result.append(f"{field}: applicability unknown")
        elif check["status"] == "Not applicable":
            result.append(f"{field}: source does not support the current briefing scope")
        if set(check["evidence_refs"]) - material_ids:
            result.append(f"{field}: evidence references are outside the saved materials")
        if check["status"] != "Unknown":
            if not check["evidence_refs"] or not str(check.get("reason", "")).strip():
                result.append(f"{field}: imported assessment lacks evidence references or an analyst reason")
            elif set(check["evidence_refs"]) - quoted_ids:
                result.append(f"{field}: referenced material lacks a saved quotation; applicability still requires verification")
    for proposal in _normalise_proposals(note.get("proposals", [])):
        if proposal["status"] == "Open":
            result.append(f"Open {proposal['category']} proposal: {proposal['reason']}")
        elif proposal["status"] in {"Resolved", "Withdrawn"}:
            result.append(f"Imported {proposal['category']} outcome '{proposal['status']}' has no current reviewer resolution")
        if set(proposal["evidence_refs"]) - material_ids:
            result.append(f"{proposal['category']} proposal: evidence references are outside the saved materials")
        if proposal["status"] in {"Accepted", "Rejected"} and (
                not proposal["evidence_refs"] or set(proposal["evidence_refs"]) - quoted_ids):
            result.append(f"{proposal['category']} proposal: recorded outcome lacks cited support; classification still requires verification")
    if not any(e.get("quotes") for e in note.get("evidence", [])):
        result.append("No saved supporting quotation; event-level support requires review")
    return result


def save_review(path: Path, key: str, note: dict, *, expected_revision: int,
                actor: str, role: str) -> dict:
    """Save one revision under a lock, rejecting a stale editor token.

    Use ``expected_revision=0`` for a new or imported legacy note. A subsequent
    edit must submit the revision returned by ``load_reviews`` or this function.
    The caller's history/actor fields are ignored; the saved original judgment
    and prior snapshots cannot be replaced by a normal edit.
    """
    _required_text(key, "Review key")
    actor = _required_text(actor, "Actor label")
    if role not in ROLES:
        raise ValueError("Role must be analyst or reviewer (local, unauthenticated)")
    if type(expected_revision) is not int or expected_revision < 0:
        raise ValueError("Expected revision must be a nonnegative integer")
    incoming = _json_copy(note)
    _validate_note(incoming)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix(".lock").open("a", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        notes = load_reviews(path)
        previous = notes.get(key)
        actual = previous["revision"] if previous else 0
        if expected_revision != actual:
            raise RevisionConflict(f"Review changed from revision {expected_revision} to {actual}; reload before saving")
        candidate = {**(previous or {}), **incoming}
        if previous and previous.get("frozen_original") and incoming.get("frozen_original", previous["frozen_original"]) != previous["frozen_original"]:
            raise ValueError("Frozen original judgment cannot be changed; record a proposal instead")
        candidate["frozen_original"] = (previous or {}).get("frozen_original") or incoming.get("frozen_original", {})
        candidate["applicability"] = _normalise_applicability(candidate.get("applicability", {}), require_support=False)
        candidate["proposals"] = _normalise_proposals(candidate.get("proposals", []))
        material_ids = {e.get("item_id") for e in candidate.get("evidence", []) if isinstance(e.get("item_id"), str)}
        for field, check in candidate["applicability"].items():
            if set(check["evidence_refs"]) - material_ids:
                raise ValueError(f"{field} evidence reference is not in this note's saved materials; attach source context first")
            earlier_check = (previous or {}).get("applicability", {}).get(field)
            if check["status"] != "Unknown" and check != earlier_check:
                if not check["evidence_refs"]:
                    raise ValueError(f"{field} requires evidence references")
                _required_text(check.get("reason"), f"{field} analyst reason")
        stamp = datetime.now(timezone.utc).isoformat()
        prior_proposals = {p["id"]: p for p in (previous or {}).get("proposals", [])}
        ids = [proposal["id"] for proposal in candidate["proposals"]]
        if len(set(ids)) != len(ids):
            raise ValueError("Duplicate proposal IDs")
        if set(prior_proposals) - set(ids):
            raise ValueError("Keep existing proposals; record a reviewer resolution instead of deleting them")
        for proposal in candidate["proposals"]:
            earlier = prior_proposals.get(proposal["id"])
            if set(proposal["evidence_refs"]) - material_ids:
                raise ValueError("Proposal evidence reference is not in this note's saved materials; attach source context first")
            if proposal["status"] in {"Resolved", "Withdrawn"} and (not earlier or proposal["status"] != earlier["status"]):
                raise ValueError("Resolved/Withdrawn are imported legacy states; use Accepted/Rejected with a reviewer reason")
            if earlier:
                # Authorship cannot be rewritten by a later editor.
                for field in ("created_by", "created_role", "created_at"):
                    if field in earlier:
                        proposal[field] = earlier[field]
            else:
                proposal.update(created_by=actor, created_role=role, created_at=stamp)
            changed_resolution = proposal["status"] in {"Accepted", "Rejected"} and (
                not earlier or any(proposal.get(field) != earlier.get(field) for field in ("status", "resolution_reason")))
            if changed_resolution:
                if role != "reviewer":
                    raise ValueError("Proposal resolution requires the local reviewer role")
                _required_text(proposal.get("resolution_reason"), "Proposal resolution reason")
                proposal.update(resolved_by=actor, resolved_role=role, resolved_at=stamp)
            elif earlier:
                for field in ("resolved_by", "resolved_role", "resolved_at"):
                    if field in earlier:
                        proposal[field] = earlier[field]
        candidate.setdefault("review_reason", "")
        candidate.setdefault("unresolved_acknowledged", False)
        gaps = review_gaps(candidate)
        if candidate["status"] in {"Approved", "Changes requested"}:
            if role != "reviewer":
                raise ValueError("This review decision requires the local reviewer role")
            _required_text(candidate.get("review_reason"), "Reviewer decision reason")
            if candidate["status"] == "Approved" and gaps and candidate.get("unresolved_acknowledged") is not True:
                raise ValueError("Approval requires explicit acknowledgement of unresolved issues")
        candidate.update(ledger_schema_version=SCHEMA_VERSION, revision=actual + 1,
                         updated_at=stamp, last_actor=actor, last_role=role,
                         identity_notice=IDENTITY_NOTICE)
        history = copy.deepcopy(previous["history"]) if previous else []
        action = "created" if not previous else ("status_changed" if previous["status"] != candidate["status"] else "updated")
        history.append(_snapshot(candidate, actor=actor, role=role, timestamp=stamp, action=action))
        candidate["history"] = history
        notes[key] = candidate
        fd, temporary = tempfile.mkstemp(prefix=".review-", dir=path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as target:
                json.dump(notes, target, ensure_ascii=False, indent=2, allow_nan=False)
                target.write("\n")
                target.flush()
                os.fsync(target.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
    return _json_copy(candidate)


def duplicate_candidates(notes: dict[str, dict]) -> list[dict]:
    """Suggest a human comparison for overlapping topics/sources; never merge."""
    pairs = []
    keys = sorted(notes)
    for index, left in enumerate(keys):
        first = notes[left]
        left_topic = first.get("topic_key") or first.get("topic_id") or first.get("topic") or first.get("scope", {}).get("reading_list")
        left_ids = {e["item_id"] for e in first.get("evidence", []) if isinstance(e.get("item_id"), str)}
        for right in keys[index + 1:]:
            second = notes[right]
            right_topic = second.get("topic_key") or second.get("topic_id") or second.get("topic") or second.get("scope", {}).get("reading_list")
            shared = sorted(left_ids & {e["item_id"] for e in second.get("evidence", []) if isinstance(e.get("item_id"), str)})
            same = bool(left_topic and left_topic not in {"all", "All signals"} and left_topic == right_topic)
            if shared or same:
                reasons = (["Same briefing topic"] if same else []) + (["Shared source material"] if shared else [])
                pairs.append({"left": left, "right": right, "same_topic": same,
                              "shared_source_ids": shared, "reasons": reasons, "automatic_merge": False})
    return pairs


def _text(value: Any) -> str:
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return str(value) if value is not None else "Not recorded"


def _scope_text(value: Any) -> str:
    if not isinstance(value, dict):
        return _text(value)
    # Import on presentation, not module load: workbench also wraps this ledger.
    from app.workbench import ASPECT_LABELS, PRODUCTS, SOURCE_LABELS, TOPICS, speaker_label
    from s2d.models import SPEAKERS

    labels = {"reading_list": "Reading list", "time_grain": "Time grouping",
              "products": "Products", "speakers": "Speakers", "sources": "Source types",
              "source_types": "Source types", "start": "From", "end": "Through",
              "date_start": "From", "date_end": "Through", "query": "Search",
              "include_undated": "Include undated", "search": "Search", "aspects": "Aspects",
              "dates": "Publication range", "window_preset": "Publication window"}
    maps = {"products": PRODUCTS, "product": PRODUCTS, "sources": SOURCE_LABELS,
            "source_types": SOURCE_LABELS, "source": SOURCE_LABELS,
            "speakers": {speaker: speaker_label(speaker) for speaker in SPEAKERS},
            "speaker": {speaker: speaker_label(speaker) for speaker in SPEAKERS},
            "aspects": ASPECT_LABELS, "aspect": ASPECT_LABELS,
            "time_grain": {"week": "Weekly · Monday–Sunday", "month": "Monthly"},
            "reading_list": {"all": "Browse all launch signals", **{key: topic["question"] for key, topic in TOPICS.items()}}}
    def display(key: str, content: Any) -> str:
        if isinstance(content, str):
            if key in {"search", "query"} and not content.strip():
                return "None"
            return maps.get(key, {}).get(content, content)
        return _text(content)

    bits = []
    for key, content in value.items():
        if isinstance(content, list):
            content = ", ".join(display(key, item) for item in content) or "None selected"
        elif isinstance(content, bool):
            content = "Yes" if content else "No"
        else:
            content = display(key, content)
        bits.append(labels.get(key, key.replace("_", " ").capitalize()) + ": " + _text(content))
    return "; ".join(bits) or "Not recorded"


def _cited_evidence(note: dict) -> list[dict]:
    return [evidence for evidence in note.get("evidence", []) if evidence.get("quotes")]


def _candidate_ids(note: dict) -> list[str]:
    supplied = note.get("candidate_ids", [])
    values = (list(supplied) if isinstance(supplied, (list, tuple)) else []) + [
        evidence.get("item_id") for evidence in note.get("evidence", []) if not evidence.get("quotes")]
    return list(dict.fromkeys(value for value in values if isinstance(value, str) and value.strip()))


def _review_stamp(note: dict) -> str:
    reviewer = next((entry for entry in reversed(note["history"]) if entry["role"] == "reviewer"), None)
    if reviewer:
        return f"Local reviewer: {reviewer['actor']} · Review date: {reviewer['timestamp']}"
    return "Local reviewer: Pending · Updated: " + note.get("updated_at", "Not recorded")


def _open_issues(note: dict) -> list[str]:
    gaps = [gap for gap in review_gaps(note) if not gap.startswith("Open ")]
    for proposal in note["proposals"]:
        if proposal["status"] == "Open":
            gaps.append(f"{proposal['category']}: {proposal['suggested_change']}; reason: {proposal['reason']}; "
                        f"evidence: {', '.join(proposal['evidence_refs']) or 'Not recorded'}")
    return gaps


def _audit_details(key: str, note: dict) -> str:
    """Closed technical appendix shared by both formats, hidden when printing."""
    sections = [("Frozen original judgment", note["frozen_original"]),
                ("Artifact hashes", note.get("artifacts", {})),
                ("Full version history", note["history"]),
                ("All proposals and recorded outcomes", note["proposals"]),
                ("Uncited reading-list candidate IDs", _candidate_ids(note)),
                ("Local note ID", key)]
    content = ['<details class="audit"><summary>Advanced audit: original judgment, hashes and version history</summary>']
    for title, value in sections:
        content.append("<h4>" + title + "</h4><pre>" + escape(
            json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), quote=True) + "</pre>")
    content.append("<p>Uncited candidates do not provide saved supporting quotations.</p></details>")
    return "".join(content)


def _md(value: Any) -> str:
    # HTML escaping also makes embedded source/user HTML inert in Markdown.
    plain = escape(_text(value), quote=False).replace("\n", " ")
    plain = re.sub(r"([\\`*{}\[\]()#+!|>~])", r"\\\1", plain)
    # Internal underscores do not create emphasis in CommonMark. Keeping them
    # readable preserves copyable artifact names such as input_sha256.
    return re.sub(r"(?<!\w)_|_(?!\w)", r"\\_", plain)


def _safe_url(value: Any) -> str | None:
    if not isinstance(value, str) or re.search(r"[\s<>\"']", value):
        return None
    try:
        parsed = urlsplit(value)
        if parsed.scheme.lower() in {"https", "http"} and parsed.hostname and not parsed.username and not parsed.password:
            return value
    except ValueError:
        pass
    return None


def _selected(notes: dict[str, dict], approved_only: bool) -> list[tuple[str, dict]]:
    return [(key, migrate_note(note)) for key, note in notes.items() if not approved_only or note.get("status") == "Approved"]


def briefing_markdown(notes: dict[str, dict], *, approved_only: bool = False,
                      include_audit: bool = True) -> str:
    """Concise draft with full citations and a closed technical audit appendix."""
    selected = _selected(notes, approved_only)
    lines = ["# Beagle · Medical Affairs brief", "", "*Launch locally. Follow the evidence.*", "",
             "Local draft · historical source review", "",
             IDENTITY_NOTICE, "", "Selection: " + ("Locally approved notes only" if approved_only else "All selected notes"), ""]
    if not selected:
        lines.extend(["No notes meet the selected review filter.", ""])
    for key, note in selected:
        lines.extend(["## " + _md(note["title"]), "", f"Status: {_md(note['status'])} · Revision: {note['revision']}", "",
                      _md(_review_stamp(note)), "", "Decision: " + _md(note.get("review_reason") or "Pending"), "",
                      "Review question: " + _md(note["question"]), "", "Evidence window: " + _md(note.get("window", "Not recorded")), "",
                      "Scope: " + _md(_scope_text(note.get("scope", {}))), "", "### Applicability", ""])
        for field, check in note["applicability"].items():
            lines.append(f"- {field.title()}: {_md(check['status'])}; evidence: {_md(', '.join(check['evidence_refs']) or 'Not recorded')}")
            if check.get("reason"):
                lines.append("  Reason: " + _md(check["reason"]))
        lines.extend(["", "### Evidence", ""])
        for evidence in _cited_evidence(note):
            lines.extend([f"- {_md(evidence.get('item_id'))} · {_md(evidence.get('source'))} · {_md(evidence.get('date'))}",
                          "  " + _md(evidence.get("title", "Untitled source"))])
            url = _safe_url(evidence.get("url"))
            lines.append("  Source: " + ("<" + url + ">" if url else _md(evidence.get("url", "Not recorded"))))
            lines.append("  Quote origin: " + _md(evidence.get("quote_origin", "Saved quotation; origin not recorded")))
            for quote in evidence.get("quotes", []):
                lines.append("  > " + _md(quote))
        if not _cited_evidence(note):
            lines.append("No supporting quotation saved in this note.")
        lines.extend(["", "Limitations: " + _md(note.get("limitations", "Not recorded")), "", "### Unresolved issues", ""])
        gaps = _open_issues(note)
        lines.extend(["- " + _md(gap) for gap in gaps] or ["No unresolved applicability or proposal checks recorded."])
        lines.extend(["", "Unresolved issues acknowledged: " + ("Yes" if note.get("unresolved_acknowledged") else "No"), ""])
        if include_audit:
            lines.extend([_audit_details(key, note), ""])
    return "\n".join(lines)


def briefing_html(notes: dict[str, dict], *, approved_only: bool = False) -> str:
    """Standalone printable draft. All dynamic text is escaped; no remote assets."""
    selected = _selected(notes, approved_only)
    h = lambda value: escape(_text(value), quote=True)
    parts = ["<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">",
             "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">",
             "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'\">",
             "<title>Beagle · Medical Affairs brief</title><style>",
             "body{font:15px/1.5 system-ui,sans-serif;color:#30251f;background:#fffcf7;margin:2rem auto;max-width:920px;padding:0 1.2rem}h1{font-size:1.8rem;color:#503a2d}.brandline{font-size:.95rem;color:#67503f}h2{font-size:1.3rem}h3{font-size:1rem}article{border-top:1px solid #b7c2cf;margin-top:1.5rem;padding-top:1rem}p,li,blockquote{overflow-wrap:anywhere}blockquote{border-left:3px solid #b7c2cf;margin:.5rem 0;padding-left:1rem;white-space:pre-wrap}.notice{background:#f3ece2;padding:.75rem}.muted{color:#44546a}.checks{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.5rem}.check{border:1px solid #cbd5e1;padding:.5rem}details{margin:.7rem 0}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:.8rem}@media print{body{font-size:10pt;max-width:none;margin:0;padding:0;background:white}.audit{display:none!important}.notice{background:none;border:1px solid #b7c2cf}a{color:inherit;text-decoration:none}article{break-before:auto}h2,h3{break-after:avoid}blockquote,.check{break-inside:avoid}}",
             "</style></head><body><h1>Beagle · Medical Affairs brief</h1>",
             "<p class=\"brandline\"><em>Launch locally. Follow the evidence.</em></p>",
             "<p>Local draft · historical source review</p><p class=\"notice\">" + h(IDENTITY_NOTICE) + "</p>",
             "<p>Selection: " + ("Locally approved notes only" if approved_only else "All selected notes") + "</p>"]
    if not selected:
        parts.append("<p>No notes meet the selected review filter.</p>")
    for key, note in selected:
        parts.extend(["<article><h2>" + h(note["title"]) + "</h2>",
                      "<p><strong>" + h(note["status"]) + "</strong> · Revision " + str(note["revision"]) + "</p>",
                      "<p class=\"muted\">" + h(_review_stamp(note)) + "</p>",
                      "<p><strong>Decision:</strong> " + h(note.get("review_reason") or "Pending") + "</p>",
                      "<p><strong>Review question:</strong> " + h(note["question"]) + "</p>",
                      "<p><strong>Evidence window:</strong> " + h(note.get("window", "Not recorded")) + "</p>",
                      "<p><strong>Scope:</strong> " + h(_scope_text(note.get("scope", {}))) + "</p>",
                      "<h3>Applicability</h3><div class=\"checks\">"])
        for field, check in note["applicability"].items():
            parts.append("<div class=\"check\"><strong>" + h(field.title()) + ": " + h(check["status"]) + "</strong><br>Evidence: " + h(", ".join(check["evidence_refs"]) or "Not recorded") + "<br>" + h(check.get("reason", "")) + "</div>")
        parts.append("</div><h3>Evidence</h3>")
        for evidence in _cited_evidence(note):
            parts.extend(["<section><p><strong>" + h(evidence.get("item_id")) + "</strong> · " + h(evidence.get("source")) + " · " + h(evidence.get("date")) + "<br>" + h(evidence.get("title", "Untitled source")) + "</p>"])
            url = _safe_url(evidence.get("url"))
            parts.append("<p>Source: " + ("<a rel=\"noreferrer\" href=\"" + h(url) + "\">" + h(url) + "</a>" if url else h(evidence.get("url", "Not recorded"))) + "</p>")
            parts.append("<p class=\"muted\">Quote origin: " + h(evidence.get("quote_origin", "Saved quotation; origin not recorded")) + "</p>")
            parts.extend("<blockquote>" + h(quote) + "</blockquote>" for quote in evidence.get("quotes", []))
            parts.append("</section>")
        if not _cited_evidence(note):
            parts.append("<p>No supporting quotation saved in this note.</p>")
        parts.extend(["<p><strong>Limitations:</strong> " + h(note.get("limitations", "Not recorded")) + "</p>", "<h3>Unresolved issues</h3><ul>"])
        gaps = _open_issues(note)
        parts.extend("<li>" + h(gap) + "</li>" for gap in gaps)
        if not gaps:
            parts.append("<li>No unresolved applicability or proposal checks recorded.</li>")
        parts.extend(["</ul><p>Unresolved issues acknowledged: " + ("Yes" if note.get("unresolved_acknowledged") else "No") + "</p>",
                      _audit_details(key, note), "</article>"])
    parts.append("</body></html>")
    return "".join(parts)
