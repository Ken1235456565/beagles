---
paths:
  - "src/cite/**"
  - "src/pipeline/parse.py"
---
# Citation rules
- A span is `text[start:end]` for offsets found by exact, case-sensitive search; never return model text as-is.
- One sentence only (ruling 10). Never join sentences, never include `…` or `...`.
- No normalization: no whitespace collapsing, case folding, unicode fixes or quote straightening.
- Shortest phrase that justifies aspect AND polarity; usually 3–15 words.
- If no valid span can be located, drop the aspect (null) and record a note; never invent or repair text.
- `fda_event`: span = the reaction/outcome words as written (e.g. "outcome: death").
- Every behavior change needs a case in `tests/test_cite.py`.
