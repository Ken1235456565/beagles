import hashlib
import random

import pytest
from pydantic import ValidationError

from cite import check_span, sentence_bounds
from s2d import ingest as I
from s2d.io import REPO
from s2d.records import InternalRecord


def _h(t):
    return hashlib.sha256(t.encode()).hexdigest()


def _row(iid="X-1", text="Osimertinib prolonged PFS. Rash was common.", source="news", **kw):
    r = {"item_id": iid, "source": source, "source_id": iid, "url": "u", "published": "2025-03-04",
         "product": "A", "title": "t", "text": text, "text_sha256": _h(text) if text is not None else _h("x")}
    r.update(kw)
    return r


EDGE_TEXTS = {
    "abbreviation": "Osimertinib vs. placebo was compared by Dr. Lee et al. in the U.S. trial. ORR was 80%.",
    "list": "Key findings: 1. PFS improved. 2. OS immature. (3) Rash in 40% of patients.",
    "newline": "First line.\nSecond line after newline.\n\nThird after blank line.",
    "non_ascii": "Grade ≥3 rash occurred in 12% — mostly in Japan (東京). Median PFS was 18·9 months. Ünchanged.",
    "padding": "  Leading space. Trailing space.  ",
    "single": "No terminal punctuation here",
}


@pytest.mark.parametrize("name", sorted(EDGE_TEXTS))
def test_sentence_offsets_slice_the_raw_text(name):
    text = EDGE_TEXTS[name]
    rec = I.to_record(_row(text=text), "dev_subset")
    assert rec.text == text                                   # raw text never rewritten
    assert rec.sentences, name
    bounds = sentence_bounds(text)
    for s in rec.sentences:
        assert text[s.start:s.end] == s.text and s.text == s.text.strip()
        assert any(b0 <= s.start and s.end <= b1 for b0, b1 in bounds)   # same splitter as the citation check
        check_span(text, s.text)                                 # a whole sentence is a valid citation
    covered = "".join(s.text for s in rec.sentences)
    assert "".join(covered.split()) == "".join(text.split())     # no characters lost or duplicated
    assert [s.start for s in rec.sentences] == sorted(s.start for s in rec.sentences)


def test_sentence_ids_stable_and_order_independent():
    rows = [("dev_subset", _row(f"X-{i}", text=EDGE_TEXTS[k])) for i, k in enumerate(sorted(EDGE_TEXTS))]
    a = {r.item_id: r.model_dump() for r in I.ingest(rows)}
    shuffled = rows[:]
    random.Random(3).shuffle(shuffled)
    b = {r.item_id: r.model_dump() for r in I.ingest(shuffled)}
    assert a == b
    first = a["X-0"]["sentences"][0]
    assert first["sid"] == "X-0#s000"


def test_missing_body_has_no_sentences():
    rec = I.to_record(_row(text=None, source="pubmed"), "test_inputs")
    assert rec.body_status == "missing" and rec.sentences == [] and rec.error_state == "body_missing"
    assert rec.score_text is None


def test_hash_mismatch_keeps_sentences_and_state():
    rec = I.to_record(_row(text="Revised abstract. Two sentences.", source="pubmed", text_sha256=_h("other")),
                      "unlabeled")
    assert rec.body_status == "hash_mismatch" and len(rec.sentences) == 2
    assert rec.error_state == "body_hash_mismatch"


@pytest.mark.parametrize("pub", [None, "", "2025/03/04", "March 2025"])
def test_unknown_date_not_guessed(pub):
    rec = I.to_record(_row(published=pub), "dev_subset")
    assert rec.published is None and rec.date_known is False
    dist = I.date_distribution([rec, I.to_record(_row("X-2"), "dev_subset")])
    assert dist["dev_subset"] == {"unknown": 1, "2025-03": 1}


def test_score_text_separate_from_raw():
    rec = I.to_record(_row(text="Osimertinib  PROLONGED\tPFS."), "dev_subset")
    assert rec.text == "Osimertinib  PROLONGED\tPFS."
    assert rec.score_text == "osimertinib prolonged pfs."


def test_dedupe_key_rule():
    same_text_news = [_row("N-1", text="Same story."), _row("N-2", text="Same story.")]
    assert I.dedupe_key(same_text_news[0]) == I.dedupe_key(same_text_news[1])
    assert I.dedupe_key(_row("N-3", text="Same story.", source="press_release")) != I.dedupe_key(same_text_news[0])
    faers = [_row("F-1", text="Reactions: Rash.", source="fda_event"),
             _row("F-2", text="Reactions: Rash.", source="fda_event")]
    assert I.dedupe_key(faers[0]) != I.dedupe_key(faers[1])     # separate safety reports count separately


def test_record_rejects_inconsistent_sentences():
    rec = I.to_record(_row(), "dev_subset").model_dump()
    bad = dict(rec, sentences=[dict(rec["sentences"][0], end=rec["sentences"][0]["end"] - 1)])
    with pytest.raises(ValidationError):
        InternalRecord.model_validate(bad)
    with pytest.raises(ValidationError):
        InternalRecord.model_validate(dict(rec, body_status="missing"))
    with pytest.raises(ValidationError):
        InternalRecord.model_validate(dict(rec, signal_type="efficacy"))     # no scored fields in records


def test_duplicate_ids_rejected():
    with pytest.raises(ValueError):
        I.ingest([("dev_subset", _row()), ("test_inputs", _row())])


def test_repo_ingest_and_committed_date_report(tmp_path):
    """Originals only (works on every machine): 2,012 unique records, PubMed bodies missing, no duplicate groups
    under DEDUPE-001, and the committed date report is current (dates come from the originals)."""
    recs = I.ingest(I.load_rows(tmp_path / "no-snapshot"))
    assert len(recs) == 39 + 240 + 1733
    assert sum(r.body_status == "missing" for r in recs) == 17 + 104 + 896
    keys = [r.dedupe_key for r in recs]
    assert len(keys) == len(set(keys))
    assert all(r.date_known for r in recs)
    report = (REPO / "docs/reports/date-distribution.md").read_text(encoding="utf-8")
    assert report == I.date_report(recs)


def test_source_ellipsis_sentence_kept_but_not_citable_whole():
    """Label diffs contain "…" in the source (160 sentences in the corpus). The sentence is kept with exact offsets;
    citing it whole is invalid (ellipsis rule), sub-spans without the ellipsis stay valid."""
    from cite import CitationError
    text = "Laboratory… Removed text: Select abnormalities worsened. Rash was common."
    rec = I.to_record(_row(text=text), "dev_subset")
    first = rec.sentences[0]
    assert "…" in first.text and text[first.start:first.end] == first.text
    with pytest.raises(CitationError):
        check_span(text, first.text)
    check_span(text, "Select abnormalities worsened")
