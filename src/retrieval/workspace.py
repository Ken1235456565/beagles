"""Read-only adapter for the existing verified predictions and review ledger.

Authorized competition bodies and review records never enter the public sample.
The original provenance inspector is required; no bypass or synthetic fallback.
"""
from dataclasses import dataclass
from pathlib import Path

from app.data import load_ui_data
from app.review_ledger import load_reviews
from retrieval.core import Corpus,Source,sha256
from s2d.provenance import inspect_run


@dataclass(frozen=True)
class WorkspaceEvidence:
    corpus: Corpus
    provenance: dict
    predictions: dict
    review_receipt: dict


def verified_workspace(repo: Path,inputs: Path,predictions: Path,*,review_path: Path | None=None,
                       selected_ids: list[str] | None=None) -> WorkspaceEvidence:
    repo=repo.resolve()
    for path in [inputs,predictions,*([review_path] if review_path else [])]:
        if not path.resolve().is_relative_to(repo):raise ValueError('Workspace path must remain inside this checkout')
    provenance=inspect_run(repo,predictions,inputs)
    data=load_ui_data(inputs,predictions)
    if data.issues:raise ValueError('Workspace has unresolved load issues')
    ids={r.item_id for r in data.records}
    if selected_ids is not None and (not selected_ids or not set(selected_ids)<=ids):
        raise ValueError('Selected source IDs must exist in the verified workspace')
    rows=[r for r in data.records if selected_ids is None or r.item_id in selected_ids]
    sources=[]
    for row in rows:
        item=row.item
        if item.text is None:raise ValueError('Missing verified source body')
        sources.append(Source(source_id=item.item_id,title=item.title,body=item.text,url=item.url,
            body_sha256=item.text_sha256,source_family=item.source+':'+item.source_id,
            near_duplicate_group=row.internal_record.dedupe_key,
            license='Authorized local competition evidence; not redistributable',license_url='',
            fetched_at='Original fetch date not recorded; recovered local snapshot with preserved body hash',
            published=item.published,synthetic=False))
    review={'status':'not_supplied','n_notes':0,'revisions':{},'sha256':None}
    if review_path is not None:
        if not review_path.is_file():raise ValueError('Requested review ledger is missing')
        raw=review_path.read_bytes()
        try:notes=load_reviews(review_path)
        except ValueError as exc:
            # Never coerce a newer local ledger to an older approval contract.
            review={'status':'rejected_incompatible','n_notes':0,'revisions':{},
                    'sha256':sha256(raw),'error':str(exc),
                    'boundary':'Ledger retained unchanged; no review status or applicability applied'}
            notes=None
        if review_path.read_bytes()!=raw:raise ValueError('Review ledger changed during read')
        if notes is not None:
            review={'status':'read_only_snapshot','n_notes':len(notes),
                    'revisions':{k:n['revision'] for k,n in notes.items()},'sha256':sha256(raw),
                    'boundary':'Historical local review state; no current-scope applicability or approval is inferred'}
    return WorkspaceEvidence(Corpus(sources),provenance,
        {r.item_id:(r.prediction.model_dump() if r.prediction else None) for r in rows},review)
