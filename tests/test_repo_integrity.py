"""Official files, splits, few-shot provenance, predictions, run manifests, dev-machine paths."""
from s2d import checks


def test_official_files_match_baseline():
    assert checks.check_official_baseline() == []


def test_splits_consistent():
    assert checks.check_splits() == []


def test_fewshot_only_from_dev_subset():
    assert checks.check_fewshot() == []


def test_prediction_files_valid():
    assert checks.check_prediction_files() == []


def test_prediction_files_skip_internal_sidecars(tmp_path):
    (tmp_path / "dev_subset").mkdir()
    for name in ("a.jsonl", "a.jsonl.internal.jsonl", "b.internal.jsonl"):
        (tmp_path / "dev_subset" / name).write_text("{}\n")
    assert [p.name for p in checks.prediction_files(tmp_path)] == ["a.jsonl"]
    assert checks.prediction_files(tmp_path / "missing") == []


def test_run_manifests_consistent():
    assert checks.check_runs() == []


def test_no_dev_machine_paths():
    assert checks.check_dev_paths() == []


def test_no_dev_machine_paths_in_docs():
    assert checks.check_doc_dev_paths() == []


def test_doc_dev_path_check_flags_user_paths(tmp_path, monkeypatch):
    user_path = "/" + "Users/" + "someone/.local/bin/uv"
    (tmp_path / "docs" / "agent" / "evidence").mkdir(parents=True)
    (tmp_path / "README.md").write_text("run " + "/" + "home/" + "someone/x\n", encoding="utf-8")
    (tmp_path / "docs" / "ok.md").write_text("paths like " + "/" + "Users/<name> are placeholders\n", encoding="utf-8")
    (tmp_path / "docs" / "bad.md").write_text("line one\nuse " + user_path + "\n", encoding="utf-8")
    # Pending entry only excuses its own known command, not other paths in the same file.
    (tmp_path / "docs" / "agent" / "evidence" / "MR16.md").write_text(
        "make check UV=" + user_path + "\nsee " + user_path + "\n", encoding="utf-8"
    )
    monkeypatch.setattr(checks, "DOC_PATH_PENDING", {"docs/agent/evidence/MR16.md": "make check UV="})
    assert checks.check_doc_dev_paths(tmp_path) == [
        "README.md:1: hard-coded dev-machine path in docs",
        "docs/agent/evidence/MR16.md:2: hard-coded dev-machine path in docs",
        "docs/bad.md:2: hard-coded dev-machine path in docs",
    ]


def test_dev_path_detector_works():
    assert checks._DEV_PATH.search("/" + "Users/" + "someone/x")
    assert not checks._DEV_PATH.search("/" + "Users/<name>")
