"""MR 17: build insight cards only from validated, attributable evidence."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import re
from typing import Iterable

from cite import citation_display, validate_quote
from s2d.models import ASPECTS, Prediction
from s2d.records import InternalRecord

CONFIDENCE_DISCLAIMER = "Evidence sufficiency, not a calibrated probability or model accuracy"

_PRODUCTS = {
    "A": "Tagrisso (osimertinib)",
    "B": "Rybrevant / Lazcluze",
    "both": "Tagrisso and Rybrevant / Lazcluze",
}
_SOURCES = {
    "fda_event": "Spontaneous adverse event report",
    "fda_label": "FDA label extract",
    "fda_notice": "FDA notice",
    "pubmed": "Published research",
    "ctgov": "Trial registry record",
    "press_release": "Company release",
    "news": "News report",
}
_ASPECT_LABELS = {
    "efficacy": "efficacy",
    "safety": "safety",
    "convenience": "treatment administration",
    "access_cost": "access and reimbursement",
    "evidence_quality": "evidence quality",
}


@dataclass(frozen=True, slots=True)
class CardCitation:
    item_id: str
    aspect: str
    polarity: int
    speaker: str
    sentence_id: str
    quote: str
    start: int
    end: int
    source: dict[str, str]


@dataclass(frozen=True, slots=True)
class InsightCard:
    item_id: str
    product: str
    published: str | None
    headline: str
    signal_type: str
    why_it_matters: str
    citations: tuple[CardCitation, ...]
    confidence: str
    # Presentation-only fields; the scored Prediction contract is unchanged.
    source_type: str = ""
    source_statement: str = ""
    interpretation: str = ""
    limitations: tuple[str, ...] = ()
    review_required: bool = False
    quality_reason: str = ""

    def to_dict(self) -> dict:
        """Return the separate internal card structure, never a scored record."""

        return asdict(self)


@dataclass(frozen=True, slots=True)
class CardIssue:
    item_id: str
    aspect: str
    reason: str


@dataclass(frozen=True, slots=True)
class CardReport:
    cards: tuple[InsightCard, ...]
    insufficient_evidence_ids: tuple[str, ...]
    ignored_duplicate_item_ids: tuple[str, ...]
    issues: tuple[CardIssue, ...]
    # CARDS-NONE-001: signal_type="none" materials get no card; appended field.
    no_signal_ids: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        return asdict(self)


def _index(rows: Iterable, label: str) -> dict[str, object]:
    result: dict[str, object] = {}
    duplicates: set[str] = set()
    for row in rows:
        if row.item_id in result:
            duplicates.add(row.item_id)
        result[row.item_id] = row
    if duplicates:
        raise ValueError(f"duplicate {label} item_ids: {sorted(duplicates)}")
    return result


def _pairs(
    records: dict[str, InternalRecord], predictions: dict[str, Prediction]
) -> tuple[list[tuple[InternalRecord, Prediction]], tuple[str, ...]]:
    extra = sorted(set(predictions) - set(records))
    if extra:
        raise ValueError(f"predictions without internal records: {extra}")
    groups: dict[str, list[tuple[InternalRecord, Prediction]]] = {}
    for item_id in sorted(set(records) & set(predictions)):
        record = records[item_id]
        groups.setdefault(record.dedupe_key, []).append((record, predictions[item_id]))
    chosen: list[tuple[InternalRecord, Prediction]] = []
    ignored: list[str] = []
    for members in groups.values():
        # A-004 #1: smallest item_id with a valid citation; else smallest item_id (B-001 #3).
        pick = next((m for m in members if _valid_citations(*m)[0]), members[0])
        chosen.append(pick)
        ignored.extend(r.item_id for r, _ in members if r is not pick[0])
    return chosen, tuple(sorted(ignored))


def _confidence(n_citations: int) -> str:
    # A card represents one material: extra aspect quotes are not corroboration.
    noun = "citation" if n_citations == 1 else "citations"
    return (
        f"Single source ({n_citations} validated {noun}; independent corroboration not established). "
        f"{CONFIDENCE_DISCLAIMER}."
    )


def _product_name(record: InternalRecord, aspect: str = "") -> str:
    if record.source == "fda_event":
        suspect = re.search(r"Suspect product:\s*([^.;\n]+)", record.text or "", re.I)
        if suspect:
            return suspect.group(1).strip()
    # An administration announcement may recap efficacy or safety from another
    # regimen. Its title alone cannot assign those outcomes to a formulation.
    if aspect == "convenience" and re.search(r"rybrevant\s+faspro", record.title, re.I):
        return "Rybrevant Faspro"
    return _PRODUCTS[record.product]


def _context(record: InternalRecord, citation: CardCitation) -> str:
    return next(
        (sentence.text for sentence in record.sentences if sentence.sid == citation.sentence_id),
        citation.quote,
    )


def _quality_reasons(record: InternalRecord, citations: list[CardCitation]) -> list[str]:
    reasons: list[str] = []
    if record.source == "fda_event":
        reasons.append("A single spontaneous report requires clinical and reporting context.")
    for citation in citations:
        quote = citation.quote.strip()
        context = _context(record, citation)
        if re.match(r"(?:permanently\s+)?(?:discontinue|withhold|interrupt)\b", quote, re.I):
            reasons.append("A treatment-management instruction needs its full indication and conditions.")
        numbers = re.findall(r"\b\d+(?:\.\d+)?\b", quote)
        table_header = re.search(r"\b(?:laboratory abnormalities|postmarketing)\b", quote, re.I)
        clause = re.search(
            r"\b(?:is|are|was|were|showed|reported|reduced|improved|demonstrated|compared|versus|varied)\b",
            quote,
            re.I,
        )
        if (len(numbers) >= 3 or table_header) and not clause:
            reasons.append("The extract may be a table fragment; recover headings, denominators and context.")
        if len(quote.split()) < 4 and len(context.split()) < 6:
            reasons.append("A short phrase alone does not establish a clinical conclusion.")
    return list(dict.fromkeys(reasons))


def _headline(record: InternalRecord, primary: CardCitation, review_required: bool) -> str:
    product = _product_name(record, primary.aspect)
    source = "News coverage" if record.source == "news" else _SOURCES[record.source]
    quote = primary.quote
    if record.source == "fda_event":
        event = f'"{quote}"' if len(quote) <= 110 else "multiple adverse events"
        return f"A single adverse event report lists {event} with {product}; review required"
    if review_required:
        return f"{source} contains a {_ASPECT_LABELS[primary.aspect]} extract for {product} that needs review"
    if primary.aspect == "convenience":
        if re.search(r"(?:reduc\w*|short\w*)\b.*\b(?:administration|time)|administration time.*\b(?:hours|minutes)", quote, re.I):
            return f"{source} reports shorter administration time; verify the formulation and regimen"
        if re.search(r"(?:switch|dosing|regimen|every \d)", quote, re.I):
            return f"{source} describes dosing schedule options; verify the eligible formulation and population"
    if primary.aspect == "efficacy":
        finding = "an overall-survival finding" if re.search(r"\boverall survival\b|\bOS\b", quote, re.I) else "an efficacy finding"
        return f"{source} reports {finding} in {product} material; verify the regimen"
    elif primary.aspect == "safety":
        finding = "a safety concern" if primary.polarity < 0 else "safety findings"
        return f"{source} reports {finding} in {product} material; verify the regimen"
    elif primary.aspect == "evidence_quality" and primary.polarity < 0:
        finding = "an evidence limitation"
    else:
        finding = f"{_ASPECT_LABELS[primary.aspect]} findings"
    return f"{source} reports {finding} for {product}"


def _interpretation(record: InternalRecord, primary: CardCitation) -> str:
    if record.source == "fda_event":
        return (
            "For the weekly Medical Affairs review, retrieve the full report and check for other "
            "independent evidence before deciding whether this event warrants a focused safety review."
        )
    product = _product_name(record, primary.aspect)
    return {
        "efficacy": (
            f"This efficacy finding is a candidate for the {product} evidence brief. "
            "Before updating it, verify the endpoint, comparator, mutation subtype, "
            "treatment line and follow-up against the population under review."
        ),
        "safety": (
            f"This finding raises a monitoring or patient-support question for {product}. "
            "Check the event definition, severity, denominator and management requirements to decide "
            "whether the medical team should revisit monitoring or patient-support questions."
        ),
        "convenience": (
            "The source's administration claim is relevant to patient visits and infusion capacity. "
            "Check administration time, visit frequency, observation and preparation requirements before "
            "estimating the burden on patients and infusion teams. Administration time alone is not total visit time."
        ),
        "access_cost": (
            f"The reported access finding could change which patients can obtain {product} in the stated setting. "
            "Verify jurisdiction, eligibility and reimbursement conditions before treating the reported "
            "access change as applicable to US patients."
        ),
        "evidence_quality": (
            f"The reported evidence-quality finding affects how the team should assess claims about {product}. "
            "Review study design, maturity and missing results before deciding how much weight this "
            "source should carry in the team's evidence brief."
        ),
    }[primary.aspect]


def _limitations(record: InternalRecord) -> tuple[str, ...]:
    specific = {
        "fda_event": (
            "A spontaneous report does not establish causality, incidence, or comparative safety. "
            "The suspected product and reported event may have other explanations."
        ),
        "fda_label": (
            "A label extract requires the full section and eligible population; an apparent text change "
            "does not by itself establish a newly identified clinical risk or benefit."
        ),
        "fda_notice": "Check the authorized indication and conditions in the full FDA notice and current label.",
        "pubmed": "An abstract may omit design details, absolute event rates and subgroup limitations. An extract may refer to background results from a different study; verify the original study and regimen.",
        "ctgov": (
            "A registry entry describes trial status or plans; it does not establish treatment outcomes "
            "unless results are explicitly reported."
        ),
        "press_release": (
            "This is a company statement. Verify the underlying study or regulatory document; "
            "republication is not independent corroboration."
        ),
        "news": (
            "This is secondary reporting. Verify the underlying study or regulatory document and "
            "check whether other articles repeat the same announcement."
        ),
    }[record.source]
    limits = [specific, "One material supports this card; multiple quotations do not establish independent corroboration."]
    if re.search(r"rybrevant\s+faspro", record.title, re.I):
        limits.append(
            "A formulation name in the source title does not identify the regimen behind every efficacy "
            "or safety claim. Verify the original study, regimen and administration route for each outcome."
        )
    if record.source == "pubmed" and re.search(r"\bcase report\b", record.title, re.I):
        limits.append("A case report cannot establish incidence or comparative effectiveness in a wider population.")
    return tuple(limits)


def _valid_citations(
    record: InternalRecord, prediction: Prediction
) -> tuple[list[CardCitation], list[CardIssue]]:
    citations: list[CardCitation] = []
    issues: list[CardIssue] = []
    source = citation_display(record)
    for aspect_name in ASPECTS:
        aspect = getattr(prediction, aspect_name)
        if aspect is None:
            continue
        check = validate_quote(record, aspect.span)
        if not check.ok:
            issues.append(
                CardIssue(record.item_id, aspect_name, f"{check.status}/{check.reason}")
            )
            continue
        citations.append(
            CardCitation(
                item_id=record.item_id,
                aspect=aspect_name,
                polarity=aspect.polarity,
                speaker=aspect.speaker,
                sentence_id=check.sentence_id or "",
                quote=check.span or aspect.span,
                start=check.start if check.start is not None else -1,
                end=check.end if check.end is not None else -1,
                source=source,
            )
        )
    return citations, issues


def generate_cards(
    records: Iterable[InternalRecord], predictions: Iterable[Prediction]
) -> CardReport:
    """Generate at most one evidence-bound card per deduplicated material."""

    record_by_id = _index(records, "record")
    prediction_by_id = _index(predictions, "prediction")
    pairs, ignored = _pairs(record_by_id, prediction_by_id)
    cards: list[InsightCard] = []
    insufficient: list[str] = []
    no_signal: list[str] = []
    issues: list[CardIssue] = []
    aspect_order = {name: index for index, name in enumerate(ASPECTS)}

    for record, prediction in pairs:
        # CARDS-NONE-001: decided after dedupe, before citation re-validation.
        if prediction.signal_type == "none":
            no_signal.append(record.item_id)
            continue
        citations, citation_issues = _valid_citations(record, prediction)
        issues.extend(citation_issues)
        if not citations:
            insufficient.append(record.item_id)
            continue
        citations.sort(key=lambda c: (-abs(c.polarity), aspect_order[c.aspect]))
        primary = citations[0]
        quality_reasons = _quality_reasons(record, citations)
        interpretation = _interpretation(record, primary)
        limitations = _limitations(record)
        source_statement = f'{_SOURCES[record.source]} states: “{_context(record, primary)}”'
        cards.append(
            InsightCard(
                item_id=record.item_id,
                product=record.product,
                published=record.published if record.date_known else None,
                headline=_headline(record, primary, bool(quality_reasons)),
                signal_type=prediction.signal_type,
                why_it_matters=interpretation,
                citations=tuple(citations),
                confidence=_confidence(len(citations)),
                source_type=record.source,
                source_statement=source_statement,
                interpretation=interpretation,
                limitations=limitations,
                review_required=bool(quality_reasons),
                quality_reason=" ".join(quality_reasons),
            )
        )

    return CardReport(
        cards=tuple(sorted(cards, key=lambda card: card.item_id)),
        insufficient_evidence_ids=tuple(sorted(insufficient)),
        ignored_duplicate_item_ids=ignored,
        issues=tuple(sorted(issues, key=lambda issue: (issue.item_id, issue.aspect))),
        no_signal_ids=tuple(sorted(no_signal)),
    )
