---
paths:
  - "src/app/**"
  - ".streamlit/**"
---
# UI (Beagle / Streamlit)
- Entry `streamlit_app.py` delegates to `workspace_ui.py`; keep all five pages and shared scope behavior aligned with docs/UI.md.
- `.streamlit/config.toml` sets loopback and `[browser] gatherUsageStats = false`; bundle fonts, scripts and images locally.
- Read frozen input/prediction files; write human review only to the separate revisioned review ledger. Never overwrite scored predictions.
- Data paths come from CLI args / config, never dev-machine paths. Defaults use config/ui_data.json and verified real-model results; synthetic replay fixtures are test-only.
- Production provenance checks bind source bodies, run manifests and per-item llama receipts. Reject replay, altered files and fallback rows; keep failed items explicitly without results.
- Ask Beagle routes product questions to built-in help, evidence questions to bounded lexical retrieval, and explicit model actions to loopback only (default 8092). No candidates means no model action.
- Exact text match, attribution, interpretation and applicability are separate checks. Call retrieved text candidates; a model selection is not a clinical conclusion.
- Local analyst/reviewer roles are unauthenticated. Objections and attachments reopen review; preserve version history and unresolved gaps in exports.
- Online rehearsal, endpoint health and fast tests do not establish system-level offline acceptance; inspect current runtime source hashes and receipts.
