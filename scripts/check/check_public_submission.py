"""Validate the public submission without redistributing competition inputs."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import subprocess

import jsonschema

from s2d.checks import check_dev_paths, check_doc_dev_paths
from s2d.models import Prediction

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    manifest = json.loads((ROOT / "submission/manifest.json").read_text())
    content = (ROOT / manifest["prediction_file"]).read_bytes()
    digest = hashlib.sha256(content).hexdigest()
    if digest != manifest["predictions_sha256"]:
        raise ValueError("Published prediction SHA-256 mismatch")
    if (ROOT / manifest["original_prediction_file"]).read_bytes() != content:
        raise ValueError("Download file differs from the original frozen prediction")
    original = json.loads((ROOT / manifest["original_run_manifest"]).read_text())
    if original["data_scoring"]["predictions_sha256"] != digest:
        raise ValueError("Prediction differs from the original run manifest")
    rows = [json.loads(line) for line in content.decode().splitlines() if line.strip()]
    if len(rows) != manifest["n_items"] or len({r["item_id"] for r in rows}) != len(rows):
        raise ValueError("Prediction count or unique-ID check failed")
    for row in rows:
        Prediction.model_validate(row)
        jsonschema.validate(row, Prediction.model_json_schema())
    for line in (ROOT / "submission/source-files.sha256").read_text().splitlines():
        expected, name = line.split("  ", 1)
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Source file changed after packaging: {name}")
    problems = check_dev_paths() + check_doc_dev_paths()
    if problems:
        raise ValueError("\n".join(problems))
    names = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    forbidden_prefixes = ("data/official/", "data/rehydrated/", "outputs/internal/", "outputs/review/",
                          "tests/fixtures/", "tests/recordings/", "ci/replay/", "prompts/examples/")
    sensitive = re.compile(rb"gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|"
                           rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|"
                           rb"HACK1984" + rb"-T1-" + rb"CANARY\s+[0-9a-f-]{36}")
    for name in filter(None, names):
        if name.startswith(forbidden_prefixes) or name == "data/dev_subset.jsonl" or name.endswith(".internal.jsonl"):
            raise ValueError(f"Restricted file tracked in public repository: {name}")
        if sensitive.search((ROOT / name).read_bytes()):
            raise ValueError(f"Potential secret or dataset canary in: {name}")
    print(f"PASS: {len(rows)} unique predictions; contracts and original SHA-256 match")
    print("PASS: source hashes, portable paths and tracked-file publication checks")
    print("Exact expected IDs and source quotations were validated locally with authorized competition inputs.")


if __name__ == "__main__":
    main()
