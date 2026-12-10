"""Freeze public JATS abstract snapshots and agent-authored evidence targets.

No model/retrieval results are read here. Fail rather than invent missing text.
"""
from collections import defaultdict
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET


def digest(x):return hashlib.sha256(x if isinstance(x,bytes) else x.encode()).hexdigest()


def shingles(body):
    words=re.findall(r'[a-z0-9]+',body.lower())
    return {tuple(words[i:i+5]) for i in range(len(words)-4)}


def main():
    preparation=Path('outputs/scratch/retrieval-preparation');out=Path('data/public_retrieval')
    if (out/'freeze.json').exists():raise RuntimeError('Benchmark already frozen; never silently overwrite')
    sources=[json.loads(l) for l in (preparation/'corpus.draft.jsonl').read_text().splitlines()]
    licenses=json.loads((preparation/'license_receipts.json').read_text())
    receipts={r['source_id']:r for r in licenses}
    dev={1,2,3,4,5,9,10,12,14,22,25,29}
    families={1:'trial-derived-models',29:'trial-derived-models',2:'amivantamab-clinical',4:'amivantamab-clinical',
              3:'uncommon-EGFR-cases',12:'uncommon-EGFR-cases',9:'cardiac-safety',22:'cardiac-safety',25:'cardiac-safety',
              20:'resistance-overviews',28:'resistance-overviews',30:'resistance-overviews',17:'PDL1-mechanisms',27:'PDL1-mechanisms'}
    for i,s in enumerate(sources,1):
        receipt=receipts[s['source_id']]
        if receipt['status']!='PASS':raise ValueError('Unverified article licence')
        root=ET.fromstring((preparation/(s['source_id']+'.xml')).read_bytes())
        abstracts=root.findall('.//article-meta/abstract')
        abstracts=[a for a in abstracts if a.get('abstract-type','') not in {'graphical','toc','teaser'}]
        if not abstracts:raise ValueError('Missing article abstract: '+s['source_id'])
        # Preserve publication text, Unicode and punctuation. Only XML markup and
        # whitespace are normalized; no body text is authored or corrected.
        body=' '.join(' '.join(a.itertext()) for a in abstracts)
        body=re.sub(r'\s+',' ',body).strip()
        s.update(body=body,body_sha256=digest(body),license='CC BY',license_url=receipt['license_url'],
                 source_family=families.get(i,s['source_id']),near_duplicate_group=s['source_id'])
    pairs=[];groups={s['source_id']:s['source_id'] for s in sources}
    for i,s in enumerate(sources):
        a=shingles(s['body'])
        for t in sources[i+1:]:
            b=shingles(t['body']);j=len(a&b)/len(a|b)
            pairs.append(dict(a=s['source_id'],b=t['source_id'],jaccard_5gram=j))
            if j>=0.60:
                old=groups[t['source_id']];new=groups[s['source_id']]
                for k,v in list(groups.items()):
                    if v==old:groups[k]=new
    rows=[]
    specs=json.loads((out/'question_specs.json').read_text())
    for spec in specs:
        i=spec['source_index'];s=sources[i-1];s['near_duplicate_group']=groups[s['source_id']]
        for j,(question,anchor) in enumerate(spec['questions'],1):
            if i==14 and j==1:question='What was the median interval between osimertinib courses in the single-institution rechallenge analysis?'
            body=s['body'];p=body.find(anchor)
            if p<0:
                print('Missing exact anchor',i,s['source_id'],repr(anchor));raise ValueError('Cannot invent target span')
            start=body.rfind('. ',0,p)+2
            if start==1:start=0
            end=body.find('. ',p+len(anchor));end=len(body) if end<0 else end+1
            quote=body[start:end]
            if len(quote)>650:
                start=max(start,p-100);end=min(end,p+len(anchor)+120)
                while start<p and body[start-1:start]!=' ':start+=1
                while end<len(body) and body[end:end+1]!=' ':end+=1
                quote=body[start:end]
            rows.append(dict(query_id=f'Q{i:02d}-{j}',question=question,split='dev' if i in dev else 'test',
                source_id=s['source_id'],source_family=s['source_family'],near_duplicate_group=s['near_duplicate_group'],
                evidence_start=start,evidence_end=end,evidence_quote=quote,body_sha256=s['body_sha256'],
                annotation_method='Agent-authored questions and target spans from authentic abstracts; no independent expert supportiveness labels',synthetic=False))
    for key in ['source_family','near_duplicate_group']:
        seen=defaultdict(set)
        for r in rows:seen[r[key]].add(r['split'])
        if any(len(s)>1 for s in seen.values()):raise ValueError('Source family/near duplicate split leakage')
    (out/'corpus.jsonl').write_text(''.join(json.dumps(s,ensure_ascii=False)+'\n' for s in sources))
    (out/'questions.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows))
    (out/'license_receipts.json').write_text(json.dumps(licenses,indent=2,ensure_ascii=False))
    (out/'duplicate_audit.json').write_text(json.dumps(dict(threshold=.60,definition='Jaccard over normalized five-token shingles',pairs=pairs,manual_families=families),indent=2))
    config=dict(methods=['bm25','dense','hybrid'],chunk_chars=900,overlap_chars=150,bm25=dict(k1=1.5,b=.75),rrf_k=60,
        top_k=5,embedding_model='BAAI/bge-small-en-v1.5',query_prefix='Represent this sentence for searching relevant passages: ',
        embedding_pooling='CLS, L2 normalization',embedding_provider='CPUExecutionProvider',embedding_threads=2,
        selection_model='SmolLM3-Q8_0.gguf',temperature=0,seed=7,max_tokens=256,model_timeout_seconds=20,
        repeats=3,answer_methods=['bm25','hybrid'],budgets=dict(hybrid_test_recall_at_5=.80,hybrid_test_mrr=.55,
        exact_citation_match_rate=1.0,delivered_schema_valid_rate=1.0,hybrid_answer_target_hit_rate=.70,
        max_model_failure_rate=.05,max_e2e_p95_seconds=30),
        freeze_rule='No test examples or outcomes used for prompt/threshold selection. No changes after dev or test outcomes; failed budgets retained.',
        human_supportiveness_audit='Required separately; not replaced by exact quote or target-span checks')
    Path('config/retrieval/benchmark.json').write_text(json.dumps(config,indent=2))
    files=['corpus.jsonl','questions.jsonl','license_receipts.json','question_specs.json','duplicate_audit.json']
    frozen=dict(frozen_at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),n_sources=len(sources),n_questions=len(rows),
        split_counts={s:sum(r['split']==s for r in rows) for s in ['dev','test']},
        files={f:digest((out/f).read_bytes()) for f in files},
        config_sha256=digest(Path('config/retrieval/benchmark.json').read_bytes()),
        publication_scope='CC BY article abstracts only; full XML cached locally, only licence notices/hashes published',
        text_transform='JATS abstract itertext; collapse whitespace; preserve Unicode/case/punctuation; no corrections or synthetic body text',
        selection_limitations='Convenience sample of 30 abstracts, including preclinical/clinical/economic/review evidence. Bibliographic identity/near duplicates grouped; no exhaustive underlying-cohort linkage audit. Questions/targets agent-authored, not clinician judgments.')
    (out/'freeze.json').write_text(json.dumps(frozen,indent=2))
    print(json.dumps(frozen,indent=2))


if __name__=='__main__':main()
