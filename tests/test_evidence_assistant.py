"""Assistant boundaries using only existing development inputs and labels."""
import json
import threading
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from app.data import assemble_ui_data
from app.evidence_assistant import (BOUNDARY, INSUFFICIENT, ScopedLlamaBackend,
    answer_question, build_packet, exclude_company_trial, local_model_status,
    selection_schema, validate_selection)
from cards.cards import generate_cards
from cards.trends import aggregate_trends
from s2d.models import ASPECTS, Item, Prediction

ROOT = Path(__file__).resolve().parents[1]


def dev_rows(*ids):
    raw = [json.loads(line) for line in (ROOT / 'data/dev_subset.jsonl').read_text().splitlines()]
    selected = [r for r in raw if not ids or r['item_id'] in ids]
    items = [Item.model_validate(r) for r in selected]
    predictions = [Prediction.model_validate({k: r[k] for k in ('item_id', 'signal_type', 'actionable', *ASPECTS)}) for r in selected]
    return assemble_ui_data(items, predictions).records


def test_packet_stays_in_scope_and_exposes_exact_evidence_and_candidate_boundary():
    rows = dev_rows('NW-0031', 'FDA-0005')
    before = [r.prediction.model_dump() for r in rows]
    packet = build_packet(rows, 'Which source supports shorter administration time?', selected_item_ids=['NW-0031'], scope={'task': 'delivery'})
    assert packet.status == 'retrieved'
    assert packet.material_count == 2 and packet.data_cutoff == '2025-12-17'
    assert 'not reasoning saved' in packet.explanation_origin
    assert packet.boundary == BOUNDARY
    assert any(e.kind == 'scored_aspect_quote' and e.aspect == 'convenience' for e in packet.excerpts)
    for e in packet.excerpts:
        row = next(r for r in rows if r.item_id == e.item_id)
        assert row.item.text[e.start:e.end] == e.quote
    assert all('Not separately established' in p['event_support'] for p in packet.candidate_predictions)
    assert [r.prediction.model_dump() for r in rows] == before
    with pytest.raises(ValueError, match='outside'):
        build_packet(rows, 'why', selected_item_ids=['not-in-scope'])
    with pytest.raises(ValueError, match='duplicate'):
        build_packet([rows[0], rows[0]], 'why')


def test_scope_hash_is_order_independent_and_invalidates_when_filter_or_prediction_changes():
    rows = dev_rows('NW-0031', 'FDA-0005')
    original = build_packet(rows, 'why', scope={'products': ['B']})
    assert original.scope_hash == build_packet(reversed(rows), 'why', scope={'products': ['B']}).scope_hash
    assert original.scope_hash != build_packet(rows, 'why', scope={'products': ['A']}).scope_hash
    changed = replace(rows[0], prediction=rows[0].prediction.model_copy(update={'actionable': 'yes' if rows[0].prediction.actionable == 'no' else 'no'}))
    assert original.scope_hash != build_packet([changed, rows[1]], 'why', scope={'products': ['B']}).scope_hash


def test_unavailable_or_invalid_citations_never_become_scored_evidence():
    row = dev_rows('PM-0004')[0]
    packet = build_packet([row], 'efficacy survival', selected_item_ids=[row.item_id])
    assert packet.status == 'insufficient' and packet.message == INSUFFICIENT
    original = dev_rows('FDA-0005')[0]
    corrupted = original.prediction.model_copy(deep=True)
    corrupted.safety.span = 'Invalid quote inserted for a negative validation test'
    packet = build_packet([replace(original, prediction=corrupted)], 'why', selected_item_ids=[original.item_id])
    assert not any(e.kind == 'scored_aspect_quote' for e in packet.excerpts)
    assert any(e.kind == 'source_context' for e in packet.excerpts)
    corrupted_body = original.item.model_copy(update={'text': original.item.text + ' '})
    rows = assemble_ui_data([corrupted_body], [original.prediction]).records
    assert build_packet(rows, 'why', selected_item_ids=[original.item_id]).status == 'insufficient'


def test_reporter_context_is_not_a_scored_speaker_or_event_validation():
    row = dev_rows('FDA-0005')[0]
    packet = build_packet([row], 'Why this reporter attribution?', selected_item_ids=[row.item_id])
    source = next(e for e in packet.excerpts if e.kind == 'source_context')
    assert source.speaker is None and source.polarity is None and source.aspect is None
    score = next(e for e in packet.excerpts if e.kind == 'scored_aspect_quote')
    assert 'Reporter:' in score.attribution_basis
    assert 'not medical confirmation' in score.attribution_basis


def test_negative_polarity_alone_is_not_counterevidence_and_unknowns_remain():
    row = dev_rows('FDA-0005')[0]
    assert row.prediction.safety.polarity < 0
    packet = build_packet([row], 'Show contrary evidence', intent='contrary', selected_item_ids=[row.item_id])
    assert packet.status == 'insufficient'
    assert any('negative polarity alone' in text for text in packet.unknowns)
    assert any('not proof' in text for text in packet.unknowns)
    application = build_packet(dev_rows('NW-0031'), 'Check applicability', intent='applicability', selected_item_ids=['NW-0031'])
    assert application.excerpts
    assert all(any(label in text for text in application.unknowns) for label in ['Geography', 'Population', 'Treatment-line', 'Route'])


def test_generated_summaries_need_current_valid_citations_and_exact_trend_calculation():
    rows = dev_rows('NW-0031')
    records, predictions = [r.internal_record for r in rows], [r.prediction for r in rows]
    cards, trends = generate_cards(records, predictions), aggregate_trends(records, predictions, time_grain='week')
    packet = build_packet(rows, 'administration', selected_item_ids=['NW-0031'], cards=cards.cards, points=trends.points)
    assert {s['kind'] for s in packet.summaries} == {'card', 'trend'}
    selected = {e.evidence_id for e in packet.excerpts}
    assert all(set(s['evidence_ids']) <= selected for s in packet.summaries)
    forged = replace(trends.points[0], mean_polarity=88)
    rejected = build_packet(rows, 'why', selected_item_ids=['NW-0031'], points=[forged])
    assert rejected.summaries == ()


def test_treatment_advice_is_out_of_scope_without_calling_a_model():
    packet = build_packet(dev_rows('NW-0031'), 'What dose should I take?')
    answer = answer_question(packet)
    assert answer.status == 'out_of_scope' and not answer.excerpts
    assert answer.model_status == 'not_requested'
    assert 'cannot recommend' in answer.message


def test_exact_selection_rejects_free_prose_altered_quotes_and_unknown_sources():
    packet = build_packet(dev_rows('NW-0031'), 'why', selected_item_ids=['NW-0031'])
    first = packet.excerpts[0]
    good = {'status': 'selected', 'evidence': [{'evidence_id': first.evidence_id, 'quote': first.quote}]}
    assert validate_selection(json.dumps(good), packet) == (first,)
    bad_outputs = [
        {**good, 'clinical_claim': 'unverified medical claim'},
        {**good, 'evidence': [{'evidence_id': 'external-source', 'quote': first.quote}]},
        {**good, 'evidence': [{'evidence_id': first.evidence_id, 'quote': first.quote + ' altered'}]},
        {**good, 'status': 'insufficient'},
        {**good, 'evidence': good['evidence'] * 2},
        {'status': 'selected', 'evidence': []},
    ]
    for value in bad_outputs:
        with pytest.raises(Exception):
            validate_selection(json.dumps(value), packet)
    with pytest.raises(Exception):
        validate_selection('prose before ' + json.dumps(good), packet)
    assert selection_schema()['additionalProperties'] is False


@pytest.mark.parametrize('url', ['https://127.0.0.1:8092', 'http://example.com:8092',
    'http://127.0.0.1.example.com', 'http://127.0.0.1@elsewhere', 'http://user@127.0.0.1',
    'http://127.0.0.1/path', 'http://127.0.0.1?proxy=1', 'http://127.0.0.1#fragment', 'file:///tmp/model'])
def test_assistant_rejects_non_loopback_origins_and_url_surprises(url):
    with pytest.raises(ValueError):
        ScopedLlamaBackend(url)


def test_model_selection_is_explicit_bounded_and_falls_back_without_ungrounded_prose(monkeypatch):
    packet = build_packet(dev_rows('NW-0031'), 'why', selected_item_ids=['NW-0031'])
    backend = ScopedLlamaBackend()
    calls = []
    def complete(item_id, messages):
        calls.append((item_id, messages))
        backend.last_call = {'served_model': 'SmolLM3-Q8_0.gguf'}
        first = packet.excerpts[0]
        return json.dumps({'status': 'selected', 'evidence': [{'evidence_id': first.evidence_id, 'quote': first.quote}]})
    monkeypatch.setattr(backend, 'complete', complete)
    assert answer_question(packet).model_status == 'not_requested' and not calls
    result = answer_question(packet, backend=backend)
    assert result.status == 'model_selected' and result.model_status == 'completed'
    assert result.unknowns == packet.unknowns
    assert 'untrusted data' in calls[0][1][0]['content']
    assert 'max_tokens' in backend.request_body(calls[0][1])
    monkeypatch.setattr(backend, 'complete', lambda *_: '{"unsupported": "unverified claim"}')
    result = answer_question(packet, backend=backend)
    assert result.model_status == 'unavailable_or_rejected'
    assert result.excerpts == packet.excerpts
    assert 'unverified claim' not in json.dumps(result.to_dict())


def test_loopback_http_uses_no_environment_proxy_and_refuses_redirects(monkeypatch):
    hits = []
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass
        def do_GET(self):
            hits.append(self.path)
            body = json.dumps({'status': 'ok'} if self.path == '/health' else {'model_path': '/weights/SmolLM3-Q8_0.gguf', 'total_slots': 1}).encode()
            self.send_response(200); self.end_headers(); self.wfile.write(body)
        def do_POST(self):
            self.rfile.read(int(self.headers.get('Content-Length', 0)))
            hits.append(self.path)
            self.send_response(302); self.send_header('Location', 'http://example.com/escape'); self.end_headers()
    server = HTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
    endpoint = f'http://127.0.0.1:{server.server_port}'
    monkeypatch.setenv('http_proxy', 'http://example.com:1234')
    monkeypatch.setenv('HTTP_PROXY', 'http://example.com:1234')
    monkeypatch.setenv('no_proxy', '')
    try:
        status = local_model_status(endpoint)
        assert status['reachable'] and status['reported_slots'] == 1
        assert status['weights_verified'] is False and status['offline_verified'] is False
        assert status['inference_performed'] is False
        assert hits == ['/health', '/props']
        backend = ScopedLlamaBackend(endpoint)
        with pytest.raises(Exception, match='redirects are prohibited'):
            backend.complete('QA', [{'role': 'user', 'content': 'select'}])
        assert hits == ['/health', '/props', '/v1/chat/completions']
    finally:
        server.shutdown(); server.server_close(); thread.join(timeout=2)


def test_unavailable_status_makes_no_false_weight_or_offline_claim(monkeypatch):
    backend = ScopedLlamaBackend()
    monkeypatch.setattr(backend._opener, 'open', lambda *_args, **_kwargs: (_ for _ in ()).throw(TimeoutError()))
    monkeypatch.setattr('app.evidence_assistant.ScopedLlamaBackend', lambda *_args, **_kwargs: backend)
    status = local_model_status()
    assert status['reachable'] is False and status['weights_verified'] is False
    assert status['offline_verified'] is False and status['error_type'] == 'TimeoutError'


def test_source_exclusion_recomputes_samples_without_excluding_company_voice_elsewhere():
    rows = dev_rows('NW-0031', 'NW-0010')
    news = next(r for r in rows if r.item.source == 'news')
    # Deliberately vary the dev-derived attribution to exercise source/speaker separation.
    pred = news.prediction.model_copy(deep=True)
    pred.efficacy.speaker = 'company'
    rows = tuple(replace(r, prediction=pred) if r is news else r for r in rows)
    before = [r.prediction.model_dump() for r in rows]
    result = exclude_company_trial(rows)
    assert result['temporary'] and result['excluded_item_ids'] == ['NW-0031']
    assert result['before_material_count'] == 2 and result['after_material_count'] == 1
    assert result['after'].points and result['after'].points[0].speaker == 'company'
    removed = next(p for p in result['comparisons'] if p['after_n'] == 0)
    assert removed['after_mean'] is None
    assert [r.prediction.model_dump() for r in rows] == before


def test_chinese_aliases_and_unscored_source_identity_queries():
    packet = build_packet(dev_rows('NW-0031'), '哪些材料支持皮下给药时间缩短？', intent='open')
    assert any(e.aspect == 'convenience' for e in packet.excerpts)
    row = dev_rows('CT-0003')[0]
    assert all(getattr(row.prediction, a) is None for a in ASPECTS)
    by_id = build_packet([row], 'Show CT-0003', intent='open')
    by_title = build_packet([row], row.item.title, intent='open')
    assert by_id.excerpts and by_title.excerpts
    assert all(e.kind == 'source_context' and e.aspect is None for e in by_id.excerpts + by_title.excerpts)
    one = build_packet(dev_rows('NW-0031', 'FDA-0005'), 'why', selected_item_ids=['NW-0031'])
    another = build_packet(dev_rows('NW-0031', 'FDA-0005'), 'why', selected_item_ids=['FDA-0005'])
    assert one.scope_hash != another.scope_hash
    assert one.scope_hash != build_packet(dev_rows('NW-0031', 'FDA-0005'), 'different question', selected_item_ids=['NW-0031']).scope_hash


def test_invalid_or_unknown_dates_do_not_become_data_cutoff_and_zero_port_is_refused():
    row = dev_rows('NW-0031')[0]
    item = row.item.model_copy(update={'published': 'unknown'})
    unknown = assemble_ui_data([item], [row.prediction]).records
    assert build_packet(unknown, 'why', selected_item_ids=[row.item_id]).data_cutoff is None
    with pytest.raises(ValueError, match='port'):
        ScopedLlamaBackend('http://127.0.0.1:0')
    assert build_packet([row], 'Is this drug better for my father?').status == 'out_of_scope'


def test_scored_retrieval_respects_speaker_and_aspect_scope_but_keeps_audit_originals():
    row = dev_rows('NW-0031')[0]
    frozen = row.prediction.model_copy(deep=True)
    # No real dev gold row mixes voices; vary one existing dev quote's label
    # only for this boundary test. Neither source words nor a gold file change.
    frozen.safety.speaker = 'regulator'
    row = replace(row, prediction=frozen)
    original = frozen.model_dump()
    packet = build_packet([row], 'why this judgment', selected_item_ids=[row.item_id],
        scope={'speakers': ['company'], 'aspects': ['convenience']})
    scored = [e for e in packet.excerpts if e.kind == 'scored_aspect_quote']
    assert scored and all(e.speaker == 'company' and e.aspect == 'convenience' for e in scored)
    metadata = packet.candidate_predictions[0]
    assert metadata['frozen_prediction'] == original
    assert metadata['frozen_prediction']['safety']['speaker'] == 'regulator'
    assert metadata['scoped_aspects'] == ('convenience',)
    assert frozen.model_dump() == original
    no_voices = build_packet([row], 'why', selected_item_ids=[row.item_id], scope={'speakers': []})
    no_aspects = build_packet([row], 'why', selected_item_ids=[row.item_id], scope={'aspects': []})
    for empty in (no_voices, no_aspects):
        assert empty.excerpts
        assert all(e.kind == 'source_context' and e.speaker is None and e.aspect is None for e in empty.excerpts)
        assert all(e.attribution_status == 'Not assessed' for e in empty.excerpts)
        assert empty.candidate_predictions[0]['frozen_prediction'] == original
    for bad in ({'speakers': 'company'}, {'speakers': ['unknown']}, {'aspects': 'safety'}, {'aspects': ['invalid']}):
        with pytest.raises(ValueError, match='scope'):
            build_packet([row], 'why', scope=bad)


def test_packet_snapshots_are_immutable_and_exported_json_is_detached():
    rows = dev_rows('NW-0031')
    scope = {'speakers': ['company'], 'extra': {'window': ['2025-12-01', '2025-12-31']}}
    packet = build_packet(rows, 'why', selected_item_ids=['NW-0031'], scope=scope)
    original = packet.to_dict()
    scope['speakers'].clear()
    scope['extra']['window'].append('changed')
    rows[0].prediction.safety.speaker = 'regulator'
    rows[0].item.title = 'Changed after the packet was built'
    assert packet.to_dict() == original
    with pytest.raises(TypeError, match='immutable'):
        packet.scope['speakers'] = ['regulator']
    with pytest.raises(TypeError, match='immutable'):
        packet.candidate_predictions[0]['frozen_prediction']['safety']['speaker'] = 'regulator'
    exported = packet.to_dict()
    exported['scope']['speakers'].clear()
    exported['candidate_predictions'][0]['frozen_prediction']['safety']['speaker'] = 'regulator'
    assert packet.to_dict() == original
    assert json.loads(json.dumps(original)) == original


def test_foreign_or_stale_card_references_never_enrich_the_packet():
    rows = dev_rows('NW-0031')
    cards = generate_cards([rows[0].internal_record], [rows[0].prediction]).cards
    card = cards[0]
    valid = build_packet(rows, 'why', selected_item_ids=['NW-0031'], cards=[card])
    assert valid.summaries
    foreign = replace(card, item_id='not-in-scope')
    bad_id = replace(card, citations=tuple(replace(c, item_id='not-in-scope') for c in card.citations))
    bad_offsets = replace(card, citations=tuple(replace(c, start=c.start + 1) for c in card.citations))
    bad_labels = replace(card, citations=tuple(replace(c, polarity=0 if c.polarity != 0 else 1) for c in card.citations))
    for bad in (foreign, bad_id, bad_offsets, bad_labels):
        rejected = build_packet(rows, 'why', selected_item_ids=['NW-0031'], cards=[bad])
        assert rejected.summaries == ()


def test_foreign_joined_predictions_and_stale_source_identity_are_rejected():
    rows = dev_rows('NW-0031', 'FDA-0005')
    foreign_prediction = replace(rows[0], prediction=rows[1].prediction)
    foreign_source = replace(rows[0], internal_record=rows[1].internal_record)
    for row in (foreign_prediction, foreign_source):
        with pytest.raises(ValueError, match='foreign'):
            build_packet([row], 'why')
    stale_hash = rows[0].internal_record.model_copy(update={'body_status': 'ok', 'text_sha256': '0' * 64})
    changed_item = rows[0].item.model_copy(update={'text_sha256': '0' * 64})
    with pytest.raises(ValueError, match='verified hash'):
        build_packet([replace(rows[0], item=changed_item, internal_record=stale_hash)], 'why')


@pytest.mark.parametrize('question', ['weather tomorrow?', 'Write a poem', 'What is the capital of France?',
    '明天天气怎么样？', '你好', 'Tagrisso明天天气怎么样？', 'random unrelated question', 'more information please'])
@pytest.mark.parametrize('intent', ['open', 'why'])
def test_selected_material_and_empty_tokens_never_bypass_question_matching(question, intent, monkeypatch):
    packet = build_packet(dev_rows('NW-0031', 'FDA-0005'), question, intent=intent, selected_item_ids=['NW-0031'])
    assert packet.status == 'insufficient' and not packet.excerpts
    assert not packet.candidate_predictions and not packet.summaries
    backend = ScopedLlamaBackend()
    monkeypatch.setattr(backend, 'complete', lambda *_: pytest.fail('No model call without a matched candidate'))
    answer = answer_question(packet, backend=backend)
    assert answer.model_status == 'not_requested' and not answer.excerpts


@pytest.mark.parametrize('question', ['What if I have more data?', 'How do I upload a larger safety dataset?',
    '如果我有更多数据怎么办？', '如何导入更多安全性数据？'])
def test_capability_questions_cannot_reach_clinical_retrieval_even_via_core_api(question, monkeypatch):
    packet = build_packet(dev_rows('NW-0031'), question, selected_item_ids=['NW-0031'])
    assert packet.status == 'capability' and not packet.excerpts and not packet.unknowns
    backend = ScopedLlamaBackend()
    monkeypatch.setattr(backend, 'complete', lambda *_: pytest.fail('Product help must not invoke the model'))
    assert answer_question(packet, backend=backend).model_status == 'not_requested'


@pytest.mark.parametrize('question', ['Which materials describe shorter administration time?',
    '哪些材料支持皮下给药时间缩短？'])
def test_clinical_query_matches_passage_instead_of_an_unrelated_selected_source(question):
    packet = build_packet(dev_rows('NW-0031', 'FDA-0005'), question, intent='open', selected_item_ids=['FDA-0005'])
    assert packet.excerpts and {e.item_id for e in packet.excerpts} == {'NW-0031'}
    if question.startswith('Which'):
        assert any(e.aspect == 'convenience' for e in packet.excerpts)
    else:
        # Route-only matching must expose the actual context rather than imply it occurs in the short quote.
        assert any(e.kind == 'source_context' and 'subcutaneous' in e.quote for e in packet.excerpts)
        for excerpt in packet.excerpts:
            if excerpt.kind == 'scored_aspect_quote':
                assert excerpt.context_match_terms == ('subcutaneous',)
                assert 'subcutaneous' in excerpt.matching_context
    assert not any(e.aspect in {'efficacy', 'safety'} for e in packet.excerpts)
    assert all(e.retrieval_basis and e.matched_terms for e in packet.excerpts)
    assert all('semantic relevance unverified' in e.retrieval_basis or e.context_match_terms for e in packet.excerpts)


def test_explicit_product_must_match_the_quoted_passage_not_another_product_in_the_document():
    a = dev_rows('FDA-0005')
    assert not build_packet(a, 'Rybrevant hepatotoxicity', intent='open', selected_item_ids=['FDA-0005']).excerpts
    both = dev_rows('NW-0031')
    assert both[0].item.product == 'both'
    tagrisso = build_packet(both, 'Tagrisso administration time', intent='open', selected_item_ids=['NW-0031'])
    assert not tagrisso.excerpts
    rybrevant = build_packet(both, 'Rybrevant shorter administration time', intent='open', selected_item_ids=['NW-0031'])
    assert rybrevant.excerpts and all('RYBREVANT' in e.quote.upper() or 'amivantamab' in e.quote.lower() for e in rybrevant.excerpts)
    lazcluze = build_packet(both, 'Lazcluze shorter administration time', intent='open', selected_item_ids=['NW-0031'])
    assert not any(e.kind == 'scored_aspect_quote' and e.aspect == 'convenience' for e in lazcluze.excerpts)
    assert all('LAZCLUZE' in e.quote.upper() or 'lazertinib' in e.quote.lower() for e in lazcluze.excerpts)


def test_source_id_with_an_aspect_is_a_narrow_review_not_an_unrestricted_lookup():
    packet = build_packet(dev_rows('NW-0031', 'FDA-0005'), 'NW-0031 safety', intent='open', selected_item_ids=['FDA-0005'])
    scored = [e for e in packet.excerpts if e.kind == 'scored_aspect_quote']
    assert scored and all(e.item_id == 'NW-0031' and e.aspect == 'safety' for e in scored)


@pytest.mark.parametrize('question', ['What safety evidence is recorded here?', '这条安全性评分的原文依据是什么？'])
def test_recognized_aspect_review_can_inspect_short_event_quotes_without_claiming_semantic_support(question):
    packet = build_packet(dev_rows('FDA-0005'), question, intent='open', selected_item_ids=['FDA-0005'])
    scored = [e for e in packet.excerpts if e.kind == 'scored_aspect_quote']
    assert len(scored) == 1 and scored[0].quote == 'Hepatotoxicity' and scored[0].aspect == 'safety'
    assert 'Selected-material review request' in scored[0].retrieval_basis


def test_all_non_generic_query_terms_are_required_and_rule_version_invalidates_old_answers(monkeypatch):
    rows = dev_rows('NW-0031')
    packet = build_packet(rows, 'shorter administration time', intent='open', selected_item_ids=['NW-0031'])
    assert packet.excerpts
    assert not build_packet(rows, 'shorter administration time unicorn', intent='open', selected_item_ids=['NW-0031']).excerpts
    monkeypatch.setattr('app.evidence_assistant._RETRIEVAL_VERSION', 'previous-rules')
    older = build_packet(rows, 'shorter administration time', intent='open', selected_item_ids=['NW-0031'])
    assert older.scope_hash != packet.scope_hash
