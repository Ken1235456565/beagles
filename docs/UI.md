# Beagle reviewable launch brief

*Follow the evidence.*

Local launch intelligence, backed by evidence.

The workspace helps a Medical Affairs analyst compress a historical evidence collection into a short, reviewable briefing. It preserves the distinction between the original model classification, later source checks and a person's review decision. A precise US first-line EGFR exon19del/L858R advanced-NSCLC administration question is one selectable briefing task; it does not replace browsing all launch signals.

## Start locally

Run commands from the repository root after `uv sync --frozen` (Python 3.12):

```bash
uv run --frozen streamlit run src/app/streamlit_app.py --server.address 127.0.0.1 --server.port 8501
```

Defaults are read from `config/ui_data.json`: 240 official test materials plus `outputs/predictions/verified/20261108-verified-model-results.jsonl`. This contains 238 saved llama.cpp results: 188 complete and 50 partial. NW-0050 and PM-0015 have no assigned result and are explicitly marked as inference failures. The original competition file retains its 240 rows for audit; the product view excludes the two failure fallback rows and is not submission-complete.

For another prepared collection, use `-- --items <items.jsonl> --predictions <verified-predictions.jsonl>`. The production gate verifies the matching run manifest, original and inference input hashes, all source bodies, per-item llama receipts, model/configuration binding and saved predictions. Missing provenance, replay, tampered results and placeholder fallback rows stop analysis loading. Exact-source authenticity does not establish clinical accuracy.

Complete rehydrated text and internal call receipts are local prerequisites; a clone does not acquire them automatically. When a supported original collection has a local rehydrated snapshot, the loader checks identity, metadata and text hashes before restoring matching text in memory. A rejected snapshot leaves the original input in use; displaying predictions still requires the provenance gate to pass. Opening the app never downloads text or runs extraction.

If the default prediction file is absent, or a different input is selected without a prediction argument, the app shows sources without results. Synthetic replay fixtures remain exclusively test aids; they are no longer no-argument defaults and cannot bypass the production gate. See [architecture](ARCHITECTURE.md) for the provenance interface.

The saved-artifact browser needs no model server. To enable the optional local evidence selector, run `scripts/runs/serve_assistant.sh` in a second terminal with the frozen weights already present. It verifies their SHA-256 against `config/default.json`, then starts one slot at `127.0.0.1:8092`; an existing GGUF path may be passed as its first argument. Configure another loopback endpoint with `S2D_ASSISTANT_URL` before launching the app. This is separate from the extraction server's default port 8080. See the [architecture and port map](ARCHITECTURE.md).

## Choose an assignment and a publication window

The top `Briefing task` selector offers `Browse all launch signals` and three editorial reading lists:

- Administration: `Which administration claims apply to the US first-line setting?`
- Survival: `What is observed, what is projected, and who is making the claim?`
- Management: `Which questions about VTE and skin reactions belong in MSL preparation?`

These are transparent keyword candidate lists, not validated clinical cohorts. A separate topical-quotation gate determines which candidates contribute to a priority summary. A candidate can remain available for source inspection without supplying a retained summary card.

The initial publication preset is `Last 52 weeks`. Alternatives are 26 weeks, 12 weeks, the full snapshot and a custom range. Presets end at the latest valid publication date in the loaded snapshot, not at today's date. The historical package covers January 2025 through October 2026; the header shows the actual loaded cutoff. Publication, acquisition, discovery and medical-event dates are different concepts.

The sidebar controls products, source types, attributed speakers, weekly/monthly grain, undated material inclusion and title/source-text search. `Browse all signals` changes the task to all signals and opens that workspace view; other scope filters remain relevant. Both-product materials remain a separate product group. Selecting fewer speakers masks non-selected aspect contributions in presentation copies; the frozen original fields stay available for audit.

## Five pages, with the detail opened when needed

| Page | Main job | Available interactions and boundaries |
| --- | --- | --- |
| **Overview** | Decide what deserves a place in the brief. | Available priorities appear as full-title buttons with cited/candidate counts and an applicability tag, beside the selected evidence and judgment. The selected right panel holds the meaning, `Trend & voices` action and latest-period sample/change context where available. The `All signals` view remains available. Open evidence, inspect judgment basis, add a topic or individual signal to review, or challenge a judgment. A model candidate is not a medically confirmed action. |
| **Trends** | Inspect who expressed which source evaluation. | Default speaker facets, mean-sentiment and positive/neutral/negative views share the source evidence. Select a point or use the keyboard alternative to inspect its mean, sample size, score distribution, exact quotations and context. A sample-count chart sits alongside the sentiment view. |
| **Evidence library** | Check source text, model labels and briefing fit separately. | Open local text and provenance, inspect quote slices and attribution conventions, filter by evidence status, challenge a classification, or query the displayed evidence scope. Original links are optional user actions; expanding local evidence does not require opening them. |
| **Review queue** | Record an analyst/reviewer decision without erasing the original judgment. | Edit questions, applicability assessments and objections, attach exact source context, retain revisions, select export items and preview a Markdown or print-ready HTML draft. Possible duplicate notes are flagged for human comparison, never automatically merged. |
| **Method & quality** | Understand checks, gaps and provenance. | Full-snapshot coverage, citation issues, missing extractions, source-key deduplication limits, frozen batch metadata, assistant boundaries and any recorded validation are separate from the current task filters. See [OFFLINE_DEMO.md](OFFLINE_DEMO.md) for runtime and network-isolation procedures. |

The expandable product × five-aspect `Evidence coverage` matrix counts materials with exact aspect quotations from the currently selected speakers, consistent with the trend scope. Color means count, not efficacy, favorability or model accuracy. A zero is a coverage gap, not neutral sentiment. A material may contribute to several aspect cells; cells cannot be summed as a count of unique studies. Clicking a cell opens its product/aspect trend. Use the point-level sources to inspect the actual contributing material.

Trends use arithmetic means of validated aspect scores after the current source-key deduplication rules. Missing aspects are excluded, not filled with zero. The vertical scale is fixed at −2 to +2; n<3 uses hollow markers; absent periods remain empty. A change is calculated only against the immediately preceding calendar week/month for the same product, aspect and speaker. An older observed point is not substituted for an empty adjacent period.

The `Source publication timeline` contains publications with frozen model signal candidates. It uses source publication dates, not verified event dates. Repeated reports can remain; placing publications near a sentiment point does not establish correlation or causation. Distinct documents, URLs or channels do not establish independent clinical studies.

`Temporary analysis · exclude company announcements` removes `press_release` source materials from that trend analysis. It does not remove every company-attributed quotation in other channels, edit predictions or revise a saved brief. Compare the original and temporary coverage before interpreting the result; a missing after-value stays missing.

## Follow the evidence trail

The Beagle header and assistant entry use the supplied beagle image, with warm white, charcoal and restrained brown accents. Product comparison colors retain their own meaning. Statuses remain explicit text; a dog image never establishes confidence, correctness or review completion. The original competition name, Signal-to-Dose, is retained in About and project documentation.

The interactive `Evidence trail` connects `Finding`, the retained quote count, the material count and the actual local review state. The `Worth checking` nose badge opens the judgment basis; it is not an actionability confirmation. Its counts describe the selected material scope, not independent clinical events. A document, URL or deduplication key cannot establish event independence: when no verified event grouping exists, event identity remains unverified. Open a node to inspect its underlying content rather than treating the path as a new validation badge. See [BRAND.md](BRAND.md) for the naming and state-copy boundaries.

## Read a decision without inventing a rationale

Evidence detail exposes independent checks:

1. **Text match:** an exact, single-sentence quotation in hash-verified local text. This checks the source slice.
2. **Attribution:** the frozen speaker label and its available reporter metadata or source convention. A source convention is not independent proof of who expressed a particular opinion; unverified attribution stays visible.
3. **Applicability:** region, population, treatment line and administration route start `Unknown`. A keyword match or a source mentioning a setting does not confirm that its result applies to the selected briefing.

A missing summary card does not mean that a material lacks valid aspect quotations. The evidence library checks exact quotations independently of summary membership and provides `Excluded duplicate from summaries` as a separate filter. Duplicate exclusion can remove a card while the material's own valid quotation remains inspectable.

The event type, source channel and attributed voice are separate fields. `View judgment basis` exposes the frozen fields, original short comment if present, current match/attribution checks and source provenance. Acquired-at is shown only when supported by the available provenance record; it is not inferred from a file timestamp or publication date.

The original run saved a signal type, actionable candidate flag, optional aspect scores/speakers/spans and a short comment. It did **not** separately save an event/actionability supporting span or a verifiable reasoning narrative. A valid safety or convenience quotation alone cannot fill that gap. Current card wording, rule summaries and assistant selections are later review aids, not the original model's reasoning trace. Confidence describes evidence sufficiency, not a calibrated probability that a medical conclusion is correct.

## Local review, objections and revisions

Saved notes live under `outputs/review/`, separated by the input/prediction artifact fingerprint. Scope-specific note keys prevent a repeated add operation from silently replacing an existing review. The review queue can still contain notes saved under earlier filters; check each note's own saved scope and evidence window.

An analyst can propose a change to speaker attribution, sentiment score, population/setting, citation support or another analysis issue. Each proposal records a suggested change, reason and source references. A new objection reopens review and clears the current decision reason and unresolved-gap acknowledgment; earlier decisions remain in history. Accepting an objection records a review outcome; it does not overwrite the frozen model fields or change the submitted JSONL.

The ledger lives at `outputs/review/<input-sha-prefix>-<prediction-sha-prefix>.json`, using the first 12 SHA-256 characters of each actual artifact (`no-results` when no prediction file is available), with a sibling lock file. A new input/prediction pair opens a different ledger; existing notes are not automatically migrated. Source restoration can change the effective input hash, so keep the exact artifact pair when reopening a brief. These files can contain quotations and local actor labels; they are separate from prediction JSONL.

The ledger retains successive snapshots, timestamps, local actor/role labels and proposal outcomes. Saving requires the loaded revision; a stale edit is rejected rather than overwriting a newer one. Existing proposals and original judgments are preserved through normal edits. This is a local revision record, not an authenticated collaboration or medical-signature system.

Available statuses are `Needs review`, `In review`, `Changes requested`, `Approved` and `Reviewed`. Recording `Approved` or `Changes requested`, or accepting/rejecting a proposal, requires the local reviewer role and a reason. Approval with unresolved checks also requires explicit acknowledgment; acknowledgment neither resolves the gap nor validates evidence. `Reviewed` is a distinct status and is not included by the approved-only export option.

Applicability assessments use `Unknown`, `Supported` or `Not applicable`. A new non-unknown assessment needs a reason and references to materials already attached to that note. The ledger can identify missing references or quotations; the person must still judge whether the quotation supports the assessment. It does not perform medical eligibility adjudication.

`Attach an exact source excerpt to this review` offers only verified local sources matching both the current filters and the note's saved products, sources, dates, speakers, task and search scope. Legacy notes without a complete saved filter scope cannot receive attachments; create a new scoped review item instead. The selected sentence is validated as an exact slice and labeled later analyst-selected source context. Attaching it reopens `Needs review`, clears the current decision reason and gap acknowledgment, and resets all four applicability checks to `Unknown`; prior reasons and assessments remain in version history. It is not retroactively an original scored quotation or saved event rationale.

Roles are selected locally and are unauthenticated. A user can choose analyst or reviewer; there is no verified identity, access-control boundary, automatic medical signoff, notification or automatic sending to MSLs.

## Export a concise brief, retain its audit record

Select review items explicitly, optionally restrict to locally `Approved` items, and preview the brief. Markdown and standalone HTML include the question, scope/window, review status/revision, local reviewer record, decision, applicability, cited source text, quotation origin, limitations and unresolved issues. Uncited reading-list candidates are not promoted to supporting evidence.

Frozen fields, artifact hashes, full version history, proposals and uncited candidate IDs are retained in a closed advanced audit appendix. The HTML uses local styles and hides that technical appendix when printed. Open the downloaded HTML in a browser and use Print to print or save as PDF; the app does not generate or send a PDF itself. Draft and local-review identity notices remain part of the brief.

## Ask Beagle: bounded local evidence assistance

`Ask Beagle` offers `What supports this?`, `Any inconsistent evidence?` and `What needs human review?` and a free-text question about the local materials. The input prompt is `Ask about the selected evidence…`. Answers use four concise sections: `Assessment`, `Citations`, `Limits` and `Next check`. These are evidence-navigation tasks, not unrestricted medical Q&A.

Recognized product questions, such as `What if I have more data?`, use deterministic built-in product help before evidence retrieval. This explains the actual versioned JSONL workflow, lack of an upload/PDF/CSV converter, unbenchmarked capacity and the difference between local inference and verified network isolation. No clinical quotation or model call is used for that help. Ambiguous clinical questions remain on the evidence path.

- `Inspect matching evidence` uses deterministic lexical retrieval and exact-quote checks; no model inference is requested.
- `Run local 3B evidence check` explicitly requests an optional local extract selector. The application uses a loopback-only endpoint, default port 8092, with proxy/redirect restrictions. No web search or model download is performed by this feature.
- The model may return only supplied evidence IDs and unchanged quotations. Unknown IDs, changed quotes, extra free-prose claims or inconsistent status are rejected. Failure is shown as a deterministic retrieval fallback; it is not disguised as a successful model answer.

Scored aspect quotations respect the current aspect and speaker allowlists. Raw `source_context` can still expose useful wording from an in-scope source, but carries no scored aspect, polarity or speaker and is labeled unassessed. Complete frozen predictions in advanced metadata are audit material, not additional retrieved evidence from excluded voices. Actual extracts appear before the collapsed `Evidence boundaries` list, so unresolved checks remain accessible without displacing the answer.

The question, intent, selected materials, filters, source/prediction snapshot and retrieval-rule version bind the answer's scope hash. Changing them invalidates the displayed answer and prompts a new check. Selection alone cannot admit an unrelated quotation. Recognized selected-material review questions and explicit ID/title lookups can inspect that source; an ID plus a named aspect restricts scored results to that aspect. Other questions must match every non-generic query concept in the displayed extract under the small documented vocabulary. If only the full sentence matches, it can appear as unassessed source context instead of an unrelated scored fragment. Explicit product constraints apply, and Rybrevant/amivantamab and Lazcluze/lazertinib remain separate named entities even though both belong to product group B. Title overlap alone is insufficient. Unknown Chinese content and unmatched questions return no candidates; the local model button is disabled when there is nothing eligible to select.

Each result is a **candidate**, with its selection basis and matched terms displayed. A narrow exception preserves a short scored quotation when at least two concrete claim terms match it and only a route qualifier (`subcutaneous` or `intravenous`) comes from the same source sentence; that route's actual matching context and separate terms are shown. This cannot borrow unrelated safety or survival claims. Quoted and matching-context text share the packet size limit. This conservative lexical gate can miss paraphrases and is not a semantic relevance score or a benchmarked accuracy claim. Reformulate the question, use a review shortcut or look up a source ID when appropriate. Material IDs, body hashes and joins are checked before retrieval. Potential limiting language is not automatically counterevidence; failing to retrieve a contradiction does not prove that none exists. Patient-specific treatment and dosing requests are outside this feature's task.

Model selection does not confirm attribution, actionability or any of the four applicability checks. It cannot produce new clinical claims or provide the original run's missing rationale. `Check local model` reports local endpoint health, not verified weights, parameter count, successful inference or network isolation. Actual runtime and offline evidence belong in [OFFLINE_DEMO.md](OFFLINE_DEMO.md) and the recorded validation artifacts.

## More data and common operational cases

| Situation | Current behavior and next action |
| --- | --- |
| More source material | Prepare a separate versioned input JSONL, validate its schema/IDs/text hashes, run the local pipeline for matching predictions, then open that pair. The app does not upload or convert arbitrary files. |
| Missing predictions or rejected snapshot | Inspect the visible loading/provenance issue; retain the original input and locate the matching source snapshot, model results and per-item receipts. The app does not silently repair a prediction. |
| Product-help question | `What if I have more data?` shows built-in workflow guidance with no clinical citations or inference. |
| Evidence query returns nothing | Inspect the scope; name a product and concrete claim, use a review shortcut or a known source ID. Empty retrieval is not proof that no relevant evidence exists. |
| Local selector unavailable or rejected | The app labels the deterministic fallback. Inspect local endpoint configuration and logs; do not call the fallback successful model inference. |
| Another review edit was saved first | Reload the latest revision before editing again; stale edits are rejected. |

There is no benchmarked maximum capacity for arbitrary larger collections. More materials do not establish independence, clinical correctness or stronger evidence. The [README](../README.md) covers preparation and separate pipeline commands; the [documentation index](README.md) locates the remaining guides.

## Verification scope

`PYTHONDONTWRITEBYTECODE=1 make check` runs the documentation guard, lock consistency and replay/local unit checks. Passing it alone is not browser acceptance, successful real-model inference or network-off acceptance. Current verification results are recorded separately in [the question-relevance evidence record](agent/evidence/ask-beagle-relevance.md); the [medical story](MEDICAL_STORY.md) describes a fictional handoff and an artifact-bound demonstration. This document does not assert that a particular offline run passed.
