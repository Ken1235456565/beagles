"""Checkable, local evidence trails for one selected investigation.

The four nodes name navigation targets, not a chain of clinical proof. Quotes
must still match the hash-verified source and an unchanged frozen aspect. A
material count or distinct URL count never establishes independent events.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Iterable, Mapping

from app.decision_views import MATCH_BOUNDARY, judgment_basis
from app.review_ledger import STATUSES


EVENT_BOUNDARY = (
    "Independent event count is unknown. Distinct source materials and URLs "
    "may describe the same event, trial, or repost."
)
REVIEW_BOUNDARY = (
    "A saved local review state applies only to its recorded scope and frozen "
    "judgment; it does not authenticate a reviewer or validate a clinical conclusion."
)


def _saved_ids(note: Mapping) -> set[str]:
    """Full membership includes uncited candidates, never title similarity."""
    return (
        {value for value in note.get("candidate_ids", []) if isinstance(value, str)}
        | {value for value in note.get("frozen_original", {}) if isinstance(value, str)}
        | {evidence["item_id"] for evidence in note.get("evidence", [])
           if isinstance(evidence, dict) and isinstance(evidence.get("item_id"), str)}
    )


def _review_matches(rows, reviews, review_key):
    by_id = {row.item_id: row for row in rows}
    selected_ids = set(by_id)
    matches = []
    reasons = []
    possible = ({review_key: reviews[review_key]} if review_key in reviews else {}) if review_key is not None else reviews
    if review_key is not None and review_key not in reviews:
        reasons.append("No saved review item exists for this exact review key.")
    for key, note in sorted(possible.items()):
        if not isinstance(note, dict) or not selected_ids or _saved_ids(note) != selected_ids:
            reasons.append(f"{key}: saved material membership differs from this selection.")
            continue
        frozen = note.get("frozen_original", {})
        if not isinstance(frozen, dict) or not frozen:
            reasons.append(f"{key}: no frozen judgment was saved; review scope cannot be verified.")
            continue
        if any(item_id not in by_id or original != (
                by_id[item_id].prediction.model_dump() if by_id[item_id].prediction else None)
               for item_id, original in frozen.items()):
            reasons.append(f"{key}: the saved frozen judgment differs from this selection.")
            continue
        status = note.get("status", "Needs review")
        if status not in STATUSES:
            reasons.append(f"{key}: unrecognized saved review state.")
            continue
        matches.append({"key": key, "status": status, "revision": note.get("revision", 0)})
    statuses = {match["status"] for match in matches}
    status = next(iter(statuses)) if len(statuses) == 1 else "Mixed review states" if statuses else "Needs review"
    if review_key is None and matches:
        reasons.append("Matched exact material membership and recorded frozen judgments; the caller must also constrain briefing scope.")
    return status, matches, reasons


def evidence_path(
    rows: Iterable, *, cards=None, reviews: Mapping | None = None,
    review_key: str | None = None,
) -> dict:
    """Return navigation data for Finding → quotes → materials → local review.

    ``rows`` is the selected investigation's candidate material scope. Repeated
    item IDs are ambiguous and rejected. ``cards=None`` uses all valid frozen
    aspect quotes; an explicit card iterable restricts to its exact item,
    aspect, quote and offsets. An empty iterable therefore supplies no quotes.
    Quote counts merge repeated aspects and existing exact-material duplicate
    groups, retaining their item IDs and aspect judgments for inspection.

    Supply ``review_key`` for the exact briefing task/scope key. With no key,
    review matching additionally needs caller-side scope filtering: identical
    materials can support different briefing questions. Missing keys, partial
    memberships and changed frozen judgments cannot inherit Approved status.
    """
    rows = list(rows)
    by_id = {row.item_id: row for row in rows}
    if len(by_id) != len(rows):
        raise ValueError("evidence path requires unique selected item IDs")
    if reviews is not None and not isinstance(reviews, Mapping):
        raise ValueError("reviews must be a mapping keyed by local review ID")

    allowed = None
    if cards is not None:
        allowed = set()
        for card in cards:
            if card.item_id not in by_id:
                continue
            for citation in card.citations:
                # The frozen basis below independently validates every span;
                # supplied card text can only narrow that set, never add proof.
                if citation.item_id == card.item_id:
                    allowed.add((citation.item_id, citation.aspect, citation.quote,
                                 citation.start, citation.end))

    materials = defaultdict(list)
    quotations = {}
    judgments = {}
    for row in sorted(rows, key=lambda row: row.item_id):
        material_key = row.internal_record.dedupe_key
        materials[material_key].append(row.item_id)
        basis = judgment_basis(row)
        judgments[row.item_id] = basis["original_classification"]
        for judgment in basis["aspect_judgments"]:
            if judgment["match_status"] != "valid":
                continue
            signature = (row.item_id, judgment["aspect"], judgment["quote"],
                         judgment["start"], judgment["end"])
            if allowed is not None and signature not in allowed:
                continue
            identity = (material_key, judgment["quote"], judgment["start"], judgment["end"])
            quote = quotations.setdefault(identity, {
                "item_id": row.item_id, "item_ids": [], "aspects": [],
                "quote": judgment["quote"], "start": judgment["start"], "end": judgment["end"],
                "sentence_id": judgment["sentence_id"], "source_url": row.item.url,
                "judgments": [], "material_key": material_key,
            })
            if row.item_id not in quote["item_ids"]:
                quote["item_ids"].append(row.item_id)
            if judgment["aspect"] not in quote["aspects"]:
                quote["aspects"].append(judgment["aspect"])
            quote["judgments"].append({"item_id": row.item_id, "aspect": judgment["aspect"],
                                      "speaker": judgment["speaker"], "polarity": judgment["polarity"]})

    quotes = list(quotations.values())
    cited_keys = {quote["material_key"] for quote in quotes}
    cited_ids = sorted({item_id for quote in quotes for item_id in quote["item_ids"]})
    source_ids = cited_ids or sorted(by_id)
    source_keys = cited_keys or set(materials)
    source_urls = sorted({by_id[item_id].item.url for item_id in source_ids if by_id[item_id].item.url})
    all_urls = sorted({row.item.url for row in rows if row.item.url})
    status, matches, review_reasons = _review_matches(rows, reviews or {}, review_key)
    review_keys = [match["key"] for match in matches]
    source_count = len(source_keys)
    source_label = f"{source_count} {'cited material' if quotes else 'source material'}{'s' if source_count != 1 else ''}"
    nodes = [
        {"target": "finding", "label": "Finding", "available": bool(rows), "item_ids": sorted(by_id), "review_keys": []},
        {"target": "citations", "label": f"{len(quotes)} exact quote{'s' if len(quotes) != 1 else ''}",
         "available": bool(quotes), "item_ids": cited_ids, "review_keys": []},
        {"target": "source", "label": source_label, "available": bool(rows), "item_ids": source_ids, "review_keys": []},
        {"target": "review", "label": status, "available": bool(rows), "item_ids": sorted(by_id), "review_keys": review_keys},
    ]
    return {
        "nodes": nodes, "finding_count": int(bool(rows)),
        "material_ids": sorted(by_id), "candidate_material_count": len(rows),
        "source_item_count": len(rows), "source_material_count": len(materials),
        "cited_material_count": len(cited_keys), "cited_item_ids": cited_ids,
        "quote_count": len(quotes), "quotes": quotes,
        "distinct_url_count": len(source_urls), "source_urls": source_urls,
        "all_source_url_count": len(all_urls), "all_source_urls": all_urls,
        "independent_event_count": None, "event_boundary": EVENT_BOUNDARY,
        "material_count_basis": "Existing source-type and exact-body duplicate groups; spontaneous reports retain report IDs.",
        "review_status": status, "review_keys": review_keys, "review_matches": matches,
        "review_reasons": review_reasons, "review_boundary": REVIEW_BOUNDARY,
        "frozen_classifications": judgments, "boundary": MATCH_BOUNDARY,
    }
