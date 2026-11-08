---
name: add-ruling
description: Use when implementing one of the 10 official rulings (LABELING_GUIDE "Rulings and clarifications") — implement, add a RULING_N switch, add a test, update the rule checklist.
---
1. Read the ruling's original text from `data/official/LABELING_GUIDE.md`; do not paraphrase from memory.
2. Choose how: code, example, or both. Code goes in `src/rules/r<N>_<slug>.py` registered with
   `@ruling(N)` (import it in `src/rules/__init__.py`); examples go in `prompts/examples/*.jsonl` with
   `item_id`s from `data/dev_subset.jsonl` only.
3. The switch `RULING_<N>` (default on) is automatic via `rules.enabled(N)`; prompt examples tied to the ruling
   must also be skipped when it is off.
4. Add a validation case to `tests/test_rulings.py` built from a dev-subset item (mark `@pytest.mark.ruling(N)`).
5. Run `make check`. In `docs/rule_checklist.md` fill How / Where / Validation sample; set Result to `待评估`.
6. Add a row to "Pending evaluation" in `docs/agent/STATUS.md`. Then run `/eval-dev` for the on/off ablation
   and fill in the result.
