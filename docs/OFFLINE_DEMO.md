# Medical Affairs workbench: real inference and offline demo

This runbook uses the frozen SmolLM3-3B Q8_0 model, existing pipeline, local evidence and the current workbench. It never changes network or firewall settings. Do not modify the final test prediction file for a demo.

## Service map and preparation

The normal workspace uses port 8501; batch extraction defaults to 8080. The optional Ask Beagle selector uses `scripts/runs/serve_assistant.sh` on 8092, checks frozen weight hashes before startup and uses one slot. Product-help questions and deterministic evidence inspection need no model. The offline script below owns separate ports 8091/8599 and supplies the 8091 endpoint for its bounded assistant check; it does not depend on the user's optional 8092 process. Keep each server to one inference client at a time.

`make prepare` prepares dependencies and allowed PubMed snapshots, not model weights. All required weights, runtime executables and dependencies must already be local. Startup over the verified real-model result view is documented in [README](../README.md) and [UI](UI.md). Synthetic fixtures are test-only; browsing saved real results does not count as fresh inference.

## UI provenance for fresh acceptance results

The script runs `pipeline.offline_view` after dev/new inference. It copies those pipeline outputs into `ui_items.jsonl` and `offline-<attempt-directory>-ui.jsonl`, then writes the required `runs/offline-<attempt-directory>-ui/manifest.json`. Each shard remains bound to its own original input file, saved metadata and per-item llama receipts. No historical metadata or frozen prediction is rewritten. The production provenance gate checks the combined view before the UI renders; replay, altered files, missing calls and failed items still block acceptance.

`ui_provenance.json` records the manifest location/hash and verified counts; the parent receipt requires `ui_model_provenance=true`. Keep the entire attempt directory **and its named runs/ directory** together. The 238-result default product view is separate and is not a replacement for the complete 240-row competition submission.

## What is already demonstrated

The workbench restores existing PubMed snapshots only after matching IDs, metadata and body hashes. Model-run provenance is matched by input and prediction artifact hashes. The prepared command runs fresh local inference; replay fixtures are not used for this demonstration.

An online rehearsal is not an offline acceptance result. Inspect `mode`, `passed`, `rehearsal_passed`, every check, source hashes, `assistant_qa.json` and partial/failure counts in `evidence.json`. A valid quotation proves source fidelity, not clinical correctness.

## Before disconnecting

1. Open a terminal in the repository root. Keep the current `127.0.0.1:8501` workbench open.
2. Confirm dependencies, `models/SmolLM3-Q8_0.gguf`, the complete local development snapshot and unlabeled snapshot are already present. No downloads occur during the demo.
3. Copy the command below while connected. Stop other inference runs. The script uses its own loopback model port 8091 and UI-check port 8599, and one inference slot.
4. Start a screen recording if required for the submission. The operator manually turns Wi-Fi off and disconnects Ethernet or other external network paths. An assistant chat may disconnect too; the terminal continues locally.

## One command after manual isolation

```bash
PYTHONDONTWRITEBYTECODE=1 scripts/check/run_offline.sh all \
  --isolation-note "Wi-Fi turned off manually; Ethernet disconnected; no other external network path"
```

Use an isolation note that describes what you actually did. The default processes all 39 development items and one unlabeled item for which no local prediction artifact is found. Retain the full development set for acceptance. `--limit 3` is only a short pipeline rehearsal: those items may produce no aspect quotations, in which case the strict UI citation-context gate correctly fails. Report the smaller sample size and actual result explicitly. The novelty check concerns this repository's local JSONL artifacts, not every other machine or prior human exposure.

The script refuses to run inference if either external probe is reachable. An HTTP response or TLS certificate error counts as reachable. It hashes the actual weights before loading, starts its own localhost server, performs real inference, validates output/schema/citations/IDs, then uses the same owned 8091 server for a sequential bounded evidence-assistant check. It renders the five-tab workbench with AppTest using **Full snapshot** so the default recent window cannot hide historical development quotations, checks a live loopback UI, rechecks the external probes and writes a receipt. It stops only the processes it started.

The assistant check uses only a quotation actually present in the **fresh development predictions** and the verified local source; it does not read a gold answer into the model. At most two excerpts are supplied. Passing requires a completed model response with normal completion (`finish_reason=stop`), a nonempty selection of those supplied IDs, unchanged quotation text and offsets, and unchanged input/prediction hashes. An unavailable model, rejected output, `insufficient` response or deterministic fallback fails this acceptance gate even if the UI can still show retrieved evidence. This tests bounded extract selection; it does not establish clinical correctness, actionability, speaker accuracy or applicability.

`assistant_qa.json` saves the exact validated JSON model response, packet scope hash, source slices, model metadata, elapsed time and individual checks. Rejected free prose is not copied into the record; its hash and failure status can be retained. The subreceipt always says `offline_verified=false`: only the parent run's network checks and operator isolation evidence can support the overall offline result. The parent `evidence.json` binds the assistant receipt by SHA-256.

The evidence combines the operator's isolation statement, system network snapshots, domain and raw-IP probes before/after, and successful localhost requests. Two unreachable endpoints alone do not establish that every possible external path was blocked. Browser interaction and browser network inspection still require a recording or operator observation.

## Inspect the saved result, then restore connectivity manually

Every attempt gets a fresh directory under `outputs/scratch/offline/`. Read `report.md`, `evidence.json`, `assistant_qa.json`, `probe.txt`, `network.txt`, `ui_check.json`, `ui_provenance.json`, and the model/UI logs. Check failures rather than treating a process exit or valid JSON alone as proof of completion.

The receipt records model hash, run mode, code revision/dirty state, source hashes, input/prediction hashes, assistant checks, counts, partial results and elapsed time. The twenty-file source bundle includes the provenance validator, acceptance-view builder, UI defaults and the active `workspace_ui.py`, decision views, review ledger, evidence assistant, product-question router, Beagle branding, evidence trail, supplied logo and `scripts/runs/serve_assistant.sh`; a receipt for an older UI is not current-build evidence. Documentation-only changes can change the Git revision without changing runtime source hashes; compare the saved source bundle as well as the revision, and keep the receipt’s original commit and results intact. `ui_check.json` must record `publication_window=Full snapshot` as well as actual citation contexts and all five tabs. Files can contain licensed evidence or local network details; they remain local and are not committed. Recover the actual directory from the terminal's final message.

A successful full acceptance has `mode=offline`, `passed=true`, `dirty=false`, all checks true, `dev.n_items=39`, `dev.n_failed=0`, one new document, a completed assistant selection and `ui_provenance.n_verified=40`. Partial results are recorded separately; do not call them complete extractions. Keep the original receipt unchanged, including its commit and actual isolation statement. Check the source hashes against the final build.

For browser footage, stay disconnected after `all` finishes. Copy the printed attempt directory into a terminal variable and reopen that exact view:

```bash
S2D_ACCEPTANCE_OUT=outputs/scratch/offline/<actual-attempt-directory>
scripts/check/run_offline.sh ui --out "$S2D_ACCEPTANCE_OUT"
```

Open the printed localhost URL (normally port 8501; stop any older UI there first). Inspect all five tabs, expand an exact quotation and its local surrounding context, and inspect Method & quality for the current-build offline record. The automatic run already performs an actual Ask Beagle selection and saves `assistant_qa.json`; its owned 8091 server stops at completion. Interactive model selection after the run needs the separate `scripts/runs/serve_assistant.sh` process on 8092; start it in another terminal using existing weights if needed for footage. Built-in product help and deterministic inspection need no model server. Stop the footage UI with Ctrl-C, then restore connectivity manually and share the directory name. Do not report acceptance as passed until the actual receipt and recording support it.

## Online rehearsal, clearly labeled

```bash
PYTHONDONTWRITEBYTECODE=1 scripts/check/run_offline.sh all --rehearsal
```

`mode=rehearsal` always keeps `passed=false` for offline acceptance. `rehearsal_passed=true` only means the functional checks passed. Network checks can correctly show FAIL while connected. Source and run provenance are preserved.

The current full online rehearsal is `outputs/scratch/offline/query-merge-final-rehearsal-20261108/`: it started at runtime fix `76f6752` and recorded completion at `438fe5b` after a documentation-only base merge. All twenty runtime source hashes match main. The 39 development items took 176 seconds (24 ok, 15 partial, 0 failed, 0 fallback); U-NW-00003 took 11 seconds (partial, 0 failed). The bounded assistant completed a validated selection in 2.142 seconds. Production provenance verified all 40 combined results, the UI rendered five tabs and two quotation contexts under Full snapshot, and live loopback checks passed. `rehearsal_passed=true`, `passed=false`: this remains an online functional rehearsal. See [integration evidence](agent/evidence/offline-ui-provenance.md) for the complete manifest, local CI, source identity, earlier failed-attempt archive and limitations. Earlier receipts stay historical and are never edited to acquire a new outcome.

## Product-question and relevance demonstration

The full inference rehearsal is separate from question-routing acceptance. On the actual loaded scope, check that `What if I have more data?` shows built-in help with no clinical quotations or model/search actions. An unrelated query must show no candidates and disable model selection. For an actually matched medical-content query, inspect the selection basis, product identity, exact quotation and unresolved applicability; deterministic retrieval alone must not acquire a successful-model label. Existing browser and real-model examples are recorded in [ask-beagle-relevance](agent/evidence/ask-beagle-relevance.md), not newly established by reading this runbook.

## Three-minute product demonstration

Follow `docs/MEDICAL_STORY.md`: Overview → administration reading list → Trends → select a voice → click a point → read its exact quotation and local context → return to Overview → write a question for the medical lead → add an analysis objection → Review queue → record a local review decision → preview and export Markdown or the print-ready HTML brief. The HTML can be printed or saved as PDF by the operator; local approval is not authenticated medical signoff and no email is sent.

The analysis is a historical review through October 2026. Do not describe the December 2025 approval as this week's discovery. Do not equate injection time with total visit time, or PALOMA-3's previously treated population with MARIPOSA's first-line comparison.
