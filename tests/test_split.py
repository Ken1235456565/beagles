"""MR 08: frozen dev/holdout split — near-duplicate groups, disjoint 39 + 21 = 60, stable IDs, guarded holdout."""
import json
import shutil
import subprocess
import sys

import pytest

from s2d import split
from s2d.io import REPO, write_jsonl

DEV = set(split.frozen_split().dev_ids)
# Synthetic holdout IDs (no real holdout content): 19 placeholders + the off-dev near-duplicate pair.
FAKE_HOLDOUT = [f"HX-{i:04d}" for i in range(19)] + ["NW-0046", "NW-0057"]


def test_in_repo_split_passes():
    assert split.check_dev_split() == []
    s = split.frozen_split()
    assert len(s.dev_ids) == split.EXPECTED_DEV and s.n_holdout == split.EXPECTED_HOLDOUT
    assert len(s.dev_ids) + s.n_holdout == split.EXPECTED_TOTAL


def test_near_duplicate_groups_on_one_side():
    assert {"NW-0008", "NW-0031"} <= DEV                       # frozen pair on the dev side
    assert not {"NW-0046", "NW-0057"} & DEV                   # frozen pair wholly off the dev side
    assert split.side_problems(DEV) == []
    broken = (DEV - {"NW-0031"}) | {"NW-0046"}
    assert len(split.side_problems(broken)) == 2              # both groups now straddle the sides


def test_repeat_runs_give_same_ids():
    a, b = split.frozen_split(), split.frozen_split()
    assert a.dev_ids == b.dev_ids == tuple(sorted(a.dev_ids))
    manifest = json.loads((REPO / split.MANIFEST).read_text())
    assert split.id_list_sha256(a.dev_ids) == manifest["dev_subset_ids_sha256"]
    assert [r["item_id"] for r in split.load_dev()] == list(a.dev_ids)


def test_full_split_disjoint_and_sixty():
    assert split.verify_full_split(FAKE_HOLDOUT) == []
    assert any("both sides" in p for p in split.verify_full_split(FAKE_HOLDOUT[:-1] + ["NW-0008"]))
    assert any("manifest says 21" in p for p in split.verify_full_split(FAKE_HOLDOUT[:-1]))
    assert any("duplicate" in p for p in split.verify_full_split(FAKE_HOLDOUT + ["HX-0000"]))
    straddle = [i for i in FAKE_HOLDOUT if i != "NW-0057"] + ["HX-9999"]
    assert any("neither side" in p for p in split.verify_full_split(straddle))


def test_dev_loader_rejects_off_dev_rows(tmp_path):
    rows = [json.loads(l) for l in (REPO / split.DEV_SUBSET).read_text().splitlines()]
    f = tmp_path / "mixed.jsonl"
    write_jsonl(f, rows + [{**rows[0], "item_id": "NW-0046"}])
    with pytest.raises(split.HoldoutAccessError):
        split.load_dev(f)
    write_jsonl(f, rows[:-1])
    with pytest.raises(split.SplitError):
        split.load_dev(f)


def _holdout_file(tmp_path):
    f = tmp_path / "holdout.jsonl"
    write_jsonl(f, [{"item_id": i} for i in FAKE_HOLDOUT])
    return f


def test_holdout_refused_without_explicit_switch(tmp_path, monkeypatch):
    f = _holdout_file(tmp_path)
    monkeypatch.delenv(split.ALLOW_ENV, raising=False)
    with pytest.raises(split.HoldoutAccessError):
        split.load_holdout(f)
    with pytest.raises(split.HoldoutAccessError):
        split.load_holdout(f, allow=True)                     # flag alone is not enough
    monkeypatch.setenv(split.ALLOW_ENV, "1")
    with pytest.raises(split.HoldoutAccessError):
        split.load_holdout(f)                                 # env alone is not enough
    assert [r["item_id"] for r in split.load_holdout(f, allow=True)] == FAKE_HOLDOUT


def test_holdout_inside_repo_refused_even_with_switch(tmp_path, monkeypatch):
    monkeypatch.setenv(split.ALLOW_ENV, "1")
    with pytest.raises(split.HoldoutAccessError):
        split.load_holdout(REPO / split.DEV_SUBSET, allow=True)
    fake_root = tmp_path / "repo"
    for rel in (split.MANIFEST, split.DEV_IDS, split.DEV_SUBSET):
        (fake_root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, fake_root / rel)
    inside = fake_root / "outputs" / "holdout.jsonl"
    write_jsonl(inside, [{"item_id": i} for i in FAKE_HOLDOUT])
    with pytest.raises(split.HoldoutAccessError):
        split.load_holdout(inside, allow=True, root=fake_root)


def test_tampered_split_files_detected(tmp_path):
    root = tmp_path / "repo"
    for rel in (split.MANIFEST, split.DEV_IDS, split.DEV_SUBSET):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, root / rel)
    assert split.check_dev_split(root) == []
    ids = (root / split.DEV_IDS).read_text().split()
    (root / split.DEV_IDS).write_text("\n".join(i for i in ids if i != "NW-0031") + "\nNW-0046\n")
    probs = split.check_dev_split(root)
    assert any("hash differs" in p for p in probs) and any("split across" in p for p in probs)
    with pytest.raises(split.SplitError):
        split.frozen_split(root)


def test_cli_receipt_is_aggregate_only(tmp_path):
    env = {"PYTHONPATH": str(REPO / "src"), "PATH": "/usr/bin:/bin"}
    f = _holdout_file(tmp_path)
    run = lambda *a, **kw: subprocess.run([sys.executable, "-m", "s2d.split", *a], capture_output=True, text=True,
                                          cwd=tmp_path, env={**env, **kw})
    r = run()
    assert r.returncode == 0 and json.loads(r.stdout)["dev"] == 39
    assert run("--holdout", str(f)).returncode == 2                         # no switch
    assert run("--holdout", str(f), "--allow-holdout").returncode == 2      # no env
    r = run("--holdout", str(f), "--allow-holdout", **{split.ALLOW_ENV: "1"})
    out = json.loads(r.stdout)
    assert r.returncode == 0 and out["holdout"] == 21 and out["full_split_problems"] == 0
    assert "HX-" not in r.stdout and "NW-" not in r.stdout                  # no IDs in the receipt


def test_spec_discloses_split_facts():
    spec = (REPO / "docs/agent/SPEC.md").read_text(encoding="utf-8")
    sec = spec[spec.index("## MR 08 回填"):]
    for needle in ("开发侧 39 / 留出侧 21","相似度阈值", "近重复组", "稀有类别", "拆分前", "S2D_ALLOW_HOLDOUT"):
        assert needle in sec, needle
