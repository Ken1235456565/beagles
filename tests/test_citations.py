"""MR 07: citations validated against MR 05 internal records (sentence IDs + original-text offsets)."""
import hashlib

import pytest

from cite import (
    check_prediction, citation_display, citation_error_state, scorer_normalize, validate_citation, validate_quote,
)
from s2d import ingest as I
from s2d.io import REPO, read_jsonl
from s2d.models import ASPECTS, Prediction
from s2d.records import InternalRecord, Sentence

TEXT = ("Osimertinib prolonged PFS versus placebo. ILD occurred in 3% of patients. "
        "Dr. Lee et al. reported No. 2 trial results vs. chemotherapy in the U.S. population.")


def _rec(text=TEXT, iid="X-1", **kw):
    row = {"item_id": iid, "source": "news", "source_id": iid, "url": "https://example.org/a", "published": "2025-03-04",
           "product": "A", "title": "Title", "text": text,
           "text_sha256": hashlib.sha256((text or "x").encode()).hexdigest()}
    row.update(kw)
    return I.to_record(row, "dev_subset")


def _sid(rec, i):
    return rec.sentences[i].sid


def test_sentence_ids_are_what_we_expect():
    rec = _rec()
    assert [s.text for s in rec.sentences] == [
        "Osimertinib prolonged PFS versus placebo.", "ILD occurred in 3% of patients.",
        "Dr. Lee et al. reported No. 2 trial results vs. chemotherapy in the U.S. population."]


@pytest.mark.parametrize("i,quote", [(0, "prolonged PFS"), (0, "Osimertinib prolonged PFS versus placebo."),
                                     (1, "3% of patients"), (2, "Dr. Lee et al. reported No. 2 trial"),
                                     (2, "results vs. chemotherapy in the U.S. population")])
def test_contiguous_quote_in_sentence_passes_and_equals_original_slice(i, quote):
    rec = _rec()
    c = validate_citation(rec, _sid(rec, i), quote)
    assert c.ok and c.reason is None and c.sentence_id == _sid(rec, i)
    assert c.span == rec.text[c.start:c.end] == quote
    assert rec.sentences[i].start <= c.start < c.end <= rec.sentences[i].end
    assert validate_quote(rec, quote) == c


@pytest.mark.parametrize("sid", ["X-1#s999", "X-2#s000", "", "X-1#s0"])
def test_unknown_sentence_id_rejected(sid):
    c = validate_citation(_rec(), sid, "prolonged PFS")
    assert (c.status, c.reason) == ("invalid", "unknown_sentence_id")


def test_cross_sentence_quote_rejected():
    rec = _rec()
    q = "versus placebo. ILD occurred"
    assert q in rec.text
    for sid in (_sid(rec, 0), _sid(rec, 1)):
        assert (validate_citation(rec, sid, q).status, validate_citation(rec, sid, q).reason) == \
            ("invalid", "outside_sentence")
    assert validate_quote(rec, q).reason == "outside_sentence"


def test_quote_from_another_sentence_rejected_for_given_id():
    rec = _rec()
    c = validate_citation(rec, _sid(rec, 0), "ILD occurred")
    assert (c.status, c.reason) == ("invalid", "outside_sentence")


@pytest.mark.parametrize("q", ["prolonged … placebo", "prolonged ... placebo", "Osimertinib prolonged PFS…",
                               "ILD occurred..."])
def test_ellipsis_rejected(q):
    rec = _rec()
    assert validate_citation(rec, _sid(rec, 0), q).reason == "ellipsis"
    assert validate_quote(rec, q).reason == "ellipsis"


def test_ellipsis_in_source_sentence_never_citable():
    rec = _rec("Removed text: … dosing table. Added text: new dose.")
    assert validate_quote(rec, "Removed text: … dosing table.").reason == "ellipsis"
    assert validate_quote(rec, "Added text: new dose.").ok


@pytest.mark.parametrize("q", ["Osimertinib PFS", "prolonged placebo", "Osimertinib prolonged PFS ILD occurred",
                               "PFS versus placebo 3% of patients"])
def test_spliced_fragments_rejected(q):
    rec = _rec()
    assert validate_quote(rec, q).reason == "not_verbatim"
    assert validate_citation(rec, _sid(rec, 0), q).status == "invalid"


@pytest.mark.parametrize("q,reason", [("Prolonged PFS", "not_verbatim"), ("prolonged  PFS", "not_verbatim"),
                                      (" prolonged PFS", "edge_whitespace"), ("", "empty"), (None, "empty")])
def test_no_normalization_accepted(q, reason):
    rec = _rec()
    assert validate_quote(rec, q).reason == reason


def test_missing_body_is_unverifiable_not_valid():
    rec = _rec(text=None, source="pubmed")
    assert rec.body_status == "missing"
    for c in (validate_quote(rec, "prolonged PFS"), validate_citation(rec, "X-1#s000", "prolonged PFS")):
        assert (c.status, c.reason, c.ok) == ("unverifiable", "body_missing", False)


def test_hash_mismatch_is_unverifiable_even_if_quote_present():
    rec = _rec(text_sha256="0" * 64)
    assert rec.body_status == "hash_mismatch" and rec.sentences
    c = validate_citation(rec, _sid(rec, 0), "prolonged PFS")
    assert (c.status, c.reason, c.ok) == ("unverifiable", "body_hash_mismatch", False)


def test_stale_sentence_ids_rejected():
    """Sentences built by another splitter (here: whole text as one) cannot certify a cross-sentence quote."""
    good = _rec()
    stale = InternalRecord(**{**good.model_dump(), "sentences": [Sentence(sid="X-1#s000", start=0, end=len(TEXT),
                                                                          text=TEXT)]})
    c = validate_citation(stale, "X-1#s000", "versus placebo. ILD occurred")
    assert (c.status, c.reason) == ("invalid", "stale_sentences")


def _pred(**aspects):
    d = {"item_id": "X-1", "signal_type": "efficacy", "actionable": "yes", **{a: None for a in ASPECTS}}
    for a, span in aspects.items():
        d[a] = {"polarity": 1, "speaker": "company", "span": span}
    return Prediction.model_validate(d)


def test_check_prediction_nulls_failed_aspects_and_records_error_state():
    rec = _rec()
    pred = _pred(efficacy="prolonged PFS", safety="ILD occurred in 3% of patients",
                 convenience="versus placebo. ILD occurred", evidence_quality="Osimertinib PFS")
    out, checks = check_prediction(rec, pred)
    assert out.efficacy.span == "prolonged PFS" and out.safety.span == "ILD occurred in 3% of patients"
    assert out.convenience is None and out.evidence_quality is None and out.access_cost is None
    assert set(checks) == {"efficacy", "safety", "convenience", "evidence_quality"}
    assert citation_error_state(checks) == \
        "citation:convenience=invalid/outside_sentence,evidence_quality=invalid/not_verbatim"
    line = out.to_line()                                   # submission keeps only official fields
    assert set(line) == {"item_id", "signal_type", "actionable", *ASPECTS}
    assert all(v is None or set(v) == {"polarity", "speaker", "span"} for k, v in line.items() if k in ASPECTS)


def test_check_prediction_all_valid_has_no_error_state():
    out, checks = check_prediction(_rec(), _pred(efficacy="prolonged PFS"))
    assert out == _pred(efficacy="prolonged PFS") and citation_error_state(checks) is None


def test_check_prediction_unverifiable_body_drops_every_aspect():
    out, checks = check_prediction(_rec(text=None, source="pubmed"), _pred(efficacy="prolonged PFS"))
    assert out.efficacy is None and checks["efficacy"].status == "unverifiable"
    assert citation_error_state(checks) == "citation:efficacy=unverifiable/body_missing"


def test_check_prediction_item_mismatch_raises():
    with pytest.raises(ValueError):
        check_prediction(_rec(iid="X-2"), _pred(efficacy="prolonged PFS"))


def test_scorer_normalization_is_local_only():
    rec = _rec()
    out, _ = check_prediction(rec, _pred(efficacy="Osimertinib prolonged PFS"))
    assert out.efficacy.span == "Osimertinib prolonged PFS"              # submitted span keeps case
    assert scorer_normalize(out.efficacy.span) == "osimertinib prolonged pfs"
    assert scorer_normalize("  A\n B ") == "a b" and scorer_normalize(None) == ""


def test_display_fields_only_when_source_provides_them():
    assert citation_display(_rec()) == {"title": "Title", "url": "https://example.org/a"}
    assert citation_display(_rec(), page="p. 4") == {"title": "Title", "url": "https://example.org/a", "page": "p. 4"}
    assert citation_display(_rec(url="", title="")) == {}


def test_dev_gold_spans_with_text_all_validate():
    """Every in-repo dev gold span whose item text is present passes and equals the original slice."""
    n = 0
    for row in read_jsonl(REPO / "data/dev_subset.jsonl"):
        rec = I.to_record(row, "dev_subset")
        for a in ASPECTS:
            g = row.get(a)
            if not g:
                continue
            c = validate_quote(rec, g["span"])
            if rec.body_status != "ok":
                assert c.status == "unverifiable"
                continue
            assert c.ok, (row["item_id"], a, c)
            assert c.span == g["span"] == rec.text[c.start:c.end]
            n += 1
    assert n > 0


# ---------- MR 14: re-location inside the named sentence ----------
from pipeline.parse import cite_aspects, relocate  # noqa: E402

RTEXT = ("TAGRISSO® (osimertinib) showed “sustained” benefit in  LAURA. "
         "Grade 3 rash was rare. Grade 3 rash was rare and grade 3 rash was manageable.")


@pytest.mark.parametrize("quote,expected", [
    ("TAGRISSO (osimertinib) showed", "TAGRISSO® (osimertinib) showed"),          # dropped (R)
    ('showed "sustained" benefit', "showed “sustained” benefit"),          # straight quotes
    ("benefit in LAURA", "benefit in  LAURA"),                                       # collapsed whitespace
    ("showed 'sustained' benefit", "showed “sustained” benefit"),          # single for double quotes
])
def test_relocated_quote_is_original_slice_and_passes_mr07(quote, expected):
    rec = _rec(RTEXT)
    sid = _sid(rec, 0)
    assert validate_citation(rec, sid, quote).reason == "not_verbatim"
    c = relocate(rec, sid, quote)
    assert c.ok and c.reason == "relocated" and c.span == expected == rec.text[c.start:c.end]
    again = validate_citation(rec, sid, c.span)                      # the MR 07 check on the relocated span
    assert again.ok and (again.start, again.end) == (c.start, c.end)


def test_relocation_fails_when_not_unique():
    rec = _rec(RTEXT)
    assert relocate(rec, _sid(rec, 2), "3  rash") is None            # folds to two hits in that sentence


@pytest.mark.parametrize("quote", ["rash was rare in LAURA", "tagrisso (osimertinib) showed", ""])
def test_relocation_fails_without_a_match(quote):
    rec = _rec(RTEXT)
    assert relocate(rec, _sid(rec, 0), quote) is None                 # no paraphrase, no case folding


def test_relocation_stays_inside_the_named_sentence():
    rec = _rec(RTEXT)
    assert relocate(rec, _sid(rec, 1), "TAGRISSO (osimertinib) showed") is None
    assert relocate(rec, "X-1#s999", "TAGRISSO (osimertinib) showed") is None


def test_cite_aspects_relocates_and_nulls_ambiguous():
    rec = _rec(RTEXT)
    pred = Prediction.model_validate({
        "item_id": "X-1", "signal_type": "efficacy", "actionable": "no",
        "efficacy": {"polarity": 1, "speaker": "media", "span": "TAGRISSO (osimertinib) showed"},
        "safety": {"polarity": -1, "speaker": "media", "span": "3  rash"},
        "convenience": None, "access_cost": None, "evidence_quality": None})
    out, checks = cite_aspects(rec, pred, {"efficacy": "s000", "safety": "s002"})
    assert out.efficacy.span == "TAGRISSO® (osimertinib) showed" and checks["efficacy"].reason == "relocated"
    assert out.safety is None and checks["safety"].reason == "not_verbatim"
    assert citation_error_state(checks) == "citation:safety=invalid/not_verbatim"
