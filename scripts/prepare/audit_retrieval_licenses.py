"""Verify article-level CC BY notices, retaining hashes without private inputs."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from retrieval_assets import fetch


def main():
    root=Path('outputs/scratch/retrieval-preparation')
    sources=[json.loads(l) for l in (root/'corpus.draft.jsonl').read_text().splitlines()]
    def one(s):
        path=root/(s['source_id']+'.xml')
        url='https://www.ebi.ac.uk/europepmc/webservices/rest/'+s['source_id']+'/fullTextXML'
        try:
            raw=path.read_bytes() if path.exists() else fetch(url)
            path.write_bytes(raw)
            r=ET.fromstring(raw)
            permissions=r.find('.//article-meta/permissions')
            notice=ET.tostring(permissions,encoding='unicode') if permissions is not None else ''
            links=re.findall(r'https?://creativecommons.org/licenses/by/[0-9.]+/?',notice)
            if not links and 'Creative Commons Attribution License (CC BY)' not in notice:
                raise ValueError('No unqualified CC BY article licence notice')
            return dict(source_id=s['source_id'],status='PASS',license_url=links[0] if links else 'https://creativecommons.org/licenses/by/',
                        license_version='URL-specified' if links else 'Not specified in original CC BY notice; no version inferred',
                        raw_xml_sha256=hashlib.sha256(raw).hexdigest(),permissions_xml=notice,url=url)
        except Exception as exc:return dict(source_id=s['source_id'],status='BLOCKED',error=str(exc),url=url)
    with ThreadPoolExecutor(max_workers=2) as pool:receipts=list(pool.map(one,sources))
    (root/'license_receipts.json').write_text(json.dumps(receipts,indent=2))
    for r in receipts:print(r['source_id'],r['status'],r.get('license_url',r.get('error')))
    if any(r['status']!='PASS' for r in receipts):raise SystemExit(1)


if __name__=='__main__':main()
