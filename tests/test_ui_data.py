from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.data import UIDataError, analysis_inputs, load_ui_data


REPO_ROOT = Path(__file__).resolve().parents[1]
REPLAY_ITEMS = REPO_ROOT / "tests/fixtures/replay_items.jsonl"
REPLAY_PREDICTIONS = REPO_ROOT / "tests/fixtures/replay_expected.jsonl"
DEV_SUBSET = REPO_ROOT / "data/dev_subset.jsonl"
UI_ITEMS = REPO_ROOT / "tests/fixtures/ui/items.jsonl"
UI_PREDICTIONS = REPO_ROOT / "tests/fixtures/ui/predictions.jsonl"


def _nonempty_lines(path: Path) -> list[str]:
    return [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_replay_fixtures_join_in_input_order() -> None:
    data = load_ui_data(REPLAY_ITEMS, REPLAY_PREDICTIONS)

    assert [record.item_id for record in data.records] == ["CT-0003", "FDA-0005", "NW-0007"]
    assert [record.prediction_status for record in data.records] == ["已生成"] * 3
    assert not data.issues
    assert not data.extra_prediction_ids


def test_none_prediction_path_is_an_explicit_empty_result() -> None:
    data = load_ui_data(REPLAY_ITEMS, None)

    assert len(data.records) == 3
    assert {record.prediction_status for record in data.records} == {"未生成"}
    assert all(record.prediction is None for record in data.records)


def test_fixed_ui_fixtures_cover_loaded_missing_body_and_both() -> None:
    data = load_ui_data(UI_ITEMS, UI_PREDICTIONS)

    assert len(data.records) == 6
    assert data.generated_count == 3
    assert sum(record.prediction_status == "未生成" for record in data.records) == 3
    assert any(record.item.product == "both" for record in data.records)
    assert data.missing_text_count == 1
    records, predictions = analysis_inputs(data)
    assert [record.item_id for record in records] == [prediction.item_id for prediction in predictions]
    assert len(records) == 3


def test_duplicate_predictions_are_reported_and_not_selected(tmp_path: Path) -> None:
    first_prediction = _nonempty_lines(REPLAY_PREDICTIONS)[0]
    duplicate_predictions = tmp_path / "duplicates.jsonl"
    duplicate_predictions.write_text(
        f"{first_prediction}\n{first_prediction}\n",
        encoding="utf-8",
    )

    data = load_ui_data(REPLAY_ITEMS, duplicate_predictions)

    assert data.duplicate_prediction_ids == ("CT-0003",)
    assert data.records[0].prediction is None
    assert data.records[0].prediction_status == "重复预测"
    assert any(issue.kind == "duplicate_prediction_id" for issue in data.issues)


def test_extra_prediction_ids_are_kept_separate(tmp_path: Path) -> None:
    two_items = tmp_path / "two_items.jsonl"
    two_items.write_text(
        "\n".join(_nonempty_lines(REPLAY_ITEMS)[:2]) + "\n",
        encoding="utf-8",
    )

    data = load_ui_data(two_items, REPLAY_PREDICTIONS)

    assert [record.item_id for record in data.records] == ["CT-0003", "FDA-0005"]
    assert data.extra_prediction_ids == ("NW-0007",)


def test_invalid_prediction_is_reported_instead_of_joined(tmp_path: Path) -> None:
    raw = json.loads(_nonempty_lines(REPLAY_PREDICTIONS)[0])
    raw["unofficial_field"] = "must be rejected"
    invalid_predictions = tmp_path / "invalid.jsonl"
    invalid_predictions.write_text(json.dumps(raw) + "\n", encoding="utf-8")

    data = load_ui_data(REPLAY_ITEMS, invalid_predictions)

    assert data.invalid_prediction_count == 1
    assert data.records[0].prediction_status == "未生成"
    assert data.issues[0].item_id == "CT-0003"


def test_missing_body_uses_an_allowed_dev_subset_record(tmp_path: Path) -> None:
    missing_text_line = next(
        line
        for line in _nonempty_lines(DEV_SUBSET)
        if json.loads(line).get("text") is None
    )
    missing_text_item = tmp_path / "missing_text.jsonl"
    missing_text_item.write_text(missing_text_line + "\n", encoding="utf-8")

    data = load_ui_data(missing_text_item, None)

    assert data.missing_text_count == 1
    assert data.records[0].text_status == "正文未恢复"


def test_unknown_date_uses_documented_in_test_synthetic_row(tmp_path: Path) -> None:
    raw = json.loads(_nonempty_lines(UI_ITEMS)[0])
    raw["item_id"] = "SYNTHETIC-UNKNOWN-DATE"
    raw["source_id"] = "SYNTHETIC-UNKNOWN-DATE"
    raw["published"] = None
    item_path = tmp_path / "unknown_date.jsonl"
    item_path.write_text(json.dumps(raw) + "\n", encoding="utf-8")

    data = load_ui_data(item_path, None)

    assert data.unknown_date_count == 1
    assert data.records[0].date_label == "日期未知"
    assert data.records[0].internal_record.date_known is False


def test_duplicate_input_ids_are_preserved_and_reported(tmp_path: Path) -> None:
    first_item = _nonempty_lines(REPLAY_ITEMS)[0]
    duplicate_items = tmp_path / "duplicate_items.jsonl"
    duplicate_items.write_text(f"{first_item}\n{first_item}\n", encoding="utf-8")

    data = load_ui_data(duplicate_items, REPLAY_PREDICTIONS)

    assert len(data.records) == 2
    assert data.duplicate_item_ids == ("CT-0003",)
    assert any(issue.kind == "duplicate_item_id" for issue in data.issues)


def test_missing_configured_path_is_a_load_error(tmp_path: Path) -> None:
    with pytest.raises(UIDataError, match="item file not found"):
        load_ui_data(tmp_path / "missing.jsonl", REPLAY_PREDICTIONS)


def _snapshot_files(tmp_path: Path) -> tuple[Path, Path, list[dict]]:
    """Use complete dev-derived replay bodies; hide two only in the input copy."""

    snapshot = [json.loads(line) for line in _nonempty_lines(REPLAY_ITEMS)]
    original = [dict(row) for row in snapshot]
    original[0]["text"] = None
    original[1]["text"] = None
    item_path = tmp_path / "original.jsonl"
    snapshot_path = tmp_path / "snapshot.jsonl"
    _write_rows(item_path, original)
    _write_rows(snapshot_path, list(reversed(snapshot)))
    return item_path, snapshot_path, snapshot


def _write_rows(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def test_verified_snapshot_restores_bodies_and_preserves_input_order(tmp_path: Path) -> None:
    item_path, snapshot_path, snapshot = _snapshot_files(tmp_path)
    original_bytes = item_path.read_bytes()

    data = load_ui_data(item_path, REPLAY_PREDICTIONS, snapshot_path=snapshot_path)

    assert data.snapshot_status == "accepted"
    assert data.snapshot_restored_count == 2
    assert data.missing_text_count == 0
    assert [row.item.item_id for row in data.records] == [row["item_id"] for row in snapshot]
    assert [row.item.text for row in data.records] == [row["text"] for row in snapshot]
    assert data.generated_count == 3
    assert not data.issues
    assert item_path.read_bytes() == original_bytes


def test_snapshot_is_optional_and_does_not_restore_by_default(tmp_path: Path) -> None:
    item_path, _, _ = _snapshot_files(tmp_path)

    data = load_ui_data(item_path, None)

    assert data.snapshot_status == "not_requested"
    assert data.snapshot_restored_count == 0
    assert data.missing_text_count == 2


@pytest.mark.parametrize("failure", ["hash", "metadata", "existing_body", "duplicate", "missing_id", "extra_id", "invalid_json"])
def test_snapshot_rejection_is_atomic(tmp_path: Path, failure: str) -> None:
    item_path, snapshot_path, snapshot = _snapshot_files(tmp_path)
    # The first missing body is valid. A problem later must still reject it.
    if failure == "hash":
        snapshot[1]["text"] += " changed"
    elif failure == "metadata":
        snapshot[1]["title"] = "Different source title"
    elif failure == "existing_body":
        snapshot[2]["text"] = None
    elif failure == "duplicate":
        snapshot.append(dict(snapshot[0]))
    elif failure == "missing_id":
        snapshot.pop()
    elif failure == "extra_id":
        snapshot.append({**snapshot[0], "item_id": "SYNTHETIC-EXTRA-SNAPSHOT-ID"})
    _write_rows(snapshot_path, snapshot)
    if failure == "invalid_json":
        with snapshot_path.open("a", encoding="utf-8") as stream:
            stream.write("{invalid json}\n")

    data = load_ui_data(item_path, REPLAY_PREDICTIONS, snapshot_path=snapshot_path)

    assert data.snapshot_status == "rejected"
    assert data.snapshot_restored_count == 0
    assert data.missing_text_count == 2
    assert data.records[0].item.text is None
    assert data.records[1].item.text is None
    assert data.records[2].item.text == json.loads(_nonempty_lines(REPLAY_ITEMS)[2])["text"]
    assert data.generated_count == 3
    assert any(issue.kind == "snapshot_rejected" for issue in data.issues)


def test_missing_snapshot_is_reported_without_losing_originals(tmp_path: Path) -> None:
    item_path, _, _ = _snapshot_files(tmp_path)

    data = load_ui_data(item_path, None, snapshot_path=tmp_path / "missing_snapshot.jsonl")

    assert data.snapshot_status == "rejected"
    assert data.missing_text_count == 2
    assert any(issue.kind == "snapshot_rejected" for issue in data.issues)


def test_snapshot_rejects_ambiguous_original_inputs(tmp_path: Path) -> None:
    item_path, snapshot_path, _ = _snapshot_files(tmp_path)
    original_lines = _nonempty_lines(item_path)
    item_path.write_text("\n".join([*original_lines, original_lines[0]]) + "\n", encoding="utf-8")

    data = load_ui_data(item_path, None, snapshot_path=snapshot_path)

    assert data.snapshot_status == "rejected"
    assert data.snapshot_restored_count == 0
    assert data.duplicate_item_ids == ("CT-0003",)
    assert any(issue.kind == "snapshot_rejected" for issue in data.issues)
