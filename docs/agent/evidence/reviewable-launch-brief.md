# Reviewable launch brief — implementation and verification

Verified locally on 2026-11-08. Runtime code: `1b000ab6038f274b16164b4ff7e9185a3e222035` on `codex/reviewable-launch-brief`. Subsequent documentation commits do not change the twelve-file runtime source bundle. No push or deployment was performed.

## User and outcome

The primary role is a lung-cancer Medical Affairs analyst preparing a reviewable internal launch briefing. The fictional Maya → medical lead → MSL handoff is documented in `docs/MEDICAL_STORY.md`; it has no interview or authenticated-signoff claim. A focused US first-line EGFR exon19del/L858R administration question is selectable alongside survival, management and all-signal browsing. Keyword membership is not clinical eligibility.

The compact Overview shows three available priorities and evidence counts. The selected topic leads to speaker facets, an exact source quotation, separate text/attribution/applicability checks, a local objection, versioned review and selected Markdown or printable HTML. Coverage colors count quoted materials, not drug benefit. Fixed −2…+2 scales, hollow n<3 markers, missing periods and adjacent-period comparisons are preserved.

## Boundaries exercised

- Event type, source channel and attributed voice are separate. Actionability is a frozen model candidate flag; its original event-level support span was not saved. Later rule explanations and assistant selections are labeled separately from original saved fields.
- A missing summary card is distinguished from a missing exact quotation, source-key duplicate exclusion and a no-signal classification. Coverage and trends apply the same selected-voice mask without changing the original extraction.
- Local objections preserve frozen fields and revision history. Updates reject stale revision tokens. Applicability references must belong to the saved item. Reviewer decisions and objection dispositions require the relevant local role and reasons; roles remain unauthenticated.
- Later source attachments must satisfy both current and saved product/source/date/voice/topic/search filters. Missing legacy scope prevents attachment. A new attachment clears current decision/acknowledgment and resets four applicability checks to Unknown; prior assessments remain in history. A new objection also clears the old current decision and acknowledgment.
- The brief has a concise preview and an expandable audit in complete downloads. Its print stylesheet hides the audit. Explicitly empty filters mean None selected; original scope and unknown legacy values remain preserved.
- Evidence inspection is deterministic. The optional loopback 3B request can select supplied IDs and unchanged quotations only. New claims, modified quotations, foreign IDs and malformed responses are rejected. A changed scope invalidates the old answer. Temporary company-announcement exclusions do not mutate predictions or saved notes.

## Automated checks

`make check`: **701 passed**, no skips in the root checkout; one expected warning from the deliberate external-socket-block test. Includes seven AppTest analyst/reviewer workflows, source/speaker masking, saved-scope attachment checks, stale edits, proposal history, applicability reference membership, approved-only Markdown/HTML and preview audit omission. These checks do not measure clinical accuracy or system network isolation.

## Browser → data → response

The actual 8501 app was restarted against the original 240 test inputs, hash-bound rehydrated snapshot and frozen predictions. Desktop and the user's narrow in-app viewport were inspected; the narrow homepage shows all three priority titles/counts. Small facets fit that viewport and keep the product legend visible.

1. A real chart click selected `2026-09-21 · Rybrevant / Lazcluze · Researcher · n=1`, opened `NW-0058`, and displayed its exact quotation and source context. The assigned convenience aspect was treated as a review question, not corrected in the frozen output.
2. A clearly marked **Demo rehearsal** objection was submitted through Evidence library by `Demo analyst`. The local ledger contains `signal-NW-0058-e3cca4927c6d`, revision 1, Needs review, one Open proposal and the unchanged original fields. No medical approval or email was issued.
3. The actual local assistant button returned a completed extract selection for a question about shorter administration time in the `NW-0032` selection. The supplied quote was retained unchanged, with attribution/applicability unverified. A separate local functional receipt is `outputs/scratch/assistant-live-proof.json`; this is not network-off evidence.
4. A scoped administration brief was created with an explicit rehearsal question. The selected printable HTML was actually downloaded as `medical-affairs-briefing (1).html`, copied to `outputs/scratch/brief-print/index.html`, opened in a temporary loopback browser preview, and inspected. It contains source links, exact quotations, Pending/Needs review, four Unknown checks, no script/remote assets, and a collapsed audit. The Streamlit preview no longer exposes escaped audit HTML/JSON.

Screenshots stay local: `outputs/scratch/brief-print/preview.png` and `outputs/scratch/reviewable-brief-overview.png`. Temporary preview tabs/server were closed. The original user tab remains on Overview; the app and dedicated evidence assistant remain available on loopback 8501/8092.

## Real-model release rehearsal

Receipt: `outputs/scratch/offline/reviewable-brief-release/evidence.json`, generated 2026-11-08 about 06:11 UTC. All twelve recorded runtime source hashes matched the final runtime code when checked.

| Observation | Actual result |
| --- | --- |
| Model | SmolLM3-3B, Q8_0; actual weights SHA-256 matched frozen configuration |
| llama.cpp | `cd959bae9`; owned loopback 8091, one slot, sequential requests |
| Fresh development inference | 39 materials, 159 seconds, 24 ok / 15 partial / 0 failed / 0 fallback |
| New local material | `U-NW-00007`, 9 seconds, partial: no aspect quotation retained |
| Bounded assistant | Real completed response, 1.938 seconds, normal stop; unchanged source quotes/offsets and artifact hashes verified |
| UI | All five AppTest tabs, 2 actual citation contexts, Full snapshot; live loopback health/page checks passed |
| Functional rehearsal | `rehearsal_passed=true` |
| System network-off acceptance | **Unverified**: `mode=rehearsal`, `passed=false`; both external probes remained reachable |

Partial extraction and the unquoted new candidate are visible limitations, not successful complete analyses. This run validates execution, schema and source fidelity; it does not establish model clinical accuracy, actionability or medical applicability.

The assistant subreceipt is `assistant_qa.json`, SHA-256 `185df80fe05babd6fd0ed04b9f1012b3b8601fefacd2f0c35449d5c865b997fb`. It saves the strictly validated actual JSON response, scope hash and model metadata; its own `offline_verified` remains false. Parent isolation checks cannot be replaced with endpoint health or local-page availability.

## Frozen artifacts and remaining operator step

Official inputs, model/prompt/configuration and final test predictions were not changed. The final test prediction SHA-256 remains `c071ebf06b16796eac9b5028a2f0470926cff152b86de4ede7fc827fa8356672`.

True system network-off acceptance remains for the human operator. `.claude/skills/offline-verify/SKILL.md` states: “Human enables blocking, keeping loopback.” Follow `docs/OFFLINE_DEMO.md`: manually isolate external network paths, retain localhost, run the full command, inspect the new receipt/recording, then restore connectivity manually. No additional download or screenshot from the user is needed to complete the current UI implementation.
