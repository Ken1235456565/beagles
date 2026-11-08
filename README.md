# Beagle

> **Competition submission — November 8, 2026**
>
> Public repository: [Ken1235456565/beagles](https://github.com/Ken1235456565/beagles).
> **Prediction file: [predictions.jsonl](predictions.jsonl) — 240 test items.**
> [Download the raw prediction file](https://raw.githubusercontent.com/Ken1235456565/beagles/main/predictions.jsonl).
> SHA-256: `c071ebf06b16796eac9b5028a2f0470926cff152b86de4ede7fc827fa8356672`.
>
> This public snapshot includes the application, pipeline, configuration, test code, documentation,
> evaluation records and submitted predictions. The restricted competition package, dataset-bearing
> fixtures/replays/examples, restored source bodies, internal model transcripts and local review ledgers
> are excluded. See [public reproduction instructions](docs/reproduce.md),
> [submission manifest](submission/manifest.json) and [validation checklist](submission/checklist.md).
>
> `make check` in this public distribution checks the published artifact and source syntax without
> restricted inputs. The original full source suite was run before packaging: **855 passed, 1 skipped**;
> the official replay gate passed. `make check-full` requires the omitted authorized local test assets.
> Historical documentation describes the development workspace; dataset-dependent commands require
> preparation as described in the reproduction guide. Offline isolation and organizer hardware
> acceptance remain unverified; this publication does not claim otherwise.

<img src="src/app/assets/beagle.png" alt="Beagle dog mark" width="96" align="right">

*Follow the evidence. Walk in prepared.*

**Local launch intelligence, backed by evidence.**

Beagle helps a Medical Affairs analyst turn a large collection of public materials into a short briefing the team can **trace, challenge and review**. It connects local AI extraction, exact source quotations and a versioned human review record in one workflow.

A beagle is a hound, a working dog and a companion. A local AI partner should share those qualities: sharp at finding useful information, careful with secrets and ready to follow a lead beside its user.

**Find the lead. Check the words. Keep the human judgment.**

[Illustrated English guide](docs/beagle-explained.html) · [Workspace guide](docs/UI.md) · [Medical user story](docs/MEDICAL_STORY.md) · [Local execution & acceptance procedure](docs/OFFLINE_DEMO.md)

The illustrated guide is a self-contained HTML document. Download it and open it in a browser to read its diagrams, follow its section links or print it.

## Meet Maya: twenty minutes before the meeting

It is 8:40 a.m. Maya, a lung-cancer Medical Affairs analyst, notices a report about shorter administration time. Her meeting starts at nine. Before the medical lead asks hard questions, she needs a useful answer backed by inspectable evidence:

> In the US, which administration claims apply to advanced non-small cell lung cancer with EGFR exon 19 deletion or L858R mutations?

For a first-line briefing, she must also check the treatment line. A shorter injection is a useful lead, but it does not settle total visit time, visit frequency or overall treatment burden. Maya needs to know what the sources actually support, which interpretation needs review and what remains unknown.

Beagle supports three connected jobs:

- **The analyst prepares:** choose a question, inspect evidence and record a precise request for review.
- **The medical lead reviews:** check the source, challenge interpretation and record a reasoned local decision.
- **The Medical Science Liaison (MSL) reads:** use a concise brief while retaining a route to quotations and review history.

Maya and this handoff are fictional design scenarios. The demonstration uses a historical January 2025–October 2026 evidence snapshot, rather than live web monitoring. The twenty-minute story describes the need, not a measured completion time.

## A workflow built around the user's work

The product's distinctive experience is the path from a question to a reviewable brief. Five connected views support that investigation:

| View | The user's question | What Beagle helps them do |
| --- | --- | --- |
| **Overview** | Where should I spend my attention? | Choose a briefing task, inspect priorities and check evidence coverage within the current scope. |
| **Trends** | What changed, who said it and how much evidence is there? | Compare products, aspects and speakers; inspect sample sizes, missing periods and contributing quotations. |
| **Evidence library** | Can I stand behind these words? | Read exact local source text, inspect attribution and provenance, and challenge a judgment. |
| **Review queue** | What needs a decision before this becomes a brief? | Save questions, objections, applicability checks and revision history; select items for export. |
| **Method & quality** | What was checked, and what still needs judgment? | Inspect coverage, missing results, validation rules and recorded model execution. |

The clickable evidence trail connects the objects behind a finding:

```text
Finding → Exact quotations → Source materials → Human review
```

This is a navigation path. Each step opens something the analyst can inspect; it does not claim to reproduce the model's hidden reasoning.

Several workflow choices keep the investigation useful:

- **Start with a task.** Administration, survival and risk-management reading lists help narrow the reading pile. All-signal browsing stays available. A keyword match creates a candidate, not a verified clinical cohort.
- **Keep the scope visible.** Product, source, speaker, search and date filters frame the question. Publication presets end at the loaded snapshot's cutoff, so an offline historical review is not presented as today's news.
- **Put disagreement beside the evidence.** “Challenge this judgment” turns a concern about a score, speaker, population or citation into a saved proposal.
- **Reopen review when the basis changes.** New objections reopen the item. Adding later source context also resets applicability checks; earlier decisions remain in history.
- **Export a usable handoff.** Selected findings become a Markdown or printable HTML brief with quotations, scope, decisions and unresolved questions. An audit appendix retains detailed records.

## Trust you can inspect

### Trace a claim back to the source

Each retained aspect quotation is checked against a hash-verified local source body. Sentence IDs and character offsets locate its exact wording. The final quote is sliced from the original text, preserving case and characters within one sentence, without an ellipsis.

The pipeline records model identity, quantization, decoding settings, seed, prompt/configuration hashes, raw output, call metadata, citation checks and errors. Input and prediction artifact hashes connect later presentation and review to the recorded run.

```text
Selected brief item
  → review key, revision and saved scope
  → frozen prediction and artifact hashes
  → item, aspect, speaker and polarity
  → exact quotation, sentence and character offsets
  → local source body, text hash and source metadata
```

Existing PubMed snapshots restore missing text only after IDs, metadata, unchanged existing bodies and SHA-256 hashes match. A rejected snapshot leaves the original inputs intact. Later card wording, assistant selections and human-selected context remain labeled as later work.

### Keep accuracy checks separate

| Check | What it establishes |
| --- | --- |
| **Source fidelity** | The words occur exactly in the verified local text. |
| **Question relevance** | The passage addresses the claim being investigated; scope helps constrain the search, but relevance still needs inspection. |
| **Interpretation & attribution** | The aspect, polarity and speaker are supported by the wording and context. |
| **Briefing applicability** | The source fits the region, population, treatment line and formulation or route. |

Passing the text check does not automatically pass the other checks. The four applicability fields begin as **Unknown**. A new `Supported` or `Not applicable` assessment needs source references and a reason.

The original prediction includes a candidate `actionable` flag, but no separate event/actionability supporting span or verifiable reasoning narrative. A valid aspect quotation alone does not establish actionability. See the [judgment and review boundaries](docs/UI.md#read-a-decision-without-inventing-a-rationale).

### Show the limits of a trend

Trends describe evaluations in the source collection. They do not measure clinical superiority, patient preference or physician adoption.

- Group scores by **product × aspect × speaker × publication week or month**.
- Average validated, non-null aspect values; missing aspects are excluded rather than assigned zero.
- Keep the scale fixed at −2 to +2, show sample counts and use hollow markers for `n < 3`.
- Leave missing periods empty. Calculate a change only against the immediately preceding period for the same group.
- Keep both-product records separate and report unknown dates outside the timeline.
- Preserve access to distributions, quotations and context behind a mean.

The current source-key deduplication reduces repeated materials under its recorded rules. Several documents or URLs may still describe one trial or event; material counts do not establish independent studies.

### Preserve the human record

Human review is stored separately from frozen model predictions. The ledger retains actor/role labels, timestamps, proposals, decisions and earlier revisions. Stale edits are rejected; file locking, flushed temporary files and atomic replacement protect saves from partial writes and lost updates.

Local `Approved` decisions require a reviewer role and reason, with explicit acknowledgment of remaining gaps. These roles are **unauthenticated local labels**, not certified medical signoff. Exported briefs preserve this distinction and keep unresolved questions visible. The workbench does not automatically send a brief or notify a colleague.

## Ask Beagle: fast evidence lookup within bounds

Recognizable product questions such as `What if I have more data?` receive built-in workflow help with no clinical retrieval or model call. Evidence questions require matching claim terms and product identity; unmatched questions return no candidates and disable the model action. Candidates expose their selection basis and still require relevance and applicability review.

Ask Beagle offers three starting points: **What supports this?**, **Any inconsistent evidence?**, and **What needs human review?** Answers use **Assessment · Citations · Limits · Next check**.

Two explicit actions support different needs:

| Action | Behavior |
| --- | --- |
| **Inspect matching evidence** | Deterministic local lexical retrieval and exact-quote checks, with no model inference. |
| **Run local 3B evidence check** | An optional local model selects among supplied evidence IDs and unchanged quotations. |

The model cannot add a free-form medical claim, invent a source or change a quotation. Unknown or duplicate IDs, altered text, extra fields and inconsistent status are rejected. Failure visibly falls back to retrieved evidence; an empty evidence packet avoids an unnecessary generation call.

Original scored quotes and later retrieved source context stay distinct. Changes to retrieval rules, the question, selection, filters or source/prediction snapshot invalidate the previous answer. Negative polarity is not automatically counterevidence, and an empty search does not prove that no contradiction exists. Patient-specific treatment and dosing advice are outside this task.

## Local by design

Prepared evidence, model weights, predictions and review records remain on the local machine during the core workflow. Browsing precomputed results requires no generation call or hosted-model service.

- Streamlit binds to `127.0.0.1`, with usage-statistics gathering disabled.
- The extraction backend accepts localhost endpoints. The optional assistant additionally disables environment proxies, rejects redirects and limits request time and response size.
- Model downloads and source rehydration belong to the separate preparation stage in `scripts/prepare/`.
- The logo is bundled locally. HTML brief exports use escaped content, local styles, no scripts or remote assets, and a restrictive content-security policy.
- Source URLs remain optional links; opening one is a deliberate browser action that may require connectivity.

The **system-level network-off acceptance tool and operator procedure are implemented**; acceptance must be rerun for the current runtime source bundle, covering weight hashes, fresh inference, output checks, bounded assistant selection, local UI rendering and network evidence. See the [execution procedure](docs/OFFLINE_DEMO.md); this README does not report an acceptance outcome.

Local execution reduces unnecessary data movement. Device access controls, storage protection and backups still matter; the local revision ledger is not a cryptographically tamper-proof audit log.

## How it works

| Layer | Implementation |
| --- | --- |
| Workbench | Python 3.12 and Streamlit |
| Local model | SmolLM3-3B, Q8_0 GGUF weights, served by llama.cpp `llama-server` |
| Data | Versioned JSONL inputs/outputs, with separate execution and review records |
| Contracts | Pydantic models and JSON Schema |
| Evidence | Hash checks, sentence IDs, character offsets and exact source slices |
| Validation | Replay-based tests, schema/citation checks, deterministic rules and run provenance |

```text
Prepared source records
  → local model extraction
  → schema + citation checks
  → source conventions + official rulings
  → final validation
  → frozen predictions + execution records
  → cards, trends, human review and selected brief
```

Each item receives an official signal type and candidate actionability flag. Five aspects—**efficacy, safety, administration convenience, access and cost, and evidence quality**—are each null or contain a polarity from −2 to +2, an attributed speaker and a verbatim quotation.

The frozen [default configuration](config/default.json) pins model revision and weight hash, llama.cpp identity, temperature 0, seed 0 and a 768-token extraction output limit. Long source bodies above 4,096 model tokens use whole-sentence chunks with configured 256-token overlap and bounded conflict adjudication.

The default prompt retrieves three development-only examples using local BM25 word matching, excluding the target item and its recorded near-duplicate group. This is prompt-example selection, separate from Ask Beagle lookup. Self-consistency voting is implemented behind configuration and is off by default.

Resumable batches use a per-item journal, bounded retries and cache keys tied to inputs, prompts, model hash, configuration and ruling switches. Missing extraction, no-signal results and persistent execution failures remain distinct rather than acquiring invented evidence.

## Recorded measurements

The following quality values are copied directly from the official scorer's [39-item MR19 development run](runs/20261107-213057-lady-PdeMacBook-Pro-fd8e651/score_raw.json):

| Metric | Recorded value |
| --- | --- |
| Signal macro-F1 | 0.47 |
| Actionable F1 | 0.64 |
| Aspect F1 | 0.449 |
| Polarity QWK | 0.7542 |
| Speaker accuracy | 1.0 |
| Span F1 | 0.6767 |
| Citation validity | 1.0 |
| **Composite** | **0.7128** |

This small development set was used for tuning and model selection. The composite is not an overall accuracy percentage, and citation validity is a source-fidelity check. The chosen example-selection setting improved the recorded composite while reducing aspect F1 compared with the no-example setting. Missed aspects remain an important limitation; see the [evaluation report](docs/reports/evaluation.md).

The [recorded local rehearsal](docs/agent/evidence/beagle.md#final-real-model-rehearsal) processed 39 development items in **154 seconds**: 24 ok, 15 partial and 0 failed. One bounded assistant selection completed in **1.978 seconds**. These are historical execution observations on the recorded machine, not new semantic quality scores or latency guarantees. Setup, model loading, hardware and human review affect total time.

## Run the workspace

From the repository root, prepare Python 3.12 and the locked dependencies while connected:

```bash
uv sync --frozen
make check
```

Start the workspace over its configured real-model result view; browsing saved results requires no running model:

```bash
uv run --frozen streamlit run src/app/streamlit_app.py --server.address 127.0.0.1 --server.port 8501
```

Open [the local workspace](http://127.0.0.1:8501). Defaults come from `config/ui_data.json`: the 240 official test materials and `outputs/predictions/verified/20261108-verified-model-results.jsonl`. That view retains **238** saved llama.cpp results (188 complete, 50 partial). NW-0050 and PM-0015 remain visible as inference failures with no assigned result. The original 240-row competition artifact is preserved for audit; its two fallback rows are excluded from the product view. The 238-row view is not a complete submission file.

To open another prepared real-model collection, use its actual matching artifacts:

```bash
uv run --frozen streamlit run src/app/streamlit_app.py --server.address 127.0.0.1 --server.port 8501 -- \
  --items <items.jsonl> --predictions <verified-predictions.jsonl>
```

Displaying predictions requires the corresponding `runs/<prediction-stem>/manifest.json`, local per-item inference receipts and hash-verified complete source text. Replayed, altered, fallback-containing or unaccounted-for results are rejected before analysis. A fresh clone needs the local rehydrated snapshots and receipt artifacts prepared; the app does not download them. If the configured prediction file is absent, it shows source materials without results, rather than substituting test data. Changing to an unrelated input path without `--predictions` also opens sources only.

Development-derived synthetic replay fixtures remain under `tests/fixtures/ui/` for automated tests. They are no longer runtime defaults, and their predictions do not pass the production provenance gate. Model execution uses llama.cpp with **SmolLM3-3B** weights. See the [data provenance audit](docs/reports/data-provenance-audit.md) for field origins, local prerequisites and the verified result counts.

## Pipeline and preparation

```bash
make prepare                             # network preparation: dependencies + PubMed rehydration
scripts/setup_machine.sh <validation_dir> # once per machine, with the human-provided validation path
make serve MODEL=models/SmolLM3-Q8_0.gguf  # existing weights; extraction server on 127.0.0.1:8080
make smoke                               # one fresh local inference
make eval-dev                            # development subset + official score.py
make predict                             # new test prediction run
```

The last three commands are separate operations. They are not needed to browse frozen artifacts. Model weights must be prepared beforehand; `make prepare` does not download them. Run one client at a time against the extraction server; the final batch previously encountered shared-context exhaustion under concurrent requests. Model/configuration decisions and run evidence are in [STATUS](docs/agent/STATUS.md) and the [evaluation report](docs/reports/evaluation.md).

## What's next

The current prototype supports a single-machine workflow. The next step is collaboration across machines on a local network:

- **Authenticated roles and permissions:** distinguish analysts, reviewers and readers with verified identities and controlled access.
- **Database-backed persistence:** dependable create, read, update and delete operations, with explicit retention of review history, backup and recovery.
- **Clear team handoffs:** ownership, shared review tasks and conflict handling across users.
- **Broader assurance:** evaluate question relevance, missed aspects, attribution and applicability on more independent examples.
- **Reviewable event grouping:** distinguish repeated coverage of one event from independent evidence using saved grouping logic.

LAN collaboration, authentication and database-backed CRUD are planned capabilities. The aim is to grow the team workflow while keeping the evidence trail and the ability to challenge a judgment.

## Repository guide

| Location | Purpose |
| --- | --- |
| `src/app/` | Connected workbench, scoped assistant and review ledger. |
| `src/pipeline/` | Local model requests, extraction, chunking, examples and resumable batches. |
| `src/cite/` | Sentence boundaries, character slices and citation validation. |
| `src/rules/` | Official labeling rulings and switches. |
| `src/cards/` | Source-bound cards and deterministic trends. |
| `src/s2d/` | Shared contracts, ingestion, integrity checks, writing and evaluation. |
| `config/` | Pinned model and runtime settings. |
| `scripts/prepare/` | Network-enabled preparation and source restoration. |
| `tests/` | Development-derived fixtures, replay and local checks. |
| `runs/` | Per-run evaluation records and raw official scores. |
| `docs/` | Product guide, user story, reports and collaboration records. |

Beagle is the product name; **Signal-to-Dose** remains the **HACK1984 Track 1** competition project context. The official package in `data/official/` is read-only and hash-checked. The full development set and holdout labels stay in the external validation directory; agents must not inspect it. Prepared source bodies and model weights are local artifacts and are not committed.

Contributors: read [AGENTS.md](AGENTS.md) and the current [project status](docs/agent/STATUS.md). Machine setup uses `scripts/setup_machine.sh <validation_dir>` once with an operator-provided path. Follow the data boundaries, file ownership and required checks.

## 三机协作入口

阅读 [协作流程](docs/agent/WORKFLOW.md)；分别执行
[A：pipeline](docs/agent/tasks/A-pipeline.md)、[B：UI](docs/agent/tasks/B-ui.md)、
[C：rules](docs/agent/tasks/C-rulings.md)。公共接口见 [CONTRACTS](docs/agent/CONTRACTS.md)，
共同问题见 [DECISION_QUEUE](docs/agent/DECISION_QUEUE.md)。

完整执行顺序：[24个MR计划](docs/agent/MR_PLAN.md)、[锁定规格](docs/agent/SPEC.md)、[来源逐项覆盖](docs/agent/SOURCE_COVERAGE.md)。
