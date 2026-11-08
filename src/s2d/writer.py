"""Scored-JSONL writer: official fields only, validated, ID-complete.

Internal records (sentence IDs, offsets, source metadata, dedupe marks, error states) may carry any extra keys;
only PREDICTION_FIELDS reach the scored file. The fallback record is exactly what score.py assumes for a missing
prediction (signal 'none', actionable 'no', every aspect null) and is used only when the caller opts in
(MR-REVIEW-001 R2: failures block submission unless the fallback policy is confirmed).
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Iterable, Mapping

from s2d.models import ASPECTS, PREDICTION_FIELDS, Prediction


class SubmissionError(ValueError):
    pass


def fallback_record(item_id: str) -> dict:
    return {"item_id": item_id, "signal_type": "none", "actionable": "no", **{a: None for a in ASPECTS}}


def validate_official(line: Mapping) -> Prediction:
    """Validate one scored line. An explicit "comment": null is rejected, as the official schema does;
    internally comment=None means "absent" and to_line() drops it."""
    if "comment" in line and line["comment"] is None:
        raise SubmissionError("comment must be a string when present (omit it instead of null)")
    return Prediction.model_validate(dict(line))


def to_official(record: Mapping) -> dict:
    """Keep official fields only, validate, return the canonical scored line."""
    line = {k: record[k] for k in PREDICTION_FIELDS if k in record}
    if line.get("comment") is None:
        line.pop("comment", None)
    return validate_official(line).to_line()


def build_submission(records: Iterable[Mapping], expected_ids: Iterable[str] | None = None,
                     allow_fallback: bool = False) -> tuple[list[dict], list[str]]:
    """Returns (lines, fallback_ids). Lines follow expected_ids order when given.

    Duplicate IDs and IDs outside expected_ids are errors. Missing IDs are errors unless allow_fallback,
    in which case each gets fallback_record() and is listed in fallback_ids."""
    lines: dict[str, dict] = {}
    for r in records:
        line = to_official(r)
        iid = line["item_id"]
        if iid in lines:
            raise SubmissionError(f"duplicate item_id {iid!r}")
        lines[iid] = line
    if expected_ids is None:
        return list(lines.values()), []
    order = list(expected_ids)
    want = set(order)
    if len(want) != len(order):
        raise SubmissionError("expected_ids contains duplicates")
    unexpected = sorted(set(lines) - want)
    if unexpected:
        raise SubmissionError(f"{len(unexpected)} item_ids not in the input set, e.g. {unexpected[:3]}")
    missing = [i for i in order if i not in lines]
    if missing and not allow_fallback:
        raise SubmissionError(f"{len(missing)} item_ids missing, e.g. {missing[:3]}; "
                              "fix or re-run them (fallback not enabled)")
    out = [lines[i] if i in lines else fallback_record(i) for i in order]
    return out, missing


def write_submission(path: str | Path, records: Iterable[Mapping], expected_ids: Iterable[str] | None = None,
                     allow_fallback: bool = False) -> list[str]:
    """Atomically write the scored JSONL (temp file + rename: no half-written file). Returns fallback IDs."""
    lines, fallback_ids = build_submission(records, expected_ids, allow_fallback)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            for line in lines:
                f.write(json.dumps(line, ensure_ascii=False) + "\n")
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return fallback_ids
