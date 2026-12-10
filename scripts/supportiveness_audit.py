"""Prepare a blind-to-method human review queue; validate supplied review files.

This program never supplies human labels or verifies a reviewer's identity.
"""
import argparse
import hashlib
import json
from pathlib import Path


LABELS={'supports','does_not_support','undetermined'}
FIELDS={'judgment','reviewer_alias','reviewer_qualification','reviewed_at','reason'}


def read(path):return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


def prepare(experiment,out):
    if out.exists():raise ValueError('Do not overwrite a prepared review queue')
    corpus={s['source_id']:s for s in read(Path('data/public_retrieval/corpus.jsonl'))}
    questions={q['query_id']:q for q in read(Path('data/public_retrieval/questions.jsonl'))}
    items={}
    for path in sorted(experiment.glob('run-*/results.jsonl')):
        for row in read(path):
            if row['kind']!='answer':continue
            for c in row['answer']['citations']:
                identity=json.dumps([row['query_id'],c['source_id'],c['start'],c['end'],c['quote']],ensure_ascii=False)
                aid=hashlib.sha256(identity.encode()).hexdigest()[:20]
                source=corpus[c['source_id']]
                items[aid]={'audit_id':aid,'query_id':row['query_id'],'question':questions[row['query_id']]['question'],
                            'source_id':c['source_id'],'source_title':source['title'],'source_url':source['url'],
                            'source_body_sha256':source['body_sha256'],'start':c['start'],'end':c['end'],'quote':c['quote'],
                            'judgment':None,'reviewer_alias':None,'reviewer_qualification':None,'reviewed_at':None,'reason':None}
    # Stable hash order hides method and repeat membership from the reviewer.
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(''.join(json.dumps(items[k],ensure_ascii=False)+'\n' for k in sorted(items)))
    print(json.dumps({'queued_unique_question_citations':len(items),'reviewed':0,'queue_sha256':hashlib.sha256(out.read_bytes()).hexdigest()}))


def validate(queue,reviewed,out):
    originals={r['audit_id']:r for r in read(queue)};rows=read(reviewed)
    if len(rows)!=len(originals) or {r['audit_id'] for r in rows}!=set(originals):raise ValueError('Missing, duplicate or unknown audit IDs')
    for r in rows:
        o=originals[r['audit_id']]
        if {k:v for k,v in r.items() if k not in FIELDS}!={k:v for k,v in o.items() if k not in FIELDS}:
            raise ValueError('Frozen review context changed')
        if r['judgment'] not in LABELS:raise ValueError('Human judgment is required for every queued citation')
        if any(not isinstance(r[k],str) or not r[k].strip() for k in FIELDS-{'judgment'}):
            raise ValueError('Reviewer, qualification, date and rationale are required')
    result={'n_reviewed':len(rows),'n_supports':sum(r['judgment']=='supports' for r in rows),
            'n_does_not_support':sum(r['judgment']=='does_not_support' for r in rows),
            'n_undetermined':sum(r['judgment']=='undetermined' for r in rows),
            'denominator':len(rows),'review_file_sha256':hashlib.sha256(reviewed.read_bytes()).hexdigest(),
            'boundary':'Structure/context validation only; reviewer identity/qualifications and actual human completion require separate attestation.'}
    out.write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--experiment',type=Path);p.add_argument('--queue',type=Path,required=True)
    p.add_argument('--reviewed',type=Path);p.add_argument('--out',type=Path)
    a=p.parse_args()
    if a.reviewed:
        if not a.out:raise ValueError('--out required for review validation')
        validate(a.queue,a.reviewed,a.out)
    else:
        if not a.experiment:raise ValueError('--experiment required for queue preparation')
        prepare(a.experiment,a.queue)
