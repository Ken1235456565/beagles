# Reproduce the public Beagle submission

This distribution contains the stable integrated source snapshot `ff943a8301e2cc9f179708554fc83edd91d28007`,
its documentation and evaluation receipts, and the unedited 240-row competition prediction file.
The prediction was generated earlier at recorded commit `3efe449`; its original manifest records a dirty
working tree and is retained unchanged. The prompt, configuration and chunk-instruction fingerprints
were checked against that manifest before publication. Later workbench and provenance changes do not
constitute a new extraction run or a new quality measurement.

## Inspect the submitted prediction without any private data

```bash
git clone https://github.com/Ken1235456565/beagles.git
cd beagles
uv sync --frozen
make check
```

Python 3.12 and `uv` are required. `make check` checks the 240 unique rows, shared Pydantic/JSON Schema
contracts, frozen file hashes, source hashes, portable paths and absence of tracked restricted files.
It does not claim to validate clinical meaning or recheck quotations without their source text.
`predictions.jsonl` is byte-identical to the original file under `outputs/predictions/test/`.
The original run manifest is under `runs/20261107-224258-MacBookPro-3efe449/`.

## Prepare authorized local inputs

The organizer's package prohibits public redistribution. Obtain it through the competition's authorized
channel, then place its unchanged files under `data/official/` with the layout listed in
`data/official.sha256`. This directory includes the original test inputs, unlabeled inputs, schema,
scorer, guide and rehydration tool. Keep every original unchanged.

The default BM25 prompt also needs the exact **39-item development subset** at `data/dev_subset.jsonl`.
Use the authorized pre-split artifact from the team; check its SHA-256 against
`splits/split_manifest.json`. The permitted IDs are listed in `splits/dev_subset_ids.txt`.
Do not place full development labels or holdout files in this repository. The public repository
includes split IDs/hashes, not development labels or complete source bodies.

With those files supplied locally, run the separate network preparation phase:

```bash
make prepare
scripts/prepare/download_model.sh ggml-org/SmolLM3-3B-GGUF \
  4965cb60b150737b68a0408c36aeefb65078f894 SmolLM3-Q8_0.gguf
```

`make prepare` installs locked dependencies and rehydrates permitted PubMed source bodies into ignored
`data/rehydrated/`. Model weights are fetched only by the preparation script and stay under `models/`.
Compare the printed weight hash with `config/default.json` before inference.

Model: **SmolLM3-3B, Q8_0 GGUF**. Weight SHA-256:
`8aa8cc74656137174a1988d993b00828e65a86fd68773412b632a75aa1373248`.
The [pinned model card](https://huggingface.co/ggml-org/SmolLM3-3B-GGUF/blob/4965cb60b150737b68a0408c36aeefb65078f894/README.md)
declares Apache-2.0. The software uses open-source dependencies and an openly licensed model.
The model name/revision/hash are included instead of the multi-gigabyte weights.

Prepare `llama-server` from llama.cpp commit `cd959bae9` during the connected setup stage and make it
available on `PATH`. Python dependencies are fixed in `uv.lock`. Host-specific performance and loading
remain to be checked on the organizer's actual hardware.

## Run inference locally

In one terminal:

```bash
make serve MODEL=models/SmolLM3-Q8_0.gguf
```

In another terminal, from the repository root:

```bash
make smoke
make predict
```

The server listens on `127.0.0.1:8080` with the frozen context/template/reasoning settings. Use one
extraction client at a time. `make predict` writes a new pipeline-generated artifact and run receipt;
it does not edit the submission file at the repository root. For bounded retries and resume:

```bash
PYTHONPATH=src uv run --frozen python scripts/runs/predict.py \
  --items data/rehydrated/test_inputs.full.jsonl \
  --out outputs/predictions/test/local-rerun.jsonl \
  --work-dir outputs/batch/local-rerun --backend llama --expect test \
  --model-file models/SmolLM3-Q8_0.gguf
```

The batch work directory keeps local per-item receipts and a resumable journal. Preserve these and
the original inputs with their run manifest when preparing a production result view. A change of
model, prompt, configuration or rules requires a new run; do not reuse old measurements as current.

## Open the workbench

```bash
uv run --frozen streamlit run src/app/streamlit_app.py \
  --server.address 127.0.0.1 --server.port 8501
```

Open `http://127.0.0.1:8501`. The five pages are Overview, Trends, Evidence library, Review queue and
Method & quality. Restoring the authorized input package lets the app show source materials.
Displaying saved predictions additionally requires complete local source bodies and matching original
per-item model receipts. Those transcripts contain restricted source text and are intentionally not
public. A downloaded prediction file and summary manifest alone do not pass that production gate.
The UI will reject missing provenance rather than substitute replay fixtures.

The committed verified view has 238 real results; the two recorded failures have no product-view
result. The **240-row root prediction file** is the submission artifact. Optional evidence selection
uses a separate local server via `scripts/runs/serve_assistant.sh` on port 8092. Local human reviews
write to ignored `outputs/review/` and never replace frozen predictions.

## Validation and limits

Before packaging, the stable source passed `make check`: **855 passed, 1 skipped** in a clean local
worktree. `make replay-check` also passed the official replay score gate. That full suite requires
authorized dataset-bearing fixtures/replays, excluded from public distribution. `make check-full`
retains the original suite command for an authorized maintainer workspace; it will require those
local assets to be restored. No checks were relaxed in the source workspace.

Official schema/ID/citation checks were run on the 240-row submission with complete authorized local
source text. Two persistent failures, NW-0050 and PM-0015, retain the pipeline's recorded EMPTY fallback;
the frozen manifest reports 0.83%, below its 2% configured cap. They were not manually relabeled.

The final single-machine manifest records 1,213.166 seconds for 240 items and 712.2 items/hour. That is
about **505.49 seconds per 100 items**, derived from the saved wall time. Hosted-model/API charges were
not used; a dollar total for hardware, electricity or labor was not measured and is not claimed.

Historical development quality is from the official raw scorer records, not test accuracy. The
development subset was used for tuning. Historical split evidence also discloses that a team member
saw holdout records after splitting, so any later holdout number would require that disclosure; no
final external holdout result is supplied as a submission claim.

Fresh system-level network-isolation acceptance, organizer-hardware reproduction and external portal
upload are **not established by publishing this repository**. The implemented operator procedure is
in `docs/OFFLINE_DEMO.md`. An online rehearsal is not offline acceptance.
