---
name: batch-run
description: Resumable batch prediction over test or unlabeled items, optionally split across machines, with merge checks.
---

1. Shard by item_id: each machine gets a disjoint ID list (`--ids` on `python -m pipeline.run`), output to
   `outputs/predictions/shards/<host>-<n>.jsonl` (pipeline only).
2. Resume: before a rerun, compute IDs already present in the shard and pass only the remaining IDs.
3. Retries: at most 2 retries per item; items still failing go to the failure list in `<out>.meta.json`.
   Do not hand-write lines for failed items (missing items score as `none`).
4. Merge with a script that checks: no duplicate IDs, no missing IDs vs `data/official/data/test_inputs.jsonl`,
   every line passes `scripts/check/validate_predictions.py --expect test`. Write the merged file to
   `outputs/predictions/test/<run_id>.jsonl` and create a run directory with a manifest (scored: false).
5. All shards must share the same commit, config hash and model sha256; refuse to merge otherwise.
