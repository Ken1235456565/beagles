import pytest

from cite import CitationError, check_span, locate, sentence_bounds, slice_span

TEXT = "Osimertinib prolonged PFS. ILD occurred in 3% of patients… More data needed."


def test_slice_by_offsets_is_exact():
    s, e = locate(TEXT, "prolonged PFS")
    assert slice_span(TEXT, s, e) == "prolonged PFS"


def test_case_must_match():
    assert locate(TEXT, "Prolonged PFS") is None


def test_no_cross_sentence():
    with pytest.raises(CitationError):
        check_span(TEXT, "PFS. ILD occurred")


def test_no_ellipsis():
    with pytest.raises(CitationError):
        check_span(TEXT, "patients… More")


def test_no_normalization_of_whitespace():
    with pytest.raises(CitationError):
        check_span("grade  3 rash", "grade 3 rash")


def test_bad_offsets():
    with pytest.raises(CitationError):
        slice_span(TEXT, 5, 500)


# A-002 / MR 07: abbreviations do not end a sentence; real sentence ends still do.
@pytest.mark.parametrize("text,n", [
    ("Osimertinib vs. placebo improved PFS. OS was immature.", 2),
    ("Approved in the U.S. Food and Drug Administration review. Next.", 2),
    ("Dr. Smith and Drs. Lee reported. Next.", 2),
    ("Smith et al. Reported results. Next.", 2),
    ("Trial No. 3 enrolled 500. Next.", 2),
    ("He said No. The trial stopped.", 2),          # "No." before a capital word is an answer, not "number"
    ("See Fig. 2 for details. Next.", 2),
    ("Benefit seen (e.g. EGFR L858R) in all. Next.", 2),
    ("AstraZeneca Inc. Announced data. Next.", 2),
    ("Results were good. Data from Inc. follow.", 2),
    ("The al. Next part.", 2),                      # bare "al." without "et" still splits
])
def test_abbreviation_aware_sentence_bounds(text, n):
    b = sentence_bounds(text)
    assert len(b) == n, [text[s:e] for s, e in b]


def test_quote_across_abbreviation_is_one_sentence():
    t = "Osimertinib vs. Placebo improved PFS in the U.S. Cohort. ILD was rare."
    check_span(t, "Osimertinib vs. Placebo improved PFS in the U.S. Cohort.")
    with pytest.raises(CitationError):
        check_span(t, "Cohort. ILD")
