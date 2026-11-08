# Local briefing review ledger

The presentation-only `src/app/review_ledger.py` keeps human review separate from
the scored prediction artifacts. Existing notes are migrated on read without a
silent write. Legacy `Reviewed` stays `Reviewed`, with unknown authorship recorded
as a legacy import; it does not enter an Approved-only brief.

`save_review(path, key, note, *, expected_revision, actor, role)` returns the saved
note. Editors submit the revision they loaded; a stale token raises
`RevisionConflict`. New/imported notes start at revision zero. A file lock,
fsynced temporary file and atomic replacement prevent a partial or lost update.
Every save adds an independent snapshot containing actor, role and UTC timestamp.
The saved original judgment is immutable once supplied; proposed corrections
remain local review data.

Local roles are explicitly unauthenticated. `Changes requested` and `Approved`
require a reviewer label and decision reason. Approval also requires explicit
acknowledgement of unresolved checks. Applicability for region, population,
treatment line and route defaults to Unknown; a Supported or Not applicable
assessment requires source references and an analyst reason. Acknowledgement
does not validate evidence or establish clinical applicability.

Proposals cover speaker, score, population, citation and other disputes. They
begin Open. Accepted/Rejected outcomes require the local reviewer role and a
resolution reason, and record reviewer and time. Acceptance never changes the
frozen original. Existing proposals remain in the record. Potential duplicates
are suggested through shared topic/source IDs, without an automatic merge.

Markdown and standalone printable HTML include cited evidence, applicability,
limitations, unresolved questions, scope, artifact hashes and local decisions.
The main body is a concise review draft with reviewer/date and full quotations.
Original judgment JSON, artifact hashes, full prior version snapshots and
deduplicated candidate IDs are retained in a closed Advanced audit appendix;
HTML print CSS excludes that appendix. Candidate IDs combine the note-level
inventory with evidence entries that have no saved quote. Approved-only output
filters by the explicit local Approved status. HTML escapes source/user text,
uses no scripts or remote resources, and permits only http(s) source links.
Nothing sends email or implies authenticated medical approval.

Save-time evidence references must belong to the note's saved source material.
A material without a quotation does not settle an applicability assessment;
that condition remains a visible review gap. Unsupported legacy assessments are
readable without being validated. New Resolved/Withdrawn proposal states cannot
bypass the reviewer gate; only their imported legacy values remain readable.
Printed quotations identify their saved origin, including analyst-selected
source context added after the original run.

Validation: `PYTHONDONTWRITEBYTECODE=1 make check` — 646 passed, 1 skipped.
The existing rehydration test skips because this isolated worktree has no
gitignored local snapshot. The existing network-blocking test emits its expected
warning. New tests use development data only and cover concurrent stale saves,
atomic write failure, legacy migration, immutable originals, reviewer gates,
proposal outcomes, applicability, duplicate suggestions and hostile print text.
