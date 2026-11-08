"""Verify source preservation, complete role catalogs and executable MR dependencies."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
AGENT = ROOT / 'docs/agent'


def check() -> list[str]:
    errors: list[str] = []
    def require(condition: bool, message: str) -> None:
        if not condition:
            errors.append(message)

    manifest = json.loads((AGENT / 'sources/manifest.json').read_text())
    saved = json.loads((AGENT / 'sources/google-doc-tabs.json').read_text())
    structure = json.loads((AGENT / 'sources/google-doc-structure.json').read_text())
    require(manifest['revision_id'] == saved['revision'] == structure['revisionId'], 'source revision mismatch')
    require({t['title'] for t in manifest['tabs']} == {'要求', '计划', 'mr划分'}, 'source tabs incomplete')
    for tab in manifest['tabs']:
        text = (AGENT / 'sources' / tab['file']).read_text()
        source = next(t for t in saved['tabs'] if t['id'] == tab['tab_id'])
        require(text == source['text'], f"source text changed: {tab['file']}")
        require(len(text) == tab['characters'], f"source character count changed: {tab['file']}")
        require(hashlib.sha256(text.encode()).hexdigest() == tab['sha256'], f"source hash mismatch: {tab['file']}")

    coverage = json.loads((AGENT / 'source-coverage.json').read_text())['units']
    mapped = {(u['source'], u['line']): u for u in coverage}
    require(len(mapped) == len(coverage), 'duplicate source coverage IDs')
    for tab in manifest['tabs']:
        for number, line in enumerate((AGENT / 'sources' / tab['file']).read_text().splitlines(), 1):
            if not line.strip():
                continue
            unit = mapped.get((tab['file'], number))
            require(unit is not None, f"unmapped source line: {tab['file']}:{number}")
            if unit:
                require(unit['text'] == line, f"coverage text differs: {unit['id']}")
                require(hashlib.sha256(line.encode()).hexdigest() == unit['sha256'], f"coverage hash differs: {unit['id']}")
                require(bool(unit['mrs']) and all(1 <= n <= 24 for n in unit['mrs']), f"invalid MR mapping: {unit['id']}")

    # Require source MR identities to remain present, even when repository paths are adapted.
    original_mrs = {int(n): title for n, title in re.findall(
        r'^MR (\d{2}) — (.+)$', (AGENT / 'sources/mr-breakdown.md').read_text(), re.M)}
    require(set(original_mrs) == set(range(1, 25)), 'original MR catalog incomplete')
    catalog = json.loads((AGENT / 'mr-index.json').read_text())
    mrs = catalog['mrs']
    require(catalog['batch_count'] == 9 and catalog['mr_count'] == 24, 'wrong Batch/MR count')
    require([m['id'] for m in mrs] == list(range(1, 25)), 'MR IDs must be unique and continuous')
    for mr in mrs:
        n = mr['id']
        require(original_mrs.get(n) == mr['title'], f'MR {n:02} differs from source title')
        require(mr['branch'] == f'codex/Signal-to-Dose-MR{n:02}', f'MR {n:02} branch mismatch')
        require(all(1 <= d < n for d in mr['depends_on']), f'MR {n:02} has a forward/cyclic dependency')
        require(mr['owner'] in 'ABC', f'MR {n:02} owner invalid')
    require([m['id'] for m in mrs if m['owner'] == 'C'] == [2, 7, 8, 13, 24], 'C sequential ownership changed')
    require({m['id'] for m in mrs if m['optional']} == {19, 20}, 'optional MR scope changed')

    def mr_blocks(text: str) -> dict[int, str]:
        result = {}
        for match in re.finditer(r'^### MR (\d{2}) — (.+)$', text, re.M):
            tail = text[match.end():]
            end = re.search(r'^(?:### MR \d{2} — |## Batch \d+:|## Launch blockers)', tail, re.M)
            require(int(match.group(1)) not in result, 'duplicate MR section')
            result[int(match.group(1))] = (match.group(0) + tail[:end.start() if end else len(tail)]).strip()
        return result

    plan = (AGENT / 'MR_PLAN.md').read_text()
    canonical = mr_blocks(plan)
    require(set(canonical) == set(range(1, 25)), 'canonical plan missing MR')
    for b in range(1, 10):
        batch = [m for m in mrs if m['batch'] == b]
        section = re.search(rf'^## Batch {b}:.*?\nMR count: (\d+)', plan, re.M)
        require(section is not None and int(section.group(1)) == len(batch), f'Batch {b} count mismatch')
    for mr in mrs:
        block = canonical.get(mr['id'], '')
        for label in ('branch:', 'Files:', 'What to change:', 'Keep as-is:', 'Done when:', 'Execution controls:'):
            require(label in block, f"MR {mr['id']:02} missing {label}")
        require(f"branch: {mr['branch']}" in block, f"MR {mr['id']:02} branch differs from index")
        expected = ', '.join(f'MR {n:02}' for n in mr['depends_on']) or 'None'
        require(f'Depends on (merge): {expected}。' in block, f"MR {mr['id']:02} dependency differs from index")
    for name in ('A-pipeline.md', 'B-ui.md', 'C-rulings.md'):
        role = mr_blocks((AGENT / 'tasks' / name).read_text())
        require(role == canonical, f'{name} omits or diverges from canonical MR content')
    for heading in ('Recommended dependencies', 'Production launch', 'Locked scope', 'Launch blockers', 'Explicitly deferred'):
        require(heading in (AGENT / 'SPEC.md').read_text(), f'spec missing {heading}')
    return errors


if __name__ == '__main__':
    failures = check()
    for failure in failures:
        print(f'ERROR: {failure}')
    if failures:
        raise SystemExit(1)
    print('Agent docs: 3 source tabs preserved; 24 MRs covered in A/B/C; dependencies consistent.')
