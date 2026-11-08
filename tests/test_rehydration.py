import hashlib
import random
import unicodedata

import pytest

from s2d import rehydration as R
from s2d.io import REPO


def _h(t: str) -> str:
    return hashlib.sha256(t.encode()).hexdigest()


def _row(iid, text=None, sha=None, source="pubmed", **kw):
    return {"item_id": iid, "source": source, "source_id": iid, "url": "u", "published": "2025-01-01",
            "product": "A", "title": "t", "text": text, "text_sha256": sha or _h(f"labelled {iid}"), **kw}


ORIG = [_row("P1"), _row("P2"), _row("P3"), _row("N1", text="news text", sha=_h("news text"), source="news")]


def _snapshot():
    return [_row("P1", text="labelled P1"),                         # matches
            _row("P2", text="revised abstract P2", sha=_row("P2")["text_sha256"]),   # fetched, hash differs
            _row("P3"),                                             # fetch failed
            _row("N1", text="news text", sha=_h("news text"), source="news")]


def test_three_classes():
    c = R.classify("x", ORIG, _snapshot())
    assert c.needed == ["P1", "P2", "P3"]
    assert c.by_status == {"ok": ["P1"], "hash_mismatch": ["P2"], "missing": ["P3"]}
    assert c.problems == []


def test_body_status_per_row():
    assert R.body_status(_row("P1", text="labelled P1")) == "ok"
    assert R.body_status(_row("P1", text="labelled P1 ")) == "hash_mismatch"   # no whitespace normalization
    assert R.body_status(_row("P1")) == "missing"


def test_no_unicode_normalization():
    nfc = "café"
    nfd = unicodedata.normalize("NFD", nfc)
    assert R.body_status(_row("P1", text=nfd, sha=_h(nfc))) == "hash_mismatch"


def test_no_snapshot_means_all_missing():
    c = R.classify("x", ORIG, None)
    assert c.by_status["missing"] == ["P1", "P2", "P3"] and c.by_status["ok"] == []


@pytest.mark.parametrize("mutate,needle", [
    (lambda s: s[0].update(title="changed"), "fields other than text"),
    (lambda s: s[3].update(text="rewritten news"), "had original text"),
    (lambda s: s.pop(), "IDs differ"),
    (lambda s: s.append(dict(s[0])), "duplicate"),
])
def test_snapshot_drift_reported(mutate, needle):
    snap = _snapshot()
    mutate(snap)
    assert any(needle in p for p in R.classify("x", ORIG, snap).problems)


def test_classification_is_deterministic_and_order_independent():
    a = R.classify("x", ORIG, _snapshot())
    rnd = random.Random(7)
    o, s = list(ORIG), _snapshot()
    rnd.shuffle(o), rnd.shuffle(s)
    b = R.classify("x", o, s)
    assert (a.needed, a.by_status) == (b.needed, b.by_status)
    hashes = {"f.jsonl": "abc"}
    assert R.build_report([a], hashes) == R.build_report([b], hashes)


def test_repo_missing_text_counts_add_up_without_snapshot(tmp_path):
    """Originals only (no snapshot): in-repo needed = 17 + 104 + 896, + 9 holdout receipt = 1,026."""
    classes = R.classify_repo(tmp_path / "none")
    assert [len(c.needed) for c in classes] == [17, 104, 896]
    assert sum(len(c.needed) for c in classes) + R.HOLDOUT_MISSING_TEXT_RECEIPT == R.EXPECTED_MISSING_TOTAL
    assert "总计与预期 1026 一致" in R.build_report(classes, R.snapshot_hashes(tmp_path / "none"))


def test_committed_report_matches_local_snapshot():
    rdir = REPO / "data/rehydrated"
    if not (rdir / "unlabeled.full.jsonl").exists():
        pytest.skip("no local rehydrated snapshot on this machine (gitignored); report check runs where it exists")
    report = R.build_report(R.classify_repo(rdir), R.snapshot_hashes(rdir))
    assert (REPO / "docs/reports/data-integrity-rehydration.md").read_text(encoding="utf-8") == report
    statuses = R.body_status_map(rdir)
    assert len(statuses) == 39 + 240 + 1733
