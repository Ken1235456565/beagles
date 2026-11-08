---
paths:
  - "src/cards/**"
  - "src/app/workbench.py"
  - "src/app/decision_views.py"
---
# Aggregation (trends, cards)
- product=both is a separate group; never copy its material into both A and B (B-001).
- A missing aspect is missing, not 0. Never average nulls as neutral; unknown dates stay outside dated points.
- Deduplicate using InternalRecord.dedupe_key: fda_event uses source:source_id; other sources use source:text_sha256 (DEDUPE-001). Do not collapse distinct safety reports just because templates match.
- Validated quotations are exact single-sentence slices. Summary exclusion is separate from a material having a valid quotation.
- signal_type=none gets no card and is not counted as insufficient evidence. Prefer a valid-quotation representative in a duplicate group.
- Confidence is single-source evidence sufficiency, never a calibrated probability, model accuracy or corroboration claim.
- Preserve fixed −2…+2 scales, n<3 hollow markers, missing periods and immediately adjacent calendar-period comparisons. Coverage colors count materials, not clinical benefit.
- Separate source statement, later interpretation and limitations; candidate reading lists and source-key deduplication do not establish clinical eligibility or independent events.
