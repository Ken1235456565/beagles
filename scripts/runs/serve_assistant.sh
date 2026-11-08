#!/usr/bin/env bash
# Dedicated optional evidence selector. Never changes network settings.
set -euo pipefail
repo_dir="$(cd "$(dirname "$0")/../.." && pwd)"
exec python3 - "$repo_dir" "${1:-}" <<'PY'
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

root = Path(sys.argv[1])
config = json.loads((root / 'config/default.json').read_text())['model']
weights = Path(sys.argv[2]).expanduser() if sys.argv[2] else root / 'models' / config['file']
if not weights.is_file():
    raise SystemExit('Local model file is missing. Supply an existing GGUF path; this launcher never downloads weights.')
hash_state = hashlib.sha256()
with weights.open('rb') as source:
    for chunk in iter(lambda: source.read(1024 * 1024), b''):
        hash_state.update(chunk)
actual = hash_state.hexdigest()
if actual != config['sha256']:
    raise SystemExit('Model hash does not match config/default.json; dedicated assistant not started.')
server = shutil.which(os.environ.get('LLAMA_SERVER_BIN', 'llama-server'))
if not server:
    raise SystemExit('llama-server executable not found. Set LLAMA_SERVER_BIN to an installed local executable.')
print(json.dumps({'endpoint': 'http://127.0.0.1:8092', 'model_id': config['id'], 'model_file': weights.name,
                  'sha256': actual, 'weights_verified': True, 'offline_verified': False,
                  'boundary': 'Hash verified before loading; this is not a system-level offline acceptance record.'}), flush=True)
os.execv(server, [server, '-m', str(weights), '--host', '127.0.0.1', '--port', '8092',
                 '--parallel', '1', '-c', '8192', '--jinja', '--reasoning', 'off'])
PY
