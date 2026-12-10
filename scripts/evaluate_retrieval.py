"""Replay frozen retrieval and local selection; keep all failures and denominators."""
from __future__ import annotations
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import platform
import statistics
import subprocess
import time

import jsonschema

from retrieval.core import Corpus,LocalBGE,Retriever,sha256
from retrieval.tools import LocalSelector,answer

ANSWER_SCHEMA={
    'type':'object','required':['status','question','method','citations','human_review_required',
                               'interpretation_verified','model_status','error','tool_calls','e2e_seconds'],
    'properties':{'status':{'enum':['abstained','partial','failed','selected_for_review','candidates_for_review']},
                  'question':{'type':'string'},'method':{'enum':['bm25','dense','hybrid']},
                  'citations':{'type':'array','maxItems':3,'items':{'type':'object','required':['passage_id','source_id','start','end','quote','source_hash','receipt_hash','url','title']}},
                  'human_review_required':{'const':True},'interpretation_verified':{'const':False},
                  'e2e_seconds':{'type':'number','minimum':0},'tool_calls':{'type':'array','maxItems':7}}}


def quantile(values,p):
    values=sorted(values)
    if not values:return None
    at=(len(values)-1)*p;lo=int(at);hi=min(lo+1,len(values)-1)
    return values[lo]+(values[hi]-values[lo])*(at-lo)


def target_hit(passage,row):
    return passage.source_id==row['source_id'] and passage.start<=row['evidence_start'] and passage.end>=row['evidence_end']


def verified_inputs(root,config):
    freeze=json.loads((root/'freeze.json').read_text())
    for name,digest in freeze['files'].items():
        if sha256((root/name).read_bytes())!=digest:raise ValueError('Frozen input changed: '+name)
    if sha256(config.read_bytes())!=freeze['config_sha256']:raise ValueError('Frozen config changed')
    return freeze


def summarize(rows):
    groups={}
    for kind in ['retrieval','answer']:
        methods=sorted({r['method'] for r in rows if r['kind']==kind})
        for method in methods:
            subset=[r for r in rows if r['kind']==kind and r['method']==method];n=len(subset)
            m={'n_questions':n,'failures':sum(r.get('error') is not None for r in subset)}
            if kind=='retrieval':
                m.update(recall_at_5={'numerator':sum(r['target_rank'] is not None for r in subset),'denominator':n},
                         mrr={'sum_reciprocal_rank':sum(1/r['target_rank'] if r['target_rank'] else 0 for r in subset),'denominator':n},
                         source_recall_at_5={'numerator':sum(r['source_found'] for r in subset),'denominator':n})
            else:
                m.update(target_hit_rate={'numerator':sum(r['target_hit'] for r in subset),'denominator':n},
                         exact_citation_match={'numerator':sum(r['exact_citations'] for r in subset),'denominator':sum(len(r['answer']['citations']) for r in subset)},
                         schema_valid={'numerator':sum(r['schema_valid'] for r in subset),'denominator':n},
                         model_output_schema_valid={'numerator':sum(r['answer'].get('model_meta',{}).get('schema_valid',False) for r in subset),
                                                    'denominator':sum(r['answer']['model_status']!='not_requested' for r in subset)},
                         refused={'numerator':sum(r['answer']['status']=='abstained' for r in subset),'denominator':n},
                         no_evidence={'numerator':sum(not r['answer']['citations'] for r in subset),'denominator':n},
                         failed_or_partial={'numerator':sum(r['answer']['status'] in {'failed','partial'} for r in subset),'denominator':n},
                         human_supportiveness_review={'numerator':0,'denominator':sum(len(r['answer']['citations']) for r in subset),'status':'NOT_PERFORMED'})
            times=[r['seconds'] for r in subset]
            m['latency_seconds']={'p50':quantile(times,.5),'p95':quantile(times,.95),'min':min(times),'max':max(times)}
            groups[kind+'/'+method]=m
    return groups


def evaluate(args):
    root=Path(args.data);config_path=Path(args.config);config=json.loads(config_path.read_text())
    freeze=verified_inputs(root,config_path)
    qs=[json.loads(l) for l in (root/'questions.jsonl').read_text().splitlines()]
    qs=[q for q in qs if q['split']==args.split]
    out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
    if list(out.glob('run-*')):raise ValueError('Refusing to overwrite previous runs')
    repo=Path(__file__).resolve().parents[1]
    code_files=sorted(list((repo/'src/retrieval').glob('*.py'))+[Path(__file__).resolve()])
    metadata={'created_at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'split':args.split,'repeats':args.repeats,
              'git_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(),
              'git_status':subprocess.check_output(['git','status','--short'],cwd=repo,text=True),
              'source_hashes':{str(p.relative_to(repo)):sha256(p.read_bytes()) for p in code_files},
              'platform':platform.platform(),'python':platform.python_version(),
              'config':config,'freeze':freeze,'answers_requested':args.answers,
              'generation_model_manifest':json.loads((repo/'config/retrieval/generation_model.json').read_text()),
              'selector_url':args.selector_url,
              'model_manifest':json.loads((Path(args.embedding_model)/'manifest.json').read_text())}
    (out/'experiment.json').write_text(json.dumps(metadata,indent=2))
    for repeat in range(1,args.repeats+1):
        run=out/f'run-{repeat}';run.mkdir()
        t=time.perf_counter();corpus=Corpus.load(root/'corpus.jsonl',chunk_chars=config['chunk_chars'],overlap_chars=config['overlap_chars'])
        encoder=LocalBGE(args.embedding_model,threads=config['embedding_threads'])
        retriever=Retriever(corpus,encoder,k1=config['bm25']['k1'],b=config['bm25']['b'],rrf_k=config['rrf_k'])
        build=time.perf_counter()-t
        selector=LocalSelector(args.selector_url,timeout=config['model_timeout_seconds']) if args.answers else None
        all_rows=[]
        with (run/'results.jsonl').open('w') as log:
            for q in qs:
                for method in config['methods']:
                    start=time.perf_counter();error=None;hits=[]
                    try:hits=retriever.search(q['question'],method,config['top_k'])
                    except Exception as exc:error=type(exc).__name__+': '+str(exc)
                    rank=next((i for i,h in enumerate(hits,1) if target_hit(h.passage,q)),None)
                    row={'kind':'retrieval','repeat':repeat,'query_id':q['query_id'],'method':method,
                         'target_rank':rank,'source_found':any(h.passage.source_id==q['source_id'] for h in hits),
                         'hits':[dict(passage_id=h.passage.passage_id,source_id=h.passage.source_id,score=h.score,start=h.passage.start,end=h.passage.end) for h in hits],
                         'seconds':time.perf_counter()-start,'error':error}
                    all_rows.append(row);log.write(json.dumps(row)+'\n');log.flush()
                if selector:
                    for method in config['answer_methods']:
                        a=answer(q['question'],retriever,method=method,selector=selector)
                        valid=True
                        try:jsonschema.validate(a,ANSWER_SCHEMA)
                        except jsonschema.ValidationError:valid=False
                        citations=a['citations'];exact=0
                        for c in citations:
                            s=corpus.sources[c['source_id']]
                            exact+=s.body[c['start']:c['end']]==c['quote'] and sha256(s.body)==c['source_hash']
                        target=any(c['source_id']==q['source_id'] and c['start']<=q['evidence_start'] and c['end']>=q['evidence_end'] for c in citations)
                        row={'kind':'answer','repeat':repeat,'query_id':q['query_id'],'method':method,'answer':a,
                             'schema_valid':valid,'exact_citations':exact,'target_hit':target,
                             'seconds':a['e2e_seconds'],'error':a['error']}
                        all_rows.append(row);log.write(json.dumps(row,ensure_ascii=False)+'\n');log.flush()
                print(f'{args.split} repeat={repeat} {q["query_id"]} complete',flush=True)
        summary={'repeat':repeat,'n_sources':len(corpus.sources),'n_passages':len(corpus.passages),
                 'index_build_seconds':build,'corpus_fingerprint':corpus.fingerprint,'metrics':summarize(all_rows)}
        (run/'summary.json').write_text(json.dumps(summary,indent=2))
        print(json.dumps(summary,indent=2),flush=True)
    summaries=[json.loads((out/f'run-{i}'/'summary.json').read_text()) for i in range(1,args.repeats+1)]
    (out/'summary.json').write_text(json.dumps({'runs':summaries,'note':'Every run reports separate denominators; repeated questions are not independent samples. No human supportiveness review performed.'},indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--data',default='data/public_retrieval');p.add_argument('--config',default='config/retrieval/benchmark.json')
    p.add_argument('--embedding-model',required=True);p.add_argument('--selector-url',default='http://127.0.0.1:8092')
    p.add_argument('--split',choices=['dev','test'],required=True);p.add_argument('--repeats',type=int,choices=[1,3],default=3)
    p.add_argument('--answers',action='store_true');p.add_argument('--out',required=True)
    evaluate(p.parse_args())
