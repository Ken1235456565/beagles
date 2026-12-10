"""Actual Streamlit events against the licensed public corpus, without a model."""
from pathlib import Path
import json

from streamlit.testing.v1 import AppTest


def test_public_evidence_ui_reads_then_invalidates_changed_question():
    root=Path(__file__).resolve().parents[1]
    app=AppTest.from_file(str(root/'src/app/retrieval_workbench.py'),default_timeout=15).run()
    assert not app.exception
    app.multiselect[0].set_value(['PMC12081244']).run()
    app.text_area[0].set_value('Which cost category dominated the Chinese amivantamab lazertinib economic sensitivity analysis?').run()
    app.button[0].click().run()
    assert not app.exception
    result=app.session_state['retrieval_result']['result']
    assert result['status']=='candidates_for_review' and result['citations']
    sources={r['source_id']:r for r in map(json.loads,(root/'data/public_retrieval/corpus.jsonl').read_text().splitlines())}
    for c in result['citations']:
        assert c['source_id']=='PMC12081244'
        assert sources[c['source_id']]['body'][c['start']:c['end']]==c['quote']
    app.text_area[0].set_value('A changed evidence question').run()
    assert not app.exception
    assert any('changed' in i.value for i in app.info)
