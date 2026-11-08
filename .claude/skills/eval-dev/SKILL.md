---
name: eval-dev
description: Run the dev-subset evaluation with the official scorer and record the run.
---

1. `make check` must pass. Confirm llama-server is up on 127.0.0.1 (`curl -s 127.0.0.1:8080/health`).
2. For ablations, set switches in the environment, one run per setting, e.g. `RULING_7=0 make eval-dev`.
3. `make eval-dev`. It writes `outputs/predictions/dev_subset/<run_id>.jsonl` and
   `runs/<run_id>/{manifest.json,score_raw.json,pipeline_meta.json}`. Do not edit any of them.
4. Report numbers **copied from `runs/<run_id>/score_raw.json`** — never recompute. Add to the report only:
   text coverage (`manifest.data_scoring.text_coverage`; PubMed items without rehydrated text are skipped by
   the citation check) and `n_failures`. These are notes, not adjustments.
5. `make runs-summary`. Compare only against runs in the same group (same items/split/scorer hash and coverage).
6. Fill pending rows in `docs/rule_checklist.md` and `docs/agent/STATUS.md` with the run directory.
