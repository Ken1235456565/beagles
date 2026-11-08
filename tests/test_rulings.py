"""Validation cases for the official rulings (docs/rule_checklist.md). Items come from data/dev_subset.jsonl
(real titles/sources); PubMed text is null in the repo, so text-dependent cases add synthetic text on a dev item.
Each coded ruling: hit, miss, boundary. Caps (7): beyond cap / exactly at cap / in range."""
import json

import pytest

from rules import REGISTRY, apply_rulings, enabled, switches
from s2d.io import REPO, read_jsonl
from s2d.models import Aspect, Item, Prediction

DEV = {r["item_id"]: r for r in read_jsonl(REPO / "data/dev_subset.jsonl")}


def item(iid: str, **over) -> Item:
    return Item.model_validate({**DEV[iid], **over})


def asp(p: int, speaker: str = "researcher", span: str = "x") -> Aspect:
    return Aspect(polarity=p, speaker=speaker, span=span)


def pred(iid: str, signal="none", actionable="no", **aspects) -> Prediction:
    base = {a: None for a in ("efficacy", "safety", "convenience", "access_cost", "evidence_quality")}
    return Prediction(item_id=iid, signal_type=signal, actionable=actionable, **{**base, **aspects})


def test_switches_default_on(monkeypatch):
    monkeypatch.delenv("RULING_1", raising=False)
    assert enabled(1) and set(switches()) == {f"RULING_{n}" for n in range(1, 11)}


def test_switch_off(monkeypatch):
    monkeypatch.setenv("RULING_3", "0")
    assert not enabled(3)


def test_registry_numbers_valid():
    assert all(1 <= n <= 10 for n in REGISTRY)


def test_coded_rulings_registered():
    assert set(REGISTRY) == {1, 2, 3, 4, 5, 7, 8, 9}   # 6 = example only, 10 = hard citation check


def test_switch_ablates_rule():
    it, p = item("FDA-0005"), pred("FDA-0005", "safety", safety=asp(-2))
    assert apply_rulings(it, p).safety.polarity == -1
    assert apply_rulings(it, p, {7: False}).safety.polarity == -2


# ---- ruling 1: ctgov ----
@pytest.mark.ruling(1)
def test_r1_hit_clears_aspects_and_no_results_safety():
    p = pred("CT-0003", "efficacy", safety=asp(0, "company", "No results posted"), evidence_quality=asp(1))
    q = REGISTRY[1](item("CT-0003"), p)
    assert q.signal_type == "trial_update" and q.safety is None and q.evidence_quality is None


@pytest.mark.ruling(1)
def test_r1_stop_reason_judging_product_kept():
    it = item("CT-0003", text="Overall Status: TERMINATED. Why stopped: terminated for futility.")
    q = REGISTRY[1](it, pred("CT-0003", "trial_update", efficacy=asp(-2, "company", "futility")))
    assert q.efficacy is not None and q.efficacy.polarity == -2


@pytest.mark.ruling(1)
def test_r1_business_stop_and_other_source_untouched():
    it = item("CT-0003", text="Why stopped: sponsor business decision, slow enrollment.")
    assert REGISTRY[1](it, pred("CT-0003", efficacy=asp(-2))).efficacy is None
    p = pred("FDA-0005", "safety", safety=asp(-1, "hcp"))
    assert REGISTRY[1](item("FDA-0005"), p) == p


# ---- ruling 2: lab / preclinical ----
@pytest.mark.ruling(2)
def test_r2_hit_our_product_kept_other_agent_cleared():
    lab = "Amivantamab shows robust antitumor activity in xenograft models."
    it = item("PM-0034", title="Amivantamab in organoid and xenograft models", text=lab)
    ours = REGISTRY[2](it, pred("PM-0034", "safety", actionable="yes", efficacy=asp(1, span="Amivantamab shows robust antitumor activity")))
    assert ours.signal_type == "efficacy" and ours.actionable == "no" and ours.efficacy is not None
    it = item("PM-0046", title="Targeting MKK3 in osimertinib-resistant cell lines", text="A new inhibitor in vitro.")
    other = REGISTRY[2](it, pred("PM-0046", "efficacy", efficacy=asp(1, span="A new inhibitor kills cells")))
    assert other.efficacy is None and other.signal_type == "efficacy"


@pytest.mark.ruling(2)
def test_r2_miss_and_boundary_dev_items():
    # PM-0064 (cell lines AND clinical patients, gold none) and a clinical case report are not lab studies.
    p = pred("PM-0064")
    assert REGISTRY[2](item("PM-0064"), p) == p
    p = pred("PM-0034", "safety", safety=asp(-1))
    assert REGISTRY[2](item("PM-0034"), p) == p


# ---- ruling 3: own results ----
@pytest.mark.ruling(3)
def test_r3_hit_own_results_vs_other_product():
    p = pred("NW-0008", "competitor_move", actionable="yes", efficacy=asp(2, "company"))
    assert REGISTRY[3](item("NW-0008"), p).signal_type == "efficacy"


@pytest.mark.ruling(3)
def test_r3_miss_rival_led_and_other_signals():
    it = item("NW-0008", title="Datopotamab beats osimertinib in EGFR NSCLC")
    p = pred("NW-0008", "competitor_move")
    assert REGISTRY[3](it, p) == p
    p = pred("NW-0008", "regulatory")
    assert REGISTRY[3](item("NW-0008"), p) == p


@pytest.mark.ruling(3)
def test_r3_boundary_no_result_cue_stays_competitor_move():
    it = item("NW-0007", title="TAGRISSO news from the quarter conference")
    p = pred("NW-0007", "competitor_move")
    assert REGISTRY[3](it, p) == p


# ---- ruling 4: design / protocol ----
@pytest.mark.ruling(4)
def test_r4_hit_and_miss():
    it = item("PM-0123", title="Study protocol of a phase 3 trial of amivantamab", text="x")
    assert REGISTRY[4](it, pred("PM-0123", "efficacy")).signal_type == "trial_update"
    p = pred("PM-0123", "efficacy", efficacy=asp(2))
    assert REGISTRY[4](item("PM-0123"), p) == p            # results commentary: untouched


@pytest.mark.ruling(4)
def test_r4_boundary_design_only_in_late_text_ignored():
    it = item("PM-0004", text=("Results were strong. " * 60) + "Study protocol follows.")
    p = pred("PM-0004", "efficacy")
    assert REGISTRY[4](it, p) == p


# ---- ruling 5: earnings ----
@pytest.mark.ruling(5)
def test_r5_hit_dev_earnings_item():
    p = pred("NW-0011", "efficacy", actionable="yes", efficacy=asp(1, "company"))
    q = REGISTRY[5](item("NW-0011"), p)
    assert q.signal_type == "competitor_move" and q.actionable == "no" and q.efficacy is None


@pytest.mark.ruling(5)
def test_r5_miss_trial_results_press_release():
    p = pred("NW-0007", "efficacy", actionable="yes", efficacy=asp(1, "company"))
    assert REGISTRY[5](item("NW-0007"), p) == p


@pytest.mark.ruling(5)
def test_r5_boundary_non_company_source():
    it = item("PM-0004", title="Johnson & Johnson Reports Q1 2025 Results")   # a journal item, not a release
    p = pred("PM-0004", "efficacy", efficacy=asp(1))
    assert REGISTRY[5](it, p) == p


# ---- ruling 7: AE cap ----
@pytest.mark.ruling(7)
@pytest.mark.parametrize("given,want", [(-2, -1), (-1, -1), (0, 0)])   # beyond cap / exactly at cap / in range
def test_r7_cap(given, want):
    q = REGISTRY[7](item("FDA-0005"), pred("FDA-0005", "safety", safety=asp(given, "hcp", "outcome: death")))
    assert q.safety.polarity == want and q.signal_type == "safety" and q.actionable == "no"


@pytest.mark.ruling(7)
def test_r7_special_reactions():
    it = item("FDA-0014")
    assert REGISTRY[7](it, pred("FDA-0014", safety=asp(-1, "hcp", "Product use issue"))).safety is None
    q = REGISTRY[7](it, pred("FDA-0014", safety=asp(-2, "patient", "disease progression")))
    assert q.safety is None and q.efficacy.polarity == -1 and q.efficacy.speaker == "patient"
    q = REGISTRY[7](it, pred("FDA-0014", safety=asp(-2, "patient", "Inability to afford medication")))
    assert q.access_cost.polarity == -1


@pytest.mark.ruling(7)
def test_r7_miss_other_source():
    p = pred("PM-0034", "safety", safety=asp(-2))
    assert REGISTRY[7](item("PM-0034"), p) == p


# ---- ruling 8: safety wording ----
@pytest.mark.ruling(8)
@pytest.mark.parametrize("span,given,want", [
    ("no new safety signals were identified", 1, 0), ("consistent with the known safety profile", -1, 0),
    ("the safety profile was manageable", 0, 1), ("amivantamab was well tolerated", 2, 1),
    ("rash was a concern", -1, -1)])   # miss: no wording cue
def test_r8_cases(span, given, want):
    q = REGISTRY[8](item("PM-0050"), pred("PM-0050", "safety", safety=asp(given, span=span)))
    assert q.safety.polarity == want


@pytest.mark.ruling(8)
def test_r8_boundary_fda_event_and_null_safety_untouched():
    p = pred("FDA-0005", "safety", safety=asp(-1, "hcp", "well tolerated"))
    assert REGISTRY[8](item("FDA-0005"), p) == p
    p = pred("PM-0050")
    assert REGISTRY[8](item("PM-0050"), p) == p


# ---- ruling 9: new schedule / formulation ----
@pytest.mark.ruling(9)
def test_r9_hit_regulator_source_new_formulation_approval():
    it = item("FDA-0047", title="FDA approves Rybrevant Faspro subcutaneous formulation")
    p = pred("FDA-0047", "regulatory", actionable="yes", efficacy=asp(1, "regulator"), safety=asp(1, "regulator"),
             convenience=asp(1, "regulator"))
    q = REGISTRY[9](it, p)
    assert (q.efficacy.polarity, q.safety.polarity, q.convenience.polarity) == (0, 0, 1)
    assert q.efficacy.speaker == "regulator"


@pytest.mark.ruling(9)
def test_r9_miss_label_change_without_approval_and_company_pr():
    p = pred("FDA-0047", "regulatory", convenience=asp(1, "regulator"))
    assert REGISTRY[9](item("FDA-0047"), p) == p
    p = pred("NW-0031", "regulatory", efficacy=asp(2, "company"))
    assert REGISTRY[9](item("NW-0031"), p) == p            # company speaker kept (dev gold NW-0031)


@pytest.mark.ruling(9)
def test_r9_boundary_absent_aspects_not_invented():
    it = item("FDA-0047", title="FDA approves new dosing schedule")
    q = REGISTRY[9](it, pred("FDA-0047", "regulatory", convenience=asp(1, "regulator")))
    assert q.efficacy is None and q.safety is None and q.convenience.polarity == 1


# ---- ruling 10 is the hard citation check (tests/test_cite.py, tests/test_citations.py) ----
def test_gold_dev_labels_stable_under_rulings():
    """The rules must not rewrite gold labels of dev items they should not touch (false-positive guard)."""
    changed = []
    for r in DEV.values():
        base = {k: r[k] for k in ("item_id", "signal_type", "actionable", "efficacy", "safety", "convenience",
                                  "access_cost", "evidence_quality")}
        p = Prediction.model_validate(base)
        if apply_rulings(Item.model_validate(r), p) != p:
            changed.append(r["item_id"])
    assert changed == []


# ---- ruling examples (prompts/examples/rulings.jsonl) ----
def test_example_file_matches_generator_and_dev_only():
    import sys
    sys.path.insert(0, str(REPO / "scripts/examples"))
    from build_ruling_examples import build
    assert read_jsonl(REPO / "prompts/examples/rulings.jsonl") == build()
    assert {r["item_id"] for r in build()} <= set(DEV)


def test_examples_skipped_when_ruling_off(monkeypatch):
    from pipeline.prompt import load_fewshot
    path = "prompts/examples/rulings.jsonl"
    full = {r["item_id"] for r in load_fewshot(path)}
    monkeypatch.setenv("RULING_7", "0")
    assert full - {r["item_id"] for r in load_fewshot(path)} == {"FDA-0005"}


def test_example_outputs_are_valid_model_json():
    for r in read_jsonl(REPO / "prompts/examples/rulings.jsonl"):
        out = json.loads(r["output"])
        Prediction.model_validate({"item_id": r["item_id"], **{k: (None if v is None else {x: y for x, y in v.items() if x != "sentence_id"}) if isinstance(v, dict) or v is None else v for k, v in out.items()}})
