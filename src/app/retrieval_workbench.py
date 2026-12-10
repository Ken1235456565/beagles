"""Opt-in public evidence pane using the existing Beagle branding and Streamlit.

Run: PYTHONPATH=src streamlit run src/app/retrieval_workbench.py
Runtime reads prepared local files only. It never changes frozen predictions or
the review ledger; quotations can be downloaded for human review.
"""
from pathlib import Path
import json
import os

import streamlit as st

from app.branding import render_brand_header
from retrieval.core import Corpus,LocalBGE,Retriever,sha256
from retrieval.tools import LocalSelector,answer
from retrieval.workspace import verified_workspace

ROOT=Path(__file__).resolve().parents[2]


@st.cache_resource
def _index(corpus_path,corpus_hash,method,model_path,manifest_hash,selected_ids):
    corpus=Corpus.load(corpus_path)
    if selected_ids:corpus=Corpus([corpus.sources[i] for i in selected_ids])
    encoder=LocalBGE(model_path) if method in {'dense','hybrid'} else None
    return Retriever(corpus,encoder)


def main():
    st.set_page_config(page_title='Beagle · Evidence retrieval',page_icon='🐶',layout='wide')
    render_brand_header()
    st.title('Find evidence to review')
    st.caption('Explore frozen source excerpts. Source matching, interpretation and clinical applicability are separate checks.')
    collection=st.selectbox('Evidence collection',['Public research sample','Verified local workspace'])
    data=Path(os.environ.get('BEAGLE_RETRIEVAL_CORPUS',str(ROOT/'data/public_retrieval/corpus.jsonl')))
    workspace=None
    if collection=='Verified local workspace':
        data=Path(os.environ.get('BEAGLE_WORKSPACE_ITEMS',str(ROOT/'data/rehydrated/test_inputs.full.jsonl')))
        predictions=Path(os.environ.get('BEAGLE_WORKSPACE_PREDICTIONS',str(ROOT/'outputs/predictions/verified/20261108-verified-model-results.jsonl')))
        review=Path(os.environ['BEAGLE_REVIEW_LEDGER']) if os.environ.get('BEAGLE_REVIEW_LEDGER') else None
        try:
            workspace=verified_workspace(ROOT,data,predictions,review_path=review)
            st.caption(f"{workspace.provenance['n_verified']} recorded model results · {len(workspace.provenance['failed_ids'])} failed results remain absent · {workspace.review_receipt['n_notes']} read-only review notes")
            if workspace.review_receipt['status']=='rejected_incompatible':
                st.warning('The local review ledger could not be interpreted. Its original contents were retained; no review state was applied.')
        except (OSError,ValueError,RuntimeError) as exc:
            st.info('Verified local evidence is unavailable: '+str(exc));return
    method=st.selectbox('Retrieval method',['bm25','dense','hybrid'],format_func=lambda x:{'bm25':'BM25 keywords','dense':'Local semantic search','hybrid':'Combined search'}[x])
    use_model=st.checkbox('Ask the local model to select candidate passages',value=False)
    question=st.text_area('Evidence question',max_chars=1000,placeholder='Ask a concrete question about the included research…')
    if not data.exists():
        st.info('Prepare an authorized local corpus before opening evidence search.');return
    available=(list(workspace.corpus.sources) if workspace else
               [json.loads(l)['source_id'] for l in data.read_text().splitlines() if l.strip()])
    selected=st.multiselect('Limit to selected source IDs',available)
    if workspace and selected:
        from dataclasses import replace
        workspace=replace(workspace,corpus=Corpus([workspace.corpus.sources[i] for i in selected]))
    st.caption(f'{len(data.read_text().splitlines())} source snapshots · read-only evidence · analyst review required')
    binding=(workspace.provenance['predictions_sha256']+str(workspace.review_receipt['sha256'])) if workspace else ''
    current=sha256(data.read_bytes()+json.dumps([collection,binding,selected,method,use_model,question]).encode())
    if st.button('Find source excerpts',disabled=not question.strip()):
        try:
            model=Path(os.environ.get('BEAGLE_EMBEDDING_MODEL',str(ROOT/'models/bge-small-en-v1.5')))
            manifest=model/'manifest.json'
            fingerprint=sha256(manifest.read_bytes()) if method!='bm25' else ''
            with st.spinner('Searching local source snapshots…'):
                retriever=(Retriever(workspace.corpus,LocalBGE(model) if method!='bm25' else None) if workspace else
                           _index(str(data),sha256(data.read_bytes()),method,str(model),fingerprint,tuple(selected)))
                selector=LocalSelector(os.environ.get('BEAGLE_SELECTOR_URL','http://127.0.0.1:8092')) if use_model else None
                result=answer(question,retriever,method=method,selector=selector)
                if workspace:
                    result['workspace_context']={'manifest_sha256':workspace.provenance['manifest_sha256'],
                        'review_receipt':workspace.review_receipt,
                        'frozen_prediction_context':{c['source_id']:workspace.predictions[c['source_id']] for c in result['citations']}}
            st.session_state['retrieval_result']={'fingerprint':current,'result':result}
        except (OSError,ValueError) as exc:st.error('Local evidence search could not run: '+str(exc))
    saved=st.session_state.get('retrieval_result')
    if saved and saved['fingerprint']!=current:
        st.info('The question, search setting or source snapshot changed. Run the search again.');return
    if saved:
        r=saved['result']
        st.write(r.get('reason','The local search did not produce reviewable extracts.'))
        if r['error']:st.error(r['error'])
        st.caption(f"{len(r['citations'])} excerpts · {r['e2e_seconds']:.3f} seconds · human review required")
        for c in r['citations']:
            st.subheader(c['source_id']+' · '+c['title'])
            st.code(c['quote'],language=None,wrap_lines=True)
            st.link_button('Read published source',c['url'])
            st.caption(f"Frozen characters {c['start']}–{c['end']} · source hash {c['source_hash'][:12]}")
        st.download_button('Download extracts for review',json.dumps(r,indent=2,ensure_ascii=False),
                           file_name='beagle-evidence-for-review.json',mime='application/json')
    st.caption('This workspace supports source inspection. Patient-specific treatment decisions require a qualified clinician.')


if __name__=='__main__':main()
