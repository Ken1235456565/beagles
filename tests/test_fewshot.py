"""MR 19: few-shot selection never returns the item itself, its near-duplicate group or an off-dev-side ID."""
from __future__ import annotations

import json

import pytest

from pipeline import fewshot as fs
from pipeline.prompt import prompt_hash
from s2d import split
from s2d.io import REPO, read_jsonl
from s2d.models import ASPECTS

DEV = {r["item_id"]: r for r in read_jsonl(REPO / "data/dev_subset.jsonl")}
DEV_IDS = frozenset(split.frozen_split().dev_ids)


def selector(mode: str, k: int = 3) -> fs.Selector:
    pool, skipped = fs.load_pool(1800, text_path=None)   # in-repo gold rows (PubMed text may be null -> skipped)
    return fs.Selector(mode, k, pool, DEV_IDS, 1800, skipped=skipped)


@pytest.fixture(scope="module", params=["fixed", "bm25"])
def sel(request):
    return selector(request.param)


def test_pool_is_dev_side_only(sel):
    assert sel.pool and {e["item_id"] for e in sel.pool} <= DEV_IDS


@pytest.mark.parametrize("item_id", sorted(DEV))
def test_no_self_or_near_duplicate(sel, item_id):
    got = [e["item_id"] for e in sel.select(DEV[item_id])]
    assert got and len(got) == len(set(got))
    assert not set(got) & fs.excluded_ids(item_id)
    assert set(got) <= DEV_IDS


def test_near_dup_groups_are_excluded_both_ways():
    for g in split.NEAR_DUP_GROUPS:
        for i in g:
            assert fs.excluded_ids(i) == frozenset(g)
    s = selector("bm25", k=len(DEV))
    dev_groups = [g for g in split.NEAR_DUP_GROUPS if set(g) <= DEV_IDS]
    assert dev_groups   # NW-0008 / NW-0031 sit on the dev side (the other group is holdout-side)
    for g in dev_groups:
        for i in g:
            assert not {e["item_id"] for e in s.select(DEV[i])} & set(g)


def test_fixed_example_is_replaced_by_reserve_for_itself():
    s = selector("fixed")
    pooled = {e["item_id"] for e in s.pool}
    first = next(i for i in s.fixed_order if i in pooled)   # without rehydrated PubMed text, PM-* are skipped
    other = next(i for i in DEV if i not in s.fixed_order)
    assert first in [e["item_id"] for e in s.select(DEV[other])]
    got = [e["item_id"] for e in s.select(DEV[first])]
    assert first not in got and len(got) == 3


def test_test_item_gets_dev_examples_only():
    row = next(iter(read_jsonl(REPO / "data/official/data/test_inputs.jsonl")))
    for mode in fs.MODES:
        assert {e["item_id"] for e in selector(mode).select(row)} <= DEV_IDS


def test_holdout_rows_cannot_enter_the_pool(tmp_path):
    rows = list(read_jsonl(REPO / "data/dev_subset.jsonl"))
    rows.append({**rows[0], "item_id": "PM-9999"})   # an ID not on the frozen dev side (holdout stands in)
    bad = tmp_path / "gold.jsonl"
    bad.write_text("".join(json.dumps(r) + "\n" for r in rows))
    with pytest.raises(split.HoldoutAccessError):
        split.load_dev(bad)
    pool, _ = fs.load_pool(1800, text_path=None)
    with pytest.raises(fs.FewshotLeak):
        fs.Selector("bm25", 3, pool + [{**pool[0], "item_id": "PM-9999"}], DEV_IDS, 1800)


def test_select_raises_rather_than_leak():
    s = selector("fixed")
    s.fixed_order = ("PM-9999",) + s.fixed_order   # off-dev ID cannot be in the pool, so it is never selected
    assert "PM-9999" not in [e["item_id"] for e in s.select(DEV["CT-0003"])]
    s2 = selector("bm25")
    s2.candidates = lambda row: [row["item_id"]]     # a broken ranker that returns the item itself
    with pytest.raises(fs.FewshotLeak):
        s2.select(DEV["CT-0003"])


def test_example_output_matches_gold_and_spans_are_shown():
    for e in selector("bm25").pool:
        out, gold = json.loads(e["output"]), DEV[e["item_id"]]
        assert (out["signal_type"], out["actionable"]) == (gold["signal_type"], gold["actionable"])
        for a in ASPECTS:
            if gold[a] is None:
                assert out[a] is None
            else:
                assert out[a]["span"] == gold[a]["span"]
                assert f"[{out[a]['sentence_id']}] " in e["input"] and gold[a]["span"] in e["input"]
        assert len(e["input"]) <= 1800


def test_bm25_prefers_same_source():
    s = selector("bm25")
    got = [e["item_id"] for e in s.select(DEV["FDA-0014"])]
    assert got[-1].startswith("FDA-")       # most similar last
    assert all(i.startswith("CT-") for i in (e["item_id"] for e in s.select(DEV["CT-0009"])))


def test_prompt_hash_tracks_selector():
    a, b = selector("fixed"), selector("bm25")
    assert prompt_hash("sys", a) != prompt_hash("sys", b) != prompt_hash("sys", [])
    assert prompt_hash("sys", a) == prompt_hash("sys", selector("fixed"))


def test_configs():
    """MR 19 decision: BM25 on by default (dev composite 0.6628 -> 0.7128); no mode = no examples."""
    cfg = json.loads((REPO / "config/default.json").read_text())
    assert cfg["prompt"]["fewshot"] is None
    assert (cfg["prompt"]["fewshot_mode"], cfg["prompt"]["fewshot_k"]) == ("bm25", 3)
    assert fs.from_config({k: v for k, v in cfg["prompt"].items() if k != "fewshot_mode"}) is None
    for m in fs.MODES:
        c = json.loads((REPO / f"config/mr19-{m}.json").read_text())
        assert c["prompt"]["fewshot_mode"] == m and {k: v for k, v in c.items() if k != "prompt"} == \
            {k: v for k, v in cfg.items() if k != "prompt"}
    with pytest.raises(ValueError):
        fs.Selector("random", 3, [], DEV_IDS, 1800)


class _Echo:
    """Scripted backend: records the messages, answers with an all-null prediction."""
    def __init__(self):
        self.seen, self.last_call = {}, {"backend": "scripted"}

    def complete(self, key, messages):
        self.seen[key] = messages
        return json.dumps({"signal_type": "none", "actionable": "no", **{a: None for a in ASPECTS}, "comment": None})


def test_extract_one_uses_per_item_examples():
    from pipeline.run import extract_one
    s, be = selector("bm25"), _Echo()
    for iid in ("NW-0008", "CT-0009"):
        r = extract_one(DEV[iid], be, "SYSTEM", s, {})
        want = s.select(DEV[iid])
        assert r["fewshot_ids"] == [e["item_id"] for e in want]
        msgs = be.seen[iid]
        assert [m["content"] for m in msgs[1:-1]] == [x for e in want for x in (e["input"], e["output"])]
        assert iid not in r["fewshot_ids"] and "NW-0031" not in r["fewshot_ids"]
    r = extract_one(DEV["CT-0009"], be, "SYSTEM", [], {})
    assert "fewshot_ids" not in r and len(be.seen["CT-0009"]) == 2
