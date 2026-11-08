"""MR 20: self-consistency voting behind a flag (config `voting`; absent or enabled=false = off, the MR 09 path).

Each vote is one full pipeline.run.extract_one pass (citations, source conventions, rulings, final check) with a
non-zero temperature and its own seed (base_seed + k). Only valid candidates (status ok/partial, an official record)
vote. Fields are aggregated separately:

- signal_type: majority; tie -> the earliest candidate holding a tied value.
- actionable: majority, independently of signal_type; same tie rule.
- each aspect: present when at least half the valid candidates have it non-null; then the majority polarity, then the
  majority speaker among candidates with that polarity (ties -> earliest). The whole {polarity, speaker, span} is
  copied from ONE candidate: the earliest whose (polarity, speaker) equals the winning pair. Quotes from different
  candidates are never spliced, so the span is that candidate's own evidence for its score and speaker.
- comment: from the earliest candidate whose signal_type won.

The aggregate goes through the same final stage as a single call (MR 07 citation check, MR 14 conventions, rulings,
final MR 06 + MR 07 check). Every sample's temperature and seed go into the internal record (`voting.samples`).
Identical config on different machines is not guaranteed to give byte-identical samples.
"""
from __future__ import annotations

import copy
from collections import Counter
from typing import Callable, Optional

from s2d.models import ASPECTS

VALID = ("ok", "partial")


def settings(cfg: Optional[dict], decoding: dict) -> Optional[dict]:
    """Normalised voting settings, or None when voting is off (absent, enabled=false or n<=1)."""
    if not cfg or not cfg.get("enabled"):
        return None
    n = int(cfg.get("n", 3))
    if n <= 1:
        return None
    t = float(cfg.get("temperature", 0))
    if t <= 0:
        raise ValueError("voting.temperature must be > 0 (sampling with temperature 0 gives identical votes)")
    base = int(cfg.get("base_seed", decoding.get("seed", 0)))
    return {"n": n, "temperature": t, "seeds": [base + k for k in range(n)]}


def sampled_backend(backend, temperature: float, seed: int):
    """A shallow copy of the backend whose decoding uses this temperature and seed (other parameters unchanged).
    Backends without `decoding` (replay, test doubles) get a `vote` attribute instead."""
    be = copy.copy(backend)
    if hasattr(backend, "decoding"):
        be.decoding = {**backend.decoding, "temperature": temperature, "seed": seed}
    be.vote = {"temperature": temperature, "seed": seed}
    be.last_call = {}
    return be


def _majority(values: list) -> object:
    """Most frequent value; tie -> the one that appears first in `values` (candidate order)."""
    counts = Counter(values)
    top = max(counts.values())
    return next(v for v in values if counts[v] == top)


def aggregate(lines: list[dict]) -> tuple[dict, dict]:
    """Aggregate official records of valid candidates (candidate order = sample order).

    Returns (official-shaped dict, chosen) where chosen maps each field to the candidate index it came from
    (aspects: index of the single candidate the whole triple was copied from; None when null)."""
    if not lines:
        raise ValueError("no valid candidates")
    n = len(lines)
    sig = _majority([c["signal_type"] for c in lines])
    act = _majority([c["actionable"] for c in lines])
    out = {"item_id": lines[0]["item_id"], "signal_type": sig, "actionable": act}
    ci = next(i for i, c in enumerate(lines) if c["signal_type"] == sig)
    chosen = {"signal_type": ci, "actionable": next(i for i, c in enumerate(lines) if c["actionable"] == act)}
    comment = next((c.get("comment") for c in lines if c["signal_type"] == sig and c.get("comment")), None)
    if comment is not None:
        out["comment"] = comment
        chosen["comment"] = next(i for i, c in enumerate(lines) if c["signal_type"] == sig and c.get("comment"))
    for a in ASPECTS:
        idx = [i for i, c in enumerate(lines) if c.get(a) is not None]
        if 2 * len(idx) < n:
            out[a], chosen[a] = None, None
            continue
        pol = _majority([lines[i][a]["polarity"] for i in idx])
        with_pol = [i for i in idx if lines[i][a]["polarity"] == pol]
        spk = _majority([lines[i][a]["speaker"] for i in with_pol])
        k = next(i for i in with_pol if lines[i][a]["speaker"] == spk)
        out[a] = {f: lines[k][a][f] for f in ("polarity", "speaker", "span")}
        chosen[a] = k
    return out, chosen


def extract_voted(row: dict, one: Callable[..., dict], backend, info: dict, vs: dict,
                  finish: Callable[[dict, dict, list[str]], dict]) -> dict:
    """Run `one(row, backend_k, info_k)` per vote, aggregate the valid candidates, then `finish(row, agg, states)`.

    `finish` re-checks citations and applies the final stage, returning the item's internal record (the caller
    builds it from pipeline.run). No valid candidate -> error record (batch retries it, MR 11)."""
    samples, calls, valid = [], [], []
    for k, seed in enumerate(vs["seeds"]):
        dec = {**(info.get("decoding") or {}), "temperature": vs["temperature"], "seed": seed}
        info_k = {**info, "decoding": dec, "seed": seed, "temperature": vs["temperature"], "vote_index": k}
        rec = one(row, sampled_backend(backend, vs["temperature"], seed), info_k)
        calls += rec["calls"]
        samples.append({"k": k, "seed": seed, "temperature": vs["temperature"], "status": rec["status"],
                        "error_state": rec["error_state"], "official": rec["official"],
                        "raw_output": rec["raw_output"], "notes": rec["notes"], "n_chunks": rec["n_chunks"],
                        "fewshot_ids": rec.get("fewshot_ids")})
        if rec["status"] in VALID and rec["official"] is not None:
            valid.append(k)
    report = {"n": vs["n"], "temperature": vs["temperature"], "seeds": vs["seeds"], "valid": valid,
              "samples": samples}
    if not valid:
        return {"item_id": row["item_id"], "status": "error", "official": None, "notes": [], "citations": {},
                "raw_output": None, "calls": calls, "n_chunks": max(s["n_chunks"] for s in samples),
                "error_state": "voting: no valid candidate (" + "; ".join(str(s["error_state"]) for s in samples)
                               + ")", "voting": report}
    agg, chosen = aggregate([samples[k]["official"] for k in valid])
    report["chosen"] = {f: (None if i is None else valid[i]) for f, i in chosen.items()}   # sample index k
    states = [] if len(valid) == vs["n"] else [f"voting:{vs['n'] - len(valid)}_invalid_samples"]
    out = finish(row, agg, states)
    out["calls"] = calls
    out["n_chunks"] = max(s["n_chunks"] for s in samples)
    out["voting"] = report
    if samples[valid[0]].get("fewshot_ids"):
        out["fewshot_ids"] = samples[valid[0]]["fewshot_ids"]
    return out
