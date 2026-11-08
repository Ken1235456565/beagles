"""MR 02: package integrity checks — synthetic negative cases plus the real in-repo package."""
import hashlib

from s2d import integrity as I
from s2d.io import REPO


def _row(i, text="t", **kw):
    r = {"item_id": i, "source": "news", "source_id": i, "url": "u", "published": "2025-01-01",
         "product": "A", "title": "x", "text": text,
         "text_sha256": hashlib.sha256(text.encode()).hexdigest() if text else "h"}
    r.update(kw)
    return r


def _eval(cols, holdout_missing=0):
    return I.evaluate(cols, [], [], n_holdout=0, expected_holdout_missing_text=holdout_missing)


# ---- negative / boundary cases ----
def test_count_mismatch_reported():
    res = I.check_collection(I.Collection("test", "t.jsonl", [_row("A1"), _row("A2")], expected=3))
    assert any("count 2 != expected 3" in p for p in res.problems)


def test_duplicate_id_listed_with_multiplicity():
    res = I.check_collection(I.Collection("test", "t.jsonl", [_row("A1"), _row("A1"), _row("A2")], expected=3))
    assert res.duplicate_ids == [("A1", 2)]
    assert "test: duplicate item_id A1 x2" in res.problems


def test_missing_field_listed_per_item():
    bad = _row("A2")
    del bad["published"], bad["product"]
    res = I.check_collection(I.Collection("test", "t.jsonl", [_row("A1"), bad], expected=2))
    assert res.rows_missing_fields == [("A2", ["published", "product"])]
    assert any("A2 missing fields published, product" in p for p in res.problems)


def test_null_text_is_missing_text_not_missing_field():
    res = I.check_collection(I.Collection("test", "t.jsonl", [_row("P2", text=None), _row("P1", text=None)], 2))
    assert res.missing_text_ids == ["P1", "P2"] and res.problems == []


def test_text_hash_mismatch_reported():
    res = I.check_collection(I.Collection("test", "t.jsonl", [_row("A1", text_sha256="0" * 64)], 1))
    assert res.text_hash_mismatch == ["A1"]


def test_id_list_differences_listed():
    c = I.Collection("dev", "d.jsonl", [_row("A1"), _row("A3")], 2, expected_ids=["A1", "A2"])
    res = I.check_collection(c)
    assert res.missing_ids_vs_list == ["A2"] and res.extra_ids_vs_list == ["A3"]


def test_cross_collection_overlap_listed():
    a = I.Collection("dev", "d", [_row("A1"), _row("X")], 2)
    b = I.Collection("test", "t", [_row("X"), _row("B1")], 2)
    r = _eval([a, b], holdout_missing=I.EXPECTED_MISSING_TEXT)
    assert r.overlaps == [("dev", "test", ["X"])]
    assert any("overlap dev & test: X" in p for p in r.problems)


def test_missing_text_total_mismatch_reported():
    r = _eval([I.Collection("t", "t", [_row("P1", text=None)], 1)], holdout_missing=0)
    assert any("missing text: repo 1 + holdout 0 != expected 1026" in p for p in r.problems)


def test_bad_date_and_product_reported():
    rows = [_row("A1", published="2025/01/01"), _row("A2", product="C")]
    r = _eval([I.Collection("t", "t", rows, 2)], holdout_missing=I.EXPECTED_MISSING_TEXT)
    assert any("A1 published is not YYYY-MM-DD" in p for p in r.problems)
    assert any("A2 product not in" in p for p in r.problems)


def test_report_deterministic_and_order_independent():
    rows = [_row("B", text=None), _row("A", text=None), _row("C")]
    r1 = _eval([I.Collection("t", "t", rows, 3)], I.EXPECTED_MISSING_TEXT - 2)
    r2 = _eval([I.Collection("t", "t", list(reversed(rows)), 3)], I.EXPECTED_MISSING_TEXT - 2)
    assert I.build_report(r1) == I.build_report(r2)
    assert "A, B" in I.build_report(r1)


def test_id_list_hash_convention_matches_split_manifest():
    import json
    m = json.loads((REPO / "splits/split_manifest.json").read_text())
    ids = (REPO / "splits/dev_subset_ids.txt").read_text().split()
    assert I.id_list_sha256(ids) == m["dev_subset_ids_sha256"]


# ---- real package ----
def test_repo_package_passes():
    r = I.load_repo()
    assert r.problems == []
    assert [c.count for c in r.collections] == [39, I.EXPECTED_TEST, I.EXPECTED_UNLABELED]
    assert r.collections[0].count + r.n_holdout == I.EXPECTED_DEV_FULL
    assert r.missing_text_in_repo + r.expected_holdout_missing_text == I.EXPECTED_MISSING_TEXT


def test_committed_report_is_current_and_repeatable():
    first = I.build_report(I.load_repo()) + "\n"
    assert first == I.build_report(I.load_repo()) + "\n"
    assert (REPO / "docs/reports/data-integrity.md").read_text(encoding="utf-8") == first


def test_null_metadata_counts_as_missing_field():
    res = I.check_collection(I.Collection("test", "t.jsonl", [_row("A1", product=None)], 1))
    assert res.rows_missing_fields == [("A1", ["product"])]


def test_report_wording_follows_result():
    ok = I.load_repo()
    assert "ID 集合：一致" in I.build_report(ok)
    ok.extra_problems.append(I.SAMPLE_MISMATCH)
    assert "ID 集合：**不一致，见不一致项**" in I.build_report(ok)


def test_script_exit_codes(tmp_path):
    import importlib.util
    spec = importlib.util.spec_from_file_location("check_package", REPO / "scripts/check/check_package.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.main(["--check"]) == 0
    stale = tmp_path / "r.md"
    stale.write_text("old", encoding="utf-8")
    assert mod.main(["--check", "--out", str(stale)]) == 2
    assert mod.main(["--out", str(stale)]) == 0 and mod.main(["--check", "--out", str(stale)]) == 0
