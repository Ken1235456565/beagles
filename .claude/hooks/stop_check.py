#!/usr/bin/env python3
"""Stop hook: run the fast checks once; on failure exit 2 so Claude keeps fixing.

Skips when stop_hook_active is true (already continuing because of this hook) to avoid loops.
Only instant feedback; final acceptance is /submit-check, the offline run and the external validation entry.
"""
import json
import os
import subprocess
import sys

payload = json.load(sys.stdin)
if payload.get("stop_hook_active"):
    sys.exit(0)
root = os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or "."
try:
    r = subprocess.run(["make", "-s", "check-fast"], cwd=root, capture_output=True, text=True, timeout=100)
except subprocess.TimeoutExpired:
    print("make check-fast timed out (>100s); it must stay fast. Investigate before finishing.", file=sys.stderr)
    sys.exit(2)
if r.returncode != 0:
    tail = "\n".join((r.stdout + r.stderr).strip().splitlines()[-25:])
    print(f"make check failed. Fix before finishing (do not edit expected results to pass):\n{tail}", file=sys.stderr)
    sys.exit(2)
sys.exit(0)
