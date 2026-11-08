# Production data provenance audit — 2026-11-08

The production workspace now uses the official test source set and a verified
view of saved real llama.cpp inference. It does not load display fixtures,
synthetic response replay, failed-item EMPTY labels or the prior rehearsal
review ledger. This is provenance verification, not independent validation of
every publisher's medical claims or every model classification.

## Findings and disposition

| Finding | Verified evidence | Production disposition |
| --- | --- | --- |
| Default startup previously loaded display fixtures | Former defaults in `workspace_ui.parse_paths`; fixtures use synthetic model-response replay | Defaults now come from `config/ui_data.json`; no runtime test bypass exists |
| Frozen test batch includes two EMPTY fallback labels | `NW-0050`, `PM-0015`; saved internal status `error`, no official result | Pipeline exports a separate view containing only the 238 successful records; failed sources remain inspectable, with no assigned label/score |
| Retrying both errors did not recover a valid result | `outputs/scratch/real-data-audit/batch/`; three attempts each on the existing hash-verified local model; output reached 768 tokens while repeating sentence IDs | No result was hand-filled and neither failed inference was presented as success |
| Old review file contains rehearsal entries | Old fingerprint `278bcbc9b531-c071ebf06b16`; explicit Demo rehearsal / Demo analyst entries alongside other local notes | Preserved for history; the new prediction fingerprint has a separate, initially empty queue. No review decisions were migrated or invented |
| Unused unlabeled snapshot has a changed body | `U-PM-00790` in `data/rehydrated/unlabeled.full.jsonl` fails its official `text_sha256` | Not loaded by the production workspace; provenance validation rejects the mismatched body |

## Active results

Inputs: `data/official/data/test_inputs.jsonl`, with the identity- and hash-checked
`data/rehydrated/test_inputs.full.jsonl` snapshot. All 240 source bodies match
their official hashes; 104 previously withheld PubMed bodies are restored.

Results: `outputs/predictions/verified/20261108-verified-model-results.jsonl`.
Run manifest: `runs/20261108-verified-model-results/manifest.json`.

| Quantity | Actual value |
| --- | --- |
| Source materials | 240 |
| Real saved results | 238 |
| Complete extractions | 188 |
| Partial extractions | 50 |
| Failed, without a result | 2 |
| Placeholder results in active view | 0 |
| Source types | 104 PubMed, 40 trial registries, 37 spontaneous event reports, 30 news, 18 company releases, 10 label extracts, 1 regulatory notice |
| Model | SmolLM3-3B, Q8_0, served by llama.cpp `cd959bae9` |
| Weight SHA-256 | `8aa8cc74656137174a1988d993b00828e65a86fd68773412b632a75aa1373248` |
| Source snapshot SHA-256 | `278bcbc9b5311bdf3003452df709d7e2da68b6ac147cfad7c61fc9ea531fa922` |
| Active prediction SHA-256 | `a2ac5b7f2bd564537d89a817d7d2ede69ea43dc5829ffba1cb056a51d4602dc0` |

SmolLM3 is the model identity; llama.cpp is its inference runtime. These are
not Meta Llama weights. The original 240-row frozen submission candidate remains
unchanged, SHA-256 `c071ebf06b16796eac9b5028a2f0470926cff152b86de4ede7fc827fa8356672`.
The 238-row view is for honest production display, not a complete submission.

## Enforced checks

`s2d.provenance.inspect_run` runs before any production cards, charts or
assistant controls render. It checks source identity and body hashes; input
and prediction file hashes; real llama backend and weight identity; shard
configuration and internal receipt hashes; each item's input cache key;
saved model calls, returned model name, generated tokens and raw output;
equality of displayed labels to the internal official result; and official
schema, citation and failed-item accounting. Missing manifests, replay,
unaccounted missing rows, changed files and EMPTY placeholders stop loading.

Reproduce the export to a **new** output path:

```bash
PYTHONPATH=src uv run --frozen python -m pipeline.verified_view \
  --source outputs/predictions/test/20261107-224258-MacBookPro-3efe449.jsonl \
  --items data/rehydrated/test_inputs.full.jsonl \
  --out outputs/predictions/verified/NEW_RUN_ID.jsonl
```

The command preserves the historical input/results and does not call a model,
download text or invent labels. It validates saved inference and exports only
successful rows. The per-item source receipts are local artifacts; a fresh
clone must obtain the real artifacts or run its own pipeline.

## Field origins and scope

Official source metadata and verbatim source bodies are inputs to the model,
not generated text. Aspect scores, event labels and comments are saved model
results after the documented deterministic source conventions, rulings and
citation validation. Chart means/counts are deterministic calculations over
the retained results. Task copy/card explanations and built-in product help
are presentation templates, not additional observations or saved model
reasoning. User review decisions are separately stored human input.

The 39-item development subset and 1,733 unlabeled source items are not added
to the active 240-item workspace as analyzed results. Synthetic test responses
remain confined to tests, whose fixture and review paths are explicitly
isolated. Production has no test-fixture option or environment bypass.

## Validation

`make check`: 846 passed, including production rejection of fixture predictions,
tampering, missing receipts/calls, replay, wrong model/input and unaccounted
missing rows; export preserves genuine model `none` results while excluding
failed fallbacks. The expected external-socket-block test emits one warning.

The live server was restarted on loopback 8501 with the new default paths.
The browser shows `Verified llama.cpp results · 238 / 240 materials · no
placeholder predictions` and the two failure IDs. The Review queue shows
`Ready for your first review`. No demonstration review was created during
this audit. System network-off acceptance remains unverified.
