# Offline UI provenance integration — 2026-11-08

- User authorized supplementing the script, merging `codex/beagle-query-relevance` into main, running local CI, then providing manual network-isolation instructions. Code merged through [PR #7](https://github.com/Ken1235456565/hackathon-nov7/pull/7) and [PR #8](https://github.com/Ken1235456565/hackathon-nov7/pull/8), main `0c20c40`.
- Starting main: `f89642b`. Main's illustrated guide was retained while fixture-default instructions were reconciled with verified real-model startup. Runtime fixes: `3bd0303` and `76f6752`.
- `pipeline.offline_view` copies only fresh pipeline results, preserves dev/new inputs, metadata and per-item calls, and emits a distinct unscored manifest with original per-batch timing records. Explicit per-shard input bindings are hash checked and compared against displayed sources. The production gate remains active. The parent requires `ui_model_provenance` and hashes 20 runtime files.

## Local CI

- `UV_OFFLINE=1 uv sync --frozen`: passed.
- `PYTHONDONTWRITEBYTECODE=1 make check`: **856 passed**, one expected warning from the deliberate external-socket-block test.
- `PYTHONDONTWRITEBYTECODE=1 make replay-check`: **passed**; official raw scorer output and gate artifacts remain under `outputs/scratch/replay-check/`. This is a replay regression, not a new live quality estimate.
- `bash -n scripts/check/run_offline.sh` and `git diff --check`: passed.
- Regressions retain both original batches unchanged and reject replay, changed prediction/internal/input files, missing receipts, different config keys, failures and mismatched displayed sources. The emitted manifest must contain all required sections; an incomplete manifest produces a diagnostic instead of an exception.
- GitHub Actions runs 42498314268 / 42498318881 failed at startup, before any job, with no logs; the latter cannot be retried. The original remote head `680e35c` already had this failure. This is not recorded as a remote CI pass; the user requested local CI.

## Current complete online rehearsal

Command: `PYTHONDONTWRITEBYTECODE=1 scripts/check/run_offline.sh all --rehearsal --out outputs/scratch/offline/query-merge-final-rehearsal-20261108`.

- The run started at `76f6752`; a concurrent documentation-only base merge advanced the completion receipt to `438fe5b222f19e0fe79ed30f703d34bb7d297a34`, `dirty=false`. All **20** runtime source hashes independently matched the completed build and main. That Git change did not alter runtime files.
- Actual SmolLM3-3B Q8_0 weights matched frozen SHA-256 `8aa8cc74656137174a1988d993b00828e65a86fd68773412b632a75aa1373248`; llama.cpp `cd959bae9`, owned loopback 8091, one slot, sequential clients.
- Fresh dev: **39**, 176 seconds, **24 ok / 15 partial / 0 failed / 0 fallback**.
- New local document: **U-NW-00003**, 11 seconds, **1 partial / 0 failed**; schema/citation checks passed. Novelty covers local prediction artifacts only; prior local new-document results were included in the scan.
- Ask Beagle: actual bounded selection completed in **2.142 seconds** with normal stop, supplied IDs, unchanged quotations/offsets and unchanged source/prediction artifacts.
- UI provenance: **40 sources / 40 verified results / 0 failed**; manifest `runs/offline-query-merge-final-rehearsal-20261108-ui/manifest.json`, SHA-256 `a5539634f7e85f76bf9cc7d9a4573d2e3642f38bb6fd3460983026d7df1f4287`.
- Unpatched production UI: five tabs, Full snapshot, **2** actual quotation contexts, no exception/error. Live loopback 8599 health and page passed; owned processes stopped afterwards.
- **Functional rehearsal passed**: `mode=rehearsal`, `rehearsal_passed=true`, `passed=false`. External probes remained reachable. This is **not system-level offline acceptance**, clinical validation or a model quality evaluation.

## Earlier attempt and correction

The earlier `query-merge-rehearsal-20261108` attempt at `3bd0303` passed its functional stages but a subsequent local CI run found its manifest missing the required `time_cost` section. This also exposed the existing checker's undefined `exact` variable on the missing-section path. The builder now copies original batch timing records; the checker reports missing sections correctly. The earlier manifest was moved unchanged to that attempt's `archived-manifest-missing-time-cost/` directory; no recorded value was edited. That first receipt is historical and is not current-build acceptance.

All actual receipts, source bodies and model/UI logs stay local under the named scratch/run directories. Frozen 240-row competition predictions, model, extraction prompts, default inference configuration, rulings, recordings and historical scores were not changed. The local historical 238-result default view requires original final-batch artifacts that are absent on this machine; use `run_offline.sh ui --out <new-attempt>` for the fresh, verified acceptance view.

Current-build network-off acceptance remains pending the human procedure in [OFFLINE_DEMO](../../OFFLINE_DEMO.md). Retain the new attempt directory and its named runs/ manifest directory intact.
