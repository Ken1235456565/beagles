# Public submission validation — 2026-11-08

| Check | Result and evidence |
| --- | --- |
| Stable source checks | PASS — `make check`: 855 passed, 1 skipped; `make replay-check`: official replay gate passed. |
| Original package integrity | PASS locally — stable source `git diff baseline-official -- data/official` was empty; baseline checks passed. Originals are excluded from the public repository. |
| Full prediction artifact | PASS — 240 rows, 240 unique expected test IDs; official schema, contracts and quotation validation returned `OK` with authorized local inputs. |
| Frozen prediction identity | PASS — root file and original-path copy match the original manifest SHA-256; prompt/config/chunk fingerprints match. Original generation commit `3efe449` had a recorded dirty tree. |
| Current network-off acceptance | FAIL / unverified — no matching final system-level isolation receipt is claimed. Online rehearsals are not acceptance. |
| Final external holdout receipt | FAIL / not available — no final external result is claimed; historical holdout exposure is disclosed in the reproduction guide. |
| Model identity/license | PASS — name, repository, full revision, weight SHA-256 and quantization in `config/default.json`; pinned model card declares Apache-2.0. |
| Reproduction instructions | PASS for documentation — setup, authorized-input prerequisites, preparation, serve, fresh inference, UI, cost basis and known limits in `docs/reproduce.md`. Organizer hardware reproduction remains unverified. |
| Public data boundary | PASS — official package, derived dataset fixtures/replays/examples, restored bodies, internal model transcripts and review ledgers excluded; portable-path and publication scans run before push. |
| Recorded failures | DISCLOSED — NW-0050 and PM-0015 are pipeline-generated fallbacks; 2/240 (0.83%), without manual replacement. |
| Public delivery | Public source plus `predictions.jsonl`, checksum and original run manifest; submitted commit tagged `submission`. No external competition-portal upload is claimed. |

This is a record of the public deliverables and actual checks. It does not mark MR23/MR24 or the
historical end-to-end acceptance plan complete while external evidence is missing.
