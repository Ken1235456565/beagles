# Medical Affairs workbench delivery evidence

User-authorized follow-up to MR16–18: improve insight quality, source review and the demonstration around a precise Medical Affairs task. Branch: `codex/medical-insight-workbench`. The live app continues on loopback port 8501. Official predictions, pipeline prompts, model choice and decoding configuration were not changed.

## User and decision

A lung-cancer Medical Affairs insights analyst prepares a medical-lead / MSL update meeting. The question is whether to update administration-burden Q&A for US adults with first-line advanced NSCLC and EGFR exon19del/L858R in light of subcutaneous amivantamab evidence. Maya is a fictional demonstration persona, not a claimed user interview. The corpus is a historical January 2025–October 2026 snapshot.

## Changes

- Full English source-aware card titles, source statement, medical-review relevance, limitations and contextual-review flags. Short phrases, spontaneous reports, table remnants and treatment-management instructions remain inspectable. Multiple quotes from one source do not increase independent corroboration. Formulation names in an article title do not establish the regimen behind a survival claim.
- Verified in-memory snapshot restoration, rejecting a whole snapshot on identity, metadata, original-body or text-hash mismatch. Original files remain unchanged.
- Five views: Overview, Trends, Evidence library, Review queue, Method & quality. Shared product/source/date/speaker filters, transparent topic reading lists, conservative topic-quotation support counts, exact local quotation context and primary-source inspection links.
- Fixed-scale monthly sentiment scatter plot with low-sample hollow markers; no invented zeros or lines across missing months. Clicking points selects mean, n, distribution and quotations. Stable identifiers support selection after filter changes. UTC plot scale and literal publication-month tooltip avoid local-time month shifts.
- Local atomic review-note persistence, filter scope and artifact hashes, status editing and selected Markdown brief export. Different scopes have distinct keys. Notes do not modify scored JSONL or send a team message.
- One-command real inference / offline acceptance tool, adapted from the existing MR22 branch. No network-setting commands; operator-controlled disconnection, independent loopback server, actual model hash checks, before/after domain and raw-IP probes, schema/citation/ID checks and current workbench rendering. Rehearsal and offline acceptance are distinct results.

## Verification

`PYTHONDONTWRITEBYTECODE=1 make check`: **606 passed**, with the existing network-guard warning caused by the intentionally blocked connection test. Tests include rejected snapshots, topic/aspect and speaker filtering, artifact binding, atomic notes/export, cross-session persistence, navigation and selection-state migration. Official input integrity checks passed.

Actual final test artifact inspection (structural/source-fidelity only; no manual test relabeling):

- 240 input materials / predictions; 104 existing PubMed bodies restored; 0 missing bodies.
- All 56 previously unverifiable quotations were due to the UI using the original body-withheld input. With the matching snapshot: 0 citation-validation issues, 100 source cards, 102 monthly aggregate points. The other 137 non-none materials have no validated aspect quotation; 3 are none. Neither missing extraction nor a none record is silently assigned zero sentiment.
- Frozen prediction SHA-256 remains `c071ebf06b16796eac9b5028a2f0470926cff152b86de4ede7fc827fa8356672`.

Browser verification on the actual 8501 app:

- Administration priority → Trends correctly sets reading list and aspect.
- Clicking the February 2026 point selected Regulator / +1.00 / n=1 and the corresponding exact quotation/context.
- A question explicitly prefixed `Demo rehearsal` was saved locally; Review queue showed Needs review, the evidence window and 30 candidate references.
- Markdown download succeeded. The downloaded file contains the question, scope, artifact hashes, limitations, 30 source references and 2 validated topic quotations. Candidates with no topic quotation are labeled as such.

Real model rehearsal:

```bash
PYTHONDONTWRITEBYTECODE=1 scripts/check/run_offline.sh all --rehearsal \
  --out outputs/scratch/offline/workbench-full-rehearsal
```

- Actual SmolLM3-3B Q8_0 weights SHA matched the frozen config; llama.cpp `cd959bae9`; dedicated server at 127.0.0.1:8091 with one slot.
- 39/39 development items processed in 166 seconds: 24 ok, 15 partial, 0 failed, 0 fallback. These are execution/validation results, not a newly scored quality improvement.
- One additional local unlabeled document, U-NW-00002, processed in 10 seconds: 1 partial, 0 failed; no local prior prediction artifact was found. This novelty check does not audit other machines. Its scored aspects remained null; no evidence card or sentiment score was fabricated.
- Output/schema/citation/ID validation passed. Current UI AppTest: 5 tabs, 12 expanders, 2 actual citation-context expanders, no exceptions. Live loopback UI: health ok and HTTP 200.
- Receipt: `outputs/scratch/offline/workbench-full-rehearsal/evidence.json`; report and logs in the same directory. Source-file hashes matched the delivered app, card, data, workbench and demo-script files when checked.
- **Offline acceptance remains unverified.** The external probes were reachable; receipt mode is rehearsal, offline passed=false, rehearsal_passed=true. Operator isolation and recording are still required. See `docs/OFFLINE_DEMO.md`.

## Practical limits

Topics are editorial keyword reading lists with conservative quote gates, not automatically validated first-line cohorts. Trends can include more extracted aspect statements than the narrow topic support summary; the method page explains the difference. The existing source-key deduplication is retained; independent trial/event deduplication is not claimed. Local review states are not authenticated medical approval. Model interpretation errors and missing aspects remain possible even when quotations match.

Clinical context and three-minute narration: `docs/MEDICAL_STORY.md`. Runtime/output files can contain licensed evidence and local network details, remain local and are not committed. This evidence note contains only aggregate results, IDs and hashes.

## Weekly-trend follow-up

The user's later review explicitly requested week-over-week presentation. The official track page also specifies week-over-week trends: <https://claudeneu.com/hackathon/#tracks>.

- The workbench defaults to Monday–Sunday weeks with a monthly switch. The aggregation API retains its original monthly default for existing callers. Adjacent-period changes require the same product, aspect and speaker in the immediately previous calendar period. Missing periods remain unscored.
- Product colors stay fixed across filters. Validated-material counts appear below the mean plot. A positive/neutral/negative count view preserves opposing source evaluations and supports the same quotation selection as the mean view.
- Evidence classification and source context appear in two columns. Analysis-input labels distinguish abstracts, news snippets and structured report fields. Reporter metadata or a source convention is shown separately from the frozen speaker label; unverifiable attribution is a review status, not a new official enum.
- Streamlit's minimal toolbar removes deployment/developer controls from the demonstration flow. The clinical story and English script describe the actual weekly view, sparse data and adjacent-period rule.
- `PYTHONDONTWRITEBYTECODE=1 make check`: **612 passed**, with the existing deliberate network-block warning. Checks cover the Sunday/Monday and year boundary, grain switching, unchanged monthly callers, exact adjacent-period comparisons, opposing sentiment counts and attribution evidence.
- Whole loaded corpus: **112 weekly points / 102 monthly points**, both preserving **114 material-aspect contributions**; 0 quotation-validation issues. These are coverage counts, not quality scores or counts of independent clinical studies. The frozen prediction SHA-256 remains unchanged.
- Actual browser check: switched weekly → monthly → weekly, rendered the distribution and separate sample-size charts, and clicked the February distribution bar. It selected week **2026-02-16**, product B, model speaker **Regulator**, **+1.00**, **n=1**, source **NW-0036**, with exact quotation and context. News attribution is explicitly unknown/unverified; missing previous-week evidence prevents a change calculation.
- Actual browser check of **FDA-0001**: single-report title, contextual-review warning, non-causal limitations and exact `Reporter: other health professional.` basis are present. Reporter identity is not treated as medical confirmation of the event.

The earlier 39-item receipt above predates this weekly UI follow-up. Source-hash mismatch is shown honestly until a new current-build rehearsal is recorded; it is not reused as current offline acceptance.

### Full weekly-build rehearsal and browser export

`outputs/scratch/offline/weekly-workbench-rehearsal/` records a fresh run at commit `c0c38e9`, with a clean tracked tree at start. The frozen model processed 39 development items in **164 seconds**: 24 ok, 15 partial, 0 failed, 0 fallback. Additional local unlabeled item **U-NW-00003** completed in **12 seconds**, with null scored aspects retained. Its absence from local prediction artifacts does not establish novelty on other machines.

All functional/schema/citation checks passed. AppTest rendered 5 tabs, 13 expanders and 2 citation contexts with no errors; the separate live loopback page returned HTTP 200 and health ok. External probes remained reachable, so the receipt correctly records **mode=rehearsal, passed=false, rehearsal_passed=true**. The final color-legend and download-rerun refinements below postdate this run; do not use this receipt as acceptance of those later source hashes.

The actual browser saved the weekly administration-burden review question, selected only that topic in the export control, and downloaded its Markdown brief. Inspection found **1 selected topic, 30 source references, 2 exact topic quotations and 28 explicitly labeled candidate-only materials**, plus the weekly filter scope, input/prediction hashes and clinical limitations. The note is explicitly marked `Demo rehearsal`; no team message or medical approval is implied.

Final UI refinements restore the product legend for hollow markers, arrange both legends vertically to fit the narrow browser, and use Streamlit's documented `on_click="ignore"` behavior for downloads. This avoids an unnecessary whole-app rerun while downloading.

### Final frozen build

`outputs/scratch/offline/weekly-workbench-verified-rehearsal/` is the final successful full rehearsal, at **a15737f** with a clean tracked tree at start. All seven recorded source hashes match the delivered files, including the weekly aggregator and Streamlit settings. Explicit `fit-x` sizing preserves the plot height when the legends wrap; the actual browser shows all −2…+2 ticks and both product/speaker legends.

- **39 development items in 169 seconds**: 24 ok, 15 partial, 0 failed, 0 fallback. These are execution counts, not new quality scores.
- Additional local document **U-NW-00005 in 8 seconds**: pipeline status ok, no failed item, all scored aspects null. No sentiment is inferred from those nulls. Schema-valid output does not establish that the source has no useful aspect evidence. Novelty remains a local-artifact check only.
- Five-tab AppTest: **13 expanders, 2 real citation contexts, no errors/exceptions**. Separate live loopback UI: health ok and HTTP 200. All functional, schema, citation, ID and weight-hash checks passed.
- **mode=rehearsal, passed=false, rehearsal_passed=true**. The system remained connected; operator-controlled offline acceptance is still outstanding.
- Final `make check`: **612 passed** with the existing intentional network-block warning. Frozen test prediction SHA-256 remains `c071ebf06b16796eac9b5028a2f0470926cff152b86de4ede7fc827fa8356672`.

For audit completeness, the three-item attempt in `weekly-workbench-final-rehearsal` produced no valid aspect quotation and correctly failed the citation-context gate. `weekly-workbench-final-full-rehearsal` was interrupted before acceptance to finish the plot-height fix. Neither attempt is claimed as a pass. The later complete run above supersedes them.
