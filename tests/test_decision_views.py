"""Presentation safeguards use only existing development materials and labels."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

import altair as alt
import pytest

from app.data import assemble_ui_data
from app.decision_views import (
    EVENT_SUPPORT, TIME_PRESETS, aggregation_rules, applicability_checks,
    compact_card, coverage_rows, coverage_spec, judgment_basis,
    publication_timeline_rows, publication_timeline_spec, source_provenance,
    speaker_faceted_spec, time_window, topic_basis,
)
from cards.cards import generate_cards
from cards.trends import aggregate_trends
from cite import validate_quote
from s2d.models import ASPECTS, Item, Prediction

ROOT = Path(__file__).resolve().parents[1]


def dev_rows():
    raw = [json.loads(line) for line in (ROOT / 'data/dev_subset.jsonl').read_text().splitlines()]
    return assemble_ui_data([Item.model_validate(r) for r in raw],
                            [Prediction.model_validate({k: r[k] for k in ('item_id', 'signal_type', 'actionable', *ASPECTS)})
                             for r in raw]).records


def cited_row(source=None):
    return next(r for r in dev_rows() if (source is None or r.item.source == source)
                and any((v := getattr(r.prediction, a)) is not None
                        and validate_quote(r.internal_record, v.span).ok for a in ASPECTS))


def joined_copy(row, *, item_updates=None, prediction_updates=None):
    item = row.item.model_copy(update=item_updates or {})
    prediction = row.prediction.model_copy(update={'item_id': item.item_id, **(prediction_updates or {})})
    return assemble_ui_data([item], [prediction]).records[0]


def test_judgment_separates_matching_labels_and_actionability_without_fabricated_reasoning():
    row = cited_row()
    original = row.prediction.model_dump()
    result = judgment_basis(row)
    assert result['original_classification'] == original
    assert result['aspect_quote_count'] > 0
    assert result['event_support'] == EVENT_SUPPORT
    assert result['original_rationale'] == 'Not separately saved in the original run'
    assert 'not an original model rationale' in result['explanation_origin']
    for aspect in result['aspect_judgments']:
        if aspect['match_status'] == 'valid':
            assert row.item.text[aspect['start']:aspect['end']] == aspect['quote']
            assert aspect['quote'] == aspect['original_span']
            assert aspect['quote'] in aspect['context']
        assert aspect['classification_status'] == 'Model classification · needs review'
        assert aspect['attribution_basis']
    assert row.prediction.model_dump() == original


def test_actionable_yes_with_no_aspect_quote_is_only_a_model_candidate():
    row = cited_row('news')
    no_quotes = joined_copy(row, prediction_updates={**{a: None for a in ASPECTS}, 'actionable': 'yes'})
    result = judgment_basis(no_quotes)
    assert result['actionability_status'] == 'Model candidate · needs review'
    assert result['aspect_quote_status'] == 'No valid aspect quotation'
    assert result['event_support'] == 'Not separately captured in original run'
    assert result['original_classification']['actionable'] == 'yes'
    assert 'Aspect quotations do not prove actionability' in result['event_support_boundary']


def test_coverage_and_trends_use_the_same_selected_voices_without_relabeling():
    from app.workbench import speaker_view
    row = cited_row()
    aspect = next(a for a in ASPECTS if getattr(row.prediction, a) is not None
                  and validate_quote(row.internal_record, getattr(row.prediction, a).span).ok)
    other = next(a for a in ASPECTS if a != aspect)
    value = getattr(row.prediction, aspect)
    prediction = {a: None for a in ASPECTS}
    prediction.update({aspect:value.model_copy(update={"speaker":"hcp"}),
                       other:value.model_copy(update={"speaker":"patient"})})
    mixed = joined_copy(row, prediction_updates=prediction)
    before = mixed.prediction.model_dump()
    cells = coverage_rows([mixed], speakers=["hcp"])
    points = aggregate_trends([mixed.internal_record], speaker_view([mixed.prediction], ["hcp"]), time_grain="week").points
    counts = {(c["product_key"], c["aspect_key"]):c["count"] for c in cells}
    assert counts[(mixed.item.product, aspect)] == 1
    assert counts[(mixed.item.product, other)] == 0
    assert sum(c["count"] for c in cells) == sum(p.sample_count for p in points) == 1
    assert mixed.prediction.model_dump() == before


def test_later_attachment_must_fit_the_saved_product_window_topic_and_voice():
    from app.workspace_ui import _matches_saved_scope
    from app.workbench import PRODUCTS, SOURCE_LABELS
    from s2d.models import SPEAKERS
    row = cited_row()
    scope = {"products":list(PRODUCTS), "sources":list(SOURCE_LABELS), "speakers":list(SPEAKERS),
             "dates":[row.item.published[:10], row.item.published[:10]], "reading_list":"all", "search":""}
    assert _matches_saved_scope(row, scope)
    assert not _matches_saved_scope(row, {})
    assert not _matches_saved_scope(row, {**scope,"products":[]})
    assert not _matches_saved_scope(row, {**scope,"sources":[]})
    assert not _matches_saved_scope(row, {**scope,"speakers":[]})
    assert not _matches_saved_scope(row, {**scope,"dates":["1900-01-01","1900-01-02"]})
    assert not _matches_saved_scope(row, {**scope,"reading_list":"unknown"})
    assert not _matches_saved_scope(row, {**scope,"search":"no such local text 748ed9"})


def test_regulatory_event_news_channel_and_unverified_speaker_are_independent_dimensions():
    row = cited_row('news')
    row = joined_copy(row, prediction_updates={'signal_type': 'regulatory'})
    summary = compact_card(row)
    assert summary['event_type'] == 'Regulatory update'
    assert summary['source_type'] == 'News headline / snippet'
    assert summary['speaker_status'] == 'Unknown / unverified'
    assert summary['quote_count'] > 0
    assert len(summary['summary']) <= 180
    assert len(summary['headline']) <= 145
    assert 'Briefing applicability unknown' in summary['limitation_tags']


def test_source_integrity_does_not_turn_missing_or_hash_mismatched_body_into_evidence():
    row = cited_row()
    missing = joined_copy(row, item_updates={'text': None})
    corrupt = joined_copy(row, item_updates={'text_sha256': '0' * 64})
    for changed in (missing, corrupt):
        result = judgment_basis(changed)
        assert result['aspect_quote_count'] == 0
        assert all(a['quote'] is None and a['context'] is None for a in result['aspect_judgments'])
        assert all(a['match_status'] == 'unverifiable' for a in result['aspect_judgments'])
    assert source_provenance(missing)['actual_text_sha256'] is None
    assert source_provenance(corrupt)['actual_text_sha256'] != source_provenance(corrupt)['expected_text_sha256']


def test_applicability_is_not_inferred_from_country_population_or_route_mentions():
    row = cited_row('news')
    checks = applicability_checks(row)
    assert [c['key'] for c in checks] == ['geography', 'population', 'treatment_line', 'route']
    assert all(c['status'] == 'Unknown' and c['evidence'] is None for c in checks)
    assert all('analyst confirmation required' in c['reason'] for c in checks)


def test_acquisition_date_requires_documented_provenance_and_never_uses_publication_or_mtime():
    row = cited_row()
    result = source_provenance(row, snapshot_path='data/local-snapshot.jsonl')
    assert result['published_at'] == row.item.published
    assert result['acquired_at'] is None
    assert result['snapshot_path'] == 'data/local-snapshot.jsonl'
    assert result['actual_text_sha256'] == hashlib.sha256(row.item.text.encode()).hexdigest()
    assert source_provenance(row, acquired_at=row.item.published)['acquired_at'] is None
    # Explicit metadata is caller-supplied, as it would be from a hash-bound receipt.
    explicit = source_provenance(row, acquired_at=row.item.published, acquisition_basis='Development test receipt')
    assert explicit['acquired_at'] == row.item.published
    assert explicit['acquisition_basis'] == 'Development test receipt'


def test_coverage_counts_deduplicated_materials_and_preserves_both_group():
    row = cited_row()
    copy = joined_copy(row, item_updates={'item_id': row.item_id + '-COPY'})
    both = joined_copy(row, item_updates={'item_id': row.item_id + '-BOTH', 'product': 'both',
                                         'source_id': row.item.source_id + '-BOTH',
                                         'text_sha256': row.item.text_sha256})
    # A different source channel with the same text is intentionally a distinct
    # source material, exposing why material counts are not independent studies.
    other_source = 'news' if row.item.source != 'news' else 'press_release'
    both = joined_copy(both, item_updates={'source': other_source})
    original = row.prediction.model_dump()
    cells = coverage_rows([row, copy, both])
    assert len(cells) == 15
    nonzero = [c for c in cells if c['count']]
    assert nonzero
    assert all(c['count'] == 1 for c in nonzero)
    assert {c['product_key'] for c in nonzero} == {row.item.product, 'both'}
    assert all(c['cell_id'] == f"{c['product_key']}|{c['aspect_key']}" for c in cells)
    assert row.prediction.model_dump() == original
    assert all(c['count'] == 0 for c in coverage_rows([row, row]))


def test_coverage_rejects_non_exact_quotes_without_hiding_empty_cells():
    row = cited_row()
    bad = joined_copy(row, item_updates={'text_sha256': '0' * 64})
    cells = coverage_rows([bad])
    assert len(cells) == 15 and all(c['count'] == 0 for c in cells)
    spec = coverage_spec(cells)
    alt.Chart.from_dict(spec).to_dict(validate=True)
    assert spec['title']['text'] == 'Evidence coverage'
    assert spec['layer'][0]['encoding']['color']['field'] == 'count'
    assert spec['layer'][0]['params'][0]['select']['fields'] == ['cell_id']


def test_coverage_selection_compiles_once_in_the_installed_browser_runtime():
    """Schema-valid layered specs can still fail when the browser parses Vega.

    Reuse Streamlit's bundled compiler and parser, without a new JS dependency.
    Node is optional for Python-only machines; this check runs where available.
    """
    import streamlit

    node = shutil.which('node')
    if node is None:
        pytest.skip('Node is needed to exercise Streamlit\'s bundled browser compiler')
    bundles = list((Path(streamlit.__file__).parent / 'static/static/js').glob('embed.*.js'))
    if len(bundles) != 1:
        pytest.skip('The installed Streamlit distribution does not expose its embed bundle')
    cells = coverage_rows([cited_row()])
    spec = coverage_spec(cells)
    # Move the parameter back to the layer root to prove the former failure,
    # then test the production spec in exactly the same compiled runtime.
    old = json.loads(json.dumps(spec))
    old['params'] = old['layer'][0].pop('params')
    script = r'''
import fs from 'node:fs';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
const filename=process.argv[1];
let code=fs.readFileSync(filename,'utf8');
const compiler=code.match(/compile:\(\)=>([\w$]+)/)?.[1];
const parser=code.match(/parse:\(\)=>([\w$]+)/)?.[1];
if(!compiler||!parser) throw Error('Cannot locate the bundled Vega compiler and parser');
code=code.replace(/from"\.\/([^\"]+)"/g,(_,file)=>'from"'+pathToFileURL(path.join(path.dirname(filename),file)).href+'"');
code+='\nexport {'+compiler+' as coverageCompile,'+parser+' as coverageParse};';
const runtime=await import('data:text/javascript;base64,'+Buffer.from(code).toString('base64'));
const specs=JSON.parse(fs.readFileSync(0,'utf8'));
const result=specs.map(spec=>{
  const compiled=runtime.coverageCompile(spec).spec;
  const names=compiled.signals.filter(s=>s.name.startsWith('coverage_pick')).map(s=>s.name);
  let error=null;
  try {runtime.coverageParse(compiled);} catch(failure) {error=failure.message;}
  return {names,error};
});
console.log(JSON.stringify(result));
'''
    completed = subprocess.run([node, '--input-type=module', '-e', script, str(bundles[0])],
        input=json.dumps([old, spec]), text=True, capture_output=True, timeout=15, check=True)
    before, after = json.loads(completed.stdout)
    assert 'Duplicate signal name' in before['error']
    assert after['error'] is None
    assert len(after['names']) == len(set(after['names']))
    assert after['names'].count('coverage_pick_tuple') == 1
    assert spec['data']['values'] == cells
    assert spec['layer'][0]['name'] == 'coverage_cells'


def test_facets_preserve_fixed_scale_colors_sparse_markers_and_evidence_selection():
    rows = dev_rows()
    report = aggregate_trends([r.internal_record for r in rows], [r.prediction for r in rows], time_grain='week')
    spec = speaker_faceted_spec(report.points, panel_width=420)
    alt.Chart.from_dict(spec).to_dict(validate=True)
    assert spec['facet']['row']['field'] == 'speaker'
    assert spec['spec']['width'] == 420
    assert 'autosize' not in spec
    assert spec['spec']['encoding']['y']['scale']['domain'] == [-2, 2]
    assert spec['spec']['encoding']['fillOpacity']['condition']['test'] == 'datum.n < 3'
    assert spec['params'][0]['name'] == 'evidence_pick'
    assert spec['params'][0]['select']['fields'] == ['point_id']
    assert spec['spec']['mark']['type'] == 'point'  # no bridge across missing periods
    assert all(r['point_id'] for r in spec['data']['values'])
    assert speaker_faceted_spec([], panel_width=420)['spec']['encoding']['color']['scale'] == spec['spec']['encoding']['color']['scale']


def test_publication_timeline_uses_metadata_dates_and_never_infers_event_occurrence_or_causality():
    rows = dev_rows()
    values = publication_timeline_rows(rows)
    by_id = {r.item_id: r for r in rows}
    assert values
    for value in values:
        original = by_id[value['publication_id']]
        assert value['published_at'] == original.item.published
        assert value['signal_type'] == original.prediction.signal_type
        assert 'event occurrence date unverified' in value['date_basis']
        assert 'event_date' not in value
    spec = publication_timeline_spec(rows)
    alt.Chart.from_dict(spec).to_dict(validate=True)
    assert spec['title']['text'] == 'Source publication timeline'
    assert spec['params'][0]['select']['fields'] == ['publication_id']
    assert not publication_timeline_rows([joined_copy(rows[0], item_updates={'published': None})])


def test_time_presets_anchor_to_snapshot_cutoff_and_preserve_exact_day_counts():
    from datetime import timedelta
    rows = dev_rows()
    first, cutoff = time_window(rows, 'Full snapshot')
    assert cutoff.isoformat() == max(r.item.published for r in rows if r.item.published)
    assert first.isoformat() == min(r.item.published for r in rows if r.item.published)
    for preset in TIME_PRESETS[:-1]:
        start, end = time_window(rows, preset)
        days = int(preset.split()[1]) * 7
        assert end == cutoff and start == max(first, cutoff - timedelta(days=days - 1))
    assert time_window([joined_copy(rows[0], item_updates={'published': None})]) == (None, None)
    assert time_window([joined_copy(rows[0], item_updates={'published': '2026-99-99'})]) == (None, None)
    with pytest.raises(ValueError, match='Unknown time preset'):
        time_window(rows, 'Today')


def test_topic_gate_trace_retains_candidates_separately_from_quoted_summary():
    rows = dev_rows()
    cards = generate_cards([r.internal_record for r in rows], [r.prediction for r in rows]).cards
    result = topic_basis(rows, 'delivery', cards=cards)
    assert set(result['included_ids']) <= set(result['candidate_ids'])
    assert len(result['membership']) == len(rows)
    assert result['required_aspect'] == 'convenience'
    assert 'not independent studies' in result['deduplication_limit']
    assert 'keyword' in aggregation_rules()['candidate_rule']
    assert result['event_support'] == EVENT_SUPPORT
    assert all(m['status'] == 'Included in topic summary' for m in result['membership']
               if m['item_id'] in result['included_ids'])
