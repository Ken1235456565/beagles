"""Pure data loading and left-join helpers for the offline review UI.

Rendering code must display ``issues`` rather than discarding them. This module
does not import Streamlit, so loading and error behavior stay unit-testable.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Iterable, Sequence, TypeVar

from pydantic import BaseModel, ValidationError

from s2d.ingest import to_record
from s2d.models import Item, Prediction
from s2d.records import InternalRecord


class UIDataError(RuntimeError):
    """Raised when a configured UI input file cannot be read."""


@dataclass(frozen=True, slots=True)
class DataIssue:
    """A load or join problem that the UI must show to the reviewer."""

    kind: str
    message: str
    item_id: str | None = None
    line_number: int | None = None


@dataclass(frozen=True, slots=True)
class UIRecord:
    """One input-led row and its optional prediction."""

    item: Item
    internal_record: InternalRecord
    prediction: Prediction | None
    prediction_status: str
    text_status: str
    date_label: str

    @property
    def item_id(self) -> str:
        return self.item.item_id


@dataclass(frozen=True, slots=True)
class UIData:
    """Complete result of loading local inputs for rendering."""

    records: tuple[UIRecord, ...]
    issues: tuple[DataIssue, ...]
    extra_prediction_ids: tuple[str, ...]
    duplicate_item_ids: tuple[str, ...]
    duplicate_prediction_ids: tuple[str, ...]
    snapshot_restored_count: int = 0
    snapshot_status: str = "not_requested"

    @property
    def unknown_date_count(self) -> int:
        return sum(record.date_label == "日期未知" for record in self.records)

    @property
    def missing_text_count(self) -> int:
        return sum(record.text_status == "正文未恢复" for record in self.records)

    @property
    def invalid_prediction_count(self) -> int:
        return sum(issue.kind == "invalid_prediction" for issue in self.issues)

    @property
    def generated_count(self) -> int:
        return sum(record.prediction_status == "已生成" for record in self.records)


ModelT = TypeVar("ModelT", bound=BaseModel)


def _read_jsonl(path: Path, model: type[ModelT], label: str) -> tuple[list[ModelT], list[DataIssue]]:
    if not path.is_file():
        raise UIDataError(f"{label} file not found: {path}")

    rows: list[ModelT] = []
    issues: list[DataIssue] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise UIDataError(f"cannot read {label} file: {path}: {exc}") from exc

    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        raw: object | None = None
        try:
            raw = json.loads(line)
            rows.append(model.model_validate(raw))
        except (json.JSONDecodeError, ValidationError, TypeError, ValueError) as exc:
            item_id = raw.get("item_id") if isinstance(raw, dict) else None
            issues.append(
                DataIssue(
                    kind=f"invalid_{label}",
                    message=f"invalid {label} on line {line_number}: {exc}",
                    item_id=item_id if isinstance(item_id, str) else None,
                    line_number=line_number,
                )
            )
    return rows, issues


def _duplicate_ids(values: Iterable[str]) -> tuple[str, ...]:
    counts = Counter(values)
    return tuple(sorted(value for value, count in counts.items() if count > 1))


def assemble_ui_data(
    items: Sequence[Item],
    predictions: Sequence[Prediction],
    *,
    issues: Sequence[DataIssue] = (),
) -> UIData:
    """Left-join predictions onto items without silently resolving duplicates."""

    duplicate_item_ids = _duplicate_ids(item.item_id for item in items)
    duplicate_prediction_ids = _duplicate_ids(pred.item_id for pred in predictions)
    all_issues = list(issues)

    for item_id in duplicate_item_ids:
        all_issues.append(
            DataIssue(
                kind="duplicate_item_id",
                item_id=item_id,
                message=f"duplicate input item_id: {item_id}",
            )
        )
    for item_id in duplicate_prediction_ids:
        all_issues.append(
            DataIssue(
                kind="duplicate_prediction_id",
                item_id=item_id,
                message=f"duplicate prediction item_id: {item_id}; prediction not selected",
            )
        )

    ambiguous = set(duplicate_prediction_ids)
    prediction_by_id = {
        prediction.item_id: prediction
        for prediction in predictions
        if prediction.item_id not in ambiguous
    }
    item_ids = {item.item_id for item in items}
    extra_prediction_ids = tuple(
        sorted({prediction.item_id for prediction in predictions} - item_ids)
    )

    records: list[UIRecord] = []
    for item in items:
        if item.item_id in ambiguous:
            prediction = None
            prediction_status = "重复预测"
        else:
            prediction = prediction_by_id.get(item.item_id)
            prediction_status = "已生成" if prediction is not None else "未生成"

        records.append(
            UIRecord(
                item=item,
                internal_record=to_record(item.model_dump(), "other"),
                prediction=prediction,
                prediction_status=prediction_status,
                text_status="正文未恢复" if item.text is None else "正文可用",
                date_label=item.published or "日期未知",
            )
        )

    return UIData(
        records=tuple(records),
        issues=tuple(all_issues),
        extra_prediction_ids=extra_prediction_ids,
        duplicate_item_ids=duplicate_item_ids,
        duplicate_prediction_ids=duplicate_prediction_ids,
    )


def analysis_inputs(data: UIData) -> tuple[list[InternalRecord], list[Prediction]]:
    """Return unambiguous joined rows for MR 16/17 pure functions.

    Duplicate input IDs are excluded rather than arbitrarily selecting one.
    Duplicate, missing, invalid and extra predictions have no joined record and
    remain visible through ``UIData`` warnings.
    """

    ambiguous_items = set(data.duplicate_item_ids)
    records: list[InternalRecord] = []
    predictions: list[Prediction] = []
    for row in data.records:
        if row.item_id in ambiguous_items or row.prediction is None:
            continue
        records.append(row.internal_record)
        predictions.append(row.prediction)
    return records, predictions


def _restore_snapshot(
    items: list[Item], snapshot_path: Path, input_issues: Sequence[DataIssue]
) -> tuple[list[Item], int, DataIssue | None]:
    """Accept a source snapshot atomically, restoring only hash-verified bodies.

    Snapshot metadata cannot change the source set, source identity, or an
    already available body. Rejection always returns the original input list.
    """

    def reject(reason: str, item_id: str | None = None):
        return items, 0, DataIssue(
            kind="snapshot_rejected",
            message=f"Source snapshot rejected; original inputs retained: {reason}",
            item_id=item_id,
        )

    if input_issues:
        return reject("the original input file contains invalid records")
    try:
        snapshot, snapshot_issues = _read_jsonl(snapshot_path, Item, "snapshot")
    except (UIDataError, UnicodeError) as exc:
        return reject(str(exc))
    if snapshot_issues:
        issue = snapshot_issues[0]
        return reject(issue.message, issue.item_id)
    if _duplicate_ids(item.item_id for item in items):
        return reject("the original inputs contain duplicate item IDs")
    duplicates = _duplicate_ids(item.item_id for item in snapshot)
    if duplicates:
        return reject("the snapshot contains duplicate item IDs", duplicates[0])
    snapshot_by_id = {item.item_id: item for item in snapshot}
    input_ids = {item.item_id for item in items}
    if input_ids != set(snapshot_by_id):
        return reject("the snapshot item IDs do not match the original inputs")

    restored: list[Item] = []
    restored_count = 0
    for item in items:
        candidate = snapshot_by_id[item.item_id]
        if item.model_dump(exclude={"text"}) != candidate.model_dump(exclude={"text"}):
            return reject("source metadata differs", item.item_id)
        if item.text is not None and candidate.text != item.text:
            return reject("an existing source body was changed", item.item_id)
        if candidate.text is not None:
            actual_hash = hashlib.sha256(candidate.text.encode("utf-8")).hexdigest()
            if actual_hash != item.text_sha256:
                return reject("a source body does not match its SHA-256 hash", item.item_id)
        if item.text is None and candidate.text is not None:
            restored.append(item.model_copy(update={"text": candidate.text}))
            restored_count += 1
        else:
            restored.append(item)
    return restored, restored_count, None


def load_ui_data(
    items_path: str | Path,
    predictions_path: str | Path | None,
    *,
    snapshot_path: str | Path | None = None,
) -> UIData:
    """Load local JSONL paths and assemble an input-led view.

    ``predictions_path=None`` is the explicit empty-result state.  Invalid
    prediction lines are reported and omitted; they never replace valid rows.
    An optional source snapshot may restore missing bodies only after its IDs,
    metadata, unchanged existing bodies and body hashes all pass verification.
    Any snapshot problem rejects the entire snapshot and preserves the inputs.
    """

    items, item_issues = _read_jsonl(Path(items_path), Item, "item")
    snapshot_restored_count = 0
    snapshot_status = "not_requested"
    snapshot_issues: list[DataIssue] = []
    if snapshot_path is not None:
        items, snapshot_restored_count, snapshot_issue = _restore_snapshot(
            items, Path(snapshot_path), item_issues
        )
        snapshot_status = "accepted" if snapshot_issue is None else "rejected"
        if snapshot_issue is not None:
            snapshot_issues.append(snapshot_issue)
    if predictions_path is None:
        predictions: list[Prediction] = []
        prediction_issues: list[DataIssue] = []
    else:
        predictions, prediction_issues = _read_jsonl(
            Path(predictions_path), Prediction, "prediction"
        )
    data = assemble_ui_data(
        items,
        predictions,
        issues=(*item_issues, *prediction_issues, *snapshot_issues),
    )
    return replace(
        data,
        snapshot_restored_count=snapshot_restored_count,
        snapshot_status=snapshot_status,
    )
