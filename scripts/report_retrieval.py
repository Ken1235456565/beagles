"""Derive a report from saved raw experiment summaries, without editing results."""
import argparse
import json
from pathlib import Path
import statistics


def ratio(value):
    n=value.get('numerator',value.get('sum_reciprocal_rank'))
    return n/value['denominator'] if value['denominator'] else None


def spread(values):
    return dict(values=values,mean=statistics.mean(values),min=min(values),max=max(values),
                sample_stddev=statistics.stdev(values) if len(values)>1 else None)


def main():
    p=argparse.ArgumentParser();p.add_argument('--experiment',required=True,type=Path)
    p.add_argument('--out',required=True,type=Path);a=p.parse_args()
    meta=json.loads((a.experiment/'experiment.json').read_text())
    runs=json.loads((a.experiment/'summary.json').read_text())['runs']
    out={'executing_commit':meta['git_commit'],'split':meta['split'],'unique_questions_per_run':36,
         'repeats':len(runs),'config':meta['config'],'metrics':{},'budgets':[],
         'raw_runs':[str(a.experiment/f'run-{r["repeat"]}'/'results.jsonl') for r in runs]}
    for name in runs[0]['metrics']:
        data=[r['metrics'][name] for r in runs];m={}
        for metric,v in data[0].items():
            if isinstance(v,dict) and 'denominator' in v and ('numerator' in v or 'sum_reciprocal_rank' in v):
                values=[ratio(r[metric]) for r in data]
                m[metric]={'per_run':[r[metric] for r in data],**(spread(values) if all(x is not None for x in values) else {'values':values})}
        m['latency_seconds']={q:spread([r['latency_seconds'][q] for r in data]) for q in ['p50','p95']}
        m['failures']=[r['failures'] for r in data]
        out['metrics'][name]=m
    budget=meta['config']['budgets']
    checks=[('hybrid_test_recall_at_5','retrieval/hybrid','recall_at_5','ge'),
            ('hybrid_test_mrr','retrieval/hybrid','mrr','ge'),
            ('hybrid_answer_target_hit_rate','answer/hybrid','target_hit_rate','ge'),
            ('exact_citation_match_rate','answer/hybrid','exact_citation_match','ge'),
            ('delivered_schema_valid_rate','answer/hybrid','schema_valid','ge'),
            ('max_model_failure_rate','answer/hybrid','failed_or_partial','le')]
    for name,group,metric,direction in checks:
        values=out['metrics'][group][metric]['values'];limit=budget[name]
        passed=all(v is not None and (v>=limit if direction=='ge' else v<=limit) for v in values)
        out['budgets'].append(dict(name=name,threshold=limit,direction=direction,values=values,status='PASS' if passed else 'FAIL'))
    values=out['metrics']['answer/hybrid']['latency_seconds']['p95']['values'];limit=budget['max_e2e_p95_seconds']
    out['budgets'].append(dict(name='max_e2e_p95_seconds',threshold=limit,values=values,status='PASS' if max(values)<=limit else 'FAIL'))
    out['computational_budgets_passed']=all(x['status']=='PASS' for x in out['budgets'])
    out['human_supportiveness_audit']={'status':'BLOCKED','reviewed_citations':0,'reason':'No qualified human review supplied; exact quotations and agent-authored target spans do not replace supportiveness review.'}
    out['limitations']=[
        'Convenience sample: 30 CC BY abstracts, 24 development and 36 held-out questions; agent-authored target spans, no independent clinical gold standard.',
        'All three test repeats use the same 36 questions; repeated exposures are not extra independent samples.',
        'Source families and near duplicates are separated by supplied audit; underlying-cohort linkage is not exhaustive.',
        'Partial source excerpts can match a target span without validating a clinical interpretation or applicability.',
        'BM25 answer runs before hybrid for each question; shared server cache and fixed order confound latency comparisons. No speedup claim.',
        'No threshold, prompt or configuration changed in response to test outcomes. Failed budgets are retained; no improvement claim is frozen.',
        'Loopback-only inference is verified by configuration and requests; physical network isolation is not established.',
        'Existing original five-page workbench and predictions remain intact; added pane is opt-in.',
        'One newer local review ledger is rejected as incompatible with the public applicability enum; preserved byte-for-byte, no review decision applied.'
    ]
    a.out.mkdir(parents=True,exist_ok=True)
    (a.out/'metrics.json').write_text(json.dumps(out,indent=2))
    lines=['# Beagle public retrieval evaluation','',
           'Real local BGE embeddings and SmolLM3 selection were evaluated against frozen, licensed article abstracts. The system returns exact source extracts for analyst review. No clinical accuracy or human supportiveness result is claimed.','',
           f'Executing commit: `{meta["git_commit"]}`. Thirty authentic sources, eighty frozen passages, thirty-six test questions, three repeats. Development questions were excluded from this test report.','',
           '| Retrieval | Recall@5, each run | MRR mean | p50 / p95 milliseconds, mean across runs |',
           '| --- | --- | --- | --- |']
    for method in ['bm25','dense','hybrid']:
        m=out['metrics']['retrieval/'+method]
        counts=', '.join(f"{x['numerator']}/{x['denominator']}" for x in m['recall_at_5']['per_run'])
        lines.append(f"| {method} | {counts} | {m['mrr']['mean']:.4f} | {m['latency_seconds']['p50']['mean']*1000:.2f} / {m['latency_seconds']['p95']['mean']*1000:.2f} |")
    lines+=['','| Local selection | Target hit, each run | Exact source quotations, each run | Model failures/partial, each run | p50 / p95 seconds, mean across runs |',
            '| --- | --- | --- | --- | --- |']
    for method in ['bm25','hybrid']:
        m=out['metrics']['answer/'+method]
        def counts(key):return ', '.join(f"{x['numerator']}/{x['denominator']}" for x in m[key]['per_run'])
        lines.append(f"| {method} | {counts('target_hit_rate')} | {counts('exact_citation_match')} | {counts('failed_or_partial')} | {m['latency_seconds']['p50']['mean']:.3f} / {m['latency_seconds']['p95']['mean']:.3f} |")
    lines+=['','The complete JSON contains every denominator, refusal/no-evidence rate, model-output schema validity, per-run timing, standard deviation and frozen budget decision. Human supportiveness review: **0 citations reviewed**.','',
            '## Frozen quality budgets','',*['- '+r['name']+': **'+r['status']+'**; observed '+str(r['values'])+', threshold '+str(r['threshold']) for r in out['budgets']],
            '', '## Limits on interpretation','',*['- '+x for x in out['limitations']],
            '', 'The raw run files, frozen corpus/targets, model manifests, config, command and source hashes accompany this report. Failed and refused questions remain in question-level denominators. Historical competition scores are separate from this experiment.','']
    (a.out/'REPORT.md').write_text('\n'.join(lines))
    print(json.dumps({'budgets':out['budgets'],'computational_budgets_passed':out['computational_budgets_passed']},indent=2))


if __name__=='__main__':main()
