"""MR 09: single-call extraction with fixed responses (no model). Fixture text comes from the dev subset only."""
import copy
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import jsonschema
import pytest

from pipeline import run
from pipeline.backends import LlamaServerBackend, ReplayBackend
from pipeline.prompt import build_messages, item_block, output_schema
from s2d import checks
from s2d.ingest import to_record
from s2d.io import REPO, read_jsonl
from s2d.models import ASPECTS, SIGNAL_TYPES, SPEAKERS, Prediction
from s2d.split import load_dev

OFFICIAL_SCHEMA = json.loads((REPO / "data/official/schema/prediction.schema.json").read_text())
SYSTEM = (REPO / "prompts/system.md").read_text(encoding="utf-8")
CFG = run.load_config("config/default.json")
DEV = {r["item_id"]: r for r in load_dev()}
ROW = DEV["FDA-0014"]   # "... [s001] Reactions: Rash, Ocular toxicity. ..."

GOOD = {"signal_type": "safety", "actionable": "no", "efficacy": None,
        "safety": {"polarity": -1, "speaker": "hcp", "sentence_id": "s001", "span": "Rash, Ocular toxicity"},
        "convenience": None, "access_cost": None, "evidence_quality": None,
        "comment": "Single adverse-event report; capped at -1."}


class Fixed:
    """Backend returning one fixed response (or raising)."""

    def __init__(self, raw, exc=None):
        self.raw, self.exc, self.last_call, self.seen = raw, exc, {}, None

    def complete(self, item_id, messages):
        self.seen = messages
        if self.exc:
            raise self.exc
        self.last_call = {"backend": "fixed"}
        return self.raw


INFO = run.run_info(CFG, LlamaServerBackend(CFG["server"]["url"], CFG["decoding"]))


def extract(raw, row=ROW, exc=None):
    return run.extract_one(row, Fixed(raw, exc), SYSTEM, [], INFO, "dev_subset")


def _with(**kw):
    d = copy.deepcopy(GOOD)
    d.update(kw)
    return json.dumps(d)


def _official_ok(line) -> bool:
    jsonschema.validate(line, OFFICIAL_SCHEMA)
    Prediction.model_validate(line)
    return checks.check_prediction_rows([line], {ROW["item_id"]: ROW["text"]}) == []


# ---------- end to end ----------
def test_dev_item_end_to_end_passes_schema_and_citation():
    r = extract(json.dumps(GOOD))
    assert r["status"] == "ok" and r["error_state"] is None
    line = r["official"]
    assert set(line) <= set(OFFICIAL_SCHEMA["properties"]) and "sentence_id" not in line["safety"]
    assert _official_ok(line)
    assert line["safety"] == {"polarity": -1, "speaker": "hcp", "span": "Rash, Ocular toxicity"}
    c = r["citations"]["safety"]
    assert c["status"] == "valid" and c["sentence_id"] == "FDA-0014#s001"
    assert ROW["text"][c["start"]:c["end"]] == "Rash, Ocular toxicity"


def test_cli_writes_official_internal_and_meta(tmp_path):
    items = tmp_path / "items.jsonl"
    items.write_text(json.dumps(ROW) + "\n")
    rec = tmp_path / "rec.json"
    rec.write_text(json.dumps({"meta": {"kind": "fixed test response", "model": CFG["model"],
                                        "decoding": CFG["decoding"]},
                               "responses": {"FDA-0014": json.dumps(GOOD)}}))
    out = tmp_path / "pred.jsonl"
    assert run.main(["--items", str(items), "--out", str(out), "--backend", "replay", "--recording", str(rec)]) == 0
    preds = read_jsonl(out)
    assert len(preds) == 1 and _official_ok(preds[0])
    meta = json.loads((tmp_path / "pred.jsonl.meta.json").read_text())
    assert meta["failures"] == [] and meta["n_items"] == meta["n_predicted"] == 1
    (internal,) = read_jsonl(str(out) + ".internal.jsonl")
    call = internal["calls"][0]
    assert call["model"]["file"] == CFG["model"]["file"] and call["quant"] == "Q8_0"
    assert call["decoding"] == CFG["decoding"] and call["seed"] == CFG["decoding"]["seed"]


def test_internal_record_has_model_quant_decoding_seed():
    r = extract(json.dumps(GOOD))
    call = r["calls"][0]
    for k in ("model", "quant", "decoding", "seed"):
        assert call[k] is not None, k
    assert call["model"]["sha256"] == CFG["model"]["sha256"] and call["model"]["revision"]
    assert call["decoding"]["temperature"] == CFG["decoding"]["temperature"]
    assert "elapsed_s" in call and call["backend"] == "fixed"   # per-call backend info merged in


# ---------- negative cases: error state, no illegal official record ----------
@pytest.mark.parametrize("raw,state", [
    ('{"signal_type": "safety", "actionable": ', "invalid_json"),
    ("signal: safety", "invalid_json"),
    ("[1, 2]", "invalid_json"),
    ("", "empty_output"),
    ("   \n", "empty_output"),
    (None, "empty_output"),
    ("I'm sorry, but I can't help with that request.", "refusal"),
    ("I cannot provide medical labels.", "refusal"),
    (_with(safety={"polarity": 3, "speaker": "hcp", "sentence_id": "s001", "span": "Rash"}), "schema_invalid"),
    (_with(safety={"polarity": -3, "speaker": "hcp", "sentence_id": "s001", "span": "Rash"}), "schema_invalid"),
    (_with(safety={"polarity": "1", "speaker": "hcp", "sentence_id": "s001", "span": "Rash"}), "schema_invalid"),
    (_with(safety={"polarity": -1, "speaker": "doctor", "sentence_id": "s001", "span": "Rash"}), "schema_invalid"),
    (_with(signal_type="other"), "schema_invalid"),
    (_with(extra=1), "schema_invalid"),
    (json.dumps({k: v for k, v in GOOD.items() if k != "signal_type"}), "schema_invalid"),  # no silent default
    (json.dumps({k: v for k, v in GOOD.items() if k != "convenience"}), "schema_invalid"),
    (_with(safety={"polarity": -1, "speaker": "hcp", "sentence_id": "s001", "span": "Rash…"}), "schema_invalid"),
])
def test_invalid_output_gets_error_state_and_no_official(raw, state):
    r = extract(raw)
    assert r["status"] == "error" and r["official"] is None
    assert r["error_state"].split(":")[0] == state, r["error_state"]
    assert r["raw_output"] == raw


def test_backend_failure_is_recorded():
    r = extract(None, exc=ConnectionRefusedError("llama-server not running"))
    assert r["status"] == "error" and r["official"] is None
    assert r["error_state"].startswith("backend_error: ConnectionRefusedError")


def test_unknown_sentence_id_nulls_aspect_with_error_state():
    bad = _with(safety={"polarity": -1, "speaker": "hcp", "sentence_id": "s099", "span": "Rash, Ocular toxicity"})
    r = extract(bad)
    assert r["status"] == "partial" and r["official"]["safety"] is None
    assert "safety=invalid/unknown_sentence_id" in r["error_state"]
    assert _official_ok(r["official"])


def test_span_from_another_sentence_is_rejected():
    bad = _with(safety={"polarity": -1, "speaker": "hcp", "sentence_id": "s000", "span": "Rash, Ocular toxicity"})
    r = extract(bad)
    assert r["official"]["safety"] is None and "safety=invalid/outside_sentence" in r["error_state"]


def test_paraphrased_span_is_rejected():
    bad = _with(safety={"polarity": -1, "speaker": "hcp", "sentence_id": "s001", "span": "rash and eye toxicity"})
    r = extract(bad)
    assert r["official"]["safety"] is None and "safety=invalid/not_verbatim" in r["error_state"]


def test_cli_does_not_write_failed_items(tmp_path):
    rows = [ROW, DEV["FDA-0016"]]
    items = tmp_path / "items.jsonl"
    items.write_text("".join(json.dumps(r) + "\n" for r in rows))
    rec = tmp_path / "rec.json"
    rec.write_text(json.dumps({"meta": {"kind": "fixed test response"},
                               "responses": {"FDA-0014": json.dumps(GOOD), "FDA-0016": "not json"}}))
    out = tmp_path / "pred.jsonl"
    run.main(["--items", str(items), "--out", str(out), "--backend", "replay", "--recording", str(rec)])
    assert [p["item_id"] for p in read_jsonl(out)] == ["FDA-0014"]
    meta = json.loads((tmp_path / "pred.jsonl.meta.json").read_text())
    assert meta["n_items"] == 2 and meta["n_predicted"] == 1
    assert meta["failures"] == [{"item_id": "FDA-0016", "error": "invalid_json: no JSON object in model output"}]
    states = {r["item_id"]: r["status"] for r in read_jsonl(str(out) + ".internal.jsonl")}
    assert states == {"FDA-0014": "ok", "FDA-0016": "error"}


def test_long_comment_truncated_with_note():
    r = extract(_with(comment=" ".join(["w"] * 25)))
    assert r["status"] == "ok" and len(r["official"]["comment"].split()) == 20
    assert any("comment truncated" in n for n in r["notes"])


# ---------- prompt and output constraint ----------
def test_prompt_gives_full_text_as_sentence_ids():
    rec = to_record(ROW, "dev_subset")
    msgs = build_messages(rec, SYSTEM, [])
    assert msgs[0] == {"role": "system", "content": SYSTEM} and len(msgs) == 2
    user = msgs[-1]["content"]
    for s in rec.sentences:
        assert f"[{s.sid.split('#')[1]}] {s.text}" in user
    assert ROW["title"] in user and '"source": "fda_event"' in user


def test_prompt_without_text_says_unavailable():
    row = dict(ROW, text=None)
    assert "(text unavailable)" in item_block(to_record(row, "other"))


def test_system_prompt_definitions_are_guide_verbatim():
    guide_lines = set((REPO / "data/official/LABELING_GUIDE.md").read_text(encoding="utf-8").splitlines())
    sect = SYSTEM.split("## Labeling guide (verbatim)\n", 1)[1].split("\n## Output\n", 1)[0]
    copied = [ln for ln in sect.splitlines() if ln.strip()]
    assert len(copied) > 50
    assert [ln for ln in copied if ln not in guide_lines] == []
    for name in (*SIGNAL_TYPES, *SPEAKERS, *ASPECTS):
        assert re.search(rf"\b{name}\b", sect), name


def test_output_schema_is_mr06_schema_plus_sentence_id():
    s = output_schema()
    p = Prediction.model_json_schema()
    assert set(s["properties"]) == set(p["properties"]) - {"item_id"}
    assert set(ASPECTS) <= set(s["required"]) and "item_id" not in s["required"]
    asp = s["$defs"]["Aspect"]
    assert asp["required"] == ["polarity", "speaker", "sentence_id", "span"] and asp["additionalProperties"] is False
    assert asp["properties"]["polarity"] == p["$defs"]["Aspect"]["properties"]["polarity"]
    jsonschema.validate(GOOD, s)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(json.loads(_with(safety={"polarity": 3, "speaker": "hcp", "sentence_id": "s001",
                                                     "span": "Rash"})), s)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(json.loads(_with(safety={"polarity": -1, "speaker": "hcp", "span": "Rash"})), s)


def test_llama_backend_is_localhost_only_and_schema_constrained():
    with pytest.raises(ValueError):
        LlamaServerBackend("http://10.0.0.5:8080", {})
    be = LlamaServerBackend("http://127.0.0.1:8080", CFG["decoding"], schema=output_schema())
    body = be.request_body([{"role": "user", "content": "x"}])
    assert body["response_format"]["type"] == "json_schema"
    assert body["response_format"]["json_schema"]["schema"] == output_schema()
    assert body["seed"] == CFG["decoding"]["seed"] and body["temperature"] == CFG["decoding"]["temperature"]


def test_llama_backend_against_local_stub():
    """A localhost stub stands in for llama-server: request shape in, per-call metadata out."""
    got = {}

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            got["path"] = self.path
            got["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            resp = {"model": "SmolLM3-Q8_0.gguf", "usage": {"prompt_tokens": 9, "completion_tokens": 5},
                    "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(GOOD)}}]}
            data = json.dumps(resp).encode()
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
        be = LlamaServerBackend(f"http://127.0.0.1:{srv.server_port}", CFG["decoding"], timeout=10,
                                schema=output_schema())
        r = run.extract_one(ROW, be, SYSTEM, [], run.run_info(CFG, be), "dev_subset")
    finally:
        srv.shutdown()
    assert got["path"] == "/v1/chat/completions" and "response_format" in got["body"]
    assert r["status"] == "ok" and _official_ok(r["official"])
    call = r["calls"][0]
    assert call["served_model"] == "SmolLM3-Q8_0.gguf" and call["finish_reason"] == "stop"
    assert call["reasoning_returned"] is False and call["seed"] == CFG["decoding"]["seed"]


def test_replay_run_info_comes_from_recording():
    be = ReplayBackend(REPO / "tests/recordings/replay_basic.json")
    info = run.run_info(CFG, be)
    assert info["backend"] == "replay" and info["model"] is None   # synthetic recording: no model claimed


# ---------- MR 14: source conventions (speaker by source, fda_event reaction span) ----------
from pipeline.parse import apply_source_conventions, reaction_span, source_speaker  # noqa: E402
from s2d.models import Item  # noqa: E402


def test_fda_event_speaker_and_reaction_span_from_dev_item():
    raw = _with(safety={"polarity": -1, "speaker": "regulator", "sentence_id": "s002",
                        "span": ROW["text"].split(". ")[2].split(";")[0]})       # "Serious: yes" (wrong field)
    r = extract(raw)
    assert r["official"]["safety"] == {"polarity": -1, "speaker": "hcp", "span": "Rash, Ocular toxicity"}
    assert any(n.startswith("source_convention:safety.speaker regulator->hcp") for n in r["notes"])
    assert _official_ok(r["official"])


@pytest.mark.parametrize("source,text,expected", [
    ("pubmed", None, "researcher"), ("ctgov", None, "company"), ("press_release", "x", "company"),
    ("fda_label", None, "regulator"), ("fda_notice", None, "regulator"), ("news", "Reporter: physician.", None),
    ("fda_event", "Reactions: Rash. Serious: no. Reporter: physician.", "hcp"),
    ("fda_event", "Reactions: Rash. Serious: no. Reporter: pharmacist.", "hcp"),
    ("fda_event", "Reactions: Rash. Serious: no. Reporter: other health professional.", "hcp"),
    ("fda_event", "Reactions: Rash. Serious: no. Reporter: consumer.", "patient"),
    ("fda_event", "Reactions: Rash. Serious: no. Reporter: lawyer.", None),
    ("fda_event", "Reactions: Rash. Serious: no.", None),
])
def test_source_speaker(source, text, expected):
    assert source_speaker(source, text) == expected


@pytest.mark.parametrize("reactions,expected", [
    ("Hepatotoxicity", "Hepatotoxicity"),
    ("Death, Cytokine release syndrome, Pneumonitis, Off label use, Skin fragility",
     "Death, Cytokine release syndrome, Pneumonitis"),                 # stops before a special reaction
    ("Off label use, Rash, Diarrhoea", "Rash, Diarrhoea"),             # leading special skipped
    ("Off label use, Drug ineffective", None),                         # nothing to cite as safety
])
def test_reaction_span(reactions, expected):
    text = f"Suspect product: osimertinib. Reactions: {reactions}. Serious: yes; outcome: death. Reporter: consumer."
    off = reaction_span(text)
    assert (text[off[0]:off[1]] if off else None) == expected


def test_news_keeps_model_speaker_and_null_aspects_stay_null():
    row = next(r for r in DEV.values() if r["source"] == "news" and r.get("text"))
    item = Item.model_validate(row)
    pred = Prediction.model_validate({"item_id": row["item_id"], "signal_type": "efficacy", "actionable": "no",
                                      "efficacy": {"polarity": 1, "speaker": "hcp", "span": row["text"][:10]},
                                      "safety": None, "convenience": None, "access_cost": None,
                                      "evidence_quality": None})
    out, notes = apply_source_conventions(item, pred)
    assert out == pred and notes == []


# ---------- MR 14: aspect sweep (one follow-up call for first-pass-null aspects) ----------
from pipeline import sweep  # noqa: E402

SWEEP = {"enabled": True}
EFF = {"polarity": 0, "speaker": "hcp", "sentence_id": "s000", "span": "Suspect product: amivantamab"}


class Keyed:
    """Backend answering by call key (item_id, item_id#sweep); records the calls it got."""

    def __init__(self, responses, exc_keys=()):
        self.responses, self.exc_keys, self.last_call, self.calls = responses, set(exc_keys), {}, []

    def complete(self, key, messages):
        self.calls.append((key, messages))
        if key in self.exc_keys:
            raise TimeoutError("slow")
        self.last_call = {"backend": "keyed"}
        return self.responses[key]


def swept(responses, exc_keys=(), cfg=SWEEP):
    be = Keyed(responses, exc_keys)
    return run.extract_one(ROW, be, SYSTEM, [], INFO, "dev_subset", sweep_cfg=cfg), be


def _null_except_safety(d):
    return {a: None for a in ASPECTS if a != "safety" and d.get(a) is None}


def test_sweep_off_by_default_makes_one_call():
    r, be = swept({"FDA-0014": json.dumps(GOOD)}, cfg=None)
    assert [k for k, _ in be.calls] == ["FDA-0014"] and "sweep" not in r


def test_sweep_fills_only_missing_aspects_and_keeps_first_pass():
    missing = [a for a in ASPECTS if a != "safety"]
    reply = {a: None for a in missing} | {"efficacy": EFF}
    r, be = swept({"FDA-0014": json.dumps(GOOD), "FDA-0014#sweep": json.dumps(reply)})
    key, msgs = be.calls[1]
    assert key == "FDA-0014#sweep" and msgs[-2] == {"role": "assistant", "content": json.dumps(GOOD)}
    assert ", ".join(missing) in msgs[-1]["content"]
    line = r["official"]
    assert line["efficacy"] == {"polarity": 0, "speaker": "hcp", "span": "Suspect product: amivantamab"}
    assert line["safety"]["span"] == "Rash, Ocular toxicity" and line["signal_type"] == "safety"
    assert r["sweep"]["asked"] == missing and r["sweep"]["filled"] == ["efficacy"]
    assert r["citations"]["efficacy"]["status"] == "valid" and _official_ok(line)


def test_sweep_span_that_fails_citation_stays_null():
    reply = {a: None for a in ASPECTS if a != "safety"} | {"efficacy": {**EFF, "span": "osimertinib works well"}}
    r, _ = swept({"FDA-0014": json.dumps(GOOD), "FDA-0014#sweep": json.dumps(reply)})
    assert r["official"]["efficacy"] is None and r["sweep"]["filled"] == []
    assert any(n.startswith("sweep:citation:efficacy=invalid") for n in r["notes"]) and r["status"] == "ok"


@pytest.mark.parametrize("reply", [
    json.dumps({a: None for a in ASPECTS}),                                    # re-answers a filled aspect
    json.dumps({"efficacy": EFF}),                                             # missing required keys
    "not json", "",
])
def test_bad_sweep_output_keeps_first_pass(reply):
    r, _ = swept({"FDA-0014": json.dumps(GOOD), "FDA-0014#sweep": reply})
    first, _ = swept({"FDA-0014": json.dumps(GOOD)}, cfg=None)
    assert r["official"] == first["official"] and r["status"] == "ok"
    assert r["sweep"]["status"] == "error" and any(n.startswith("sweep_failed") for n in r["notes"])


def test_sweep_backend_error_keeps_first_pass():
    r, _ = swept({"FDA-0014": json.dumps(GOOD)}, exc_keys={"FDA-0014#sweep"})
    assert r["status"] == "ok" and r["official"]["safety"] is not None
    assert r["sweep"]["error_state"].startswith("backend_error: TimeoutError")


def test_no_missing_aspect_means_no_sweep_call():
    full = dict(GOOD, **{a: EFF for a in ASPECTS if a != "safety"})
    r, be = swept({"FDA-0014": json.dumps(full)})
    assert len(be.calls) == 1 and r["sweep"]["status"] == "skipped"


def test_sweep_schema_and_backend_copy():
    s = sweep.schema(["efficacy", "convenience"])
    assert s["required"] == ["efficacy", "convenience"] and s["additionalProperties"] is False
    jsonschema.validate({"efficacy": EFF, "convenience": None}, s)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate({"efficacy": EFF, "convenience": None, "safety": None}, s)
    be = LlamaServerBackend(CFG["server"]["url"], CFG["decoding"], schema=output_schema())
    b2 = sweep.backend_for(be, ["efficacy"])
    assert b2.schema["required"] == ["efficacy"] and be.schema == output_schema()
    assert b2.request_body([])["response_format"]["json_schema"]["schema"]["required"] == ["efficacy"]


def test_fresh_sweep_does_not_show_first_answer():
    reply = {a: None for a in ASPECTS if a != "safety"} | {"efficacy": EFF}
    r, be = swept({"FDA-0014": json.dumps(GOOD), "FDA-0014#sweep": json.dumps(reply)},
                  cfg={"enabled": True, "show_first": False})
    msgs = be.calls[1][1]
    assert [m["role"] for m in msgs] == ["system", "user"] and "Label ONLY these aspects" in msgs[-1]["content"]
    assert r["official"]["efficacy"]["span"] == "Suspect product: amivantamab" and r["sweep"]["show_first"] is False


def test_sweep_span_cap_discards_long_spans_only():
    long_eff = {**EFF, "span": "Suspect product: amivantamab"}
    reply = {a: None for a in ASPECTS if a != "safety"} | {"efficacy": long_eff}
    cfg = {"enabled": True, "max_span_words": 2}
    r, _ = swept({"FDA-0014": json.dumps(GOOD), "FDA-0014#sweep": json.dumps(reply)}, cfg=cfg)
    assert r["official"]["efficacy"] is None and r["sweep"]["too_long"] == ["efficacy"]
    assert "sweep:efficacy=span_over_2_words" in r["notes"] and r["official"]["safety"] is not None
    r, _ = swept({"FDA-0014": json.dumps(GOOD), "FDA-0014#sweep": json.dumps(reply)},
                 cfg={"enabled": True, "max_span_words": 3})
    assert r["official"]["efficacy"] is not None and r["sweep"]["too_long"] == []


def test_sweep_timeout_applies_to_the_sweep_call_only():
    be = LlamaServerBackend(CFG["server"]["url"], CFG["decoding"], schema=output_schema())
    assert sweep.backend_for(be, ["efficacy"], 60).timeout == 60 and be.timeout == 300
    assert sweep.backend_for(be, ["efficacy"]).timeout == 300
