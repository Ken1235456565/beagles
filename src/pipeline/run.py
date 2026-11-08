"""Pipeline entry point.

  python -m pipeline.run --items FILE --out FILE [--backend replay|llama] [--recording FILE]
                         [--config config/default.json] [--limit N] [--ids A,B]

Writes predictions JSONL (official fields only), a sidecar <out>.meta.json (config/prompt/input hashes, run info,
notes, failures) and <out>.internal.jsonl: one internal record per item with status, error state, citation
checks, the raw model output and per-call model / quant / decoding / seed (MR 09).

Per item (MR 09): MR 05 record (sentence IDs) -> one model call with the full text -> JSON -> MR 06 schema ->
MR 07 citations -> rulings -> final MR 06 + MR 07 check -> official record. Invalid output (empty, refusal,
bad JSON, schema violation) gets an error state and no official record; retries: pipeline.batch (MR 11).

MR 10: when the rendered body exceeds config `chunking.threshold_tokens` (model tokenizer), the item is split into
overlapping sentence chunks (pipeline.chunking), one call per chunk, merged per item; conflicting judgments are
re-judged by one adjudication call on the relevant sentences. Each internal record carries `n_chunks` (MR 11).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Optional

from cite import check_prediction, citation_error_state
from pipeline import chunking, fewshot as fewshot_mod, sweep, voting
from pipeline.backends import LlamaServerBackend, ReplayBackend
from pipeline.parse import OutputError, apply_source_conventions, cite_aspects, extract_json, to_prediction
from pipeline.prompt import build_messages, load_fewshot, load_system, output_schema, prompt_hash, short_sid
from rules import apply_rulings, switches
from s2d.ingest import to_record
from s2d.io import REPO, read_jsonl, sha256_file, sha256_text, write_jsonl
from s2d.models import ASPECTS, Item, Prediction
from s2d.writer import to_official, write_submission

MODEL_KEYS = ("id", "repo", "revision", "file", "sha256", "llama_cpp_commit", "chat_template")


def load_config(path: str) -> dict:
    return json.loads((REPO / path).read_text(encoding="utf-8")) if not Path(path).is_absolute() \
        else json.loads(Path(path).read_text(encoding="utf-8"))


def run_info(cfg: dict, backend) -> dict:
    """Model, quantization, decoding parameters and seed for every call of this run."""
    if isinstance(backend, ReplayBackend):
        model = backend.meta.get("model") or {}
        decoding = backend.meta.get("decoding")
        return {"backend": "replay", "recording_kind": backend.meta.get("kind"),
                "model": {k: model.get(k) for k in MODEL_KEYS} if model else None,
                "quant": model.get("quant"), "decoding": decoding, "seed": (decoding or {}).get("seed")}
    model = cfg["model"]
    return {"backend": "llama", "model": {k: model.get(k) for k in MODEL_KEYS}, "quant": model.get("quant"),
            "decoding": cfg["decoding"], "seed": cfg["decoding"].get("seed"),
            "output_constraint": "json_schema (pipeline.prompt.output_schema)"}


def _citation_view(checks: dict) -> dict:
    return {a: {"status": c.status, "reason": c.reason, "sentence_id": c.sentence_id, "start": c.start,
                "end": c.end} for a, c in sorted(checks.items())}


class _ItemFailed(Exception):
    """A call or its output failed: the item gets this error state and no official record."""


def _call(backend, key: str, messages: list[dict], info: dict, out: dict) -> str:
    t0 = time.time()
    try:
        raw = backend.complete(key, messages)
    except Exception as e:  # noqa: BLE001 - server down, timeout, missing recording: recorded, retried by MR 11
        out["calls"].append({**info, **getattr(backend, "last_call", {}), "key": key,
                             "elapsed_s": round(time.time() - t0, 3)})
        raise _ItemFailed(f"backend_error: {type(e).__name__}: {e}") from None
    call = {**info, **backend.last_call, "key": key, "elapsed_s": round(time.time() - t0, 3)}
    out["calls"].append(call)
    if call.get("reasoning_returned"):
        out["notes"].append(f"server returned reasoning text for {key} (batch extraction expects non-reasoning mode)")
    return raw


def _parse(item_id: str, raw, prefix: str = "") -> tuple[Prediction, dict, list[str]]:
    try:
        return to_prediction(item_id, extract_json(raw))
    except OutputError as e:
        raise _ItemFailed(prefix + str(e)) from None


def _finish(item: Item, rec, pred: Prediction, checks: dict, states: list[str], out: dict) -> dict:
    """MR 14 source conventions and rulings after citation checks, then the final MR 06 + MR 07 check
    (neither may introduce a bad span)."""
    pred, conv = apply_source_conventions(item, pred)
    out["notes"] += conv
    pred = apply_rulings(item, pred)
    pred = Prediction.model_validate(pred.model_dump())
    pred, post = check_prediction(rec, pred)
    if (s := citation_error_state(post)):
        states.append("after_rulings:" + s)
    out["citations"] = _citation_view({**checks, **{a: c for a, c in post.items() if not c.ok}})
    out["official"] = to_official(pred.to_line())
    out["error_state"] = ";".join(states) or None
    out["status"] = "partial" if states else "ok"
    out["notes"] += states
    return out


def _view(rec, idx: list[int]):
    """The record with only these sentences shown (text, offsets and sentence IDs unchanged)."""
    return rec.model_copy(update={"sentences": [rec.sentences[i] for i in idx]})


def _messages(view, system: str, fewshot: list[dict], note: str) -> list[dict]:
    msgs = build_messages(view, system, fewshot)
    msgs[-1] = {**msgs[-1], "content": msgs[-1]["content"] + "\n\n" + note}
    return msgs


def _candidate(k: int, pred: Prediction, checks: dict) -> chunking.Candidate:
    asp = {a: None for a in ASPECTS}
    for a, c in checks.items():
        if c.ok:
            v = getattr(pred, a)
            asp[a] = {"polarity": v.polarity, "speaker": v.speaker, "span": c.span, "sentence_id": c.sentence_id}
    return chunking.Candidate(k, pred.signal_type, pred.actionable, asp, pred.comment)


def _extract_chunked(item: Item, rec, plan: list, lines: list[str], count, ccfg: dict, backend, system: str,
                     fewshot: list[dict], info: dict, out: dict) -> dict:
    """MR 10: one call per chunk (each judged only on its own sentences), merge per item, adjudicate conflicts."""
    sids = [s.sid for s in rec.sentences]
    states: list[str] = []
    cands = []
    for ch in plan:
        view = _view(rec, list(range(ch.start, ch.end)))
        note = chunking.CHUNK_NOTE.format(k=ch.index + 1, n=len(plan), first=short_sid(sids[ch.start]),
                                          last=short_sid(sids[ch.end - 1]), total=len(sids))
        raw = _call(backend, f"{item.item_id}#c{ch.index}", _messages(view, system, fewshot, note), info, out)
        out["raw_output"].append(raw)
        pred, csids, notes = _parse(item.item_id, raw, f"chunk {ch.index}: ")
        out["notes"] += [f"chunk {ch.index}: {n}" for n in notes]
        pred, checks = cite_aspects(view, pred, csids)          # a chunk may only cite sentences it was shown
        if (s := citation_error_state(checks)):
            states.append(f"chunk{ch.index}:{s}")
        out["chunks"][ch.index]["citations"] = _citation_view(checks)
        cands.append(_candidate(ch.index, pred, checks))

    m = chunking.merge_chunks(cands)
    aspects = dict(m.aspects)
    signal, actionable, comment = m.signal_type, m.actionable, m.comment
    if m.conflicts:
        idx = chunking.relevant_window(sids, m.relevant_sids, lines, count, ccfg["threshold_tokens"])
        view = _view(rec, idx)
        adj = {"fields": m.conflicts, "sentence_ids": [sids[i] for i in idx], "status": "error",
               "chunk_judgments": {f: [_judgment_view(c, f) for c in cands] for f in m.conflicts}}
        out["adjudication"] = adj
        note = chunking.ADJUDICATION_NOTE.format(fields=", ".join(m.conflicts))
        try:
            raw = _call(backend, f"{item.item_id}#adj", _messages(view, system, fewshot, note), info, out)
            out["raw_output"].append(raw)
            pred, asids, notes = _parse(item.item_id, raw, "adjudication: ")
        except _ItemFailed as e:
            adj["error_state"] = str(e)
            if "signal_type" in m.conflicts or "actionable" in m.conflicts:
                raise                    # no item-level judgment without adjudication: no official record
            for a in m.conflicts:        # aspect conflict unresolved: the official empty value, never an average
                aspects[a] = None
            states.append("adjudication_failed:" + ",".join(m.conflicts))
        else:
            out["notes"] += [f"adjudication: {n}" for n in notes]
            pred, checks = cite_aspects(view, pred, asids)
            if (s := citation_error_state({a: c for a, c in checks.items() if a in m.conflicts})):
                states.append("adjudication:" + s)
            adj["status"] = "ok"
            adj["citations"] = _citation_view(checks)
            final = _candidate(-1, pred, checks)
            for a in m.conflicts:
                if a in ASPECTS:
                    aspects[a] = final.aspects[a]
            if "signal_type" in m.conflicts:
                signal, comment = pred.signal_type, pred.comment
            if "actionable" in m.conflicts:
                actionable = pred.actionable
            adj["result"] = {f: _judgment_view(final, f) for f in m.conflicts}

    merged = Prediction.model_validate({
        "item_id": item.item_id, "signal_type": signal, "actionable": actionable, "comment": comment,
        **{a: (None if v is None else {k: v[k] for k in ("polarity", "speaker", "span")}) for a, v in aspects.items()}})
    out["merged_sentence_ids"] = {a: v["sentence_id"] for a, v in aspects.items() if v is not None}
    merged, checks = cite_aspects(rec, merged, {a: short_sid(sid) for a, sid in out["merged_sentence_ids"].items()})
    if (s := citation_error_state(checks)):
        states.append("merged:" + s)
    return _finish(item, rec, merged, checks, states, out)


def _judgment_view(c: chunking.Candidate, f: str):
    if f in ASPECTS:
        v = c.aspects.get(f)
        return None if v is None else {"polarity": v["polarity"], "speaker": v["speaker"],
                                       "sentence_id": v["sentence_id"]}
    return getattr(c, f)


def extract_one(row: dict, backend, system: str, fewshot: list[dict], info: dict,
                collection: str = "other", chunk_cfg: Optional[dict] = None,
                sweep_cfg: Optional[dict] = None, vote_cfg: Optional[dict] = None) -> dict:
    """One item end to end. Returns its internal record; `official` is None unless status != 'error'.

    chunk_cfg (config `chunking`): body tokens <= threshold_tokens -> the MR 09 single call; above -> MR 10 chunks.
    None = single call (no token count). sweep_cfg (config `sweep`, MR 14): {"enabled": true} adds one follow-up
    call for the aspects the single call left null (pipeline.sweep); chunked items are not swept.
    vote_cfg (config `voting`, MR 20): enabled with n > 1 -> n sampled passes of this function, aggregated by
    pipeline.voting; absent / disabled -> this path, unchanged."""
    vs = voting.settings(vote_cfg, info.get("decoding") or {})
    if vs is not None:
        return voting.extract_voted(
            row, lambda r, be, inf: extract_one(r, be, system, fewshot, inf, collection, chunk_cfg, sweep_cfg),
            backend, info, vs, lambda r, agg, states: _finish_voted(r, agg, states, collection))
    item = Item.model_validate(row)
    rec = to_record(row, collection)
    out: dict = {"item_id": item.item_id, "status": "error", "error_state": None, "official": None,
                 "notes": [], "citations": {}, "body_status": rec.body_status, "raw_output": None, "calls": [],
                 "n_chunks": 1}
    fewshot = fewshot_mod.resolve(fewshot, row)   # MR 19: per-item examples when a Selector is configured
    if fewshot:
        out["fewshot_ids"] = [e.get("item_id") for e in fewshot]
    plan = None
    if chunk_cfg and rec.sentences:
        count = getattr(backend, "count_tokens", None)
        out["token_count_source"] = "model_tokenizer" if count else "estimate_utf8_bytes_div3"
        count = count or chunking.estimate_tokens
        lines = [chunking.line(short_sid(s.sid), s.text) for s in rec.sentences]
        try:
            out["body_tokens"] = count("\n".join(lines))
            plan = chunking.plan_chunks(lines, count, chunk_cfg["threshold_tokens"], chunk_cfg["overlap_tokens"],
                                        total_tokens=out["body_tokens"])
        except Exception as e:  # noqa: BLE001 - tokenizer endpoint unreachable: recorded, retried by MR 11
            out["error_state"] = f"token_count_error: {type(e).__name__}: {e}"
            return out
        out["n_chunks"] = len(plan)
    if plan is not None and len(plan) > 1:
        sids = [s.sid for s in rec.sentences]
        out["raw_output"] = []
        out["chunks"] = [{"index": c.index, "first": sids[c.start], "last": sids[c.end - 1],
                          "n_sentences": c.end - c.start, "tokens": c.tokens} for c in plan]
        try:
            return _extract_chunked(item, rec, plan, lines, count, chunk_cfg, backend, system, fewshot, info, out)
        except _ItemFailed as e:
            out["error_state"] = str(e)
            return out

    # MR 09 single-call path (unchanged).
    msgs = build_messages(rec, system, fewshot)
    try:
        raw = _call(backend, item.item_id, msgs, info, out)
        out["raw_output"] = raw
        pred, sids, notes = _parse(item.item_id, raw)
    except _ItemFailed as e:
        out["error_state"] = str(e)
        return out
    out["notes"] += notes
    pred, checks = cite_aspects(rec, pred, sids)
    states = [s for s in [citation_error_state(checks)] if s]
    if sweep_cfg and sweep_cfg.get("enabled") and rec.sentences:
        pred, checks = _sweep(rec, pred, checks, msgs, raw, backend, info, out, sweep_cfg)
    return _finish(item, rec, pred, checks, states, out)


def _finish_voted(row: dict, agg: dict, states: list[str], collection: str) -> dict:
    """MR 20: the voted aggregate through the same final stage as one call (citation check, conventions, rulings,
    final MR 06 + MR 07 check)."""
    item = Item.model_validate(row)
    rec = to_record(row, collection)
    out: dict = {"item_id": item.item_id, "status": "error", "error_state": None, "official": None,
                 "notes": [], "citations": {}, "body_status": rec.body_status, "raw_output": None, "calls": [],
                 "n_chunks": 1}
    pred, checks = check_prediction(rec, Prediction.model_validate(agg))
    if (s := citation_error_state(checks)):
        states = states + ["voted:" + s]
    return _finish(item, rec, pred, checks, states, out)


def _sweep(rec, pred: Prediction, checks: dict, msgs: list[dict], raw: str, backend, info: dict, out: dict,
           cfg: dict):
    """MR 14: fill only first-pass-null aspects from one follow-up call; any failure (incl. the per-call timeout
    `timeout_s`) keeps the first pass. Spans over `max_span_words` words are discarded."""
    show_first, max_words = cfg.get("show_first", True), cfg.get("max_span_words")
    missing = sweep.missing_aspects(pred, ASPECTS)
    rep = out["sweep"] = {"asked": missing, "status": "skipped" if not missing else "error", "filled": [],
                          "show_first": show_first}
    if not missing:
        return pred, checks
    try:
        sraw = _call(sweep.backend_for(backend, missing, cfg.get("timeout_s")), f"{pred.item_id}#sweep", sweep.messages(msgs, raw, missing, show_first),
                     info, out)
        rep["raw_output"] = sraw
        d = extract_json(sraw)
    except (_ItemFailed, OutputError) as e:
        rep["error_state"] = str(e)
        out["notes"].append(f"sweep_failed: {e}")
        return pred, checks
    if (err := sweep.validate(d, missing)):
        rep["error_state"] = f"schema_invalid: {err}"
        out["notes"].append(f"sweep_failed: schema_invalid: {err}")
        return pred, checks
    new = {a: {k: d[a][k] for k in ("polarity", "speaker", "span")} for a in missing if d[a] is not None}
    rep["status"] = "ok"
    rep["too_long"] = [a for a in new if sweep.too_long(new[a]["span"], max_words)]
    for a in rep["too_long"]:
        del new[a]
        out["notes"].append(f"sweep:{a}=span_over_{max_words}_words")
    if not new:
        return pred, checks
    cand = Prediction.model_validate({**pred.model_dump(), **{a: None for a in ASPECTS}, **new})
    cand, nchecks = cite_aspects(rec, cand, {a: d[a]["sentence_id"] for a in new})
    rep["citations"] = _citation_view(nchecks)
    rep["filled"] = [a for a in new if getattr(cand, a) is not None]
    if (s := citation_error_state(nchecks)):
        out["notes"].append("sweep:" + s)
    pred = pred.model_copy(update={a: getattr(cand, a) for a in rep["filled"]})
    return pred, {**checks, **{a: nchecks[a] for a in rep["filled"]}}


def setup(config: str, backend: str, recording: Optional[str] = None):
    """Config, backend, system prompt, few-shot and run info for a run (shared with the MR 11 batch runner)."""
    cfg = load_config(config)
    system = load_system(cfg["prompt"]["system"])
    fewshot = load_fewshot(cfg["prompt"].get("fewshot"))
    selector = fewshot_mod.from_config(cfg["prompt"])   # MR 19; None unless prompt.fewshot_mode is set
    if selector is not None:
        if fewshot:
            raise ValueError("prompt.fewshot and prompt.fewshot_mode are exclusive")
        fewshot = selector
    voting.settings(cfg.get("voting"), cfg["decoding"])   # MR 20: reject a bad voting config before any call
    if backend == "replay":
        if not recording:
            raise ValueError("--recording is required for the replay backend")
        be = ReplayBackend(recording)
    else:
        be = LlamaServerBackend(cfg["server"]["url"], cfg["decoding"], schema=output_schema())
    return cfg, be, system, fewshot, run_info(cfg, be)


def chunk_prompt_sha256() -> str:
    """Hash of the MR 10 chunk / adjudication instructions (not part of prompt_sha256)."""
    return sha256_text(chunking.CHUNK_NOTE + "\n" + chunking.ADJUDICATION_NOTE)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--items", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--backend", choices=["replay", "llama"], default="llama")
    ap.add_argument("--recording")
    ap.add_argument("--config", default="config/default.json")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--ids", help="comma-separated item_ids to run")
    args = ap.parse_args(argv)

    try:
        cfg, backend, system, fewshot, info = setup(args.config, args.backend, args.recording)
    except ValueError as e:
        ap.error(str(e))

    rows = read_jsonl(args.items)
    if args.ids:
        keep = set(args.ids.split(","))
        rows = [r for r in rows if r["item_id"] in keep]
    if args.limit:
        rows = rows[: args.limit]

    t0 = time.time()
    ccfg = cfg.get("chunking")
    records = [extract_one(r, backend, system, fewshot, info, chunk_cfg=ccfg, sweep_cfg=cfg.get("sweep"),
                           vote_cfg=cfg.get("voting"))
               for r in rows]
    officials = [r["official"] for r in records if r["official"] is not None]
    write_submission(args.out, officials)
    write_jsonl(args.out + ".internal.jsonl", records)
    failures = [{"item_id": r["item_id"], "error": r["error_state"]} for r in records if r["status"] == "error"]
    notes = {r["item_id"]: r["notes"] for r in records if r["notes"] and r["status"] != "error"}
    meta = {"items_file": args.items, "items_sha256": sha256_file(args.items), "n_items": len(rows),
            "n_predicted": len(officials), "failures": failures, "notes": notes, "backend": args.backend,
            "run_info": info, "config": args.config, "config_sha256": sha256_text(json.dumps(cfg, sort_keys=True)),
            "prompt_sha256": prompt_hash(system, fewshot), "rulings": switches(), "chunking": ccfg,
            "fewshot": (fewshot.fingerprint() | {"pool": len(fewshot.pool), "skipped": fewshot.skipped}
                        if isinstance(fewshot, fewshot_mod.Selector) else None),
            "chunk_prompt_sha256": chunk_prompt_sha256(), "sweep": cfg.get("sweep"), "voting": cfg.get("voting"),
            "sweep_note_sha256": sha256_text(sweep.SWEEP_NOTE + "\n" + sweep.FRESH_NOTE),
            "n_chunks": {r["item_id"]: r["n_chunks"] for r in records if r["n_chunks"] > 1},
            "n_model_calls": sum(len(r["calls"]) for r in records),
            "predictions_sha256": sha256_file(args.out),
            "internal_sha256": sha256_file(args.out + ".internal.jsonl"), "elapsed_s": round(time.time() - t0, 3)}
    Path(args.out + ".meta.json").write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: meta[k] for k in ("n_items", "n_predicted", "elapsed_s")}), file=sys.stderr)
    if failures:
        print(f"{len(failures)} failures, see {args.out}.meta.json", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
