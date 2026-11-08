# MR 04 — llama.cpp load test (2026-11-07)

Raw per-model results: `docs/reports/load-test-results.jsonl` (written by `scripts/prepare/load_test.py`,
not hand-edited). Pinned candidates: `config/models.json`.

## Setup
- Machine: M1 Max, 64 GB (`lady-PdeMacBook-Pro`, role A). Only this machine measured — see Limits.
- llama.cpp: Homebrew bottle 0.9.0, `version: 0.9.0 (build 12110, commit cd959bae9)`, Metal backend.
- Item: `U-NW-00001` (first unlabeled item with text, press release, ~2.1k prompt tokens).
- Server: `llama-server -c 8192 -lv 4` + per-model `chat_template.server_args`; default `n_parallel = 4`, unified KV.
- Request: temperature 0, seed 0, max_tokens 256, `response_format: json_schema` with the **minimal** schema
  (`signal_type` enum from `s2d.models.SignalType`, `actionable` yes/no, `comment` ≤160 chars).
  Official schema constraint is MR 09.
- Weights downloaded with `scripts/prepare/download_model.sh`; every sha256 equals the HF LFS hash for the
  pinned revision (`models/DOWNLOADS.log`, re-checked by load_test.py before loading).

## Results

| Model (repo @ revision) | License | Load | Structured output | Load s | Infer s | Prompt tok/s | Gen tok/s | Metal self = model + KV + compute (MiB) | Host (MiB) | RSS after infer (MiB) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Ministral 3 3B Instruct 2512 — `mistralai/Ministral-3-3B-Instruct-2512-GGUF@eb599d4` | apache-2.0 | ok | ok | 1.02 | 3.45 | 819 | 53.3 | 4590 = 3474 + 832 + 283 | 440 | 4521 |
| Granite 4.1 3B — `unsloth/granite-4.1-3b-GGUF@5b88826` | apache-2.0 | ok | ok | 1.02 | 3.51 | 779 | 53.6 | 4244 = 3448 + 640 + 155 | 288 | 4272 |
| Qwen2.5-3B-Instruct — `Qwen/Qwen2.5-3B-Instruct-GGUF@7dabda4` | qwen-research (not OSI) | ok | ok | 1.03 | 2.95 | 901 | 54.7 | 3516 = 3127 + 288 + 100 | 339 | 3935 |
| SmolLM3-3B (alternate) — `ggml-org/SmolLM3-3B-GGUF@4965cb6` | apache-2.0 | ok | ok | 1.02 | 3.34 | 928 | 53.3 | 3833 = 3116 + 576 + 141 | 290 | 3901 |

Load seconds are warm (file in page cache); the first cold load of Ministral took 8.6 s. RSS includes the
mmap'd weight file; `phys_footprint` (in the JSONL) excludes it. KV is for the whole 8192-token context.

No candidate failed to load, so no fallback was required. SmolLM3 was still run through the same procedure as
the alternate. Llama-3.2-3B-Instruct was not downloaded.

## Pipeline smoke (`make smoke`, 1 dev-subset item `CT-0003`, no output constraint)
Same server settings (`-c 8192`), current `prompts/system.md`, free-form output parsed by `pipeline.parse`:

| Model | Result |
| --- | --- |
| Ministral 3 3B | fail — `evidence_quality` emitted as a string (`"limited"`), parser `AttributeError` |
| Granite 4.1 3B | fail — `efficacy.speaker` = sponsor name instead of the speaker enum (Pydantic error) |
| Qwen2.5-3B | fail — an aspect emitted as an int, parser `AttributeError` |
| SmolLM3-3B | pass — one prediction, `validate_predictions.py` OK |

A human then chose SmolLM3 as the provisional default; `config/default.json` registers it and `make serve` now
defaults to `-c 8192 --jinja --reasoning off` (smoke re-run through `make serve`: pass). MR 15 picks the winner. The primaries' failures are output-format errors that MR 09's official-schema
constrained decoding addresses; n=1, not a quality comparison.

## Granite 4.1 chat template (plan hypothesis)
- Verified on llama.cpp 0.9.0: `--jinja` is **on by default** (`--jinja, --no-jinja … default: enabled`); the
  unsloth GGUF's embedded template renders Granite role tokens
  (`<|start_of_role|>system<|end_of_role|>…<|end_of_text|>`), not ChatML.
- Still unverified: "older llama.cpp defaults to ChatML" — no older build tested. We keep `--jinja` explicit in
  `make serve` and `config/models.json`.

## Findings / limits
- `make serve` previously passed no `-c`, so llama-server used the model's training context (Ministral:
  `n_ctx 262144`). Now `CTX ?= 8192` (override with `make serve CTX=...`).
- Memory measured only on the M1 Max. M3 Air (B) and M4 Air (C) need their operators to run
  `scripts/prepare/load_test.py`; "3B fits in memory at normal context" stays a hypothesis for the Airs.
- Sustained-load memory (many items, 4 parallel slots full) not measured.
