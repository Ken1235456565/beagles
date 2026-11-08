---
name: error-analysis
description: Break down dev-subset errors by the seven score.py metrics after an eval run — missed/extra aspects, span location, speaker attribution. Use when asked why a score is low or what to fix next.
---
Use only `data/dev_subset.jsonl` and dev-subset runs. Never look for or use holdout or test labels.

1. Pick the run: `runs/<run_id>/` (latest unless named). Predictions: `manifest.data_scoring.predictions_file`.
2. `PYTHONPATH=src uv run python .claude/skills/error-analysis/breakdown.py <predictions.jsonl>` prints per-item
   diffs vs gold: signal/actionable confusion, aspect FN/FP, polarity deltas, speaker mismatches, span overlap.
3. Prioritize in this order: (a) aspect misses (FN), (b) span location (low overlap / dropped as unlocatable —
   see `runs/<id>/pipeline_meta.json` notes), (c) speaker attribution; then signal and polarity.
4. For each cluster: cite 2–3 item IDs, the rule in LABELING_GUIDE that applies, and a proposed fix
   (prompt wording, ruling code via `/add-ruling`, or parsing). Do not apply fixes in this skill.
5. Write the analysis to `docs/agent/error_analysis/<run_id>.md` (run directories are generated; do not write there).
