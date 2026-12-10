# Beagle retrieval experiment evidence

This bundle contains authentic local-model results over the CC BY article
abstract snapshots in `data/public_retrieval`, plus separately marked synthetic
prompt-injection probes. Article attribution and licences accompany the corpus.
No competition source bodies, private predictions/receipts, review ledger, model
weights, local service logs or credentials are included in this new bundle.

- [Quality report](quality/REPORT.md) and [metrics with denominators and variation](quality/metrics.json)
- [Rejected model selections](quality/failure_analysis.json)
- [Three test repeats](test/summary.json), with `run-*/results.jsonl` raw question results
- [Development smoke run](dev/summary.json)
- [Actual local safety probes](safety/summary.json)
- [Hardware and pinned model configuration](environment.json)

The test uses 36 unique questions repeated three times. The hybrid path retrieves
its target span for 32/36 questions and returns a target-containing selected
extract for 26/36 per run. Four of 36 model selections per run are rejected by
source-ID/receipt checks, exceeding the pre-frozen 5% failure budget. BM25 target
Recall@5 is 33/36. No overall retrieval improvement is claimed.

Every returned citation matches the frozen source snapshot exactly. Exact text
matching is separate from semantic supportiveness; no human supportiveness labels
are included. The local workflow exposes only read-only discovery and reading.

Executing commit IDs and source hashes are in each experiment manifest. The final
packaging adds evidence and navigation/support files; the measured retrieval
source hashes and frozen data/configuration are retained. See
`docs/RETRIEVAL.md` for setup and replay commands. Historical competition scores
are separate from this experiment.
