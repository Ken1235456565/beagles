"""MR 10: long-material chunking and per-item merge, with scripted responses (no model).

Fixture text comes from the dev subset only (NW-0051, 42 sentences, the longest dev item). Tokens are counted as
whitespace words here so chunk boundaries are exact and model-independent; the real run uses the model tokenizer.
"""
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import jsonschema
import pytest

from cite import validate_citation
from pipeline import chunking, run
from pipeline.backends import LlamaServerBackend
from pipeline.prompt import build_messages, short_sid
from s2d.ingest import to_record
from s2d.io import REPO, read_jsonl
from s2d.models import ASPECTS
from s2d.split import load_dev

OFFICIAL_SCHEMA = json.loads((REPO / "data/official/schema/prediction.schema.json").read_text())
SYSTEM = (REPO / "prompts/system.md").read_text(encoding="utf-8")
CFG = run.load_config("config/default.json")
INFO = run.run_info(CFG, LlamaServerBackend(CFG["server"]["url"], CFG["decoding"]))
DEV = {r["item_id"]: r for r in load_dev()}
LONG = DEV["NW-0051"]
REC = to_record(LONG, "dev_subset")
LINES = [chunking.line(short_sid(s.sid), s.text) for s in REC.sentences]
SIDS = [s.sid for s in REC.sentences]


def words(text: str) -> int:
    return len(text.split())


TOTAL = words("\n".join(LINES))
CC = {"threshold_tokens": 400, "overlap_tokens": 40}    # NW-0051 has ~1,400 words -> several chunks
SIDE_EFFECTS = "Common side effects include diarrhoea, rash"            # NW-0051 s007
ORAL = "taken orally"                                                  # NW-0051 s019
SID_LINE = re.compile(r"^\[(s\d{3,})\] ", re.M)


def shown(messages) -> list[str]:
    return SID_LINE.findall(messages[-1]["content"])


def pred(signal="safety", actionable="no", **aspects):
    d = {"signal_type": signal, "actionable": actionable, "comment": "test", **{a: None for a in ASPECTS}}
    d.update(aspects)
    return json.dumps(d)


def asp(pol, sid, span, speaker="company"):
    return {"polarity": pol, "speaker": speaker, "sentence_id": sid, "span": span}


class Scripted:
    """Backend whose response is a function of (key, sentence IDs shown); counts tokens as words."""

    def __init__(self, respond, tokenizer=True):
        self.respond, self.keys, self.seen, self.last_call = respond, [], {}, {}
        if tokenizer:
            self.count_tokens = words

    def complete(self, key, messages):
        self.keys.append(key)
        self.seen[key] = messages
        self.last_call = {"backend": "scripted"}
        out = self.respond(key, shown(messages))
        if isinstance(out, Exception):
            raise out
        return out


def extract(be, row=LONG, cc=CC):
    return run.extract_one(row, be, SYSTEM, [], INFO, "dev_subset", chunk_cfg=cc)


def _official_ok(line):
    jsonschema.validate(line, OFFICIAL_SCHEMA)
    return True


# ---- plan_chunks -------------------------------------------------------------------------------------------------

def test_every_sentence_in_a_chunk_and_overlap_keeps_sentence_ids():
    plan = chunking.plan_chunks(LINES, words, 400, 40)
    assert len(plan) > 2 and plan[0].start == 0 and plan[-1].end == len(LINES)
    covered = [i for c in plan for i in range(c.start, c.end)]
    assert set(covered) == set(range(len(LINES)))                     # every sentence in at least one chunk
    for a, b in zip(plan, plan[1:]):
        assert b.start < a.end <= b.end                              # consecutive chunks overlap, and progress
    # chunk views show the record's own sentence IDs: an overlapped sentence has the same ID in both chunks
    be = Scripted(lambda k, s: pred())
    extract(be)
    views = [shown(be.seen[f"NW-0051#c{c.index}"]) for c in plan]
    for c, v in zip(plan, views):
        assert v == [short_sid(SIDS[i]) for i in range(c.start, c.end)]
    for v1, v2 in zip(views, views[1:]):
        assert set(v1) & set(v2)


def test_overlap_reaches_target_and_chunks_respect_threshold():
    sizes = [words(x) + 1 for x in LINES]
    for th in (300, 400, 600):
        plan = chunking.plan_chunks(LINES, words, th, 40)
        for a, b in zip(plan, plan[1:]):
            ov = sum(sizes[b.start:a.end])
            # overlap reaches the target, unless the previous chunk had nothing more to give or the next
            # sentence leaves no room for it inside the window
            assert ov >= 40 or b.start == a.start + 1 or sizes[a.end - 1] + sizes[a.end] > th
        for c in plan:
            assert c.tokens <= th or c.end - c.start == 1            # only a lone over-long sentence exceeds it
            assert sum(sizes[c.start:c.end]) == c.tokens


def test_no_room_for_overlap_still_covers_everything():
    plan = chunking.plan_chunks(LINES, words, 300, 40)    # s001 (73) + s002 (263) do not fit in 300
    assert plan[1].start == plan[0].end == 2
    assert set(i for c in plan for i in range(c.start, c.end)) == set(range(len(LINES)))


def test_over_threshold_sentence_is_its_own_chunk_never_split():
    plan = chunking.plan_chunks(LINES, words, 100, 20)                # s002 has 262 words
    big = [c for c in plan if c.start <= 2 < c.end]
    assert any(c.end - c.start == 1 and c.start == 2 for c in big)
    assert set(i for c in plan for i in range(c.start, c.end)) == set(range(len(LINES)))


@pytest.mark.parametrize("t,o", [(0, 0), (100, 100), (100, -1)])
def test_bad_parameters_rejected(t, o):
    with pytest.raises(ValueError):
        chunking.plan_chunks(LINES, words, t, o)


# ---- routing -----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("threshold,expect_chunks", [(TOTAL + 1, 1), (TOTAL, 1), (TOTAL - 1, 2)])
def test_below_and_equal_threshold_single_path_above_chunked(threshold, expect_chunks):
    be = Scripted(lambda k, s: pred(safety=asp(-1, "s007", SIDE_EFFECTS)) if "s007" in s else pred())
    r = extract(be, cc={"threshold_tokens": threshold, "overlap_tokens": 40})
    assert r["body_tokens"] == TOTAL
    if expect_chunks == 1:
        assert r["n_chunks"] == 1 and be.keys == ["NW-0051"] and "chunks" not in r
        # the MR 09 single call: exactly the MR 09 messages, raw output kept as one string
        assert be.seen["NW-0051"] == build_messages(REC, SYSTEM, [])
        assert isinstance(r["raw_output"], str)
    else:
        assert r["n_chunks"] >= 2 and be.keys[0] == "NW-0051#c0" and "NW-0051" not in be.keys
    assert r["status"] == "ok" and _official_ok(r["official"])


def test_single_path_output_unchanged_by_chunking_config():
    resp = pred(safety=asp(-1, "s007", SIDE_EFFECTS))
    plain = run.extract_one(LONG, Scripted(lambda k, s: resp), SYSTEM, [], INFO, "dev_subset")
    routed = extract(Scripted(lambda k, s: resp), cc={"threshold_tokens": TOTAL, "overlap_tokens": 40})
    assert plain["official"] == routed["official"] and plain["citations"] == routed["citations"]


def test_short_item_single_path_with_replay_style_estimate():
    row = DEV["FDA-0014"]
    be = Scripted(lambda k, s: pred(safety=asp(-1, "s001", "Rash, Ocular toxicity", "hcp")), tokenizer=False)
    r = extract(be, row=row, cc=CFG["chunking"])
    assert r["n_chunks"] == 1 and r["token_count_source"] == "estimate_utf8_bytes_div3" and r["status"] == "ok"


def test_frozen_config_keeps_every_dev_item_on_single_path():
    """CHUNK-001: no dev item exceeds the frozen threshold even under the over-counting estimate."""
    th = CFG["chunking"]["threshold_tokens"]
    for row in DEV.values():
        rec = to_record(row, "dev_subset")
        body = "\n".join(chunking.line(short_sid(s.sid), s.text) for s in rec.sentences)
        assert chunking.estimate_tokens(body) <= th, row["item_id"]


# ---- merge and adjudication --------------------------------------------------------------------------------------

def _chunk_of(sid_label):
    plan = chunking.plan_chunks(LINES, words, CC["threshold_tokens"], CC["overlap_tokens"])
    i = SIDS.index(f"NW-0051#{sid_label}")
    return [c.index for c in plan if c.start <= i < c.end]


def test_agreeing_chunks_merge_without_adjudication():
    def respond(key, sids):
        a = {}
        if "s007" in sids:
            a["safety"] = asp(-1, "s007", SIDE_EFFECTS)
        if "s019" in sids:
            a["convenience"] = asp(1, "s019", ORAL)
        return pred(**a)
    be = Scripted(respond)
    r = extract(be)
    assert "adjudication" not in r and not any(k.endswith("#adj") for k in be.keys)
    o = r["official"]
    assert o["safety"]["polarity"] == -1 and o["safety"]["span"] == SIDE_EFFECTS
    assert o["convenience"]["polarity"] == 1 and o["convenience"]["span"] == ORAL     # seen by one chunk only: kept
    assert r["status"] == "ok" and _official_ok(o)


def test_conflict_triggers_adjudication_and_score_comes_from_it_not_average():
    def respond(key, sids):
        if key.endswith("#adj"):
            assert "s007" in sids and "s019" in sids               # relevant sentences of both chunk judgments
            return pred(safety=asp(-1, "s007", SIDE_EFFECTS))
        a = {}
        if "s007" in sids and "s019" not in sids:
            a["safety"] = asp(-2, "s007", SIDE_EFFECTS)
        if "s019" in sids and "s007" not in sids:
            a["safety"] = asp(2, "s019", ORAL)
        return pred(**a)
    assert not set(_chunk_of("s007")) & set(_chunk_of("s019"))
    be = Scripted(respond)
    r = extract(be)
    assert be.keys[-1] == "NW-0051#adj"
    assert r["adjudication"]["fields"] == ["safety"] and r["adjudication"]["status"] == "ok"
    assert r["official"]["safety"]["polarity"] == -1          # adjudicated; the chunk average would be 0
    assert r["official"]["safety"]["span"] == SIDE_EFFECTS
    assert {j["polarity"] for j in r["adjudication"]["chunk_judgments"]["safety"] if j} == {-2, 2}
    assert r["status"] == "ok" and _official_ok(r["official"])


def test_signal_type_conflict_adjudicated():
    def respond(key, sids):
        if key.endswith("#adj"):
            return pred("access_pricing", "yes", access_cost=asp(1, "s001", _span("s001")))
        if key == "NW-0051#c0":
            return pred("access_pricing", "yes", access_cost=asp(1, "s001", _span("s001")))
        return pred("none", "no")
    be = Scripted(respond)
    r = extract(be)
    assert set(r["adjudication"]["fields"]) == {"signal_type", "actionable"}
    assert r["official"]["signal_type"] == "access_pricing" and r["official"]["actionable"] == "yes"


def _span(sid_label):
    s = REC.sentences[SIDS.index(f"NW-0051#{sid_label}")]
    return s.text[:60].rstrip()


def test_failed_aspect_adjudication_gives_null_not_average():
    def respond(key, sids):
        if key.endswith("#adj"):
            return "not json"
        if "s007" in sids and "s019" not in sids:
            return pred(safety=asp(-2, "s007", SIDE_EFFECTS))
        if "s019" in sids and "s007" not in sids:
            return pred(safety=asp(2, "s019", ORAL))
        return pred()
    r = extract(Scripted(respond))
    assert r["official"]["safety"] is None and r["status"] == "partial"
    assert "adjudication_failed:safety" in r["error_state"]
    assert r["adjudication"]["error_state"].startswith("adjudication: invalid_json")


def test_failed_item_level_adjudication_writes_no_official_record():
    def respond(key, sids):
        if key.endswith("#adj"):
            return RuntimeError("server down")
        return pred("safety" if key.endswith("#c0") else "none")
    r = extract(Scripted(respond))
    assert r["status"] == "error" and r["official"] is None and r["error_state"].startswith("backend_error")


def test_chunk_failure_fails_the_item():
    r = extract(Scripted(lambda k, s: "" if k.endswith("#c1") else pred()))
    assert r["status"] == "error" and r["official"] is None and r["error_state"] == "chunk 1: empty_output"


# ---- citations ---------------------------------------------------------------------------------------------------

def test_merged_citations_pass_mr07_and_are_never_concatenated():
    def respond(key, sids):
        a = {}
        if "s007" in sids:
            a["safety"] = asp(-1, "s007", SIDE_EFFECTS)
        if "s019" in sids:
            a["convenience"] = asp(1, "s019", ORAL)
        return pred(**a)
    r = extract(Scripted(respond))
    for a, sid in r["merged_sentence_ids"].items():
        span = r["official"][a]["span"]
        c = validate_citation(REC, sid, span)
        assert c.ok and LONG["text"][c.start:c.end] == span
        sent = REC.sentences[SIDS.index(sid)]
        assert sent.start <= c.start and c.end <= sent.end                     # inside one sentence
    assert all(v["status"] == "valid" for v in r["citations"].values())


def test_chunk_cannot_cite_a_sentence_it_was_not_shown():
    far = SIDS[-1].rsplit("#", 1)[1]
    far_text = REC.sentences[-1].text.split()[0]

    def respond(key, sids):
        if key == "NW-0051#c0":
            assert far not in sids
            return pred(safety=asp(-1, far, far_text))
        return pred()
    r = extract(Scripted(respond))
    assert r["official"]["safety"] is None
    assert "chunk0:citation:safety=invalid/unknown_sentence_id" in r["error_state"]


def test_relevant_window_cited_plus_neighbours_within_budget():
    idx = chunking.relevant_window(SIDS, ["NW-0051#s007", "NW-0051#s019"], LINES, words, 10_000)
    assert idx == [6, 7, 8, 18, 19, 20]
    tight = chunking.relevant_window(SIDS, ["NW-0051#s007", "NW-0051#s019"], LINES, words, 40)
    assert 7 in tight and 19 in tight and len(tight) <= 3


# ---- run meta and backend ----------------------------------------------------------------------------------------

def test_cli_records_chunk_counts(tmp_path, monkeypatch):
    items = tmp_path / "items.jsonl"
    items.write_text(json.dumps(LONG) + "\n" + json.dumps(DEV["FDA-0014"]) + "\n")
    cfg = dict(CFG, chunking=CC)
    cfg_path = tmp_path / "cfg.json"
    cfg_path.write_text(json.dumps(cfg))
    n = len(chunking.plan_chunks(LINES, chunking.estimate_tokens, 400, 40))
    responses = {f"NW-0051#c{k}": pred() for k in range(n)}
    responses["FDA-0014"] = pred(safety=asp(-1, "s001", "Rash, Ocular toxicity", "hcp"))
    rec = tmp_path / "rec.json"
    rec.write_text(json.dumps({"meta": {"kind": "fixed test response"}, "responses": responses}))
    out = tmp_path / "pred.jsonl"
    assert run.main(["--items", str(items), "--out", str(out), "--backend", "replay", "--recording", str(rec),
                     "--config", str(cfg_path)]) == 0
    meta = json.loads((tmp_path / "pred.jsonl.meta.json").read_text())
    assert meta["failures"] == [] and meta["n_chunks"] == {"NW-0051": n} and meta["n_model_calls"] == n + 1
    assert meta["chunking"] == cfg["chunking"] and len(meta["chunk_prompt_sha256"]) == 64
    internal = {r["item_id"]: r for r in read_jsonl(str(out) + ".internal.jsonl")}
    assert internal["NW-0051"]["n_chunks"] == n and internal["FDA-0014"]["n_chunks"] == 1
    assert all(_official_ok(p) for p in read_jsonl(out))


def test_llama_backend_counts_tokens_with_local_tokenize_endpoint():
    got = {}

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            got["path"] = self.path
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            data = json.dumps({"tokens": list(range(len(body["content"].split())))}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        be = LlamaServerBackend(f"http://127.0.0.1:{srv.server_port}", CFG["decoding"], timeout=10)
        assert be.count_tokens("a b c") == 3
    finally:
        srv.shutdown()
    assert got["path"] == "/tokenize"
