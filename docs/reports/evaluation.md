# Evaluation report

Official numbers are copied verbatim from `runs/<id>/score_raw.json` (output of `data/official/scoring/score.py`);
nothing is recomputed. Generate a new entry with:

```bash
PYTHONPATH=src uv run --frozen python scripts/runs/predict.py --items data/rehydrated/dev_subset.full.jsonl --out outputs/scratch/dev.jsonl --work-dir outputs/scratch/dev_work --expect dev_subset --backend llama
PYTHONPATH=src uv run --frozen python scripts/runs/score_dev.py --pred outputs/scratch/dev.jsonl --work-dir outputs/scratch/dev_work
```

The scoring stage (`scripts/runs/score_dev.py`, `src/s2d/evaluation.py`) refuses the test set (no gold) and refuses
holdout gold unless `--allow-holdout`, `S2D_ALLOW_HOLDOUT=1` and a gold file outside the repository (MR 24, human).

## Current product versus evaluation artifacts

The current Beagle workspace adds five-page source review, task/speaker filters, a separate human-review ledger, Markdown/HTML exports and bounded Ask Beagle assistance. These presentation and review features do not change this report’s historical predictions or official scores. Exact quotation matching and assistant extract selection are not new accuracy metrics. See [UI](../UI.md), [architecture](../ARCHITECTURE.md) and [the current runtime evidence](../agent/evidence/ask-beagle-relevance.md). The recorded online rehearsal is functional evidence, not a new scored evaluation or network-off acceptance result.

## How the composite is formed
composite 由 score.py 自身计算：signal_macro_f1、actionable_f1、aspect_f1、max(polarity_qwk, 0)、speaker_accuracy（null 按 0）、span_f1（null 按 0）六项，citation_validity 非 null 时作为第七项，取算术平均。本报告只抄录，不重算。citation_validity 为 null 表示无有正文的可核对引用，此时 composite 是六项平均，不与七项平均的成绩直接比较。

Body text: items with null text are skipped by score.py's citation check; items whose text does not match the
official `text_sha256` are passed to score.py with text null (never treated as verified full text). The scorer is
unchanged. Every run records its coverage label; runs with different coverage are not compared directly.

## Runs

### 20261107-183920-lady-PdeMacBook-Pro-eec1c75 — hour-9 baseline (dev side, 39 items)
- Model: SmolLM3-3B Q8_0 (provisional default), llama.cpp llama-server, ctx 8192, reasoning off; M1 Max.
- Coverage: 39/39 text (hash ok 39, mismatch 0, missing 0).

| Metric | Value |
|---|---|
| signal_macro_f1 | 0.2425 |
| actionable_f1 | 0.4865 |
| aspect_f1 | 0.549 |
| polarity_qwk | 0.6784 |
| speaker_accuracy | 0.5714 |
| span_f1 | 0.1893 |
| citation_validity | 1.0 |
| **composite** | **0.531** |

- Human-reviewed subset (score.py `human_reviewed_only`, 10 items; subset diagnostic, not independent validation):
  composite 0.5123.
- Internal diagnostics (not official): aspect precision 1.0, recall 0.3784 (TP 14 / FP 0 / FN 23). Priority issues:
  aspect missed 23, citation location 14, speaker attribution 6. Error entries per metric: signal 21, actionable 19,
  aspect 23, polarity 7, speaker 6, span 14, citation 0. Full lists: `runs/20261107-183920-lady-PdeMacBook-Pro-eec1c75/evaluation.json`.
- Format failures 0/39. Throughput 1,207.9 items/hour (M1 Max, no chunking).
- Cost per 100 items: 298.0 s wall clock on M1 Max; USD not computed (no hourly rate given; not zero).
  Counted: per-item wall clock of the full flow; excluded: model download, setup, human review, idle time.
- Semantic spot checks ("present in text" vs "supports the conclusion"): not yet done; dev side only when done.

## MR 14 — aspect recall, citation location, speaker attribution (dev subset, 39 items)

Error list and grouping: `docs/agent/error_analysis/20261107-185345-lady-PdeMacBook-Pro-1b0ef20.md`.
SmolLM3-3B Q8_0, temperature 0, seed 0, rulings all on (MR 13). Steps 1–3 are scored by replaying the baseline's
real model outputs (`outputs/scratch/mr14_base_replay.json`, built from the baseline run's internal records), so
each delta comes from the code change alone; the live 1+2+3 run reproduced the replay exactly. Values are
`score_raw.json` `all` verbatim.

| Variant | Run | signal | actionable | aspect | qwk | speaker | span | citation | composite | aspect P / R (internal) | failures |
|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline MR 13 all_on (live) | `runs/20261107-185345-lady-PdeMacBook-Pro-1b0ef20` | 0.3353 | 0.5806 | 0.549 | 0.6806 | 0.5714 | 0.1893 | 1.0 | 0.558 | 1.0 / 0.3784 | 0 |
| +1 speaker by source (replay) | `runs/20261107-194000-lady-PdeMacBook-Pro-6beeb6b` | 0.3353 | 0.5806 | 0.549 | 0.6806 | 1.0 | 0.1893 | 1.0 | 0.6193 | 1.0 / 0.3784 | 0 |
| +2 fda_event reaction span (replay) | `runs/20261107-194018-lady-PdeMacBook-Pro-2e11272` | 0.3353 | 0.5806 | 0.549 | 0.6806 | 1.0 | 0.4812 | 1.0 | 0.661 | 1.0 / 0.3784 | 0 |
| +3 same-sentence relocation (replay) | `runs/20261107-194214-lady-PdeMacBook-Pro-6375d1a` | 0.3353 | 0.5806 | 0.5769 | 0.6977 | 1.0 | 0.4492 | 1.0 | 0.6628 | 1.0 / 0.4054 | 0 |
| 1+2+3 (live, determinism check) | `runs/20261107-194415-lady-PdeMacBook-Pro-6375d1a` | 0.3353 | 0.5806 | 0.5769 | 0.6977 | 1.0 | 0.4492 | 1.0 | 0.6628 | 1.0 / 0.4054 | 0 |
| 1+2+3 + quote folding (replay) | `runs/20261107-194828-lady-PdeMacBook-Pro-285feb0` | 0.3353 | 0.5806 | 0.5769 | 0.6977 | 1.0 | 0.4492 | 1.0 | 0.6628 | 1.0 / 0.4054 | 0 |
| 4a prompt: aspect checklist + span (live, rejected) | `runs/20261107-194711-lady-PdeMacBook-Pro-aa28360` | 0.3215 | 0.5625 | 0.5098 | 0.7124 | 1.0 | 0.5069 | 1.0 | 0.659 | 0.9286 / 0.3514 | 0 |
| 4b prompt: span guidance only (live, rejected) | `runs/20261107-195101-lady-PdeMacBook-Pro-5c4e9f6` | 0.3801 | 0.5161 | 0.52 | 0.786 | 1.0 | 0.5323 | 1.0 | 0.6764 | 1.0 / 0.3514 | 1 |
| **final** 1+2+3, MR 13 prompt (live) | `runs/20261107-195326-lady-PdeMacBook-Pro-0d9a7ad` | 0.3353 | 0.5806 | 0.5769 | 0.6977 | 1.0 | 0.4492 | 1.0 | 0.6628 | 1.0 / 0.4054 | 0 |
| 5a sweep, continues first conversation (live) | `runs/20261107-195943-lady-PdeMacBook-Pro-aa56546` | 0.3353 | 0.5806 | 0.5769 | 0.6977 | 1.0 | 0.4492 | 1.0 | 0.6628 | 1.0 / 0.4054 | 0 |
| 5b sweep, fresh question (live) | `runs/20261107-202315-lady-PdeMacBook-Pro-efa0332` | 0.3353 | 0.5806 | 0.6567 | 0.6961 | 1.0 | 0.3777 | 1.0 | 0.6638 | 0.7333 / 0.5946 | 0 |
| 5b replay (reproduction check) | `runs/20261107-204824-lady-PdeMacBook-Pro-171fc8f` | 0.3353 | 0.5806 | 0.6567 | 0.6961 | 1.0 | 0.3777 | 1.0 | 0.6638 | 0.7333 / 0.5946 | 0 |
| 5c = 5b + 15-word span cap (replay, criteria fixed beforehand; fails) | `runs/20261107-204825-lady-PdeMacBook-Pro-171fc8f` | 0.3353 | 0.5806 | 0.6071 | 0.6957 | 1.0 | 0.4065 | 1.0 | 0.6608 | 0.8947 / 0.4595 | 0 |

Priority issue counts (internal diagnostics), baseline → final: aspect missed 23 → 22, citation location 14 → 10,
speaker attribution 6 → 0. Aspect precision / recall 1.0 / 0.378 → 1.0 / 0.405.

- Step 1 (speaker by source, guide table; news keeps the model's speaker; fda_event from `Reporter:`): speaker
  0.5714 → 1.0. Every one of the 37 dev gold aspects outside news matches the table.
- Step 2 (fda_event safety span = first contiguous run of reaction words, stopping before a special reaction,
  sliced by offset): span_f1 0.1893 → 0.4812.
- Step 3 (relocation of `not_verbatim` quotes inside the named sentence; unique match or failure; MR 07 re-check):
  recovers NW-0007 efficacy (the model had dropped "®"); aspect_f1 0.549 → 0.5769. span_f1 falls to 0.4492
  because the recovered aspect quotes a different phrase from gold; composite still rises (0.661 → 0.6628).
  Quotes found in another sentence stay `outside_sentence` (MR 09 behaviour, NW-0019).
- Step 4 rejected. 4a (aspect checklist): raw model aspects 17 → 16, recall down, one FP, composite 0.659.
  4b (span guidance only): composite 0.6764, but the rise is not a real gain. PM-0028 failed three times
  (invalid JSON) and its EMPTY fallback matches gold `none`, which lifts signal_macro_f1. Span and qwk rise
  because NW-0007 and NW-0010 lost their low-overlap matches, and recall drops to 0.351. Fallback 2.56% also
  exceeds FALLBACK-001 (2%). The prompt is back to MR 13's (same prompt_sha256 6f71b615…).
- Step 5, aspect sweep (`pipeline.sweep`, config `sweep.enabled`; off in default.json). This is one follow-up
  call per item for the aspects the first call left null. It is restricted to those keys by schema, uses the same
  citation check, and never touches filled aspects or the item fields.
  - 5a continues the conversation, so the model sees its own first answer. It filled no new aspect: 3 re-tries of
    earlier failures, all rejected again. Scores are identical to the final run.
  - 5b asks a fresh question without the first answer: aspect TP 15 → 22, FP 0 → 8, recall 0.405 → 0.595,
    precision 1.0 → 0.733, aspect_f1 0.5769 → 0.6567. span_f1 0.4492 → 0.3777 (long spans; some spans were
    sentence IDs such as "s005"). Composite 0.6628 → 0.6638.
  - Of the 5b fills, 12 more were dropped by the citation check. 6 of them were gold aspects (e.g. PM-0089
    "manageable safety" given the wrong sentence ID).
  - Cost: median sweep call 1.2 s against a 2.6 s first call, so about +45% model time per item on these items.
    The 5b run's wall clock is not usable as a cost figure: one sweep call (PM-0064) took 661 s for 129 tokens,
    and first calls were also slower in that run.
  - Not enabled by default. The composite gain is +0.001 on 39 items and comes with 8 FP and longer spans.
    Whether to enable it is a decision (useful for card recall vs. precision and cost).
- Step 5c: 5b plus a 15-word cap on sweep spans. The criteria were fixed before running (see evidence/MR14.md):
  composite ≥ 0.6728, failures ≤ 2%, FP ≤ 2. It was run once by replaying 5b's real outputs; the un-capped
  replay reproduced 5b exactly (0.6638). Result: FP 2, failures 0, but composite 0.6608 (below even 0.6628).
  The cap removed 5 true and 6 false aspects, and the span gain (0.3777 → 0.4065) did not offset the
  aspect_f1 loss. **Verdict: fail.** The sweep stays off in default.json, the cap stays as a config option
  (`sweep.max_span_words`), and 5b is not iterated further on dev.
- Sweep calls now take `sweep.timeout_s` (60 s in config/mr14-sweep-fresh-cap15.json). On timeout the first
  pass is kept, which guards against stalls like PM-0064's 661 s call.
- Rejected without running: re-locating quotes in a neighbouring sentence. It would recover 1 gold aspect
  (PM-0089) and add 1 FP, and it conflicts with MR 09 (`test_span_from_another_sentence_is_rejected`).
- Not possible here: a larger evaluation set. The test set has no labels, and only the people who hold the
  holdout (MR 24) can score it. 39 items cannot separate effects of about 0.001.
- UI-only use of the sweep: handed to B as request A-005, not built on this branch.

## MR 19 — few-shot: none vs fixed vs BM25-retrieved (dev subset, 39 items)

SmolLM3-3B Q8_0 (MODEL-001), temperature 0, seed 0, rulings all on (MR 13), MR 14 prompt (`prompts/system.md`
unchanged), same 39 dev-side items, code fd8e651. Driver `scripts/runs/compare_fewshot.py --cap-minutes 60`
(cap set at 21:25 EST, used about 9 min). Values are `score_raw.json` `all` verbatim. The `dirty` flag in these
manifests comes only from untracked `outputs/` files; the code was the committed fd8e651.

| Variant | Run | signal | actionable | aspect | qwk | speaker | span | citation | composite | aspect P / R (internal) | failures | run.py s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| none (no examples) | `runs/20261107-212526-lady-PdeMacBook-Pro-fd8e651` | 0.3353 | 0.5806 | 0.5769 | 0.6977 | 1.0 | 0.4492 | 1.0 | 0.6628 | 1.0 / 0.4054 | 0 | 179.5 |
| fixed (3 examples) | `runs/20261107-212826-lady-PdeMacBook-Pro-fd8e651` | 0.578 | 0.5625 | 0.3478 | 0.5873 | 1.0 | 0.4411 | 1.0 | 0.6452 | 0.8889 / 0.2162 | 0 | 149.6 |
| **BM25 (3 retrieved)** | `runs/20261107-213057-lady-PdeMacBook-Pro-fd8e651` | 0.47 | 0.64 | 0.449 | 0.7542 | 1.0 | 0.6767 | 1.0 | **0.7128** | 0.9167 / 0.2973 | 0 | 194.4 |

`none` reproduces the MR 14 / MR 15 final run (0.6628, same prompt_sha256 6f71b615…), so the deltas come from the
examples alone.

Setup (`src/pipeline/fewshot.py`):
- Pool: the 39 dev-subset items (gold from `data/dev_subset.jsonl`, text from its rehydrated copy), both loaded
  through `split.load_dev`, which refuses any non-dev-side row. Holdout items can't be in the pool.
- Example = the pipeline's own user message for a sentence-subset view (gold-span sentences plus leading sentences
  up to 1,800 chars; sentence IDs and text unchanged) + the gold label as model-output JSON (comment null).
- Exclusion: for every item, the item itself and every member of its `NEAR_DUP_GROUPS` group (NEARDUP-001) are
  removed before selection, and `select` raises `FewshotLeak` if a result is excluded or off the dev side.
- fixed: first 3 of PM-0123, NW-0010, FDA-0047 (reserves PM-0096, NW-0019, CT-0003) not excluded for the item.
- BM25: plain-Python Okapi BM25 (k1 1.5, b 0.75) over title + text tokens; top 3, most similar last. No new
  dependency (rank_bm25 not added) and no download. BGE-small was not tried, because BM25 already beat both
  alternatives.

Reading:
- BM25 raises composite by +0.05. The gain is in signal_macro_f1 (+0.135; accuracy 0.51 → 0.82), actionable (+0.06),
  polarity_qwk (+0.06) and span_f1 (+0.23). aspect_f1 falls 0.577 → 0.449 (matched aspects 15 → 11 of 37). Part of
  the span_f1 rise comes from fewer, easier matched aspects, not better quotes on the same aspects.
- Fixed examples help signal type but hurt aspects the most (recall 0.22): the model copies the examples' sparse
  aspect pattern.
- Main remaining issue: missed aspects (26 with BM25 vs 22 with none). Few-shot does not fix it. The MR 14 aspect
  sweep (step 5, off by default) was measured without few-shot and has not been re-run with BM25 on.

Decision (FEWSHOT-001): **enabled**, BM25 k 3, by the MR rule "decide by dev composite". `config/default.json` now
sets `prompt.fewshot_mode: "bm25"`. To disable, remove `fewshot_mode` (or use `config/mr19-*.json` for the
variants). Recorded caveats: 39 items, one deterministic run per variant; the aspect_f1 drop is real and
partly offsets the gain; a test item retrieves from all 39 dev items, while a dev item retrieves from 38 or fewer.

Throughput re-test (MR 11 batch runner, `scripts/runs/predict.py --expect dev_subset`, back to back on M1 Max,
`outputs/scratch/mr19/tp_*_work/throughput.json`): BM25 982.2 items/h (142.9 s, 39/39, 0 failures, 0 retries) vs
none 1,049.1 items/h (133.8 s) on the same machine state, −6.4%. The BM25 batch predictions match the scored BM25
run exactly. Earlier MR 11/12 measurements (1,208–1,258/h) were taken under lighter load, and today's none rerun is
also slower. Freeze re-check with `s2d.evaluation.plan_schedule` at 982.2/h (scoring 300 + trend 1,733 + 1.0 h
overhead): 3.07 h, so a final batch starting 02:00 EST ends about 05:04 EST. That is 4.0 h lead and a 0.93 h buffer
before 11:00 UTC, so the MR 12 freeze is unchanged.

Context budget: three examples add at most about 6.5k chars (about 2k tokens). The longest in-repo item (2,433 tokens)
plus the system prompt (1,602) and max_tokens (768) stays under 8,192. A chunked item near the 4,096 CHUNK-001
threshold would not fit with examples. No in-repo item is chunked (MR 15 re-check), so this is recorded, not fixed.

## MR 20 — self-consistency voting: 1 vs 3 vs 5 votes (dev subset, 39 items)

SmolLM3-3B Q8_0 (MODEL-001), BM25 few-shot (FEWSHOT-001), rulings all on, `prompts/system.md` unchanged
(prompt_sha256 ff2592e5… in all three runs), code e545a63, M1 Max (hostname reported as `MacBookPro`), run back to back
22:44–23:00 EST with no other client on llama-server (connections logged every 5 s,
`outputs/scratch/mr20/clients_*.log`). Values are `score_raw.json` `all` verbatim.

| Votes | Config | Run | signal | actionable | aspect | qwk | speaker | span | citation | composite | calls | run.py s | items/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 (temperature 0, seed 0) | `config/default.json` | `runs/20261107-224400-MacBookPro-e545a63` | 0.47 | 0.64 | 0.4082 | 0.72 | 1.0 | 0.6807 | 1.0 | 0.7027 | 39 | 162.1 | 866 |
| 3 (temperature 0.6, seeds 0–2) | `config/mr20-vote3.json` | `runs/20261107-224657-MacBookPro-e545a63` | 0.47 | 0.6923 | 0.4167 | 0.8571 | 1.0 | 0.5732 | 1.0 | 0.7156 | 117 | 294.7 | 477 |
| 5 (temperature 0.6, seeds 0–4) | `config/mr20-vote5.json` | `runs/20261107-225216-MacBookPro-e545a63` | 0.47 | 0.64 | 0.3478 | 0.8491 | 1.0 | 0.6616 | 1.0 | 0.7098 | 195 | 484.2 | 290 |

All runs 39/39 predicted, 0 failures; under voting every sample was valid (3/3 and 5/5 for all 39 items).
items/h = 39 / pipeline elapsed_s (pipeline_meta.json; scoring excluded); 3 votes cost 1.82× the 1-vote time
(later samples reuse the prompt prefix cache), 5 votes 2.99×.

Aggregation (`src/pipeline/voting.py`): signal_type, actionable and each aspect are voted separately; an aspect is kept
when at least half the valid samples have it; then majority polarity, then majority speaker among those samples; the
whole {polarity, speaker, span} is copied from the earliest sample holding the winning pair (never spliced). The
aggregate goes through the normal final stage (citation check, source conventions, rulings, final schema check).

Reading:
- 3 votes +0.013 composite (qwk +0.137, actionable +0.05, span −0.11); 5 votes +0.007 (aspect −0.06, matched 10 → 8).
  The signal score is identical in all three.
- Noise floor: the same 1-vote config (identical prompt_sha256, temperature 0, seed 0) scored 0.7128 in MR 19
  (`runs/20261107-213057-…-fd8e651`) and 0.7027 here; 2 of 39 items differ (PM-0022 efficacy, PM-0039 safety).
  So llama-server output is not byte-reproducible even at temperature 0 on one machine (likely prompt cache / slot
  reuse), and the voting gains are within that ±0.01 band. Identical config on different machines is not guaranteed
  to give identical output either.
- Runs that overlapped other llama-server clients were discarded (not committed): `220137` (5 HTTP 500,
  MR 22 offline rehearsal), `220809` (overlap with MR 22), `221351` (3 HTTP 500, MR 21 final test shard). Cause of the
  500s: "Context size has been exceeded" — the server's 4 slots share one 8,192-token KV cache, so concurrent long
  prompts (NW-0051: 5,457 prompt tokens with examples) fail. The final batch must run with no other client
  (or `-np 1`).

Decision (VOTING-001): **off** (no `voting` key in `config/default.json`). Gains are not distinguishable from run-to-run
noise and cost 1.8–3× inference. Not enabled, so the MR 11 throughput re-test with voting is not needed and the MR 12
freeze is unchanged. Had 3 votes been enabled for all 2,033 final items, `plan_schedule` at 982.2/3 items/h gives
7.21 h (02:00 → 09:12 EST, not ok); 3 votes on the 300 scored items only + 1 vote on 1,733 unlabeled = 2.68 h + 1.0 h
overhead = 3.68 h (→ about 05:41 EST, 0.3 h buffer).
