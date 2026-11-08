#!/usr/bin/env python3
"""PreToolUse guard for Edit|Write|MultiEdit|NotebookEdit.

Blocks (exit 2, reason on stderr) writes to official files, generated predictions/run outputs and split files.
Those change only through the pipeline or the external validation entry point.
Configured with onFailure "block", so a crash or timeout here also blocks the write.
"""
import json
import os
import sys
from fnmatch import fnmatch

PROTECTED = [
    ("data/official/*", "official package file: read-only, checked against data/official.sha256"),
    ("data/official.sha256", "baseline hashes: change only via reviewed baseline update + tag"),
    ("outputs/predictions/*", "predictions are produced only by the pipeline (make eval-dev / make predict)"),
    ("runs/*", "run records are produced only by scripts/runs/run.py"),
    ("splits/*", "split files are produced by the external validation entry point"),
    ("data/dev_subset.jsonl", "dev subset is produced by the external validation entry point"),
]


def main() -> int:
    payload = json.load(sys.stdin)
    ti = payload.get("tool_input") or {}
    target = ti.get("file_path") or ti.get("notebook_path")
    if not target:
        return 0
    root = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or os.getcwd())
    real = os.path.realpath(target if os.path.isabs(target) else os.path.join(payload.get("cwd") or root, target))
    if not (real == root or real.startswith(root + os.sep)):
        return 0
    rel = os.path.relpath(real, root)
    for pat, why in PROTECTED:
        if fnmatch(rel, pat):
            print(f"Blocked write to {rel}: {why}. Use the pipeline / make target, or ask a human.", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
