# Model selection (MR 15)

**Result: SmolLM3-3B Q8_0 stays the final model.** It ranked first in both stages. F16 was not better
(composite 0.6593 vs 0.6628) and took 38% longer per item. `config/models.json` marks `smollm3-3b` as `final`.
`config/default.json` already pointed at this exact file (revision, sha256, llama.cpp commit), so it is unchanged and
its config hash and comparability key stay the same.

- Host: lady-PdeMacBook-Pro (M1 Max 64 GB), llama.cpp 0.9.0 build 12110 commit cd959bae9, `-c 8192`, temperature 0,
  seed 0, max_tokens 768, official-schema JSON constraint.
- Frozen during selection: prompt `prompts/system.md` (prompt_sha256 6f71b6153219…, the same as MR 14), all
  RULING_n switches on (the MR 13 default), MR 14 citation/speaker code, CHUNK-001. Only the model and server changed
  (`compare_models.variant_config`).
- Data: dev side only (39 IDs, `splits/dev_subset_ids.txt`). The script refuses any test or holdout ID. The holdout
  was not used.
- Time cap: 90 min for stages 1–2, set at the start (2026-11-07 20:53 EST). The cap is in the remaining budget
  before the 02:00 EST feature freeze. Actual time was about 15 min.
- Scores are `score.py` output copied as-is from each `runs/<id>/score_raw.json` (`all` block). Raw rows are in
  `model-selection-results.jsonl`, produced by `scripts/runs/compare_models.py`.
- Format failures are pipeline error states (fallback records); there were 0 in every run. Time is the wall clock of
  the whole pipeline: warm server, one item at a time, server load time excluded.

## Stage 1: four Q8_0 candidates on 10 dev items

Sample `STAGE1_IDS`: CT-0003, CT-0023 (trial registry); FDA-0005, FDA-0040 (adverse-event reports); FDA-0047 (label);
NW-0007, NW-0051 (press releases over 7k characters); NW-0010 (news); PM-0004, PM-0119 (PubMed).

| Model | composite | signal F1 | actionable F1 | aspect F1 | polarity QWK | speaker | span F1 | citation | fmt fail | s/item | run |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **SmolLM3-3B** | **0.7311** | 0.4563 | 0.6667 | 0.6667 | 0.9091 | 1.0 | 0.4187 | 1.0 | 0/10 | 2.81 | runs/20261107-205739-lady-PdeMacBook-Pro-17e45bc |
| Qwen2.5-3B-Instruct | 0.7181 | 0.8333 | 0.75 | 0.4615 | 0.6667 | 1.0 | 0.3154 | 1.0 | 0/10 | 2.92 | runs/20261107-205707-lady-PdeMacBook-Pro-17e45bc |
| Ministral 3 3B Instruct 2512 | 0.7136 | 0.5873 | 0.8571 | 0.7368 | 0.5625 | 0.8571 | 0.3946 | 1.0 | 0/10 | 4.35 | runs/20261107-205602-lady-PdeMacBook-Pro-17e45bc |
| Granite 4.1 3B | 0.6998 | 0.55 | 0.6667 | 0.6667 | 0.6667 | 1.0 | 0.3485 | 1.0 | 0/10 | 2.89 | runs/20261107-205634-lady-PdeMacBook-Pro-17e45bc |

All four models finished within 0.031 composite of each other on 10 items, so stage 1 is only a screen. The top two
moved on to stage 2.

## Stage 2: top two on the other 29 items, then all 39

| Model | items | composite | signal F1 | actionable F1 | aspect F1 | polarity QWK | speaker | span F1 | citation | fmt fail | s/item | run |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **SmolLM3-3B** | 29 (stage 2) | 0.6544 | 0.4055 | 0.5455 | 0.5405 | 0.625 | 1.0 | 0.4644 | 1.0 | 0/29 | 2.90 | runs/20261107-210107-lady-PdeMacBook-Pro-e33bdf3 |
| Qwen2.5-3B-Instruct | 29 (stage 2) | 0.5449 | 0.5862 | 0.5714 | 0.4324 | −0.25 | 1.0 | 0.2245 | 1.0 | 0/29 | 2.67 | runs/20261107-210231-lady-PdeMacBook-Pro-e33bdf3 |
| **SmolLM3-3B** | **39 (1+2)** | **0.6628** | 0.3353 | 0.5806 | 0.5769 | 0.6977 | 1.0 | 0.4492 | 1.0 | 0/39 | 2.87 | runs/20261107-210109-lady-PdeMacBook-Pro-e33bdf3 |
| Qwen2.5-3B-Instruct | 39 (1+2) | 0.565 | 0.6123 | 0.6207 | 0.44 | 0.033 | 1.0 | 0.2493 | 1.0 | 0/39 | 2.74 | runs/20261107-210232-lady-PdeMacBook-Pro-e33bdf3 |

SmolLM3 wins by 0.098 composite. Its 39-item score of 0.6628 matches the MR 14 run
(runs/20261107-195326-lady-PdeMacBook-Pro-0d9a7ad), which shows the pipeline is deterministic. Qwen has the better
signal F1 (0.61 vs 0.34). It loses on polarity (QWK 0.03) and span F1 (0.25). The prompt and rulings were tuned on
SmolLM3 in MR 13/14, which may favour it. That is a known bias of selecting after tuning, and the plan's experiment
order accepts it. Qwen's signal strength is a lead for MR 19 error analysis, not a reason to switch models.

## Q8_0 vs F16 (winner only, all 39 dev items)

| Quant | file | composite | signal F1 | actionable F1 | aspect F1 | polarity QWK | speaker | span F1 | citation | fmt fail | s/item | run |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Q8_0** | 3.28 GB | **0.6628** | 0.3353 | 0.5806 | 0.5769 | 0.6977 | 1.0 | 0.4492 | 1.0 | 0/39 | 2.87 | runs/20261107-210109-lady-PdeMacBook-Pro-e33bdf3 |
| F16 | 6.16 GB | 0.6593 | 0.3333 | 0.5625 | 0.566 | 0.7111 | 1.0 | 0.4425 | 1.0 | 0/39 | 3.96 | runs/20261107-210814-lady-PdeMacBook-Pro-1716181 |

F16 is from the same repo and revision (`ggml-org/SmolLM3-3B-GGUF` @ 4965cb60…, `SmolLM3-f16.gguf`, sha256 8e6ad54c…).
The download was approved by the user on 2026-11-07, and its sha256 matches the Hugging Face LFS record.
**Final quant: Q8_0.** F16 scored no better, was 38% slower and uses twice the memory. This is relevant for the two
Air machines.

## Optional: SmolLM3 reasoning mode (`--reasoning on`, stage-1 items, not ranked)

| Variant | composite | aspect F1 | polarity QWK | span F1 | fmt fail | s/item | run |
| --- | --- | --- | --- | --- | --- | --- | --- |
| reasoning off (default) | 0.7311 | 0.6667 | 0.9091 | 0.4187 | 0/10 | 2.81 | runs/20261107-205739-lady-PdeMacBook-Pro-17e45bc |
| reasoning on | 0.7224 | 0.5714 | 0.8889 | 0.4734 | 0/10 | 2.96 | runs/20261107-210306-lady-PdeMacBook-Pro-e33bdf3 |

Reasoning-on changed only the templated system prompt (6 fewer prompt tokens). The model produced no reasoning
tokens (`reasoning_returned` false in every call; completion lengths similar, e.g. CT-0003 124 vs 120 tokens): the JSON-schema grammar leaves no room for a
`<think>` block. This run therefore does not test real reasoning, and the default stays off. The run's
`manifest.json`/variant config labels the server args as `--reasoning off`. That label is wrong: the server was
started with `--reasoning on` (command in evidence). The label bug was fixed in 1716181, after this run. The Ministral
3 Reasoning variant was not downloaded and not tested.

## CHUNK-001 re-check with the selected model

`compare_models.py --stage chunk --models smollm3-3b` counted all 2,012 in-repo items that have text (dev, test,
unlabeled) with SmolLM3's tokenizer, using the rendered sentence-ID body. Results (`model-selection-chunk-review.json`):

- Templated system prompt: 1,601 tokens. Body budget: 8,192 − 1,601 − 768 = 5,823 tokens.
- Longest item: U-NW-00034 at 2,433 tokens. 0 items exceed the 4,096 threshold.

**CHUNK-001 is unchanged** (4,096 / 256). The model is the same as when it was frozen, so the throughput schedule
from MR 12 / MR 21 still holds.

## Limitations

- 39 dev items only; differences of about 0.01 (Q8_0 vs F16, reasoning on vs off) are within noise. Stage 1 used 10 items.
- One host (M1 Max). Timings on the two Airs are not measured (MR 04 Air memory blocker still open).
- One extra run, runs/20261107-205408-lady-PdeMacBook-Pro-8adbbc5, is **invalid** and not used. In that run,
  score.py scored 10 predictions against a 39-item items file before the subset fix in 17e45bc. A deny rule blocks
  removing it, so it is listed here instead.
- Some run manifests record `dirty: true`. The cause is untracked run directories and the results file in the
  worktree. Code and config were committed before each stage (commits 17e45bc, e33bdf3, 1716181, as in each run ID).
