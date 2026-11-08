"""Compact, evidence-led views of frozen classifications.

These helpers create presentation data only. Exact quotation matching, source
attribution conventions and briefing applicability are separate checks. They do
not infer clinical eligibility, manufacture a model rationale, or edit labels.
"""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
from datetime import date, timedelta
import hashlib
import re
from typing import Iterable

from cite import validate_quote
from s2d.models import ASPECTS, SPEAKERS

from app.workbench import (
    ASPECT_LABELS, PRODUCTS, SOURCE_LABELS, chart_rows, chart_spec,
    product_colors, source_body_label, speaker_basis, speaker_label,
    TOPICS, TOPIC_QUOTE_PATTERNS, topic_summary,
)

EVENT_LABELS = {
    "efficacy": "Efficacy finding", "safety": "Safety finding",
    "regulatory": "Regulatory update", "trial_update": "Trial update",
    "competitor_move": "Competitor update", "access_pricing": "Access / pricing update",
    "guideline": "Guideline update", "expert_opinion": "Expert opinion", "none": "No candidate signal",
}
TIME_PRESETS = ("Last 12 weeks", "Last 26 weeks", "Last 52 weeks", "Full snapshot")
MATCH_BOUNDARY = "An exact source match does not establish correct classification, a clinical conclusion, or briefing applicability."
EXPLANATION_ORIGIN = "Presentation summary generated from frozen fields and current deterministic checks; not an original model rationale."
EVENT_SUPPORT = "Not separately captured in original run"


def _short(text: str, length: int = 180) -> str:
    text = " ".join(text.split())
    if len(text) <= length:
        return text
    return text[:length - 1].rsplit(" ", 1)[0] + "…"


def applicability_checks(row) -> list[dict]:
    """Unknown is an honest review state, never an automatically inferred label.

    A mention of a country, population or route does not prove that a particular
    result applies to the briefing. None of these four decisions was captured in
    the original official prediction contract.
    """
    return [{"key": key, "label": label, "status": "Unknown", "evidence": None,
             "reason": "Not captured in the original run; analyst confirmation required."}
            for key, label in (("geography", "Geography"), ("population", "Population"),
                               ("treatment_line", "Treatment line"), ("route", "Administration route"))]


def source_provenance(row, *, snapshot_path=None, acquired_at=None, acquisition_basis=None) -> dict:
    """Expose available source metadata without inventing an acquisition date.

    ``acquired_at`` must be a real date supplied by the caller from verified
    provenance, not the file mtime, publication date, or current time. The source
    Item contract itself contains no acquisition timestamp. With no documented
    basis supplied this field remains unknown.
    """
    text = row.item.text
    documented = bool(acquired_at and acquisition_basis)
    return {
        "item_id": row.item_id, "source_id": row.item.source_id,
        "source_type": SOURCE_LABELS[row.item.source], "source_key": row.item.source,
        "original_url": row.item.url, "published_at": row.item.published,
        "acquired_at": acquired_at if documented else None,
        "acquisition_basis": acquisition_basis if documented else "Unknown; not recorded on the source item",
        "snapshot_path": str(snapshot_path) if snapshot_path is not None else None,
        "body_type": source_body_label(row), "body_status": row.internal_record.body_status,
        "expected_text_sha256": row.item.text_sha256,
        "actual_text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest() if text is not None else None,
        "boundary": "Snapshot integrity concerns source text; it does not validate the model's interpretation.",
    }


def judgment_basis(row, card=None) -> dict:
    """Return checkable fields, source rules and exact slices, not hidden reasoning.

    Card prose is a later presentation interpretation, separately labeled. A
    source-level actionable flag has no separately recorded event-level support
    span in the original contract; valid aspect quotations cannot fill that gap.
    """
    prediction = row.prediction
    judgments = []
    if prediction is not None:
        for aspect in ASPECTS:
            value = getattr(prediction, aspect)
            if value is None:
                continue
            checked = validate_quote(row.internal_record, value.span)
            status, reason = speaker_basis(row, value.speaker)
            sentence = next((s for s in row.internal_record.sentences
                             if s.sid == checked.sentence_id), None)
            judgments.append({
                "aspect": aspect, "aspect_label": ASPECT_LABELS[aspect],
                "polarity": value.polarity, "speaker": value.speaker,
                "speaker_label": speaker_label(value.speaker),
                "original_span": value.span, "quote": checked.span if checked.ok else None,
                "match_status": checked.status, "match_reason": checked.reason,
                "sentence_id": checked.sentence_id, "start": checked.start, "end": checked.end,
                "context": sentence.text if sentence is not None and checked.ok else None,
                "attribution_status": status, "attribution_basis": reason,
                "classification_status": "Model classification · needs review",
                "interpretation_support": "Human assessment required; exact matching alone is insufficient",
            })
    valid_count = sum(j["match_status"] == "valid" for j in judgments)
    if prediction is None:
        actionability_status = "No model classification available"
    elif prediction.actionable == "yes":
        actionability_status = "Model candidate · needs review"
    else:
        actionability_status = "Model did not flag a candidate · review permitted"
    return {
        "item_id": row.item_id,
        "original_classification": prediction.model_dump() if prediction is not None else None,
        "original_comment": prediction.comment if prediction is not None else None,
        "original_rationale": "Not separately saved in the original run",
        "actionability_status": actionability_status,
        "aspect_quote_count": valid_count,
        "aspect_quote_status": (f"{valid_count} exact aspect quotation(s) matched" if valid_count
                                 else "No valid aspect quotation"),
        "event_support": EVENT_SUPPORT,
        "event_support_boundary": "The frozen actionable flag has no separate event-level supporting span. Aspect quotations do not prove actionability.",
        "aspect_judgments": judgments,
        "applicability": applicability_checks(row),
        "provenance": source_provenance(row),
        "explanation_origin": EXPLANATION_ORIGIN,
        "presentation_interpretation": getattr(card, "interpretation", "") if card is not None else "",
        "presentation_interpretation_origin": "Later deterministic card wording; not a saved model explanation",
        "boundary": MATCH_BOUNDARY,
        "aggregation_rules": aggregation_rules(),
    }


def aggregation_rules(topic=None) -> dict:
    """Explain current presentation gates, not a rationale saved by the model."""
    result = {
        "origin": "Current deterministic presentation rules; not original model reasoning",
        "candidate_rule": "Transparent keyword reading list; matching does not establish clinical applicability",
        "topic_quote_gate": "A retained card must contain an exact, topical quotation in the selected topic aspect",
        "deduplication": "Same source type plus the exact body hash is treated as the same material; spontaneous reports retain their source report IDs",
        "deduplication_limit": "Cross-channel reposts and reports of one trial can remain separate; material counts and distinct URLs are not independent studies",
        "trend_rule": "One validated aspect score per deduplicated material; arithmetic mean within product, aspect, speaker and publication period",
        "event_support": EVENT_SUPPORT,
    }
    if topic is not None:
        definition = TOPICS[topic]
        result.update(topic=topic, candidate_keywords=definition["pattern"],
                      required_aspect=definition["aspect"], topical_quote_keywords=TOPIC_QUOTE_PATTERNS[topic],
                      explicit_exclusions="Head-and-neck / SCCHN materials; MARIPOSA-2 is also excluded from the survival reading list")
    return result



def topic_basis(rows, topic, *, cards=()) -> dict:
    """Show candidates and materials retained by the actual topic-card gates."""
    rows = list(rows)
    summary = topic_summary(rows, cards, topic)
    retained = {card.item_id for card in summary["cards"]}
    candidates = {row.item_id for row in summary["rows"]}
    return {**aggregation_rules(topic), "candidate_ids": sorted(candidates),
            "included_ids": sorted(retained),
            "membership": [{"item_id": row.item_id,
                            "status": "Included in topic summary" if row.item_id in retained else "Candidate only" if row.item_id in candidates else "Outside keyword list",
                            "reason": "Retained topical exact aspect quotation" if row.item_id in retained else
                                      "No topical aspect card retained after quotation and duplicate gates; source remains available" if row.item_id in candidates else
                                      "Does not match this reading-list rule; this is not a clinical eligibility decision"}
                           for row in rows]}


def compact_card(row, card=None) -> dict:
    """Keep event, channel, voice, text match and applicability visibly separate."""
    basis = judgment_basis(row, card)
    judgments = basis["aspect_judgments"]
    attribution = sorted({j["attribution_status"] for j in judgments})
    unverified = not judgments or any(s in {"Unknown / unverified", "Attribution requires review"}
                                     for s in attribution)
    prediction = row.prediction
    headline = getattr(card, "headline", "") or row.item.title
    summary = getattr(card, "interpretation", "") or getattr(card, "why_it_matters", "")
    if not summary:
        summary = "Check the source, attribution and briefing setting before adding this candidate to a reviewed brief."
    tags = ["Single material", "Attribution unverified" if unverified else "Source attribution rule matches",
            "Briefing applicability unknown"]
    if row.item.source == "fda_event":
        tags.append("Spontaneous report")
    if basis["aspect_quote_count"] == 0:
        tags.append("No valid aspect quotation")
    if getattr(card, "review_required", False):
        tags.append("Context review required")
    return {
        "item_id": row.item_id, "headline": _short(headline, 145), "summary": _short(summary),
        "event_type": EVENT_LABELS[prediction.signal_type] if prediction is not None else "Unclassified",
        "event_type_key": prediction.signal_type if prediction is not None else None,
        "source_type": SOURCE_LABELS[row.item.source],
        "speaker_labels": sorted({j["speaker_label"] for j in judgments}),
        "speaker_status": "Unknown / unverified" if unverified else "Source rule matches · interpretation needs review",
        "quote_status": basis["aspect_quote_status"], "quote_count": basis["aspect_quote_count"],
        "actionability_status": basis["actionability_status"], "event_support": basis["event_support"],
        "applicability": basis["applicability"], "limitation_tags": tags,
        "published_at": row.item.published, "product": PRODUCTS[row.item.product],
        "boundary": MATCH_BOUNDARY,
    }


def _unambiguous(rows: Iterable) -> list:
    rows = list(rows)
    counts = Counter(r.item_id for r in rows)
    return [r for r in rows if counts[r.item_id] == 1 and r.prediction is not None]


def coverage_rows(rows: Iterable, *, speakers=None) -> list[dict]:
    """Count materials with exact aspect quotations, not drug benefit or accuracy.

    Mirrors trend deduplication: smallest item_id represents each dedupe_key.
    Product 'both' stays separate; one material never supplies an A/B comparison.
    A material with two aspects contributes once to each corresponding cell.
    """
    representatives = {}
    for row in sorted(_unambiguous(rows), key=lambda r: r.item_id):
        representatives.setdefault(row.internal_record.dedupe_key, row)
    materials = {(product, aspect): [] for product in PRODUCTS for aspect in ASPECTS}
    for row in representatives.values():
        for aspect in ASPECTS:
            value = getattr(row.prediction, aspect)
            if value is not None and (speakers is None or value.speaker in speakers) and validate_quote(row.internal_record, value.span).ok:
                materials[(row.item.product, aspect)].append(row.item_id)
    return [{"cell_id": f"{product}|{aspect}", "product_key": product, "product": PRODUCTS[product],
             "aspect_key": aspect, "aspect": ASPECT_LABELS[aspect], "count": len(ids),
             "item_ids": sorted(ids)} for (product, aspect), ids in materials.items()]


def coverage_spec(cells: list[dict]) -> dict:
    return {
        "title": {"text": "Evidence coverage", "subtitle": "Materials with exact aspect quotations; color shows count only"},
        "data": {"values": cells}, "height": {"step": 44},
        "encoding": {
            "x": {"field": "aspect", "type": "nominal", "sort": list(ASPECT_LABELS.values()), "title": None,
                  "axis": {"labelAngle": 0, "labelLimit": 170}},
            "y": {"field": "product", "type": "nominal", "sort": list(PRODUCTS.values()), "title": None},
            "tooltip": [{"field": "product"}, {"field": "aspect"}, {"field": "count", "title": "Materials with matched quotes"}],
        },
        "layer": [
            # A root-level selection is expanded into both layers by Vega-Lite,
            # creating duplicate signals. The data-bearing rect owns it once.
            {"name": "coverage_cells", "mark": {"type": "rect", "cornerRadius": 3},
             "params": [{"name": "coverage_pick", "select": {"type": "point", "fields": ["cell_id"], "on": "click", "clear": "dblclick"}}],
             "encoding": {
                "color": {"field": "count", "type": "quantitative", "scale": {"scheme": "blues", "domainMin": 0},
                          "legend": {"title": "Material count", "format": "d"}},
                "stroke": {"condition": {"param": "coverage_pick", "value": "#0f172a", "empty": False}, "value": "white"},
                "strokeWidth": {"condition": {"param": "coverage_pick", "value": 2, "empty": False}, "value": 1},
            }},
            {"mark": {"type": "text", "fontWeight": "bold"}, "encoding": {
                "text": {"field": "count", "type": "quantitative"},
                "color": {"condition": {"test": "datum.count > 0", "value": "#172554"}, "value": "#64748b"},
            }},
        ], "config": {"view": {"stroke": None}},
    }


def speaker_faceted_spec(points, time_grain="week", *, panel_width=640) -> dict:
    """Faceted scatter plots preserve evidence selection and absent periods.

    Explicit child width avoids Vega-Lite's unsupported fit sizing for facets.
    Use Streamlit's width='content' for this chart; the caller may choose a width
    suited to its column. This uses points, so no interpolation bridges gaps.
    """
    rows = chart_rows(points)
    base = chart_spec(rows, time_grain)
    encoding = deepcopy(base["encoding"])
    encoding.pop("shape", None)
    return {
        "data": {"values": rows}, "params": base["params"],
        "facet": {"row": {"field": "speaker", "type": "nominal", "title": None,
                           "sort": [speaker_label(s) for s in SPEAKERS],
                           "header": {"labelAngle": 0, "labelOrient": "top", "labelAnchor": "start", "labelFontWeight": "bold"}}},
        "spec": {"width": max(240, int(panel_width)), "height": 110,
                 "mark": base["mark"], "encoding": encoding},
        "resolve": {"scale": {"x": "shared", "y": "shared", "color": "shared"}},
        "spacing": 14, "config": {**base["config"], "legend": {"orient": "bottom", "columns": 1}},
    }


def _published(row) -> date | None:
    value = row.item.published
    if not value or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def time_window(rows: Iterable, preset: str = "Last 12 weeks") -> tuple[date | None, date | None]:
    """Inclusive dates anchored to this snapshot's last source publication.

    A 12-week window includes exactly 84 calendar days ending at the cutoff. It
    is not a claim of fresh data relative to today's date. Custom dates are left
    to the caller; this helper does not silently replace them.
    """
    if preset not in TIME_PRESETS:
        raise ValueError(f"Unknown time preset: {preset}")
    dates = [value for row in rows if (value := _published(row)) is not None]
    if not dates:
        return None, None
    first, cutoff = min(dates), max(dates)
    if preset == "Full snapshot":
        return first, cutoff
    weeks = int(preset.split()[1])
    return max(first, cutoff - timedelta(days=weeks * 7 - 1)), cutoff


def publication_timeline_rows(rows: Iterable) -> list[dict]:
    """One row per source publication, never a verified medical event date.

    Repeated coverage is retained and visibly counted as publications. No arrow,
    correlation or causal link is computed between these rows and sentiment.
    """
    result = []
    for row in sorted(_unambiguous(rows), key=lambda r: (r.item.published or "", r.item_id)):
        published = _published(row)
        if published is None or row.prediction.signal_type == "none":
            continue
        result.append({
            "publication_id": row.item_id, "published_at": published.isoformat(),
            "product": PRODUCTS[row.item.product], "product_key": row.item.product,
            "event_type": EVENT_LABELS[row.prediction.signal_type],
            "signal_type": row.prediction.signal_type, "source_type": SOURCE_LABELS[row.item.source],
            "title": row.item.title, "url": row.item.url,
            "date_basis": "Source publication date; event occurrence date unverified",
            "duplicate_basis": row.internal_record.dedupe_key,
        })
    counts = Counter(r["duplicate_basis"] for r in result)
    return [{**r, "same_material_publications": counts[r["duplicate_basis"]]} for r in result]


def publication_timeline_spec(rows: Iterable) -> dict:
    """Publication candidates colored by product; not a causal event overlay."""
    values = publication_timeline_rows(rows)
    return {
        "title": {"text": "Source publication timeline", "subtitle": "Model event candidates; publication dates are not verified event dates"},
        "data": {"values": values}, "height": {"step": 32},
        "params": [{"name": "publication_pick", "select": {"type": "point", "fields": ["publication_id"], "on": "click", "clear": "dblclick"}}],
        "mark": {"type": "point", "filled": True, "size": 90},
        "encoding": {
            "x": {"field": "published_at", "type": "temporal", "title": "Source publication date", "scale": {"type": "utc"}},
            "y": {"field": "event_type", "type": "nominal", "title": "Frozen model signal type"},
            "color": {"field": "product", "type": "nominal", "scale": product_colors(), "title": "Product"},
            "shape": {"field": "source_type", "type": "nominal", "title": "Source channel"},
            "opacity": {"condition": {"param": "publication_pick", "value": 1, "empty": True}, "value": 0.35},
            "tooltip": [{"field": "title"}, {"field": "published_at"}, {"field": "event_type"},
                        {"field": "source_type"}, {"field": "product"}, {"field": "date_basis"},
                        {"field": "same_material_publications", "title": "Same-material publication records"}],
        }, "config": {"view": {"stroke": None}, "legend": {"orient": "bottom"}},
    }
