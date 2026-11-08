# Scope-bound evidence assistant

Implemented as a separate review aid in `src/app/evidence_assistant.py`. It does not alter the official prediction contract, frozen model configuration, source data, or saved predictions.

The assistant accepts the current filtered UI records and an optional selected material, card, or trend point. Its scope hash binds the current source contents and predictions, filters, question, intent, and selected IDs. Changing any of those invalidates a previously displayed answer. It reports the latest publication date in that supplied scope and labels every explanation as generated later, rather than original model reasoning.

## Review behavior

- Deterministic lexical retrieval, with a small explicit Chinese query alias list; no embedding service, cross-corpus BM25, web search, or source translation.
- Every extract is a hash-verified, exact one-sentence source slice. Saved aspect quotations are marked `scored_aspect_quote`. Other source wording, including reporter metadata and first-sentence lookup by title or item ID, is marked `source_context` and has no attached score or attributed speaker.
- A candidate actionable flag is displayed separately. The official output has no event-level quote field; valid aspect quotations do not certify actionability.
- Contrary lookup requires explicit limiting wording. A negative polarity is never itself treated as counterevidence. The assistant states that failure to retrieve a contradiction is not evidence that no contradiction exists.
- Geography, population, treatment line, formulation/route, attribution, and classification remain unresolved review checks. The assistant never changes those to verified merely because a sentence contains a related term.
- Cards contribute source IDs only when their quotations remain valid in the current scope. Supplied trend summaries must equal a deterministic recomputation over the current records and predictions.
- Empty evidence returns `Current local materials are insufficient.` Patient treatment/dosing recommendations are outside this evidence-review scope.
- Temporary company-announcement exclusion uses `source=press_release`, rather than removing every company-attributed quotation. It recomputes trends and sample counts in memory and leaves absent sentiment as missing.

## Optional local model

`ScopedLlamaBackend` reuses the existing llama-server request-body format with a separate QA selection schema. It accepts only plain HTTP loopback origins, normalizes localhost to a literal address, disables environment proxies, rejects redirects, caps the timeout at 60 seconds, and caps response size. It does not perform a request at construction.

The model can only select or reorder existing evidence IDs and copy their exact quotations. Free medical prose, unsupported source IDs, altered quotations, extra fields, and inconsistent status are rejected. A failure visibly falls back to deterministic retrieval. Unknowns are retained after every successful selection. The UI must invoke model generation only after an explicit user action and distinguish deterministic retrieval from an actual local model selection.

`local_model_status()` reads local health/props with a one-second timeout per request and never generates tokens. Reachability, readiness, a reported model filename, weight verification, and system-level offline acceptance are separate claims. This helper never claims verified weights or offline operation.

Optional launcher: `scripts/runs/serve_assistant.sh [existing-local-GGUF]`. It verifies the model SHA-256 against the frozen `config/default.json` before starting a dedicated single-slot llama-server at `http://127.0.0.1:8092`. It downloads nothing and changes no network setting. Root integration owns runtime start and any actual model acceptance test.

## Validation

Agent worktree `make check`: **638 passed, 1 skipped**, plus the existing deliberate external-network-block warning. The skipped existing rehydration report test requires a local gitignored snapshot absent from the agent worktree. Tests use development-derived records and cover quote provenance, empty/invalid/mismatched evidence, candidate boundaries, attribution context, no automatic counterevidence from negative polarity, Chinese query aliases, title/ID lookup with null aspects, scope invalidation, exact trend summaries, selection schema rejection, local HTTP proxy/redirect protection, model failure fallback, and temporary source exclusions.

No real model inference or system-level network-off validation was performed by this implementation agent. No predictions were written.

## Speaker/aspect scope hardening

`scope["speakers"]` and `scope["aspects"]`, when supplied, are explicit allowlists for scored quotations and recomputed trend provenance. An empty list selects no scored evidence. Other wording from a selected material can still appear as source context, explicitly carrying no scored speaker or aspect. The complete original prediction is retained in separate audit metadata with a warning that excluded voices and aspects are not current scored support.

Input records are deep-copied before retrieval; foreign prediction/source joins, stale source metadata and falsely claimed verified body hashes are refused. Packet scope and audit metadata are recursively immutable snapshots, and `to_dict()` exports detached ordinary JSON. Card references must match current source IDs, quotation, offsets, sentence, speaker and polarity; foreign or stale references cannot enrich the result. Additional development-derived tests vary one existing quote's speaker because the real development gold contains no multi-speaker material. They verify independent speaker/aspect filters, empty filters, retained frozen originals, immutable snapshots and rejection of foreign/stale references.
