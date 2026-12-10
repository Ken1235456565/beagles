"""Check the additive retrieval release without changing historical packaging."""
import hashlib
import json
from pathlib import Path

root=Path(__file__).resolve().parents[2]
manifest=json.loads((root/'config/retrieval/release_manifest.json').read_text())
for name,digest in manifest['files'].items():
    path=(root/name).resolve()
    if not path.is_relative_to(root) or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
        raise ValueError('Retrieval release file mismatch: '+name)
for name,digest in manifest['measured_runtime_source_hashes'].items():
    if hashlib.sha256((root/name).read_bytes()).hexdigest()!=digest:
        raise ValueError('Measured retrieval source changed: '+name)
print('PASS:',len(manifest['files']),'additive release files; measured runtime source hashes unchanged')
