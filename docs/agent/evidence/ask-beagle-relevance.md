# Ask Beagle — intent routing and query relevance

Verified locally on 2026-11-08. Runtime revision: `fdcb366c00143a75f12390aae745049943c5014b`; branch `codex/beagle-query-relevance`. No deployment or push was performed.

## Reported failure and root cause

The question **What if I have more data?** returned NW-0056's Tagrisso/Orpathys survival headline. That quotation could be an exact source slice while failing to answer an operational question. The original selected-material boost and empty-token fallback admitted unrelated excerpts; checking allowed IDs and unchanged quotations did not establish semantic relevance. Chinese questions without recognized ASCII terms could also become match-all queries. Calling the returned quotation “relevant” overstated what had been checked.

## Changes

- A small deterministic English/Chinese router sends recognizable data-ingestion, capacity, offline and capability questions to built-in product guidance. It describes the actual versioned JSONL workflow, absent upload/PDF/CSV converter, unbenchmarked maximum capacity and human-controlled offline acceptance. It makes no clinical search or model call.
- The same route guard exists in the core packet API, not only the UI. The actual reported NW-0056 source produces zero excerpts for the more-data question, unrelated weather question and an unsupported shorter-administration question.
- Selecting a material is a ranking preference, never sufficient eligibility for a free content question. Recognized selected-material review questions and explicit ID/title lookups remain supported. An ID plus a named aspect narrows the scored results instead of bypassing the query.
- Free questions require all non-generic claim concepts in the displayed extract. A long sentence cannot make its unrelated survival or safety fragment answer an administration-time question. Short scored quotations can use a route qualifier from the same sentence only when at least two concrete claim terms match the short quote; the exact route context is displayed separately. Quote and context text share the packet size bound.
- Explicit product constraints apply. Named Rybrevant/amivantamab and Lazcluze/lazertinib entities remain distinct within product group B; an unnamed short fragment cannot transfer a route claim between them.
- Unknown Chinese content and unmatched queries return no candidates. The local-model action is disabled without eligible extracts. Results are called candidate quotations and expose their selection basis/matched terms. Semantic relevance and clinical applicability remain unverified.
- Retrieval-rule version is part of the scope hash. Old answers invalidate when rules change. Product help replaces the old clinical answer without rendering its citations.

These are conservative lexical and routing rules, not a trained intent classifier, an embedding search or a measured relevance-accuracy improvement. Paraphrases and unrecognized wording can produce false negatives. A retrieved contradiction is still a review candidate, and an empty result does not prove that no relevant evidence exists.

## Validation

`PYTHONDONTWRITEBYTECODE=1 make check`: **833 passed**, no skips; one expected warning from the deliberate external-socket-block test. No gold result, official file, frozen prediction, recording, model, global prompt or pipeline configuration was edited to pass these checks.

New cases cover bilingual operational questions and medical near-misses, unrelated selected sources, unknown Chinese, literal claim matching, product identity, aspect-specific ID review, unchanged exact quotations, model-call suppression, stale answers and retained review shortcuts.

Actual browser checks on loopback 8501:

1. The reported more-data question shows **Product help · built-in guidance · no clinical search or model inference**, the supported JSONL workflow and actual limitations; no clinical citations or model/search actions appear.
2. `weather tomorrow?` shows no matching evidence and a disabled local-model button, even with NW-0032/NW-0036 selected.
3. `Which materials describe shorter administration time?` completed an actual local 3B selection and returned one NW-0032 quotation: “reduces dosing time from hours to minutes with reduced administration-related reactions”. Its matched concepts are administration/reduce/time; attribution and applicability remain unverified.
4. The user's tab was left displaying the corrected more-data help. No review note or medical approval was created.

Local proof: `outputs/scratch/beagle-proof/more-data-help.png`, `unmatched-question.png`, `matched-model-answer.png` and `query-relevance.json`. The JSON regression uses the actual reported NW-0056 input/prediction join and confirms zero model calls for the three unmatched/operational questions.

## Current-build real-model rehearsal

The final full online rehearsal is `outputs/scratch/offline/beagle-query-release/`, completed about 07:30 UTC. Its receipt records clean runtime revision `fdcb366c00143a75f12390aae745049943c5014b`. All **sixteen** runtime source hashes match, including the new query-router module.

| Check | Actual result |
| --- | --- |
| Model | SmolLM3-3B Q8_0, actual weights matched the frozen SHA-256 |
| Server | llama.cpp `cd959bae9`, owned loopback 8091, one slot, sequential requests |
| Fresh development inference | 39 materials in 153 seconds, 24 ok / 15 partial / 0 failed / 0 fallback |
| New local material | U-NW-00010 in 6 seconds, pipeline status ok, all five aspects null |
| Bounded assistant | Actual completed selection in 1.882 seconds; allowed IDs, exact quotation/offsets, normal stop and unchanged artifacts verified |
| UI | All five AppTest tabs, 2 citation contexts, Full snapshot; separate live health/page checks passed |
| Functional rehearsal | `rehearsal_passed=true` |
| Network-off acceptance | **Unverified**: `mode=rehearsal`, `passed=false`; external probes remained reachable |

The assistant subreceipt SHA-256 is `cd713fff8bb3a46a68cbb44e347919dce14c23a93cac5c9fc92c0a1ea0e71da5`. The parent source bundle and assistant receipt hash were independently rechecked. Temporary 8091/8599 processes cleaned up; the user's 8501 app and 8092 assistant remain available. Pipeline “ok” is a processing status, not a finding about model accuracy or clinical usefulness.

Frozen final test prediction SHA-256 remains `c071ebf06b16796eac9b5028a2f0470926cff152b86de4ede7fc827fa8356672`. True offline acceptance still requires the human-isolated run described in `docs/OFFLINE_DEMO.md`; no network setting was changed here.
