from copy import deepcopy
import json

from fastapi.testclient import TestClient
import pytest

from procurement_desktop import dataset_demo as demo
from procurement_desktop.app import create_app


def trace(category=demo.AFTER, events=None):
    return {'case_id': 'TEST', 'item_category': category, 'goods_receipt_required': True,
        'events': [{'event_id': f'TEST:{i}', 'activity': a, 'timestamp': t, 'source_order': i}
                   for i, (a, t) in enumerate(events or [(demo.PO, '2018-01-01T00:00:00+00:00'),
                       (demo.IR, '2018-01-02T00:00:00+00:00'), (demo.GR, '2018-01-04T00:00:00+00:00'),
                       (demo.CI, '2018-01-05T00:00:00+00:00')])]}


def test_live_results_are_repeatable_and_each_finding_has_source_events():
    data = demo.catalog()
    first, second = demo.analyze_sample(), demo.analyze_sample()
    assert data['counts'] == {'cases': 87, 'events': 2082, 'purchase_documents': 73}
    assert first['run_id'] != second['run_id']
    assert first['analysis_sha256'] == second['analysis_sha256']
    assert sum(first['counts'][k] for k in ('candidates', 'no_signal', 'excluded')) == 87
    assert first['counts']['candidates'] > 0 and first['counts']['no_signal'] == 48 and first['counts']['excluded'] == 12
    source = {c['case_id']: c for c in data['cases']}
    for row in first['rows']:
        ids = {e['event_id'] for e in source[row['case_id']]['events']}
        for f in row['findings']:
            assert f['facts'] and f['expected'] and f['explanation'] and f['alternative']
            assert set(f['evidence_ids']) <= ids
            assert set(f['focus_event_ids']) <= set(f['evidence_ids'])
    assert first['legal_violation_confirmed'] is first['fraud_confirmed'] is False


def test_observed_times_change_finding_and_equal_times_are_not_early():
    case = trace()
    result = demo.analyze_case(case)
    assert [f['control'] for f in result['findings']] == ['invoice_before_receipt']
    assert result['findings'][0]['facts'][-1]['value'] == 2
    case['events'][2]['timestamp'] = case['events'][1]['timestamp']
    assert demo.analyze_case(case)['status'] == 'no_signal'


def test_flow_and_rework_exceptions_do_not_produce_false_anomalies():
    assert demo.analyze_case(trace(demo.BEFORE))['status'] == 'no_signal'
    assert demo.analyze_case(trace(demo.TWO))['status'] == 'no_signal'
    case = trace()
    case['events'].append({'event_id': 'TEST:9', 'activity': 'Cancel Goods Receipt',
        'timestamp': '2018-01-06T00:00:00+00:00', 'source_order': 9})
    result = demo.analyze_case(case)
    assert result['status'] == 'excluded' and result['findings'] == [] and result['evaluated_controls'] == []


def test_millisecond_gap_is_not_reported_as_zero_days():
    case = trace(demo.TWO, [(demo.PO, '2018-01-01T00:00:00Z'),
        (demo.CI, '2018-01-02T00:00:00.000Z'), (demo.IR, '2018-01-02T00:00:00.001Z')])
    finding = demo.analyze_case(case)['findings'][0]
    assert finding['control'] == 'clear_before_invoice'
    assert finding['facts'][-1] == {'label': 'Zaman farkı (saniye)', 'value': 0.001}
    assert '0.001 saniye' in finding['observation'] and '0.00 gün' not in finding['observation']
    assert finding['focus_event_ids'] == ['TEST:1', 'TEST:2']


def test_missing_event_uses_entire_history_but_focuses_only_closing_events():
    case = trace(events=[(demo.PO, '2018-01-01T00:00:00Z'),
        (demo.IR, '2018-01-02T00:00:00Z'), (demo.CI, '2018-01-03T00:00:00Z')])
    finding = demo.analyze_case(case)['findings'][0]
    assert finding['control'] == 'clear_without_receipt'
    assert finding['evidence_ids'] == ['TEST:0', 'TEST:1', 'TEST:2']
    assert finding['focus_event_ids'] == ['TEST:2']
    assert finding['facts'][-1]['value'] == 3


def test_equal_instants_with_different_offsets_do_not_trigger_early_control():
    case = trace(demo.TWO, [(demo.PO, '2018-01-01T00:00:00Z'),
        (demo.CI, '2018-01-02T03:00:00+03:00'), (demo.IR, '2018-01-02T00:00:00Z')])
    assert demo.analyze_case(case)['status'] == 'no_signal'


def test_subset_is_recomputed_and_invalid_selections_are_rejected():
    selected = demo.catalog()['cases'][0]['case_id']
    result = demo.analyze_sample([selected])
    assert result['counts']['cases'] == 1 and result['case_ids'] == [selected]
    for ids in ([], [selected, selected], ['unknown']):
        with pytest.raises(ValueError):
            demo.analyze_sample(ids)


def test_sample_tampering_fails_closed(monkeypatch, tmp_path):
    path = tmp_path / 'sample.json'
    data = deepcopy(demo.load_sample())
    data['cases'][0]['events'][0]['timestamp'] = '2026-01-01'
    path.write_text(json.dumps(data), encoding='utf-8')
    monkeypatch.setattr(demo, 'SAMPLE_PATH', path)
    with pytest.raises(ValueError, match='integrity'):
        demo.catalog()


def test_endpoints_need_no_research_files_and_create_no_user_records(tmp_path):
    client = TestClient(create_app(folder=tmp_path / 'records'))
    data = client.get('/api/operator/dataset-demo')
    assert data.status_code == 200
    assert data.json()['provenance']['kind'] == 'real_public'
    result = client.post('/api/operator/dataset-demo/analyze', json={})
    assert result.status_code == 200 and result.json()['counts']['cases'] == 87
    assert client.post('/api/operator/dataset-demo/analyze', json={'case_ids': ['unknown']}).status_code == 422
    assert client.get('/api/operator/cases').json()['total'] == 0


def test_all_sample_controls_match_existing_research_engine():
    pd = pytest.importorskip('pandas')
    pytest.importorskip('pyarrow')
    from procurement.analysis import extract, RULES
    cases, events = [], []
    for c in demo.load_sample()['cases']:
        cases.append({k: v for k, v in c.items() if k != 'events'})
        events.extend({**e, 'case_id': c['case_id'], 'cumulative_net': 0.0} for e in c['events'])
    frame = pd.DataFrame(events)
    frame['timestamp'] = pd.to_datetime(frame.timestamp, utc=True, format='mixed')
    expected, _ = extract(pd.DataFrame(cases), frame)
    actual = {r['case_id']: r for r in demo.analyze_sample()['rows']}
    for _, row in expected.iterrows():
        found = {f['control'] for f in actual[row.case_id]['findings']}
        assert found == {code for code in RULES if row[code]}
        assert (actual[row.case_id]['status'] != 'excluded') == bool(row.control_eligible)


def test_release_contains_attributed_sample_and_build_identity_covers_it(tmp_path):
    from procurement_desktop import build_id
    from research_tools.build_local_release import copy_public_samples
    manifest = copy_public_samples(tmp_path)
    sample = tmp_path / manifest[0]['path']
    assert sample.read_bytes() == demo.SAMPLE_PATH.read_bytes()
    assert (sample.parent / 'README.md').is_file()
    before = build_id(tmp_path)
    sample.write_bytes(sample.read_bytes() + b' ')
    assert build_id(tmp_path) != before
