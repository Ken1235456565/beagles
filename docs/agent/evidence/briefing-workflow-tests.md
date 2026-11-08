# Briefing workflow integration checks

Seven headless Streamlit AppTest flows exercise the compact workspace over development-derived inputs (`NW-0031`, `CT-0023`) and a temporary local ledger. These tests validate UI wiring and transaction boundaries; they do not measure model accuracy, clinical correctness, authentication, browser chart rendering, or real offline operation.

1. An actionable candidate with no aspect quotations stays a candidate requiring review, with the missing event-level support explained. The temporary classification deliberately simulates missed aspects from an existing development source; no gold or frozen artifact is edited.
2. An analyst objection records the original classification, proposed speaker correction, reason, local authorship, and revision snapshot without changing prediction bytes.
3. A medical reviewer can return an item with an explicit reason. An intervening edit injected between UI read and save causes a visible revision conflict and cannot be overwritten by the stale editor.
4. Attaching a hash-verified exact sentence inside the review's complete saved filter scope reopens an approved item. It clears the current approval reason and gap acknowledgment and resets applicability to Unknown; the prior approval reason, acknowledgment, and route assessment remain in history. Frozen classifications remain unchanged.
5. A source visible in the current UI but not attached to the selected saved note cannot be used as an applicability evidence reference. The rejected update leaves the prior ledger revision intact.
6. Approved-only export excludes an unreviewed item from both the Markdown preview and generated printable HTML while preserving the original review statuses. Both download controls remain present.
7. A shortcut evidence question runs deterministic retrieval with no model call. A changed publication-window scope makes the prior answer visibly stale rather than silently presenting it as current.

Local model probing and inference are monkeypatched to fail if accidentally invoked. Local ledger wrappers forward revision/actor/role keyword arguments. All writable files are temporary. The fixture's complete scope mirrors the actual Full snapshot / all-signal filters, rather than relaxing attachment checks for tests.

Validation after integrating the saved-scope attachment fix (`921acc9`): `make check` **694 passed, 1 skipped**, plus the existing deliberate external-network-block warning. The skipped existing rehydration report test requires a gitignored local snapshot absent from this isolated worktree. No model, server, or external network was used.
