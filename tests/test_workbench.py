"""Presentation checks: no clinical labels are invented or frozen outputs mutated."""
import json
from pathlib import Path
import pytest

pytestmark = pytest.mark.usefixtures("ui_fixture_data")

from app.data import assemble_ui_data
from app.workbench import (briefing_markdown, chart_rows, chart_spec, load_reviews,
                          read_manifest, save_review, selected_point_id, topic_summary)
from cards.cards import generate_cards
from cards.trends import TrendCitation, TrendPoint
from s2d.models import ASPECTS, Item, Prediction

ROOT = Path(__file__).resolve().parents[1]


def test_topic_cards_never_borrow_another_aspects_headline():
    # Real development input + gold, deliberately selecting an article whose
    # background discusses survival as well as administration.
    raw = next(json.loads(l) for l in (ROOT/'data/dev_subset.jsonl').read_text().splitlines()
               if json.loads(l)['item_id'] == 'NW-0031')
    item = Item.model_validate(raw)
    label = raw.get('labels', raw)
    pred = Prediction.model_validate({k: label[k] for k in ('item_id', 'signal_type', 'actionable', *ASPECTS)}) if 'item_id' in label else None
    assert pred is not None
    data = assemble_ui_data([item], [pred])
    report = generate_cards([data.records[0].internal_record], [pred])
    summary = topic_summary(data.records, report.cards, 'delivery')
    assert summary['candidate_count'] == 1
    assert pred.convenience is not None
    assert summary['validated_count'] == 1
    assert all(c.aspect == 'convenience' for card in summary['cards'] for c in card.citations)
    assert all('survival' not in card.headline.lower() for card in summary['cards'])
    assert pred.model_dump() == Prediction.model_validate(pred.model_dump()).model_dump()


def test_chart_has_fixed_scale_sample_holes_and_reversible_selection():
    quote = TrendCitation('DEV', 'DEV#s0', 'quote', 0, 5)
    points = [TrendPoint('B','convenience','company','2025-12',2.0,
                       {i: int(i == 2) for i in range(-2,3)},1,(quote,))]
    rows = chart_rows(points)
    spec = chart_spec(rows)
    assert spec['encoding']['y']['scale']['domain'] == [-2,2]
    assert spec['mark']['filled'] is True
    assert rows[0]['limited'] is True
    assert selected_point_id({'selection': {'evidence_pick': [rows[0]]}}) == rows[0]['point_id']
    assert selected_point_id({'selection': {'evidence_pick': []}}) is None


def test_review_updates_merge_atomically_and_export_scope_and_limits(tmp_path):
    path = tmp_path/'notes.json'
    note = {'title':'Briefing question', 'question':'Check the population', 'status':'Needs review',
            'window':'2025-01 – 2026-10', 'limitations':'One source; causality not established',
            'scope':{'speakers':['company']}, 'artifacts':{'input_sha256':'abc'},
            'evidence':[{'item_id':'DEV','source':'Company','date':'2025-12-17',
                         'title':'Source title','url':'https://example.org/source','quotes':['exact quote']}]}
    save_review(path, 'delivery-scope1', note)
    save_review(path, 'delivery-scope2', {**note, 'question':'Different scope'})
    save_review(path, 'delivery-scope1', {**note, 'status':'In review'})
    loaded = load_reviews(path)
    assert len(loaded) == 2
    assert loaded['delivery-scope1']['status'] == 'In review'
    brief = briefing_markdown(loaded)
    assert all(v in brief for v in ['exact quote','One source','company','input_sha256','https://example.org/source'])
    assert not list(tmp_path.glob('.review-*'))


def test_manifest_binds_both_input_and_prediction_artifacts(tmp_path):
    import hashlib
    inputs, predictions = tmp_path/'items.jsonl', tmp_path/'batch.jsonl'
    inputs.write_text('input'); predictions.write_text('prediction')
    path = tmp_path/'runs/batch/manifest.json'; path.parent.mkdir(parents=True)
    path.write_text(json.dumps({'data_scoring':{
        'items_sha256':hashlib.sha256(inputs.read_bytes()).hexdigest(),
        'predictions_sha256':hashlib.sha256(predictions.read_bytes()).hexdigest()}}))
    manifest = read_manifest(tmp_path,predictions,inputs)
    assert manifest['input_hash_verified'] and manifest['prediction_hash_verified']
    predictions.write_text('changed')
    assert not read_manifest(tmp_path,predictions,inputs)['prediction_hash_verified']


def test_speaker_view_filters_aspects_without_mutating_the_frozen_record():
    from app.workbench import speaker_view
    from s2d.models import Aspect
    pred = Prediction(item_id='DEV', signal_type='efficacy', actionable='yes',
        efficacy=Aspect(polarity=1, speaker='company', span='source phrase'),
        safety=Aspect(polarity=-1, speaker='researcher', span='another source phrase'),
        convenience=None, access_cost=None, evidence_quality=None)
    before = pred.model_dump()
    view = speaker_view([pred], ['researcher'])[0]
    assert view.efficacy is None and view.safety == pred.safety
    assert pred.model_dump() == before


def test_topic_navigation_and_review_notes_survive_a_new_session(monkeypatch, tmp_path):
    import sys
    import app.workbench as workbench
    from streamlit.testing.v1 import AppTest
    review_file = tmp_path/'review.json'
    original_save, original_load = workbench.save_review, workbench.load_reviews
    monkeypatch.setattr(workbench, 'save_review', lambda _path, key, note, **kw: original_save(review_file,key,note,**kw))
    monkeypatch.setattr(workbench, 'load_reviews', lambda _path: original_load(review_file))
    fixtures = ROOT/'tests/fixtures/ui'
    monkeypatch.setattr(sys, 'argv', ['streamlit_app.py','--items',str(fixtures/'items.jsonl'),
                                    '--predictions',str(fixtures/'predictions.jsonl')])
    app = AppTest.from_file(str(ROOT/'src/app/streamlit_app.py')).run()
    next(b for b in app.button if b.key == 'explore-delivery').click().run()
    assert not app.exception
    assert app.session_state['workspace_tab'] == 'Trends'
    assert app.session_state['trend_aspect'] == 'convenience'
    next(b for b in app.button if b.key == 'queue-delivery').click().run()
    assert not app.exception
    notes = original_load(review_file)
    assert len(notes) == 1
    note = next(iter(notes.values()))
    assert note['scope']['reading_list'] == 'delivery'
    assert note['artifacts']['input_sha256']
    reloaded = AppTest.from_file(str(ROOT/'src/app/streamlit_app.py')).run()
    assert not reloaded.exception
    assert any(s.label == 'Review status' and s.value == 'Needs review' for s in reloaded.selectbox)


def test_selection_uses_stable_ids_after_filter_or_legacy_state_changes(monkeypatch):
    import sys
    from streamlit.testing.v1 import AppTest
    fixtures = ROOT/'tests/fixtures/ui'
    monkeypatch.setattr(sys, 'argv', ['streamlit_app.py','--items',str(fixtures/'items.jsonl'),
                                    '--predictions',str(fixtures/'predictions.jsonl')])
    app = AppTest.from_file(str(ROOT/'src/app/streamlit_app.py'))
    app.session_state['evidence-point'] = 'legacy-index'
    app.session_state['library-source'] = 999
    app.run()
    assert not app.exception
    assert '|' in app.session_state['library-source']
    if any(s.key == 'evidence-point' for s in app.selectbox):
        assert app.session_state['evidence-point'] != 'legacy-index'


def test_period_changes_use_the_adjacent_calendar_period_and_same_voice():
    from dataclasses import replace
    from app.workbench import adjacent_change, previous_period
    previous = TrendPoint('A','efficacy','researcher','2025-12-29',-1,
                          {-2:0,-1:2,0:0,1:0,2:0},2,())
    current = replace(previous, period='2026-01-05',mean_polarity=1)
    change = adjacent_change([previous,current],current,'week')
    assert change[0] == 2 and change[1] is previous
    assert adjacent_change([replace(previous,period='2025-12-22'),current],current,'week') is None
    assert adjacent_change([replace(previous,speaker='company'),current],current,'week') is None
    assert previous_period('2026-01','month') == '2025-12'


def test_distribution_preserves_opposite_scores_and_product_colors_are_stable():
    from app.workbench import distribution_rows, product_colors, sample_count_spec
    p = TrendPoint('A','safety','hcp','2026-01-05',0,{-2:1,-1:0,0:0,1:0,2:1},2,())
    rows = distribution_rows([p])
    assert {(r['evaluation'],r['count']) for r in rows} == {('Negative',1),('Positive',1)}
    assert sum(r['count'] for r in rows) == p.sample_count
    assert chart_rows([p])[0]['period'] == '2026-01-05'
    assert chart_spec(chart_rows([p]),'week')['encoding']['color']['scale'] == product_colors()
    assert chart_spec([], 'week')['encoding']['color']['scale'] == product_colors()
    assert sample_count_spec([p],'week')['data']['values'][0]['n'] == 2


def test_reporter_qualification_is_traceable_and_unknown_is_not_a_new_prediction_class():
    import hashlib
    from app.workbench import speaker_basis
    raw = json.loads((ROOT/'tests/fixtures/replay_items.jsonl').read_text().splitlines()[1])
    raw.update(source='fda_event', text='Reporter: Physician. Reactions: Rash. Serious: Yes.')
    raw['text_sha256'] = hashlib.sha256(raw['text'].encode()).hexdigest()
    row = assemble_ui_data([Item.model_validate(raw)],[]).records[0]
    status,reason = speaker_basis(row,'hcp')
    assert status == 'Reporter metadata matches' and 'Reporter: Physician.' in reason
    raw['text'] = 'Reporter: Unknown. Reactions: Rash. Serious: Yes.'
    raw['text_sha256'] = hashlib.sha256(raw['text'].encode()).hexdigest()
    row = assemble_ui_data([Item.model_validate(raw)],[]).records[0]
    status,reason = speaker_basis(row,'hcp')
    assert status == 'Unknown / unverified' and 'Frozen model label: hcp' in reason


def test_ui_week_default_month_switch_and_distribution_keep_citations(monkeypatch):
    import sys
    from streamlit.testing.v1 import AppTest
    fixtures=ROOT/'tests/fixtures/ui'
    monkeypatch.setattr(sys,'argv',['streamlit_app.py','--items',str(fixtures/'items.jsonl'),
                                  '--predictions',str(fixtures/'predictions.jsonl')])
    app=AppTest.from_file(str(ROOT/'src/app/streamlit_app.py')).run()
    assert not app.exception
    grain=next(s for s in app.selectbox if s.label=='Time grain')
    assert grain.value == 'week'
    first=app.session_state['evidence-point']
    assert len(first.split('|')[-1]) == 10
    grain.select('month').run()
    assert not app.exception
    assert len(app.session_state['evidence-point'].split('|')[-1]) == 7
    next(r for r in app.radio if r.label=='Trend view').set_value('Positive / neutral / negative').run()
    assert not app.exception
    assert any(e.label=='Read surrounding context' for e in app.expander)
