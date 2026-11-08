"""MR 20: self-consistency voting (no model). Fixture text comes from the dev subset only."""
import copy
import json

import pytest

from pipeline import run, voting
from pipeline.backends import LlamaServerBackend
from s2d.models import ASPECTS
from s2d.split import load_dev

SYSTEM = (run.REPO / "prompts/system.md").read_text(encoding="utf-8")
CFG = run.load_config("config/default.json")
DEV = {r["item_id"]: r for r in load_dev()}
NEWS = DEV["NW-0010"]      # news: speaker is the model's (no source convention)
INFO = run.run_info(CFG, LlamaServerBackend(CFG["server"]["url"], CFG["decoding"]))
VOTE3 = {"enabled": True, "n": 3, "temperature": 0.7, "base_seed": 100}

S0 = "Adding Dato-DXd After Progression on Osimertinib Improves PFS in EGFR-Mutated NSCLC Trial"
S3_WORDS = "first efficacy and safety data"


def resp(signal="trial_update", actionable="no", efficacy=None, safety=None, comment="c"):
    d = {"signal_type": signal, "actionable": actionable, "efficacy": efficacy, "safety": safety,
         "convenience": None, "access_cost": None, "evidence_quality": None, "comment": comment}
    return json.dumps(d)


def asp(pol, spk, sid, span):
    return {"polarity": pol, "speaker": spk, "sentence_id": sid, "span": span}


class BySeed:
    """Returns a response chosen by the sampling seed; records every (temperature, seed) it was called with."""

    def __init__(self, by_seed: dict, decoding=None):
        self.by_seed, self.last_call, self.log = by_seed, {}, []
        self.decoding = dict(decoding or CFG["decoding"])

    def complete(self, item_id, messages):
        self.log.append((self.decoding["temperature"], self.decoding["seed"]))
        self.last_call = {"backend": "byseed"}
        r = self.by_seed[self.decoding["seed"]]
        if isinstance(r, Exception):
            raise r
        return r


def one(row, backend, vote_cfg=None, **kw):
    return run.extract_one(row, backend, SYSTEM, [], INFO, "dev_subset", vote_cfg=vote_cfg, **kw)


# ---------- off path ----------
@pytest.mark.parametrize("cfg", [None, {}, {"enabled": False, "n": 3, "temperature": 0.7},
                                 {"enabled": True, "n": 1, "temperature": 0.7}])
def test_voting_off_is_the_single_call_path(cfg):
    r = resp(efficacy=asp(1, "researcher", "s000", S0))
    base = run.extract_one(NEWS, BySeed({0: r}), SYSTEM, [], INFO, "dev_subset")
    be = BySeed({0: r})
    got = one(NEWS, be, cfg)
    assert got == base and "voting" not in got
    assert be.log == [(CFG["decoding"]["temperature"], CFG["decoding"]["seed"])]   # one call, config decoding


def test_settings_rejects_zero_temperature_and_derives_seeds():
    with pytest.raises(ValueError):
        voting.settings({"enabled": True, "n": 3, "temperature": 0}, {"seed": 0})
    assert voting.settings({"enabled": True, "n": 3, "temperature": 0.5}, {"seed": 7})["seeds"] == [7, 8, 9]
    assert voting.settings(VOTE3, {"seed": 0})["seeds"] == [100, 101, 102]


def test_setup_rejects_bad_voting_config(tmp_path):
    cfg = copy.deepcopy(CFG)
    cfg["voting"] = {"enabled": True, "n": 3, "temperature": 0}
    p = tmp_path / "c.json"
    p.write_text(json.dumps(cfg))
    with pytest.raises(ValueError):
        run.setup(str(p), "llama")


def test_sampled_backend_does_not_touch_the_original():
    be = LlamaServerBackend(CFG["server"]["url"], CFG["decoding"])
    s = voting.sampled_backend(be, 0.7, 5)
    assert s.request_body([])["temperature"] == 0.7 and s.request_body([])["seed"] == 5
    assert be.decoding == CFG["decoding"]


# ---------- aggregation ----------
def line(signal="trial_update", act="no", **aspects):
    d = {"item_id": "X", "signal_type": signal, "actionable": act, "comment": f"{signal}/{act}"}
    d.update({a: aspects.get(a) for a in ASPECTS})
    return d


def t(pol, spk, span):
    return {"polarity": pol, "speaker": spk, "span": span}


def test_fields_are_aggregated_separately():
    agg, chosen = voting.aggregate([line("efficacy", "no"), line("trial_update", "yes"), line("trial_update", "no")])
    assert (agg["signal_type"], agg["actionable"]) == ("trial_update", "no")
    assert chosen["signal_type"] == 1 and chosen["actionable"] == 0 and agg["comment"] == "trial_update/yes"


def test_divergent_candidates_triple_comes_from_one_candidate():
    c = [line(efficacy=t(2, "company", "A")),        # polarity 2 (minority)
         line(efficacy=t(1, "hcp", "B")),            # polarity 1, speaker hcp
         line(efficacy=t(1, "researcher", "C")),         # polarity 1, speaker researcher
         line(efficacy=t(1, "researcher", "D")),         # polarity 1, speaker researcher  -> winner pair (1, researcher)
         line()]                                     # null
    agg, chosen = voting.aggregate(c)
    assert agg["efficacy"] == t(1, "researcher", "C") and chosen["efficacy"] == 2
    k = chosen["efficacy"]
    assert agg["efficacy"] == c[k]["efficacy"]      # score, speaker and quote all from the same candidate


def test_aspect_presence_needs_half_the_votes_and_ties_go_to_earliest():
    agg, _ = voting.aggregate([line(safety=t(-1, "hcp", "x")), line(), line()])
    assert agg["safety"] is None
    agg, ch = voting.aggregate([line(), line(safety=t(-1, "hcp", "x")), line(safety=t(1, "patient", "y")), line()])
    assert agg["safety"] == t(-1, "hcp", "x") and ch["safety"] == 1


# ---------- end to end ----------
def test_end_to_end_divergent_samples_records_seeds_and_temperatures():
    be = BySeed({100: resp(efficacy=asp(2, "company", "s000", S0)),
                 101: resp(efficacy=asp(1, "researcher", "s003", S3_WORDS), comment="second"),
                 102: resp(signal="efficacy", efficacy=asp(1, "hcp", "s000", S0))})
    r = one(NEWS, be, VOTE3)
    assert be.log == [(0.7, 100), (0.7, 101), (0.7, 102)]
    v = r["voting"]
    assert [(s["temperature"], s["seed"]) for s in v["samples"]] == be.log
    assert [(c["decoding"]["temperature"], c["decoding"]["seed"], c["vote_index"]) for c in r["calls"]] == \
        [(0.7, 100, 0), (0.7, 101, 1), (0.7, 102, 2)]
    assert r["status"] == "ok" and r["official"]["signal_type"] == "trial_update"
    # polarity 1 wins (2 of 3); speakers researcher/hcp tie -> earliest (sample 1): its own quote, not sample 2's
    assert r["official"]["efficacy"] == {"polarity": 1, "speaker": "researcher", "span": S3_WORDS}
    assert v["chosen"]["efficacy"] == 1
    assert v["samples"][1]["official"]["efficacy"] == r["official"]["efficacy"]
    assert r["official"]["comment"] == "c"


def test_invalid_samples_do_not_vote():
    be = BySeed({100: "not json", 101: resp(efficacy=asp(-1, "hcp", "s000", S0)), 102: TimeoutError("slow")})
    r = one(NEWS, be, VOTE3)
    assert r["voting"]["valid"] == [1] and r["status"] == "partial"
    assert "voting:2_invalid_samples" in r["error_state"]
    assert r["official"]["efficacy"] == {"polarity": -1, "speaker": "hcp", "span": S0}


def test_no_valid_sample_is_an_error_record():
    be = BySeed({100: "x", 101: "", 102: TimeoutError("slow")})
    r = one(NEWS, be, VOTE3)
    assert r["status"] == "error" and r["official"] is None and r["error_state"].startswith("voting: no valid")
    assert len(r["voting"]["samples"]) == 3


def test_cli_meta_records_voting(tmp_path, monkeypatch):
    cfg = copy.deepcopy(CFG)
    cfg["voting"] = VOTE3
    cp, items, out = tmp_path / "c.json", tmp_path / "i.jsonl", tmp_path / "o.jsonl"
    cp.write_text(json.dumps(cfg))
    items.write_text(json.dumps(NEWS) + "\n")
    rec = tmp_path / "rec.json"
    rec.write_text(json.dumps({"meta": {"kind": "test"}, "responses": {"NW-0010": resp()}}))
    run.main(["--items", str(items), "--out", str(out), "--backend", "replay", "--recording", str(rec),
              "--config", str(cp)])
    meta = json.loads((tmp_path / "o.jsonl.meta.json").read_text())
    assert meta["voting"] == VOTE3 and meta["n_model_calls"] == 3 and meta["n_predicted"] == 1
    internal = [json.loads(x) for x in (tmp_path / "o.jsonl.internal.jsonl").read_text().splitlines()]
    assert [s["seed"] for s in internal[0]["voting"]["samples"]] == [100, 101, 102]
