# Beagle public retrieval evaluation

Real local BGE embeddings and SmolLM3 selection were evaluated against frozen, licensed article abstracts. The system returns exact source extracts for analyst review. No clinical accuracy or human supportiveness result is claimed.

Executing commit: `364cb93290bb1239b1d6d03715d8a38a99ea77e5`. Thirty authentic sources, eighty frozen passages, thirty-six test questions, three repeats. Development questions were excluded from this test report.

| Retrieval | Recall@5, each run | MRR mean | p50 / p95 milliseconds, mean across runs |
| --- | --- | --- | --- |
| bm25 | 33/36, 33/36, 33/36 | 0.7454 | 0.49 / 0.71 |
| dense | 32/36, 32/36, 32/36 | 0.8148 | 13.37 / 19.70 |
| hybrid | 32/36, 32/36, 32/36 | 0.7824 | 13.65 / 17.84 |

| Local selection | Target hit, each run | Exact source quotations, each run | Model failures/partial, each run | p50 / p95 seconds, mean across runs |
| --- | --- | --- | --- | --- |
| bm25 | 25/36, 25/36, 25/36 | 69/69, 69/69, 69/69 | 6/36, 6/36, 6/36 | 3.137 / 3.857 |
| hybrid | 26/36, 26/36, 26/36 | 72/72, 72/72, 72/72 | 4/36, 4/36, 4/36 | 2.164 / 3.249 |

The complete JSON contains every denominator, refusal/no-evidence rate, model-output schema validity, per-run timing, standard deviation and frozen budget decision. Human supportiveness review: **0 citations reviewed**.

## Frozen quality budgets

- hybrid_test_recall_at_5: **PASS**; observed [0.8888888888888888, 0.8888888888888888, 0.8888888888888888], threshold 0.8
- hybrid_test_mrr: **PASS**; observed [0.7824074074074074, 0.7824074074074074, 0.7824074074074074], threshold 0.55
- hybrid_answer_target_hit_rate: **PASS**; observed [0.7222222222222222, 0.7222222222222222, 0.7222222222222222], threshold 0.7
- exact_citation_match_rate: **PASS**; observed [1.0, 1.0, 1.0], threshold 1.0
- delivered_schema_valid_rate: **PASS**; observed [1.0, 1.0, 1.0], threshold 1.0
- max_model_failure_rate: **FAIL**; observed [0.1111111111111111, 0.1111111111111111, 0.1111111111111111], threshold 0.05
- max_e2e_p95_seconds: **PASS**; observed [3.0343916980782524, 3.6366621452616528, 3.077139552158769], threshold 30

## Limits on interpretation

- Convenience sample: 30 CC BY abstracts, 24 development and 36 held-out questions; agent-authored target spans, no independent clinical gold standard.
- All three test repeats use the same 36 questions; repeated exposures are not extra independent samples.
- Source families and near duplicates are separated by supplied audit; underlying-cohort linkage is not exhaustive.
- Partial source excerpts can match a target span without validating a clinical interpretation or applicability.
- BM25 answer runs before hybrid for each question; shared server cache and fixed order confound latency comparisons. No speedup claim.
- No threshold, prompt or configuration changed in response to test outcomes. Failed budgets are retained; no improvement claim is frozen.
- Loopback-only inference is verified by configuration and requests; physical network isolation is not established.
- Existing original five-page workbench and predictions remain intact; added pane is opt-in.

The raw run files, frozen corpus/targets, model manifests, config, command and source hashes accompany this report. Failed and refused questions remain in question-level denominators. Historical competition scores are separate from this experiment.
