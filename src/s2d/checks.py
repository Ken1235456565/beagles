"""Programmatic checks behind `make check`. Each returns a list of problems (empty = pass)."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import jsonschema
from pydantic import ValidationError

from cite import CitationError, check_span
from s2d.io import REPO, read_jsonl, sha256_file
from s2d.models import ASPECTS, PREDICTION_FIELDS, Prediction

OFFICIAL = REPO / "data/official"
BASELINE = REPO / "data/official.sha256"
SCHEMA = OFFICIAL / "schema/prediction.schema.json"
DEV_SUBSET = REPO / "data/dev_subset.jsonl"
SPLIT_MANIFEST = REPO / "splits/split_manifest.json"
TEST_INPUTS = OFFICIAL / "data/test_inputs.jsonl"
REHYDRATED = REPO / "data/rehydrated"


# ---------- official files ----------
def official_hashes() -> dict[str, str]:
    return {str(p.relative_to(REPO)): sha256_file(p) for p in sorted(OFFICIAL.rglob("*")) if p.is_file()}


def check_official_baseline() -> list[str]:
    if not BASELINE.exists():
        return [f"missing baseline {BASELINE.relative_to(REPO)} (run `make baseline` once, then tag)"]
    want = dict(reversed(l.split("  ", 1)) for l in BASELINE.read_text().splitlines() if l.strip())
    want = {k.strip(): v for k, v in want.items()}
    have = official_hashes()
    probs = [f"official file changed: {k}" for k in want if have.get(k) != want[k]]
    probs += [f"official file not in baseline: {k}" for k in have if k not in want]
    # baseline file itself must match the tagged commit when git + tag exist
    try:
        tagged = subprocess.run(["git", "show", "baseline-official:data/official.sha256"], cwd=REPO,
                                capture_output=True, text=True, timeout=10)
        if tagged.returncode == 0 and tagged.stdout != BASELINE.read_text():
            probs.append("data/official.sha256 differs from tag baseline-official")
    except (OSError, subprocess.SubprocessError):
        pass
    return probs


# ---------- splits / few-shot ----------
def dev_subset_ids() -> set[str]:
    return {r["item_id"] for r in read_jsonl(DEV_SUBSET)}


def check_splits() -> list[str]:
    m = json.loads(SPLIT_MANIFEST.read_text())
    probs = []
    if sha256_file(DEV_SUBSET) != m["dev_subset_file_sha256"]:
        probs.append("data/dev_subset.jsonl hash differs from splits/split_manifest.json")
    ids_txt = (REPO / "splits/dev_subset_ids.txt").read_text()
    if sorted(ids_txt.split()) != sorted(dev_subset_ids()):
        probs.append("splits/dev_subset_ids.txt does not match data/dev_subset.jsonl")
    test_ids = {r["item_id"] for r in read_jsonl(TEST_INPUTS)}
    if test_ids & dev_subset_ids():
        probs.append("dev subset overlaps test inputs")
    return probs


def check_fewshot() -> list[str]:
    """Few-shot examples and test fixtures may only use dev-subset items."""
    allowed, probs = dev_subset_ids(), []
    files = sorted((REPO / "prompts/examples").glob("*.jsonl")) + sorted((REPO / "tests/fixtures").glob("*.jsonl"))
    for f in files:
        for n, r in enumerate(read_jsonl(f), 1):
            if r.get("item_id") not in allowed:
                probs.append(f"{f.relative_to(REPO)}:{n} item_id {r.get('item_id')!r} not in dev subset")
    return probs


# ---------- predictions ----------
def item_texts() -> dict[str, str | None]:
    """Best available text per item: rehydrated copy wins over the null original."""
    texts: dict[str, str | None] = {}
    for f in [TEST_INPUTS, OFFICIAL / "data/unlabeled.jsonl", DEV_SUBSET, *sorted(REHYDRATED.glob("*.jsonl"))]:
        if f.exists():
            for r in read_jsonl(f):
                if r.get("text") or r["item_id"] not in texts:
                    texts[r["item_id"]] = r.get("text")
    return texts


def check_prediction_rows(rows: list[dict], texts: dict[str, str | None] | None = None,
                          expected_ids: set[str] | None = None, exact: bool = True) -> list[str]:
    """exact=False allows missing IDs (partial runs score them as `none`) but still rejects unknown IDs."""
    schema = json.loads(SCHEMA.read_text())
    probs, seen = [], []
    for n, r in enumerate(rows, 1):
        extra = set(r) - set(PREDICTION_FIELDS)
        if extra:
            probs.append(f"line {n}: non-official fields {sorted(extra)}")
        try:
            jsonschema.validate(r, schema)
        except jsonschema.ValidationError as e:
            probs.append(f"line {n}: schema: {e.message}")
        try:
            Prediction.model_validate(r)
        except ValidationError as e:
            probs.append(f"line {n}: pydantic: {e.errors()[0]['msg']}")
        iid = r.get("item_id")
        seen.append(iid)
        if texts is not None:
            t = texts.get(iid)
            for a in ASPECTS:
                v = r.get(a)
                if v and t:
                    try:
                        check_span(t, v.get("span", ""))
                    except CitationError as e:
                        probs.append(f"line {n} {iid} {a}: citation: {e}")
    dup = {i for i in seen if seen.count(i) > 1}
    if dup:
        probs.append(f"duplicate item_ids: {sorted(dup)[:5]}")
    if expected_ids is not None:
        missing, extra_ids = expected_ids - set(seen), set(seen) - expected_ids
        if missing and exact:
            probs.append(f"{len(missing)} expected item_ids missing, e.g. {sorted(missing)[:3]}")
        if extra_ids:
            probs.append(f"{len(extra_ids)} unexpected item_ids, e.g. {sorted(extra_ids)[:3]}")
    return probs


def expected_ids_for(path: Path) -> tuple[set[str] | None, bool]:
    """test/* must cover the test inputs exactly (it is a submission candidate); dev_subset/* may be partial but
    only contain dev-subset IDs; other folders (smoke, shards) get no ID-set check."""
    parts = path.relative_to(REPO / "outputs/predictions").parts
    if parts[0] == "test":
        return {r["item_id"] for r in read_jsonl(TEST_INPUTS)}, True
    if parts[0] == "dev_subset":
        return dev_subset_ids(), False
    return None, True


INTERNAL_SUFFIX = ".internal.jsonl"   # run.py sidecar next to each prediction file; internal fields, never scored


def prediction_files(root: Path) -> list[Path]:
    """Scored prediction JSONL under root; run.py's `<out>.internal.jsonl` sidecars are internal records, skipped."""
    if not root.exists():
        return []
    return sorted(p for p in root.rglob("*.jsonl") if not p.name.endswith(INTERNAL_SUFFIX))


def check_prediction_files() -> list[str]:
    root, probs = REPO / "outputs/predictions", []
    files = prediction_files(root)
    texts = item_texts() if files else {}
    for f in files:
        exp, exact = expected_ids_for(f)
        for p in check_prediction_rows(read_jsonl(f), texts, exp, exact):
            probs.append(f"{f.relative_to(REPO)}: {p}")
    return probs


# ---------- run manifests ----------
RUN_KEYS = {"code_config", "model_runtime", "data_scoring", "time_cost"}


def check_runs() -> list[str]:
    probs = []
    for m in sorted((REPO / "runs").glob("*/manifest.json")):
        d = json.loads(m.read_text())
        missing = RUN_KEYS - set(d)
        if missing:
            probs.append(f"{m.relative_to(REPO)}: missing sections {sorted(missing)}")
            continue
        pf = d["data_scoring"].get("predictions_file")
        want = d["data_scoring"].get("predictions_sha256")
        if pf and (REPO / pf).exists() and sha256_file(REPO / pf) != want:
            probs.append(f"{m.relative_to(REPO)}: predictions hash mismatch for {pf}")
        if not (m.parent / "score_raw.json").exists() and d.get("scored", True):
            probs.append(f"{m.relative_to(REPO)}: score_raw.json missing")
    return probs


# ---------- dev-machine paths ----------
_DEV_PATH = re.compile(r"/(?:Users|home)/(?!<)[A-Za-z0-9._-]+")
SCAN_DIRS = ("src", "scripts", "config", "prompts", "app", "tests", ".claude", ".githooks")
SCAN_FILES = ("Makefile", "pyproject.toml")
SCAN_SKIP = {".claude/settings.local.json"}


def check_dev_paths() -> list[str]:
    probs = []
    targets = [REPO / f for f in SCAN_FILES] + [p for d in SCAN_DIRS for p in (REPO / d).rglob("*")]
    for p in targets:
        rel = str(p.relative_to(REPO))
        if not p.is_file() or rel in SCAN_SKIP or "__pycache__" in rel or "recordings/_new" in rel:
            continue
        try:
            for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
                if _DEV_PATH.search(line):
                    probs.append(f"{rel}:{n}: hard-coded dev-machine path")
        except UnicodeDecodeError:
            continue
    return probs


# ---------- dev-machine paths in docs ----------
# Docs must run on any machine/account: no /Users/<user> or /home/<user> paths
# (the literal "<name>" placeholder is allowed by _DEV_PATH).
DOC_SCAN_DIRS = ("docs",)
# Temporary exceptions {relative path: substring of the one allowed line}.
# Empty: the MR16-18 evidence lines were fixed on main. Add an entry only with a
# request ID and remove it once the owner fixes the line.
DOC_PATH_PENDING: dict[str, str] = {}


def check_doc_dev_paths(root: Path = REPO) -> list[str]:
    probs = []
    targets = sorted(root.glob("*.md")) + [p for d in DOC_SCAN_DIRS for p in sorted((root / d).rglob("*.md"))]
    for p in targets:
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        pending = DOC_PATH_PENDING.get(rel)
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if _DEV_PATH.search(line) and not (pending and pending in line):
                probs.append(f"{rel}:{n}: hard-coded dev-machine path in docs")
    return probs
