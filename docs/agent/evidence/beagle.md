# Beagle — implementation and verification

Verified locally on 2026-11-08. Branch: `codex/beagle-evidence-partner`. Runtime source bundle and revision are bound by the final rehearsal receipt below. No push or deployment was performed.

## Product identity and user story

Beagle is the evidence-following partner for a lung-cancer Medical Affairs analyst preparing an internal launch brief. The fictional Maya → medical lead → MSL story remains in `docs/MEDICAL_STORY.md`. The selectable US first-line EGFR administration question is a reading task, not verified eligibility of every source. All-signal browsing, survival and safety-management priorities remain available.

The supplied PNG is bundled byte-for-byte in `src/app/assets/beagle.png` (SHA-256 `307e37cc6acdd73a22108c4d44bfc2e8bc89bfaba110738c59c48622e13cde6f`). The header, favicon, Ask Beagle entry and small empty/completion states use this local asset. The promise is **Follow the evidence.** / **Local launch intelligence, backed by evidence.** Warm white, charcoal and brown accents leave product comparison colors intact. Signal-to-Dose remains in About and historical competition records.

## Following evidence is an actual workflow

Four clickable nodes open the finding, exact quotations, cited source materials and the matching human review. Counts come from the current scoped, validated evidence; candidate materials remain distinct. Independent source-event identity is explicitly unknown. A document count is not an independent-event count.

The same quote selection feeds both the trail and saved review references. Missing summary cards can retain a valid frozen quotation; explicitly empty card scopes retain no quotations. Speaker/aspect masks apply without rewriting the frozen prediction. Duplicate IDs yield an unavailable trail rather than a misleading count.

Review navigation targets the selected record even when a newer unrelated note exists. Saved frozen fields, scope membership and revision history are checked before inheriting a review status. The nose-marked “Worth checking” entry opens the judgment basis; local review is unauthenticated and does not establish medical signoff.

Ask Beagle displays the material range, cutoff and actual model status. Three shortcuts and free text lead to **Assessment · Citations · Limits · Next check**, with a nearby challenge action. Deterministic inspection is labeled separately from a local 3B request. Later retrieved context remains distinct from original scored quotations. Editing a shortcut question resets its intent; switching source/scope clears unsaved objection content. Frozen predictions remain unchanged.

The sequential node animation exists only around actual retrieval/inference and is removed on completion or failure; reduced-motion preferences are respected. The compact shortcut row wraps complete labels in the user's narrow viewport. Markdown and printable HTML briefs carry Beagle branding and preserve citations, questions, review state and audit history.

## Automated and actual-browser checks

`PYTHONDONTWRITEBYTECODE=1 make check`: **723 passed**, no skips; one expected warning from the deliberate external-socket-block test. Tests cover exact quote/material counts, zero-quote source access, scope masking, review-record targeting, four-part responses, objection state isolation, escaping, animation cleanup and printable output.

Browser verification used the actual 8501 app, the original 240 inputs, hash-bound restored sources and frozen predictions. The user's 574-pixel viewport was kept unchanged.

- The Overview showed all three priority titles/counts with the supplied logo and product promise. The actual 8092 health check displayed Ask Beagle Ready.
- The selected administration trail showed **2 exact quotes → 2 cited materials → Needs review**. Clicking quotations showed NW-0032/NW-0036; source and review nodes opened their corresponding material/record.
- A real local 3B request for shorter administration time completed with an unchanged NW-0032 quotation, four response sections and unresolved attribution/applicability. Its active retrieval animation disappeared afterward. The adjacent challenge action opened NW-0032 in Evidence library with a clean objection form.
- A subsequent deterministic query visibly identified itself as no-model inspection and separated original quotations from later context.
- The selected branded printable brief was actually downloaded as `beagle-briefing.html`, opened in a temporary loopback browser and visually inspected. It retained source links, exact quotations, review gaps, four Unknown checks, CSP and audit history, with no scripts or remote assets.
- Actual rendering exposed a coverage-chart duplicate-selection-signal error. The fix places the selection in the named rectangle unit only. A regression uses Streamlit's bundled Vega-Lite compiler and Vega parser: the old spec fails, the fixed spec parses with one selection tuple. In a fresh browser tab, clicking Rybrevant / Lazcluze × Administration & convenience opened the correct scoped Trends view and source quotation; no browser error was recorded.

Local screenshots: `outputs/scratch/beagle-proof/overview.png`, `evidence-trail.png`, `ask-beagle.png` and `print-preview.png`. The downloaded HTML copy is `outputs/scratch/beagle-proof/brief.html`. Temporary verification tabs and the print-preview server were closed; the original user tab remains on Overview. The app and dedicated assistant remain on loopback 8501/8092.

## Final real-model rehearsal

Receipt: `outputs/scratch/offline/beagle-final/evidence.json`, completed about 07:08 UTC on 2026-11-08. It records runtime revision `525b7104c7fce6618deda0b578eb555a1ad54978`, a clean tracked checkout and fifteen matching source hashes, including the supplied logo, branding and evidence-trail module. The run began at the preceding documentation revision; the final shortcut-wrap stylesheet was committed before UI verification. Model, prompt, pipeline and model configuration did not change.

| Observation | Actual result |
| --- | --- |
| Model | SmolLM3-3B Q8_0; actual weight SHA-256 matched frozen configuration |
| llama.cpp | `cd959bae9`; owned loopback 8091, one slot, sequential requests |
| Fresh development inference | 39 materials in 154 seconds: 24 ok / 15 partial / 0 failed / 0 fallback |
| New local material | `U-NW-00009`, 8 seconds, partial: no aspect quotation retained |
| Bounded assistant | Actual completed response in 1.978 seconds, normal stop; allowed IDs and unchanged quotations/offsets verified |
| UI | Five AppTest tabs, 2 actual citation contexts, Full snapshot; separate live health/page checks passed |
| Functional rehearsal | `rehearsal_passed=true` |
| System network-off acceptance | **Unverified**: `mode=rehearsal`, `passed=false`; external probes remained reachable |

The assistant subreceipt SHA-256 is `dc89497a17f9792debf1d769abb99c0662755b9773335c833d93b420468e1cb2`. All fifteen runtime hashes and the subreceipt hash were independently rechecked after completion. Partial extraction and an unquoted new candidate remain visible limitations; this verifies execution and source fidelity, not clinical accuracy or actionability.

## Preserved artifacts and operator step

Official inputs, frozen model/prompt/configuration and final test predictions were unchanged. The prediction SHA-256 remains `c071ebf06b16796eac9b5028a2f0470926cff152b86de4ede7fc827fa8356672`.

True network-off acceptance remains for the human operator under `.claude/skills/offline-verify/SKILL.md` (“Human enables blocking, keeping loopback.”). Follow `docs/OFFLINE_DEMO.md`, inspect the actual receipt and retain the recording. The branding implementation needs no additional user download or screenshot.

