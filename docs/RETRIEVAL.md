# Source-bound retrieval in Beagle

This opt-in extension lets an analyst compare keyword, semantic and combined
retrieval against the same frozen source passages, then inspect exact quotations.
The existing five-page workspace, original predictions and historical submission
remain the baseline. Launch the additional local evidence pane explicitly.

The answer path returns source extracts, not newly generated medical conclusions.
A local SmolLM3 selector can select up to three issued passage IDs or abstain.
The server cannot request tools: the application calls one `find_evidence` and at
most five `read_source` operations. Every citation requires a read receipt and a
fresh check of its source hash and character offsets. Analyst supportiveness and
applicability review are required before using an extract in a brief.

## Public reproduction

Use Python 3.12 and `uv`. The additive dependency lock preserves the original
competition package's dependency snapshot and source hashes.

```sh
uv venv .venv-retrieval --python 3.12.13
uv pip sync --python .venv-retrieval/bin/python config/retrieval/requirements.lock
.venv-retrieval/bin/python scripts/prepare/download_retrieval_model.py
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 .venv-retrieval/bin/python -m pytest tests/test_bounded_retrieval.py
make check
PYTHONPATH=src .venv-retrieval/bin/streamlit run src/app/retrieval_workbench.py --server.address 127.0.0.1
```

Keyword retrieval needs no model. Semantic/combined retrieval uses pinned
`BAAI/bge-small-en-v1.5`, MIT licence, ONNX CPU execution, CLS pooling and L2
normalization. The model is downloaded only during explicit preparation. Runtime
does not contact Hugging Face, Europe PMC or the original publishers.

For actual local selection, obtain the GGUF declared in
`config/retrieval/generation_model.json`, verify its SHA-256, and start the
installed `llama-server` with that file:

```sh
llama-server -m "$BEAGLE_GGUF" --host 127.0.0.1 --port 18892 --parallel 1 -c 8192 --threads 2 --threads-batch 2 --n-gpu-layers 99 --jinja --reasoning off
PYTHONPATH=src .venv-retrieval/bin/python scripts/evaluate_retrieval.py --split dev --repeats 1 --embedding-model models/bge-small-en-v1.5 --selector-url http://127.0.0.1:18892 --answers --out outputs/scratch/retrieval-dev
PYTHONPATH=src .venv-retrieval/bin/python scripts/evaluate_retrieval.py --split test --repeats 3 --embedding-model models/bge-small-en-v1.5 --selector-url http://127.0.0.1:18892 --answers --out outputs/scratch/retrieval-test
```

Set `BEAGLE_SELECTOR_URL=http://127.0.0.1:18892` for the optional UI selector.
The model URL accepts loopback IPs only; redirects are rejected. The tested
generation engine version and actual run receipts accompany the evaluation.
CPU-only hosts can choose fewer GPU layers and must report their own timing.
Do not claim physical network isolation from loopback-only inference alone.

## Frozen public evidence

`data/public_retrieval` contains 30 authentic CC BY article abstract snapshots,
60 individually authored questions with exact evidence targets, original source
URLs, authors, DOI, publication/fetch dates, body hashes and article-level licence
notices. Sources include clinical, preclinical, economic and review material.
Bodies come from JATS abstract text with XML markup removed and whitespace
collapsed; Unicode, case and punctuation are preserved. No clinical statement is
corrected or supplied by this project. Full XML is cached only in local scratch;
its hash and licence notice are published for provenance. Credit the article
authors and publications when reusing extracts. The articles' original notices
govern their content; this repository claims no ownership of those articles.

The questions and target spans are agent-authored retrieval annotations, not
independent clinician judgments. Twenty-four development questions and thirty-six
test questions are separated by source family and normalized five-token-shingle
near-duplicate groups. Manually grouped families are recorded in the duplicate
audit. This is a convenience sample; it does not establish clinical accuracy or
exhaustive linkage of all underlying study cohorts. Test questions are never
prompt examples or inputs to parameter/threshold selection.

`freeze.json` hashes data and the quality-budget configuration before evaluation.
Every run verifies these hashes and records the executing commit, source hashes,
model identity, config, raw per-question results, denominators and latency.
Recall@5 and MRR require a retrieved passage to contain the complete target span;
source-only recall is reported separately. Exact citation matching means byte-for-
byte equality to the frozen UTF-8 source text at the recorded character offsets.
It does not establish semantic supportiveness. Failures and abstentions remain in
all question-level denominators. Repeated runs measure variation, not extra
independent samples. A separate human supportiveness audit is required.

## Tool contract and review boundary

`FindEvidenceParams` and `ReadSourceParams` in `retrieval.tools` reject extra keys,
type coercions, empty/oversized queries, invalid methods, excessive result counts
and arbitrary paths or URLs. A session has a six-attempt budget and a thirty-second
deadline; rejected and repeated calls consume attempts. Read IDs must be issued by
that session. The deadline is cooperative for local indexing/search; it does not
kill a running embedding computation. HTTP inference has a twenty-second timeout.

The application exposes no write, shell, browsing, messaging or treatment-action
tool. Untrusted source text is a quoted data field in the selector request. Wrong
IDs, absent receipts, changed sources, malformed/partial model output and failed
requests produce explicit failure/partial status with no successful citation.
Synthetic adversarial fixtures are used only for deterministic boundary tests;
they are excluded from the authentic retrieval-quality benchmark.

Historical per-item prediction receipts and the review ledger stay separate from
this retrieval session. Selecting a source does not amend an original prediction,
approve a review, or provide medical signoff. The pane can export extracts for a
human to inspect; it does not save an approval or run an external action.

## Existing workspace adapter

Choose **Verified local workspace** in the new pane to use the existing
`inspect_run` provenance gate, authorized source bodies and frozen predictions.
`BEAGLE_WORKSPACE_ITEMS` and `BEAGLE_WORKSPACE_PREDICTIONS` can select local
repository paths. `BEAGLE_REVIEW_LEDGER` optionally points to a repository-local
review ledger; only its hash and validated revision metadata are read. Neither
the sources, predictions nor ledger are written. Missing inference results stay
missing. An incompatible ledger is retained, explicitly rejected and never
coerced into approval or applicability. Source inspection remains available.
Limit either collection to selected source IDs before searching; changing the
question, selection, collection, prediction binding or ledger binding invalidates
the displayed result. Authorized competition materials remain local and must
never be published as part of the public corpus or quality logs.

The original Streamlit entry point also discovers
`src/app/pages/6_Evidence_retrieval.py` through native multipage navigation. The
five existing tabs stay in the main workspace; the added evidence pane is a
separate navigation choice. Its standalone entry remains useful for reproducing
the public sample without competition assets.

## Matching code, config and evidence

`config/retrieval/release_manifest.json` hashes the additive source, configuration,
public sample and result bundle. Run
`.venv-retrieval/bin/python scripts/check/check_retrieval_release.py` to check
those files and verify that the measured runtime source hashes are retained.
The existing submission manifest continues to describe its original frozen
package; it is not silently rebaselined for this extension.

A blank human supportiveness queue can be prepared with
`scripts/supportiveness_audit.py --experiment <saved-test-directory> --queue <new-jsonl-path>`.
The validator rejects unfilled labels and altered source context. It validates
structure and context only; a reviewer's identity, qualification and actual human
work require separate attestation. It does not create human labels.
