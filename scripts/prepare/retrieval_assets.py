"""Network preparation only: CC BY abstracts and pinned BGE ONNX files.

Run explicitly, before evaluation. Runtime modules never download.
"""
from __future__ import annotations
import argparse
import datetime as dt
import hashlib
import html
import json
from pathlib import Path
import re
import time
import urllib.parse
import urllib.request


def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Beagle-public-research-reproduction/1.0'})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=45) as f:
                return f.read()
        except (OSError, TimeoutError) as exc:
            print('Download attempt failed:', attempt+1, url, str(exc), flush=True)
            if attempt==2:raise
            time.sleep(attempt+1)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--model-dir',type=Path)
    a=p.parse_args(); a.out.mkdir(parents=True,exist_ok=True)
    query='OPEN_ACCESS:Y AND (TITLE:osimertinib OR TITLE:amivantamab OR TITLE:lazertinib) AND FIRST_PDATE:[2020-01-01 TO 2025-12-31]'
    url='https://www.ebi.ac.uk/europepmc/webservices/rest/search?'+urllib.parse.urlencode(dict(query=query,format='json',resultType='core',pageSize=150))
    raw=fetch(url); (a.out/'europepmc_search.json').write_bytes(raw)
    data=json.loads(raw); selected=[]
    for r in data['resultList']['result']:
        if r.get('license','').lower()!='cc by' or not r.get('pmcid') or not r.get('abstractText'):
            continue
        title=html.unescape(re.sub('<[^>]+>','',r['title']))
        body=html.unescape(re.sub('<[^>]+>',' ',r['abstractText']))
        body=re.sub(r'\s+',' ',body).strip()
        if len(body)<900 or re.search(r'correction|erratum|review|meta-analysis|case report|protocol',title,re.I):
            continue
        selected.append(dict(source_id=r['pmcid'],title=title,body=body,
            url='https://pmc.ncbi.nlm.nih.gov/articles/'+r['pmcid']+'/',
            doi=r.get('doi'),authors=r.get('authorString'),published=r.get('firstPublicationDate'),
            license='CC BY (Europe PMC core metadata; version verified from article XML before publication)',
            license_url='https://creativecommons.org/licenses/by/4.0/',
            retrieval_url=url,fetched_at=dt.datetime.now(dt.timezone.utc).isoformat(),
            body_sha256=hashlib.sha256(body.encode()).hexdigest(),
            raw_record_sha256=hashlib.sha256(json.dumps(r,sort_keys=True).encode()).hexdigest(),
            source_family=r['pmcid'],near_duplicate_group=r['pmcid'],synthetic=False))
        if len(selected)==30: break
    if len(selected)<30:raise RuntimeError(f'Only {len(selected)} eligible abstracts; retain query response for audit')
    (a.out/'corpus.draft.jsonl').write_text(''.join(json.dumps(s,ensure_ascii=False)+'\n' for s in selected))
    print('Prepared',len(selected),'CC BY abstracts; DRAFT until licence/family/qrel audit.')
    if a.model_dir:
        from huggingface_hub import HfApi, hf_hub_download
        a.model_dir.mkdir(parents=True,exist_ok=True)
        info=HfApi().model_info('BAAI/bge-small-en-v1.5')
        records=[]
        for name in ['onnx/model.onnx','tokenizer.json','tokenizer_config.json','config.json','README.md']:
            f=Path(hf_hub_download('BAAI/bge-small-en-v1.5',name,revision=info.sha,local_dir=a.model_dir))
            records.append(dict(path=name,sha256=hashlib.sha256(f.read_bytes()).hexdigest(),bytes=f.stat().st_size))
        (a.model_dir/'manifest.json').write_text(json.dumps(dict(repo='BAAI/bge-small-en-v1.5',revision=info.sha,license=info.card_data.get('license'),files=records),indent=2))
        print('Pinned BGE',info.sha)


if __name__=='__main__':main()
