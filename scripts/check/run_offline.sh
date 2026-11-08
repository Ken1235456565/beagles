#!/usr/bin/env bash
# MR 22 — network-off acceptance run (docs/offline-verification.md).
#
# The network is cut and restored BY HAND (Wi-Fi off / cable out); this script never changes network or firewall
# settings. It only verifies that the network is off and then runs every check with one command:
#
#   scripts/check/run_offline.sh all [opts]   verify offline -> dedicated llama-server on 127.0.0.1 -> dev-side
#                                             inference -> bounded extractive QA -> a never-processed local document -> UI checks
#                                             (headless + live Streamlit on 127.0.0.1) -> evidence saved
#   scripts/check/run_offline.sh probe        only the network check (outside must fail; nothing is started)
#   scripts/check/run_offline.sh ui --out DIR Streamlit on 127.0.0.1 over the results of an `all` run (for video)
#
# all options:
#   --out DIR      output dir (repo-relative; default outputs/scratch/offline/<UTC stamp>)
#   --limit N      dev items to run (default: all 39; the full set is also checked against the dev ID set)
#   --new-id ID    unlabeled item to process as the new local document (default: first one with text whose
#                  prompt fits the context and that no file under outputs/, runs/, ci/ or tests/ mentions)
#   --rehearsal    allow the run with the network ON; evidence is marked mode=rehearsal and is not offline proof
#
# Every artefact goes to the output dir automatically: log.txt, network.txt, probe.txt, dev.jsonl, new.jsonl,
# assistant_qa.json, ui_check.json, ui_live.txt, evidence.json, report.md.
# Exit codes: 0 all passed; 1 a check failed; 2 usage / setup error; 3 network is still on (cut it, run again).
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT" || exit 2
ENV_FILE="${S2D_OFFLINE_ENV:-config/offline.env}"

die() { echo "run_offline: $*" >&2; exit 2; }

load_env() {   # KEY=VALUE lines, no shell expansion; values may contain spaces
  [[ -f "$ENV_FILE" ]] || die "missing $ENV_FILE"
  local line key val
  while IFS= read -r line || [[ -n "$line" ]]; do
    [[ -z "${line// }" || "$line" == \#* ]] && continue
    key="${line%%=*}"; val="${line#*=}"
    [[ "$line" == *=* && "$key" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || die "bad line in $ENV_FILE: $line"
    export "$key=$val"
  done < "$ENV_FILE"
}

load_env
UV="${UV:-uv}"
PY=("$UV" run --frozen python)
export PYTHONPATH=src
PORT="${S2D_PORT:-8091}"
UI_PORT="${S2D_UI_CHECK_PORT:-8599}"
HEALTH="http://127.0.0.1:${PORT}/health"

network_snapshot() {   # what the OS reports; supporting evidence only, the probe below is the proof
  echo "time_utc: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "-- scutil --nwi"; scutil --nwi 2>&1 | sed 's/^/  /'
  echo "-- route -n get default"; route -n get default 2>&1 | sed 's/^/  /'
}

probe_external() {   # 0 only if every outside host fails (by name AND by raw IP, so DNS alone is not the proof)
  local bad=0 url rc err code
  err=$(mktemp)
  for url in ${S2D_PROBE_EXTERNAL:-https://example.com https://1.1.1.1}; do
    code=$(curl -sS -m 5 --noproxy '*' -o /dev/null -w '%{http_code}' "$url" 2>"$err"); rc=$?
    # HTTP responses and TLS certificate errors both prove remote reachability.
    if [[ $rc -eq 0 || $rc -eq 60 || "$code" =~ ^[1-5][0-9][0-9]$ ]]; then
      echo "external $url: REACHABLE (curl exit $rc, HTTP $code) -> network is still ON"; bad=1
    else
      echo "external $url: unreachable (curl exit $rc: $(tr -d '\n' <"$err"))"
    fi
  done
  rm -f "$err"
  return $bad
}

probe_local() {
  local body
  if body=$(curl -sS -m 5 --noproxy '*' "$HEALTH" 2>&1); then
    echo "localhost $HEALTH: ok ($body)"
  else
    echo "localhost $HEALTH: FAILED ($body)"; return 1
  fi
}

MODE=offline OUT="" LIMIT="" NEW_ID="" ISOLATION_NOTE=""
parse_args() {
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --out) OUT="${2:?--out needs a dir}"; shift 2 ;;
      --limit) [[ "${2:-}" =~ ^[1-9][0-9]*$ ]] || die "--limit needs a positive integer"; LIMIT="$2"; shift 2 ;;
      --new-id) NEW_ID="${2:?--new-id needs an item_id}"; shift 2 ;;
      --rehearsal) MODE=rehearsal; shift ;;
      --isolation-note) ISOLATION_NOTE="${2:?--isolation-note needs your actual isolation method}"; shift 2 ;;
      *) die "unknown option: $1" ;;
    esac
  done
  [[ -z "$OUT" || "$OUT" != /* ]] || die "--out must be repo-relative"
  OUT="${OUT:-outputs/scratch/offline/$(date -u +%Y%m%dT%H%M%SZ)}"
}

PIDS=()
cleanup() { local p; for p in "${PIDS[@]:-}"; do [[ -n "$p" ]] && kill "$p" 2>/dev/null; done; }
trap cleanup EXIT

port_free() { ! lsof -nP -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1; }

start_server() {   # dedicated server: no other session shares its slots/context, timings are this run's own
  [[ -f "${S2D_MODEL:-}" ]] || die "S2D_MODEL not found: ${S2D_MODEL:-unset}"
  port_free "$PORT" || die "port $PORT is already in use; set S2D_PORT in $ENV_FILE to a free port"
  echo "starting dedicated llama-server on 127.0.0.1:$PORT ($S2D_MODEL); log $OUT/llama-server.log"
  llama-server -m "$S2D_MODEL" --host 127.0.0.1 --port "$PORT" -c 8192 --jinja --reasoning off \
    -np 1 >"$OUT/llama-server.log" 2>&1 &
  PIDS+=($!)
  local pid=$!
  for _ in $(seq 1 180); do
    curl -sf -m 2 --noproxy '*' "$HEALTH" >/dev/null && return 0
    kill -0 "$pid" 2>/dev/null || die "llama-server exited; see $OUT/llama-server.log"
    sleep 1
  done
  die "llama-server not healthy after 180 s"
}

cmd_all() {
  parse_args "$@"
  [[ -d "$OUT" && -n "$(ls -A "$OUT" 2>/dev/null)" ]] && die "$OUT already has files; use a new --out"
  mkdir -p "$OUT" || die "cannot create $OUT"
  exec > >(tee -a "$OUT/log.txt") 2>&1
  echo "== MR 22 offline run: mode=$MODE out=$OUT commit=$(git rev-parse HEAD) dirty=$(git status --porcelain -uno | wc -l | tr -d ' ')"

  echo "== 1/7 network state (cut by hand before this run)"
  network_snapshot | tee "$OUT/network.txt"
  probe_external | tee "$OUT/probe.txt"; local ext_rc=${PIPESTATUS[0]}
  if [[ $ext_rc -ne 0 && $MODE == offline ]]; then
    echo
    echo ">>> 网络仍然连通：请手动关闭 Wi-Fi / 拔掉网线，然后重新运行同一条命令。未记录任何断网证据。"
    echo ">>> Network is still ON: turn Wi-Fi off / unplug the cable by hand, then run the same command again."
    exit 3
  fi
  if [[ $MODE == offline && -z "$ISOLATION_NOTE" ]]; then
    die "--isolation-note is required: describe how you manually disconnected all external network paths"
  fi

  local dev_items=data/rehydrated/dev_subset.full.jsonl unl=data/rehydrated/unlabeled.full.jsonl
  [[ -f "$dev_items" ]] || die "missing $dev_items (local rehydrated dev text)"
  [[ -f "$unl" ]] || die "missing $unl"

  echo "== 2/7 model + dedicated localhost server"
  local model_sha expected_sha
  model_sha=$(shasum -a 256 "$S2D_MODEL" | cut -d' ' -f1) || die "cannot hash $S2D_MODEL"
  expected_sha=$("${PY[@]}" -c 'import json; print(json.load(open("config/default.json"))["model"]["sha256"])') || exit 1
  [[ "$model_sha" == "$expected_sha" ]] || die "model hash does not match the frozen config"
  echo "file=$S2D_MODEL sha256=$model_sha"
  llama-server --version 2>&1 | head -1
  start_server
  probe_local | tee -a "$OUT/probe.txt"; local loc_rc=${PIPESTATUS[0]}
  [[ $loc_rc -eq 0 ]] || { echo "localhost check failed"; exit 1; }
  # same config as production, only server.url points at the dedicated port
  "${PY[@]}" -c 'import json,sys; c=json.load(open("config/default.json")); c["server"]["url"]=sys.argv[2]
open(sys.argv[1],"w").write(json.dumps(c, indent=1)+"\n")' "$OUT/config.json" "http://127.0.0.1:$PORT" || exit 1

  echo "== 3/7 dev-side inference"
  local dev_args=(--items "$dev_items" --out "$OUT/dev.jsonl" --work-dir "$OUT/dev-work" --backend llama
                  --config "$OUT/config.json" --model-file "$S2D_MODEL")
  if [[ -n "$LIMIT" ]]; then dev_args+=(--limit "$LIMIT"); else dev_args+=(--expect dev_subset); fi
  local t0 t1 dev_rc
  t0=$(date +%s)
  "${PY[@]}" scripts/runs/predict.py "${dev_args[@]}"; dev_rc=$?
  t1=$(date +%s)
  echo "dev predict exit=$dev_rc seconds=$((t1 - t0))"
  local val_args=("$OUT/dev.jsonl"); [[ -z "$LIMIT" ]] && val_args+=(--expect dev_subset)
  "${PY[@]}" scripts/check/validate_predictions.py "${val_args[@]}"; local dev_valid=$?

  echo "== 4/7 bounded local evidence assistant (same owned server, sequential)"
  # No second server or competing client. The previous pipeline command has completed.
  "${PY[@]}" - "$dev_items" "$OUT" "$PORT" <<'PY'; local assistant_rc=$?
# Assistant QA probe: functional receipt, not a separate network-isolation claim.
import hashlib, json, sys, time
from datetime import datetime, timezone
from pathlib import Path
from app.data import load_ui_data
from app import evidence_assistant as E
from cite import validate_quote
from s2d.models import ASPECTS
items, out, port = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
predictions = out / "dev.jsonl"
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
started = time.monotonic()
receipt = {"kind": "bounded_extractive_assistant_qa", "mode": "functional_probe",
           "generated_at": datetime.now(timezone.utc).isoformat(),
           "endpoint": f"http://127.0.0.1:{port}", "server_ownership": "Started by this acceptance script; used sequentially after development inference",
           "max_excerpts": 2, "model_inference_requested": False, "functional_passed": False,
           "offline_verified": False,
           "boundary": "Exact extract selection tests model execution and source fidelity, not clinical correctness or event-level rationale. Network isolation is assessed only by the parent evidence.json record."}
checks = {}
try:
    before = {"items_sha256": sha(items), "predictions_sha256": sha(predictions)}
    receipt["artifact_hashes"] = before
    data = load_ui_data(items, predictions)
    # Choose an actual output with a valid quote; never use development gold labels.
    eligible = []
    for row in data.records:
        for name in ASPECTS:
            aspect = getattr(row.prediction, name, None)
            if aspect is not None and validate_quote(row.internal_record, aspect.span).ok:
                readable = row.item.source != "fda_event" and 8 <= len(aspect.span.split()) and len(aspect.span) <= 1000
                eligible.append((not readable, len(aspect.span), row.item_id, row))
    if not eligible:
        raise ValueError("No exact aspect quotation in the fresh development outputs")
    chosen = min(eligible, key=lambda v: v[:3])[3]
    packet = E.build_packet([chosen], f"Select the exact local source extract for {chosen.item_id}.",
        intent="why", selected_item_ids=[chosen.item_id], max_excerpts=2,
        scope={"kind": "acceptance_probe", "material_ids": [chosen.item_id], **before})
    if not packet.excerpts:
        raise ValueError("Fresh development quotation was not retrieved")
    class RecordingBackend(E.ScopedLlamaBackend):
        raw_selection = None
        def complete(self, item_id, messages):
            self.raw_selection = super().complete(item_id, messages)
            return self.raw_selection
    backend = RecordingBackend(f"http://127.0.0.1:{port}", timeout=45)
    receipt["model_inference_requested"] = True
    answer = E.answer_question(packet, backend=backend)
    receipt.update(item_id=chosen.item_id, scope_hash=packet.scope_hash,
                   packet=packet.to_dict(), answer=answer.to_dict())
    checks["completed_model_response"] = answer.model_status == "completed"
    checks["normal_completion"] = answer.model_meta.get("finish_reason") == "stop"
    checks["nonempty_bounded_selection"] = 1 <= len(answer.excerpts) <= 2
    # Revalidate against the actual source, not just a model-provided quote or ID.
    checks["unchanged_valid_quotes"] = bool(answer.excerpts) and all(
        q.item_id == chosen.item_id and (check := validate_quote(chosen.internal_record, q.quote)).ok
        and (check.start, check.end, check.sentence_id) == (q.start, q.end, q.sentence_id)
        and chosen.item.text[q.start:q.end] == q.quote for q in answer.excerpts)
    if answer.model_status == "completed" and backend.raw_selection:
        selected = E.validate_selection(backend.raw_selection, packet)
        checks["response_matches_saved_selection"] = selected == answer.excerpts
        # This is the actual model response, saved only after strict validation.
        receipt["validated_model_response"] = json.loads(backend.raw_selection)
        receipt["model_response_sha256"] = hashlib.sha256(backend.raw_selection.encode()).hexdigest()
    else:
        checks["response_matches_saved_selection"] = False
        if backend.raw_selection:
            receipt["rejected_model_response_sha256"] = hashlib.sha256(backend.raw_selection.encode()).hexdigest()
    checks["artifacts_unchanged"] = before == {"items_sha256": sha(items), "predictions_sha256": sha(predictions)}
    receipt["functional_passed"] = all(checks.values())
except Exception as exc:
    receipt["error_type"] = type(exc).__name__
    receipt["message"] = "Assistant QA did not complete all strict checks; inspect the checks and local logs."
receipt.update(checks=checks, seconds=round(time.monotonic() - started, 3))
(out / "assistant_qa.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=1) + "\n")
print(json.dumps({"assistant_functional_passed": receipt["functional_passed"], "checks": checks,
                  "seconds": receipt["seconds"], "error_type": receipt.get("error_type")}, ensure_ascii=False))
sys.exit(0 if receipt["functional_passed"] else 1)
PY

  echo "== 5/7 new local document"
  "${PY[@]}" - "$unl" "$OUT/new_item.jsonl" "$NEW_ID" "$PORT" "$OUT/config.json" <<'PY' || exit 1
import json, subprocess, sys, urllib.request
from pipeline import fewshot as F, run as R
from pipeline.prompt import build_messages
from s2d.ingest import to_record
src, dst, want, port, config = sys.argv[1:6]
rows = [json.loads(l) for l in open(src) if l.strip()]
cfg, _, system, fewshot, _ = R.setup(config, "llama", None)
def post(path, data):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=json.dumps(data).encode(),
                                 headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=30))
n_ctx = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/props", timeout=10))["default_generation_settings"]["n_ctx"]
def prompt_tokens(r):   # the exact single-call prompt (system + BM25 few-shot + body), counted by the model tokenizer
    msgs = build_messages(to_record(r, "other"), system, F.resolve(fewshot, r))
    return len(post("/tokenize", {"content": post("/apply-template", {"messages": msgs})["prompt"]})["tokens"])
def fits(r):
    return prompt_tokens(r) + int(cfg["decoding"]["max_tokens"]) <= n_ctx
from pathlib import Path
# Scan prediction artifacts once. A mention in an input inventory is not proof
# of previous inference, and rescanning every log for every ID is needlessly slow.
processed = set()
current = Path(dst).parent.resolve()
for directory in ("outputs", "runs", "ci", "tests"):
    for path in Path(directory).rglob("*.jsonl"):
        if current in path.resolve().parents:
            continue
        try:
            for line in path.read_text().splitlines():
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if isinstance(row, dict) and row.get("item_id") and (
                    "signal_type" in row or isinstance(row.get("official"), dict)):
                    processed.add(row["item_id"])
        except (OSError, UnicodeError):
            continue
def seen(iid):
    return iid in processed
if want:
    pick = next((r for r in rows if r["item_id"] == want), None)
    if pick is None or not pick.get("text"):
        sys.exit(f"--new-id {want}: not in {src} or has no text")
    if seen(want):
        sys.exit(f"--new-id {want}: already appears in a local prediction artifact")
else:   # skip bodies whose prompt + max_tokens exceed n_ctx
    pick = next((r for r in rows if r.get("text") and not seen(r["item_id"]) and fits(r)), None)
    if pick is None:
        sys.exit("no never-processed unlabeled item with text that fits the context left")
open(dst, "w").write(json.dumps(pick, ensure_ascii=False) + "\n")
print(f"new document: {pick['item_id']} ({pick['source']}, {len(pick['text'])} chars, prompt {prompt_tokens(pick)} "
      f"tokens / n_ctx {n_ctx}): {pick.get('title', '')[:90]}")
print("Novelty check: no prediction for this ID found in local JSONL artifacts; this does not audit other machines.")
PY
  local new_id
  new_id=$("${PY[@]}" -c 'import json,sys;print(json.loads(open(sys.argv[1]).readline())["item_id"])' "$OUT/new_item.jsonl")
  local n0 n1 new_rc
  n0=$(date +%s)
  "${PY[@]}" scripts/runs/predict.py --items "$OUT/new_item.jsonl" --out "$OUT/new.jsonl" \
    --work-dir "$OUT/new-work" --backend llama --config "$OUT/config.json" --model-file "$S2D_MODEL"; new_rc=$?
  n1=$(date +%s)
  echo "new-document predict exit=$new_rc seconds=$((n1 - n0))"
  "${PY[@]}" scripts/check/validate_predictions.py "$OUT/new.jsonl"; local new_valid=$?
  echo "-- prediction for $new_id:"; cat "$OUT/new.jsonl"

  echo "== 6/7 UI"
  "${PY[@]}" -m pipeline.offline_view --out "$OUT"; local provenance_rc=$?
  local ui_predictions="$OUT/offline-$(basename "$OUT")-ui.jsonl"
  echo "-- headless page render (AppTest)"
  "${PY[@]}" - "$OUT" <<'PY'; local ui_rc=$?
import json, sys
from pathlib import Path
from streamlit.testing.v1 import AppTest
out = Path(sys.argv[1])
sys.argv = ["streamlit_app.py", "--items", str(out / "ui_items.jsonl"), "--predictions", str(out / f"offline-{out.name}-ui.jsonl")]
at = AppTest.from_file("src/app/streamlit_app.py", default_timeout=60)
# Acceptance inspects the whole supplied historical snapshot, not the default recent window.
at.session_state["period_preset"] = "Full snapshot"
at.run()
res = {"exception": [str(e.value) for e in at.exception], "tabs": [t.label for t in at.tabs],
       "expanders": len(list(at.expander)), "errors": [e.value for e in at.error],
       "citation_contexts": sum(e.label == "Read surrounding context" for e in at.expander),
       "publication_window": next((w.value for w in at.selectbox if w.key == "period_preset"), None)}
(out / "ui_check.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n")
print(json.dumps(res, ensure_ascii=False))
expected_tabs = ["Overview", "Trends", "Evidence library", "Review queue", "Method & quality"]
sys.exit(1 if res["exception"] or res["errors"] or not res["citation_contexts"] or res["tabs"] != expected_tabs or res["publication_window"] != "Full snapshot" else 0)
PY
  echo "-- live Streamlit on 127.0.0.1:$UI_PORT"
  local live_rc=1
  if port_free "$UI_PORT"; then
    "$UV" run --frozen streamlit run src/app/streamlit_app.py --server.address 127.0.0.1 --server.port "$UI_PORT" \
      --server.headless true --browser.gatherUsageStats false -- \
      --items "$OUT/ui_items.jsonl" --predictions "$ui_predictions" >"$OUT/streamlit.log" 2>&1 &
    PIDS+=($!)
    for _ in $(seq 1 60); do curl -sf -m 2 --noproxy '*' "http://127.0.0.1:$UI_PORT/_stcore/health" >/dev/null && break; sleep 1; done
    {
      echo "health: $(curl -sS -m 5 --noproxy '*' "http://127.0.0.1:$UI_PORT/_stcore/health" 2>&1)"
      echo "page: HTTP $(curl -sS -m 5 --noproxy '*' -o /dev/null -w '%{http_code}' "http://127.0.0.1:$UI_PORT/" 2>&1)"
      echo "listen:"; lsof -nP -iTCP:"$UI_PORT" -sTCP:LISTEN 2>&1 | sed 's/^/  /'
    } | tee "$OUT/ui_live.txt"
    grep -q '^health: ok' "$OUT/ui_live.txt" && grep -q '^page: HTTP 200' "$OUT/ui_live.txt" \
      && ! grep -E 'TCP \*:|TCP 0\.0\.0\.0:' "$OUT/ui_live.txt" >/dev/null && live_rc=0
    kill "${PIDS[${#PIDS[@]}-1]}" 2>/dev/null
  else
    echo "port $UI_PORT busy; live UI check failed" | tee "$OUT/ui_live.txt"
  fi

  echo "== 7/7 evidence"
  # network re-checked at the end: it must still be off for the whole run to count
  echo "-- end of run"; probe_external | tee -a "$OUT/probe.txt"; local ext_end=${PIPESTATUS[0]}
  network_snapshot >>"$OUT/network.txt"
  "${PY[@]}" - "$OUT" "$MODE" "$model_sha" "$S2D_MODEL" "$new_id" "$((t1 - t0))" "$((n1 - n0))" \
      "$dev_rc" "$dev_valid" "$new_rc" "$new_valid" "$ui_rc" "$live_rc" "$ext_rc" "$ext_end" "$PORT" "$ISOLATION_NOTE" "$assistant_rc" "$provenance_rc" <<'PY'
import json, subprocess, sys
from pathlib import Path
(out, mode, sha, mfile, new_id, dev_s, new_s, dev_rc, dev_valid, new_rc, new_valid, ui_rc, live_rc, ext_rc,
 ext_end, port, isolation_note, assistant_rc, provenance_rc) = sys.argv[1:]
out = Path(out)
cfg = json.load(open("config/default.json"))["model"]
meta = lambda d: json.loads((out / d / "meta.json").read_text()) if (out / d / "meta.json").exists() else {}
dm, nm = meta("dev-work"), meta("new-work")
import hashlib
qa_path = out / "assistant_qa.json"
try:
    qa = json.loads(qa_path.read_text())
except (OSError, ValueError):
    qa = {}
try:
    ui_provenance = json.loads((out / "ui_provenance.json").read_text())
except (OSError, ValueError):
    ui_provenance = {}
source_files = ("src/app/streamlit_app.py", "src/app/workspace_ui.py", "src/app/workbench.py", "src/app/data.py",
                "src/app/decision_views.py", "src/app/review_ledger.py", "src/app/evidence_assistant.py",
                "src/app/branding.py", "src/app/evidence_path.py", "src/app/assets/beagle.png", "src/app/assistant_queries.py",
                "src/cards/cards.py", "src/cards/trends.py", ".streamlit/config.toml",
                "scripts/runs/serve_assistant.sh", "scripts/check/run_offline.sh",
                "src/s2d/provenance.py", "src/s2d/checks.py", "src/pipeline/offline_view.py", "config/ui_data.json")
missing_source_files = [p for p in source_files if not Path(p).is_file()]
checks = {"network_off_at_start": ext_rc == "0", "network_off_at_end": ext_end == "0",
          "operator_isolation_attestation": bool(isolation_note),
          "model_sha256_matches_config": sha == cfg["sha256"], "dev_predict": dev_rc == "0",
          "dev_schema_valid": dev_valid == "0", "new_doc_predict": new_rc == "0", "new_doc_schema_valid": new_valid == "0",
          "dev_no_failed_items": dm.get("n_failed") == 0,
          "new_doc_no_failed_items": nm.get("n_failed") == 0,
          "dev_complete": bool(dm.get("n_items")) and dm.get("n_ok", 0) + dm.get("n_partial", 0) == dm.get("n_items"),
          "ui_headless_citations": ui_rc == "0", "ui_live_localhost": live_rc == "0",
          "ui_model_provenance": provenance_rc == "0" and ui_provenance.get("passed") is True,
          "assistant_qa_completed": assistant_rc == "0" and qa.get("functional_passed") is True,
          "assistant_completed_response": qa.get("checks", {}).get("completed_model_response") is True,
          "assistant_unchanged_valid_quotes": qa.get("checks", {}).get("unchanged_valid_quotes") is True,
          "assistant_normal_completion": qa.get("checks", {}).get("normal_completion") is True,
          "assistant_artifacts_unchanged": qa.get("checks", {}).get("artifacts_unchanged") is True,
          "source_bundle_complete": not missing_source_files}
ev = {"mode": mode, "passed": all(checks.values()) and mode == "offline", "checks": checks,
      "verification": "Operator-controlled isolation with probes by name and raw IP at start and end. "
                      "These observations do not prove that every possible external network path is blocked.",
      "operator_isolation_note": isolation_note,
      "dirty": bool(subprocess.run(["git", "status", "--porcelain", "-uno"], capture_output=True, text=True).stdout.strip()),
      "input_sha256": dm.get("items_sha256"),
      "prediction_sha256": dm.get("predictions_sha256"),
      "commit": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
      "model": {"id": cfg["id"], "repo": cfg["repo"], "revision": cfg["revision"], "file": mfile,
                "quant": cfg["quant"], "sha256": sha, "llama_cpp_commit": cfg.get("llama_cpp_commit"),
                "server": f"dedicated llama-server 127.0.0.1:{port}"},
      "dev": {"n_items": dm.get("n_items"), "n_ok": dm.get("n_ok"), "n_partial": dm.get("n_partial"),
              "n_failed": dm.get("n_failed"), "fallback_ids": dm.get("fallback_ids"), "seconds": int(dev_s),
              "items_per_hour": round(3600 * (dm.get("n_items") or 0) / int(dev_s), 1) if int(dev_s) else None},
      "new_document": {"item_id": new_id, "seconds": int(new_s), "n_ok": nm.get("n_ok")},
      "ui_provenance": ui_provenance,
      "assistant_qa": {"receipt": "assistant_qa.json", "receipt_sha256": hashlib.sha256(qa_path.read_bytes()).hexdigest() if qa_path.is_file() else None,
                       "functional_passed": qa.get("functional_passed", False), "model_inference_requested": qa.get("model_inference_requested", False),
                       "item_id": qa.get("item_id"), "scope_hash": qa.get("scope_hash"), "artifact_hashes": qa.get("artifact_hashes", {}),
                       "model_meta": qa.get("answer", {}).get("model_meta", {}), "seconds": qa.get("seconds"),
                       "validated_model_response_present": bool(qa.get("validated_model_response")), "offline_verified": False},
      "missing_source_files": missing_source_files}
ev["rehearsal_passed"] = mode == "rehearsal" and all(v for k, v in checks.items()
    if not k.startswith("network_off_") and k != "operator_isolation_attestation")
ev["source_hashes"] = {p: hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in source_files if Path(p).is_file()}
(out / "evidence.json").write_text(json.dumps(ev, ensure_ascii=False, indent=1) + "\n")
mark = lambda b: "PASS" if b else "FAIL"
status = "PASS" if ev["passed"] else ("FUNCTIONAL REHEARSAL COMPLETE; offline acceptance unverified" if ev["rehearsal_passed"] else "FAIL")
lines = [f"# Medical workbench inference run — {status} ({mode})", "",
         f"- commit `{ev['commit']}`; model {cfg['id']} {cfg['quant']} `{sha}`",
         f"- dev: {ev['dev']['n_items']} items in {dev_s} s ({ev['dev']['items_per_hour']} items/h), "
         f"ok {ev['dev']['n_ok']} / partial {ev['dev']['n_partial']} / failed {ev['dev']['n_failed']}",
         f"- new document: {new_id} in {new_s} s",
         f"- bounded assistant QA: {mark(ev['assistant_qa']['functional_passed'])}; {ev['assistant_qa']['seconds']} s; see assistant_qa.json", "", "| check | result |", "| --- | --- |"]
lines += [f"| {k} | {mark(v)} |" for k, v in checks.items()]
(out / "report.md").write_text("\n".join(lines) + "\n")
print("\n".join(lines))
PY
  local ok
  ok=$("${PY[@]}" -c 'import json,sys;e=json.load(open(sys.argv[1]));print(e["passed"] or e.get("rehearsal_passed",False))' "$OUT/evidence.json")
  echo
  echo "== 结果 / result: $([[ $ok == True ]] && echo PASS || echo FAIL) (mode=$MODE)"
  [[ "$MODE" != rehearsal ]] || echo "ONLINE REHEARSAL ONLY: network isolation has not been verified."
  echo "== 数据已保存 / saved: $OUT  (report.md, evidence.json, log.txt ...)"
  echo "== 测试结束，现在可以手动恢复网络。 / Done: you can turn the network back on by hand."
  echo "   (录屏用界面 / UI for the video: scripts/check/run_offline.sh ui --out $OUT)"
  [[ $ok == True ]]
}

cmd_ui() {
  [[ "${1:-}" == "--out" && -n "${2:-}" ]] || die "usage: run_offline.sh ui --out DIR"
  local out="$2"
  local predictions="$out/offline-$(basename "$out")-ui.jsonl"
  [[ -f "$out/ui_items.jsonl" && -f "$predictions" ]] || die "$out has no prepared UI view (run all first)"
  exec "$UV" run --frozen streamlit run src/app/streamlit_app.py --server.address 127.0.0.1 \
    --server.port "${STREAMLIT_SERVER_PORT:-8501}" --browser.gatherUsageStats false -- \
    --items "$out/ui_items.jsonl" --predictions "$predictions"
}

case "${1:-}" in
  all) shift; cmd_all "$@" ;;
  probe) network_snapshot; if probe_external; then echo "PROBE PASS (network off)"; else echo "PROBE FAIL (network on)"; exit 3; fi ;;
  ui) shift; cmd_ui "$@" ;;
  *) sed -n '2,22p' "$0" >&2; exit 2 ;;
esac
