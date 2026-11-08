"""Presentation-only topics, chart selection, provenance and local review notes.

No inference, new medical labels, or changes to the scored predictions happen here.
Topics are transparent keyword-based reading lists, not independent clinical studies.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

PRODUCTS = {"A": "Tagrisso", "B": "Rybrevant / Lazcluze", "both": "Both product groups"}
ASPECT_LABELS = {"efficacy": "Efficacy", "safety": "Safety", "convenience": "Administration & convenience", "access_cost": "Access & cost", "evidence_quality": "Evidence quality"}
SOURCE_LABELS = {"pubmed": "Research abstract", "ctgov": "Trial registry", "fda_event": "Spontaneous event report", "fda_label": "Prescribing information", "fda_notice": "Regulatory announcement", "press_release": "Company announcement", "news": "News headline / snippet"}
TOPICS = {
    "delivery": {
        "title": "Review reported dosing gains for subcutaneous Rybrevant",
        "question": "Which administration claims apply to the US first-line setting?",
        "why": "A new route of administration can change the questions MSLs receive. Separate injection time, visit frequency and the total treatment burden before updating the medical Q&A.",
        "limit": "Check route, geography, indication and treatment line. PALOMA-3 enrolled previously treated patients; its administration findings are not a first-line survival comparison with osimertinib.",
        "next": "Confirm the US label and study population before updating the administration-burden Q&A.",
        "aspect": "convenience",
        "pattern": r"subcutaneous|faspro|paloma|administration|dosing time|injection",
    },
    "survival": {
        "title": "Check the regimen and endpoint behind survival updates",
        "question": "What is observed, what is projected, and who is making the claim?",
        "why": "The medical team needs the endpoint, comparator and follow-up behind a survival claim. A company announcement and a later report of the same study do not provide two independent trials.",
        "limit": "Do not convert a projected median survival gain into an observed result. Keep MARIPOSA distinct from MARIPOSA-2 and from post-progression studies.",
        "next": "Verify the primary study, treatment line, endpoint maturity and absolute results.",
        "aspect": "efficacy",
        "pattern": r"overall survival|\bOS\b|mariposa|survival benefit",
    },
    "management": {
        "title": "Keep VTE and skin management on the briefing agenda",
        "question": "Which questions about VTE and skin reactions belong in MSL preparation?",
        "why": "A shorter injection does not answer the team's questions about toxicity management. Read the relevant warnings and the evidence behind proposed prevention measures separately.",
        "limit": "Spontaneous reports cannot establish causality, incidence or comparative risk. A meeting announcement does not establish that a preventive strategy has removed a risk.",
        "next": "Ask the medical lead to review VTE and dermatologic-risk language against the current local label.",
        "aspect": "safety",
        "pattern": r"thrombo|\bVTE\b|dermatolog|skin|cocoon|anticoag",
    },
}

# Topic summaries require topical wording as well as a model-assigned aspect.
# This is a conservative presentation gate, not a correction of model labels.
TOPIC_QUOTE_PATTERNS = {
    "delivery": r"administr|dosing|inject|infus|clinic|visit|schedule|every|subcutaneous|minutes|hours",
    "survival": r"survival|overall|death|mortality|\bOS\b",
    "management": r"thrombo|\bVTE\b|skin|clot|dermat|rash|anticoag|venous|prevent|cocoon",
}


def matched_topic(row, topic: str) -> bool:
    """A candidate reading list; no automatic confirmation of a clinical setting."""
    text = row.item.title + " " + (row.item.text or "")
    if re.search(r"head.and.neck|\bSCCHN\b", text, re.I):
        return False
    if topic == "survival" and re.search(r"mariposa[ -]2", text, re.I):
        return False
    return bool(re.search(TOPICS[topic]["pattern"], text, re.I))


def canonical_url(url: str) -> str:
    parsed = urlsplit(url)
    return urlunsplit((parsed.scheme.lower(), parsed.netloc.lower(), parsed.path.rstrip("/"), "", ""))


def source_families(rows) -> int:
    """Count source URLs, deliberately not advertised as independent evidence."""
    return len({canonical_url(r.item.url) or r.item.source_id for r in rows})


def speaker_view(predictions, speakers):
    from s2d.models import ASPECTS
    return [p.model_copy(update={a: None for a in ASPECTS if getattr(p, a) is not None
        and getattr(p, a).speaker not in speakers}) for p in predictions]


def speaker_label(value):
    return "HCP" if value == "hcp" else value.title()


def topic_summary(rows, cards, topic: str, *, time_grain="week") -> dict:
    from cards.cards import generate_cards
    from cards.trends import aggregate_trends
    from s2d.models import ASPECTS

    candidates = [r for r in rows if matched_topic(r, topic)]
    ids = {r.item_id for r in candidates}
    aspect = TOPICS[topic]["aspect"]
    eligible = {c.item_id for c in cards if c.item_id in ids and any(
        q.aspect == aspect and re.search(TOPIC_QUOTE_PATTERNS[topic], q.quote, re.I) for q in c.citations)}
    cited_rows = [r for r in candidates if r.item_id in eligible]
    # Regenerate presentation cards using this aspect only. The frozen model output
    # remains intact; neither an efficacy headline nor another voice is borrowed.
    predictions = [r.prediction.model_copy(update={a: None for a in ASPECTS if a != aspect}) for r in cited_rows]
    records = [r.internal_record for r in cited_rows]
    selected = list(generate_cards(records, predictions).cards)
    points = aggregate_trends(records, predictions, time_grain=time_grain).points
    # Avoid counting several aspects from one material as several evidence items.
    validated = len({c.item_id for c in selected})
    speakers = sorted({q.speaker for c in selected for q in c.citations})
    return {"rows": candidates, "cards": selected, "candidate_count": len(candidates), "validated_count": validated,
            "source_urls": source_families(candidates), "speakers": speakers,
            "points": points,
            "review_count": sum(getattr(c, "review_required", False) for c in selected)}


def chart_rows(points) -> list[dict]:
    return [{"point_id": "|".join((p.product, p.aspect, p.speaker, p.period or "unknown")),
             "period": p.period if len(p.period) == 10 else p.period + "-01", "month_label": p.period, "mean": p.mean_polarity, "n": p.sample_count,
             "product": PRODUCTS[p.product], "aspect": ASPECT_LABELS[p.aspect], "speaker": speaker_label(p.speaker),
             "series": PRODUCTS[p.product] + " · " + speaker_label(p.speaker),
             "limited": p.sample_count < 3} for p in points if p.period]


def chart_spec(rows: list[dict], time_grain="month") -> dict:
    # Points only: a gap between sparse months must not look like continuous evidence.
    return {
        "data": {"values": rows}, "height": 300, "autosize": {"type": "fit-x", "contains": "padding"},
        "params": [{"name": "evidence_pick", "select": {"type": "point", "fields": ["point_id"], "on": "click", "clear": "dblclick"}}],
        "mark": {"type": "point", "filled": True, "size": 150, "strokeWidth": 2.5},
        "encoding": {
            "x": {"field": "period", "type": "temporal", "title": "Week starting Monday" if time_grain == "week" else "Publication month", "scale": {"type": "utc"}, "axis": {"format": "%d %b %y" if time_grain == "week" else "%b %Y"}},
            "y": {"field": "mean", "type": "quantitative", "title": "Mean source sentiment", "scale": {"domain": [-2, 2], "nice": False}, "axis": {"values": [-2, -1, 0, 1, 2]}},
            "color": {"field": "product", "type": "nominal", "title": "Product", "scale": product_colors()},
            "stroke": {"field": "product", "type": "nominal", "title": "Product", "scale": product_colors()},
            "shape": {"field": "speaker", "type": "nominal", "title": "Speaker"},
            "fillOpacity": {"condition": {"test": "datum.n < 3", "value": 0}, "value": 0.85},
            "opacity": {"condition": {"param": "evidence_pick", "value": 1, "empty": True}, "value": 0.35},
            "tooltip": [{"field": "product"}, {"field": "speaker"}, {"field": "aspect"}, {"field": "month_label", "title": "Week starting" if time_grain == "week" else "Publication month"}, {"field": "mean", "format": ".2f"}, {"field": "n", "title": "Materials"}, {"field": "limited", "title": "Limited sample"}],
        },
        "config": {"view": {"stroke": None}, "axis": {"gridColor": "#e5e7eb"}, "legend": {"orient": "bottom", "direction": "vertical"}},
    }


def product_colors():
    return {"domain": list(PRODUCTS.values()), "range": ["#2563eb", "#e07140", "#64748b"]}


def previous_period(period, time_grain):
    if time_grain == "week":
        return (date.fromisoformat(period) - timedelta(days=7)).isoformat()
    year, month = map(int, period.split("-"))
    return f"{year - 1}-12" if month == 1 else f"{year}-{month - 1:02d}"


def adjacent_change(points, current, time_grain):
    prior = previous_period(current.period, time_grain)
    previous = next((p for p in points if (p.product, p.aspect, p.speaker, p.period) ==
        (current.product, current.aspect, current.speaker, prior)), None)
    return None if previous is None else (current.mean_polarity - previous.mean_polarity, previous)


def distribution_rows(points):
    result = []
    dated = [p for p in points if p.period]
    for point, row in zip(dated, chart_rows(dated)):
        groups = {"Negative": point.score_counts[-2] + point.score_counts[-1],
                  "Neutral": point.score_counts[0], "Positive": point.score_counts[1] + point.score_counts[2]}
        result.extend({**row, "evaluation": label, "count": count} for label, count in groups.items() if count)
    return result


def distribution_spec(points, time_grain):
    spec = chart_spec(chart_rows(points), time_grain)
    return {"data": {"values": distribution_rows(points)}, "params": spec["params"],
        "facet": {"row": {"field": "product", "type": "nominal", "title": None}},
        "spec": {"height": 130, "mark": {"type": "bar", "size": 8}, "encoding": {
            "x": spec["encoding"]["x"], "y": {"field": "count", "type": "quantitative", "title": "Materials", "stack": "zero", "axis": {"tickMinStep": 1}},
            "detail": {"field": "point_id", "type": "nominal"},
            "color": {"field": "evaluation", "type": "nominal", "title": "Source evaluation",
                "scale": {"domain": ["Negative", "Neutral", "Positive"], "range": ["#b45353", "#94a3b8", "#25806c"]}},
            "tooltip": [{"field": "month_label", "title": "Period"}, {"field": "product"}, {"field": "speaker"}, {"field": "evaluation"}, {"field": "count"}],
        }}, "config": spec["config"]}


def sample_count_spec(points, time_grain):
    totals = {}
    for row in chart_rows(points):
        key = (row["period"], row["product"])
        totals[key] = totals.get(key, 0) + row["n"]
    return {"data": {"values": [{"period": p, "product": product, "n": n} for (p, product), n in totals.items()]},
        "height": 130, "autosize": {"type": "fit-x", "contains": "padding"}, "mark": {"type": "bar", "size": 8}, "encoding": {
            "x": chart_spec([], time_grain)["encoding"]["x"],
            "y": {"field": "n", "type": "quantitative", "title": "Materials", "stack": "zero", "axis": {"tickMinStep": 1}},
            "color": {"field": "product", "type": "nominal", "scale": product_colors(), "legend": None},
            "tooltip": [{"field": "period", "title": "Period"}, {"field": "product"}, {"field": "n"}],
        }, "config": {"view": {"stroke": None}}}


def source_body_label(row):
    if row.item.text is None:
        return "Body unavailable in this loaded snapshot; quotation support cannot be established"
    if row.internal_record.body_status != "ok":
        return "Source body hash mismatch; quotations are excluded from evidence scoring"
    return {"pubmed": "Hash-verified PubMed abstract (not the full article)",
            "news": "Provided headline and news snippet (not the full article)",
            "fda_event": "Provided structured spontaneous-report fields",
            "fda_label": "Provided prescribing-information text",
            "fda_notice": "Provided FDA announcement text",
            "press_release": "Provided company announcement text",
            "ctgov": "Provided trial-registry text"}[row.item.source]


def speaker_basis(row, speaker):
    from pipeline.parse import source_speaker
    expected = source_speaker(row.item.source, row.item.text)
    if row.item.source == "fda_event":
        match = re.search(r"Reporter: ([^.]+)\.", row.item.text or "")
        field = match.group(0) if match else "Reporter qualification is absent from this source snapshot."
        if expected is None:
            return "Unknown / unverified", field + f" Frozen model label: {speaker}; it is not independently confirmed."
        return ("Reporter metadata matches" if expected == speaker else "Attribution requires review",
                field + f" The official convention maps this field to {expected}. A reporter qualification is not medical confirmation of the event.")
    if expected is not None:
        return ("Source convention matches" if expected == speaker else "Attribution requires review",
                f"The official labeling convention assigns {row.item.source} statements to {expected}. Verify the original claim and named source when relevant.")
    return "Unknown / unverified", f"{speaker.title()} is the model-assigned voice for this quotation. The news channel alone does not verify the speaker; inspect the surrounding attribution."


def selected_point_id(event) -> str | None:
    selection = event.get("selection", {}) if hasattr(event, "get") else {}
    picks = selection.get("evidence_pick", [])
    return picks[0].get("point_id") if picks and isinstance(picks[0], dict) else None


def file_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_manifest(repo: Path, predictions_path: Path | None, items_path: Path) -> dict:
    if not predictions_path or not predictions_path.is_file():
        return {}
    path = repo / "runs" / predictions_path.stem / "manifest.json"
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text())
        scoring = raw.get("data_scoring", {})
        raw["prediction_hash_verified"] = scoring.get("predictions_sha256") == file_sha(predictions_path)
        expected = raw.get("code_config", {}).get("items_sha256") or scoring.get("items_sha256")
        raw["input_hash_verified"] = expected == file_sha(items_path)
        return raw
    except (ValueError, OSError):
        return {}


def load_reviews(path: Path) -> dict:
    from app.review_ledger import load_reviews as read
    return read(path)


def save_review(path: Path, key: str, note: dict, *, expected_revision=None,
                actor="Local analyst", role="analyst") -> dict:
    from app.review_ledger import save_review as write
    # Backward-compatible callers may omit the token. Interactive editors submit
    # the revision they actually loaded, so stale local edits are rejected.
    if expected_revision is None:
        expected_revision = load_reviews(path).get(key, {}).get("revision", 0)
    return write(path, key, note, expected_revision=expected_revision, actor=actor, role=role)


def briefing_markdown(notes: dict) -> str:
    from app.review_ledger import briefing_markdown as export
    return export(notes)
