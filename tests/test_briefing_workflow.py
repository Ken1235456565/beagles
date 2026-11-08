"""Headless analyst-to-reviewer flows over development-derived source fixtures.

No model or server is started. Temporary labels exercise UI state transitions;
source words and gold/frozen artifacts in the repository remain unchanged.
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

pytestmark = pytest.mark.usefixtures("ui_fixture_data")
from streamlit.testing.v1 import AppTest

from app import evidence_assistant as assistant
from app import review_ledger as ledger
from app import workbench
from s2d.models import ASPECTS, SPEAKERS, Item, Prediction

ROOT = Path(__file__).resolve().parents[1]
APP = str(ROOT / 'src/app/streamlit_app.py')


@dataclass
class Harness:
    path: Path
    items: Path
    predictions: Path
    raw: dict
    app: AppTest
    race: dict

    def notes(self):
        return ledger.load_reviews(self.path)

    def run(self):
        self.app.run()
        assert not self.app.exception
        return self.app


def _raw_dev(*ids):
    return {r['item_id']: r for line in (ROOT / 'data/dev_subset.jsonl').read_text().splitlines()
            if (r := json.loads(line))['item_id'] in ids}


def _prediction(raw, *, no_aspects=False):
    return Prediction.model_validate({k: None if no_aspects and k in ASPECTS else raw[k]
                                     for k in ('item_id', 'signal_type', 'actionable', *ASPECTS)})


def _note(raw, *, title='Administration review', status='Needs review'):
    pred = _prediction(raw)
    return {'title': title, 'question': 'Verify population and formulation before briefing reuse', 'status': status,
            'scope': {'reading_list': 'all', 'time_grain': 'week', 'speakers': ['company']},
            'window': raw['published'], 'limitations': 'Source context requires medical review',
            'frozen_original': {raw['item_id']: pred.model_dump()},
            'evidence': [{'item_id': raw['item_id'], 'title': raw['title'], 'url': raw['url'],
                          'source': raw['source'], 'date': raw['published'],
                          'quotes': [raw['convenience']['span']]}]}


def _element(elements, *, label=None, key=None):
    found = [e for e in elements if (label is None or e.label == label) and (key is None or e.key == key)]
    assert len(found) == 1, f'Expected one element label={label!r} key={key!r}; got {[(getattr(e, "label", None),getattr(e, "key", None)) for e in elements]}'
    return found[0]


@pytest.fixture
def harness(monkeypatch, tmp_path):
    raw = _raw_dev('NW-0031', 'CT-0023')
    items, predictions = tmp_path / 'items.jsonl', tmp_path / 'predictions.jsonl'
    items.write_text(''.join(Item.model_validate(r).model_dump_json() + '\n' for r in raw.values()))
    predictions.write_text(''.join(_prediction(r).model_dump_json() + '\n' for r in raw.values()))
    review_path = tmp_path / 'review-ledger.json'
    original_read, original_save = workbench.load_reviews, workbench.save_review
    race = {'enabled': False}
    monkeypatch.setattr(workbench, 'load_reviews', lambda _path, **kwargs: original_read(review_path, **kwargs))
    def save(_path, key, note, **kwargs):
        if race['enabled']:
            race['enabled'] = False
            current = ledger.load_reviews(review_path)[key]
            ledger.save_review(review_path, key, {**current, 'question': 'Concurrent medical lead edit'},
                expected_revision=current['revision'], actor='Medical lead (local)', role='reviewer')
        return original_save(review_path, key, note, **kwargs)
    monkeypatch.setattr(workbench, 'save_review', save)
    monkeypatch.setattr(sys, 'argv', ['streamlit_app.py', '--items', str(items), '--predictions', str(predictions)])
    # Any accidental runtime/model/network dependency is a test failure.
    monkeypatch.setattr(assistant, 'local_model_status', lambda *_args, **_kwargs: pytest.fail('No model probe requested'))
    monkeypatch.setattr(assistant.ScopedLlamaBackend, 'complete', lambda *_args, **_kwargs: pytest.fail('No model inference requested'))
    app = AppTest.from_file(APP, default_timeout=30)
    app.session_state['period_preset'] = 'Full snapshot'
    app.session_state['reading_list'] = 'all'
    app.session_state['workspace_tab'] = 'Evidence library'
    app.session_state['library_target'] = 'NW-0031'
    return Harness(review_path, items, predictions, raw, app, race)


def _seed(h, key='delivery', *, title='Administration review', status='Needs review', applicability=None):
    note = _note(h.raw['NW-0031'], title=title, status=status)
    dates = sorted(row['published'] for row in h.raw.values())
    # Match the actual app's all-signal / Full snapshot filters. Attaching new
    # context must remain inside the scope saved with this review, not merely
    # inside whichever UI filters happen to be active later.
    note['scope'] = {'reading_list': 'all', 'time_grain': 'week', 'speakers': list(SPEAKERS),
        'products': list(workbench.PRODUCTS), 'sources': list(workbench.SOURCE_LABELS),
        'dates': [dates[0], dates[-1]], 'include_undated': True, 'search': '', 'window_preset': 'Full snapshot'}
    if applicability is not None:
        note['applicability'] = applicability
    if status == 'Approved':
        note.update(review_reason='Approved as an internal evidence-review draft', unresolved_acknowledged=True)
    return ledger.save_review(h.path, key, note, expected_revision=0,
        actor='Medical lead (local)' if status == 'Approved' else 'Maya (local)',
        role='reviewer' if status == 'Approved' else 'analyst')


def test_actionable_without_aspect_quotes_is_only_a_review_candidate(harness):
    h = harness
    # A missed-aspect extraction is simulated using an existing development
    # source and event flag; this is not an accuracy claim or a gold edit.
    h.predictions.write_text(''.join(_prediction(r, no_aspects=r['item_id'] == 'NW-0031').model_dump_json() + '\n'
                                     for r in h.raw.values()))
    before = h.predictions.read_bytes()
    app = h.run()
    text = '\n'.join(m.value for m in app.markdown)
    assert 'Model candidate · needs review' in text
    assert 'No valid aspect quotation' in text
    assert 'Model flags as actionable: yes' not in text
    assert any('event-level support was not separately captured' in item.value for item in app.info)
    assert h.predictions.read_bytes() == before


def test_analysis_objection_saves_original_and_proposal_without_relabeling(harness):
    h = harness
    before = h.predictions.read_bytes()
    app = h.run()
    _element(app.selectbox, key='library-challenge-category').select('speaker')
    _element(app.text_area, key='library-challenge-suggested').set_value('Recheck the named claimant before using the assigned voice')
    _element(app.text_area, key='library-challenge-reason').set_value('The source channel does not independently verify the claimant')
    _element(app.text_input, key='library-challenge-actor').set_value('Maya (local)')
    _element(app.button, key='library-challenge-save').click()
    h.run()
    assert len(h.notes()) == 1
    note = next(iter(h.notes().values()))
    assert note['frozen_original']['NW-0031'] == _prediction(h.raw['NW-0031']).model_dump()
    assert note['status'] == 'Needs review'
    assert note['proposals'][0]['category'] == 'speaker'
    assert note['proposals'][0]['status'] == 'Open'
    assert note['proposals'][0]['created_by'] == 'Maya (local)'
    assert note['history'][0]['note']['frozen_original'] == note['frozen_original']
    assert h.predictions.read_bytes() == before


def test_reviewer_edit_records_role_reason_and_stale_editor_cannot_overwrite(harness):
    h = harness
    initial = _seed(h)
    h.app.session_state['workspace_tab'] = 'Review queue'
    app = h.run()
    _element(app.selectbox, key='delivery-v1-role').select('reviewer')
    _element(app.text_input, key='delivery-v1-actor').set_value('Medical lead (local)')
    _element(app.text_area, key='delivery-v1-question').set_value('Confirm the first-line population before MSL reuse')
    _element(app.selectbox, key='delivery-v1-status').select('Changes requested')
    _element(app.text_area, key='delivery-v1-decision').set_value('The source population requires further verification')
    _element(app.button, key='save-delivery').click()
    h.run()
    saved = h.notes()['delivery']
    assert saved['revision'] == 2 and saved['status'] == 'Changes requested'
    assert saved['review_reason'] == 'The source population requires further verification'
    assert saved['last_role'] == 'reviewer'
    assert saved['history'][0]['note']['question'] == initial['question']
    assert saved['frozen_original'] == initial['frozen_original']
    _element(h.app.text_input, key='delivery-v2-actor').set_value('Maya (local)')
    _element(h.app.text_area, key='delivery-v2-question').set_value('Stale overwrite must not win')
    h.race['enabled'] = True
    _element(h.app.button, key='save-delivery').click()
    app = h.run()
    assert any('reload before saving' in error.value for error in app.error)
    assert h.notes()['delivery']['question'] == 'Concurrent medical lead edit'
    assert h.notes()['delivery']['revision'] == 3


def test_attaching_verified_context_reopens_review_and_preserves_frozen_original(harness):
    h = harness
    initial = _seed(h, status='Approved', applicability={'route': {'status': 'Supported',
        'evidence_refs': ['NW-0031'], 'reason': 'Analyst checked administration wording for this internal draft'}})
    before = h.predictions.read_bytes()
    h.app.session_state['workspace_tab'] = 'Review queue'
    app = h.run()
    _element(app.text_input, key='delivery-v1-actor').set_value('Maya (local)')
    _element(app.selectbox, key='delivery-v1-attach-source').select('CT-0023')
    app = h.run()
    sentence_id = _element(app.selectbox, label='Exact source sentence').value
    assert sentence_id.startswith('CT-0023#')
    _element(app.button, key='delivery-v1-attach').click()
    h.run()
    saved = h.notes()['delivery']
    assert saved['revision'] == 2 and saved['status'] == 'Needs review'
    assert saved['review_reason'] == ''
    assert saved['unresolved_acknowledged'] is False
    assert all(check['status'] == 'Unknown' for check in saved['applicability'].values())
    assert saved['frozen_original'] == initial['frozen_original']
    context = next(e for e in saved['evidence'] if e['item_id'] == 'CT-0023')
    record = context['quote_records'][0]
    text = h.raw['CT-0023']['text']
    assert record['kind'] == 'analyst_selected_source_context'
    assert record['sentence_id'] == sentence_id
    assert text[record['start']:record['end']] == record['quote'] == context['quotes'][0]
    assert record['text_sha256'] == h.raw['CT-0023']['text_sha256']
    assert saved['history'][0]['note']['status'] == 'Approved'
    assert saved['history'][0]['note']['review_reason'] == initial['review_reason']
    assert saved['history'][0]['note']['unresolved_acknowledged'] is True
    assert saved['history'][0]['note']['applicability']['route']['status'] == 'Supported'
    assert h.predictions.read_bytes() == before


def test_applicability_reference_outside_saved_note_is_rejected_by_ui(harness):
    h = harness
    initial = _seed(h)
    h.app.session_state['workspace_tab'] = 'Review queue'
    app = h.run()
    _element(app.text_input, key='delivery-v1-actor').set_value('Maya (local)')
    _element(app.selectbox, key='delivery-v1-route').select('Supported')
    _element(app.text_input, key='delivery-v1-route-refs').set_value('CT-0023')
    _element(app.text_input, key='delivery-v1-route-why').set_value('A visible source has not yet been attached to this saved note')
    _element(app.text_area, key='delivery-v1-decision').set_value('Request route review with a reference')
    _element(app.button, key='save-delivery').click()
    app = h.run()
    assert any('not in this note' in error.value for error in app.error)
    assert h.notes()['delivery'] == initial


def test_approved_only_export_uses_review_status_and_excludes_unreviewed_item(harness, monkeypatch):
    h = harness
    rendered = {}
    original_html = ledger.briefing_html
    def capture_html(notes, **kwargs):
        result = original_html(notes, **kwargs)
        rendered.update(html=result, approved_only=kwargs.get('approved_only'))
        return result
    monkeypatch.setattr(ledger, 'briefing_html', capture_html)
    approved_title = 'Locally approved administration finding'
    draft_title = 'Unreviewed administration candidate'
    _seed(h, 'approved', title=approved_title, status='Approved')
    _seed(h, 'draft', title=draft_title)
    h.app.session_state['workspace_tab'] = 'Review queue'
    app = h.run()
    _element(app.multiselect, label='Include in the briefing export').set_value(['approved', 'draft'])
    _element(app.checkbox, label='Export only locally approved items').check()
    app = h.run()
    preview = _element(app.expander, label='Briefing preview · draft and review status retained')
    text = '\n'.join(m.value for m in preview.markdown)
    assert approved_title in text and draft_title not in text
    assert 'Approved' in text and 'locally' in text.lower()
    assert len(app.get('download_button')) == 2
    assert rendered['approved_only'] is True
    assert approved_title in rendered['html'] and draft_title not in rendered['html']
    assert h.notes()['draft']['status'] == 'Needs review'


def test_quick_evidence_question_is_deterministic_and_scope_change_invalidates_answer(harness):
    h = harness
    before = h.predictions.read_bytes()
    app = h.run()
    _element(app.button, key='library-assistant-why').click()
    app = h.run()
    assert _element(app.text_input, key='library-assistant-question').value.startswith('Why was this material')
    _element(app.button, key='library-assistant-inspect').click()
    app = h.run()
    answer = app.session_state['library-assistant-answer']
    assert answer['model_status'] == 'not_requested'
    assert answer['excerpts'] and answer['packet']['scope']['reading_list'] == 'all'
    assert all(e['item_id'] in h.raw for e in answer['excerpts'])
    old_hash = answer['packet']['scope_hash']
    _element(app.selectbox, label='Publication window').select('Last 26 weeks')
    app = h.run()
    assert any('scope changed' in info.value for info in app.info)
    assert app.session_state['library-assistant-answer']['packet']['scope_hash'] == old_hash
    assert h.predictions.read_bytes() == before
