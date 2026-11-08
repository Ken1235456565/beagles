#!/usr/bin/env bash
# Per-machine setup (run once on each of the three machines, by a human).
#   scripts/setup_machine.sh <validation_dir> [--sandbox]
# - installs the git pre-commit hook (core.hooksPath)
# - makes data/official read-only (prevents accidental writes; the same user can undo it)
# - writes .claude/settings.local.json (gitignored) with absolute paths for this machine:
#     * deny Claude's file tools any access to the external validation dir (holdout boundary)
#     * with --sandbox: enable the Bash sandbox and deny Bash writes to protected dirs
set -euo pipefail
cd "$(dirname "$0")/.."
root=$(pwd -P)
val=$(cd "${1:?usage: setup_machine.sh <validation_dir> [--sandbox]}" && pwd -P)
sandbox=${2:-}
[ -e .claude/settings.local.json ] && { echo ".claude/settings.local.json exists; merge by hand"; exit 1; }
git config core.hooksPath .githooks
chmod -R a-w data/official data/official.sha256 2>/dev/null || true
python3 - "$root" "$val" "$sandbox" <<'PY'
import json, sys
root, val, sb = sys.argv[1:4]
s = {"permissions": {"deny": [f"Read(/{val}/**)", f"Edit(/{val}/**)"]}}
if sb == "--sandbox":
    s["sandbox"] = {"enabled": True, "filesystem": {"denyWrite": [
        f"{root}/data/official", f"{root}/data/official.sha256", f"{root}/splits", val],
        "denyRead": [val]}}
open(".claude/settings.local.json", "w").write(json.dumps(s, indent=2) + "\n")
print(json.dumps(s, indent=2))
PY
echo "done. Restart Claude Code sessions to pick up settings.local.json."
