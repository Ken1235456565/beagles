---
name: submit-check
description: Go through the submission checklist item by item before the 2026-11-08 11:00 deadline.
---

Report each item as PASS/FAIL with evidence.

1. `make check` — run it explicitly (pre-commit may have been skipped with `--no-verify`).
2. Official files: `make check` covers baseline hashes; also `git diff baseline-official -- data/official` is empty.
3. Predictions: `outputs/predictions/test/<run_id>.jsonl` exists, 240 lines, `scripts/check/validate_predictions.py
   --expect test` OK, hash equals `runs/<run_id>/manifest.json`, produced at the frozen commit.
4. Offline evidence exists (`/offline-verify` record) for the frozen commit/model.
5. Holdout verification done externally for the frozen commit; if results influenced changes, disclosed in README.
6. Model: name/repo/revision/sha256 in `config/default.json`; model license permits use; weights or name included.
7. README: setup, `make prepare`, `make serve`, `make predict`, UI launch, offline note, cost per 100 items
   (from the run manifest), known limitations.
8. No secrets, no dev-machine paths (`make check`), no PubMed text committed (`data/rehydrated/` ignored), canary
   string not published.
9. Final: tag the submitted commit `submission`; list what is being submitted.
