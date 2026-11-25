from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import time

from fastapi import FastAPI
from fastapi.testclient import TestClient
import numpy as np
import pandas as pd
import pytest
from pydantic import ValidationError

from invoice_benchmark.features import build_features
from invoice_benchmark.pair_features_v2 import build_pair_features
from procurement_desktop import live_invoice_model as engine, live_invoices as live


def record(identity='a', **changes):
    return {'transaction_id': identity, 'timestamp': '2024-01-01T12:00:00Z', 'buyer_id': 'buyer',
            'supplier_id': 'supplier', 'amount': 100., 'payment_terms_days': 30., 'supplier_bank_account': 'bank',
            'supplier_category': 'software', 'buyer_country': 'GB', **changes}


def complete(client, result):
    assert result.status_code == 200, result.text
    identity = result.json()['run_id']
    for _ in range(200):
        state = client.get(f'/api/operator/live-invoices/runs/{identity}').json()
        if state['status'] != 'running': break
        time.sleep(.025)
    assert state['status'] == 'completed', state
    return identity, state


@pytest.fixture
def client():
    app = FastAPI(); live.register(app)
    return TestClient(app)


def test_export_matches_original_native_scores_at_split_boundaries_and_unknown_categories():
    fixture = json.loads((Path(__file__).parent/'fixtures/live_invoice_parity.json').read_text(encoding='utf-8'))
    assert fixture['original_model_sha256'] == engine.load()[0]['original_model_sha256']
    values = engine.scores(pd.DataFrame(fixture['features']))
    np.testing.assert_allclose(values, fixture['scores'], rtol=0, atol=1e-12)
    assert np.array_equal(values >= engine.load()[0]['threshold'], np.array(fixture['scores']) >= engine.load()[0]['threshold'])


@pytest.mark.parametrize('changes', [
    {'timestamp': '2024-01-01'}, {'timestamp': 1704110400000}, {'timestamp': True}, {'timestamp': float('nan')},
    {'timestamp': '2024-01-01T00:00:00'}, {'transaction_id': ''}, {'buyer_id': 'x\x00y'},
    {'amount': float('inf')}, {'amount': True}, {'payment_terms_days': 9999}, {'buyer_country': ['GB']},
    {'fraud_injected': True}, {'fraud_topology': 'T2'}, {'score': .9},
])
def test_strict_input_rejects_labels_nonfinite_ambiguous_time_and_invalid_fields(changes):
    with pytest.raises(ValidationError): live.Batch(records=[record(**changes)])


def test_duplicate_ids_empty_and_over_limit_are_rejected():
    for records in ([], [record(), record()], [record()]*100001):
        with pytest.raises(ValidationError): live.Batch(records=records)


def test_past_only_ties_order_and_future_invariance():
    original = pd.DataFrame([record('a'), record('b', amount=100.1, timestamp='2024-01-02T12:00:00Z'),
                             record('tie', amount=200., timestamp='2024-01-02T12:00:00Z')])
    a = build_features(original).join(build_pair_features(original)[0])
    with_future = pd.concat([original, pd.DataFrame([record('future', amount=999., timestamp='2024-02-01T12:00:00Z')])], ignore_index=True)
    b = build_features(with_future).join(build_pair_features(with_future)[0])
    pd.testing.assert_frame_equal(a, b.loc[a.index])
    assert a.loc['b', 'edge_history_count'] == a.loc['tie', 'edge_history_count'] == 1
    shuffled = original.iloc[[2, 0, 1]]
    c = build_features(shuffled).join(build_pair_features(shuffled)[0])
    pd.testing.assert_frame_equal(a, c.loc[a.index])


def test_live_upload_recomputes_scores_refs_and_sensitivity_without_fake_accuracy(client):
    source = [record('first'), record('next', timestamp='2024-01-02T12:00:00Z', amount=100.05)]
    before = deepcopy(source)
    identity, state = complete(client, client.post('/api/operator/live-invoices/runs', json={'records': source}))
    assert source == before and state['summary']['metrics'] is None
    assert state['summary']['records'] == 2 and state['summary']['cold_start'] == 1
    detail = client.get(f'/api/operator/live-invoices/runs/{identity}/record', params={'record_id': 'next'}).json()
    assert len(detail['features']) == 74 and detail['source_label'] is None
    assert detail['run_id'] == identity and detail['input_sha256'] == state['summary']['input_sha256']
    assert detail['model_sha256'] == state['summary']['model_sha256']
    assert [r['transaction_id'] for r in detail['references']] == ['first']
    assert detail['references'][0]['timestamp'] < detail['record']['timestamp']
    features = pd.DataFrame([detail['features']]); expected = float(engine.scores(features)[0])
    assert expected == detail['score']
    for entry in detail['sensitivity']:
        changed = features.copy(); changed[entry['feature']] = entry['baseline']
        assert float(engine.scores(changed)[0]) == pytest.approx(entry['score_if_baseline'], abs=1e-12)
        assert expected-entry['score_if_baseline'] == pytest.approx(entry['score_difference'], abs=1e-12)
    rows = client.get(f'/api/operator/live-invoices/runs/{identity}/rows', params={'limit': 1, 'offset': 1}).json()
    assert rows['total'] == 2 and [r['id'] for r in rows['rows']] == ['next']
    assert client.get(f'/api/operator/live-invoices/runs/{identity}/record', params={'record_id': 'missing'}).status_code == 404
    export = client.get(f'/api/operator/live-invoices/runs/{identity}/export').json()
    canonical = json.dumps(export['records'], ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()
    assert sha256(canonical).hexdigest() == state['summary']['input_sha256']
    assert len(export['rows']) == 2 and all(r['outcome'] is None for r in export['rows'])
    assert client.get(f'/api/operator/live-invoices/runs/{identity}/rows?kind=fn').status_code == 422
    identity2, _ = complete(client, client.post('/api/operator/live-invoices/runs', json={'records': [record('fresh')]}))
    assert identity2 != identity and client.get(f'/api/operator/live-invoices/runs/{identity}').status_code == 404


def test_null_observations_are_flagged_and_score_remains_finite(client):
    r = record(amount=None, payment_terms_days=None, buyer_id=None, supplier_id=None,
               supplier_bank_account=None, supplier_category=None, buyer_country=None)
    identity, _ = complete(client, client.post('/api/operator/live-invoices/runs', json={'records': [r]}))
    value = client.get(f'/api/operator/live-invoices/runs/{identity}/record', params={'record_id': 'a'}).json()
    assert value['features']['amount_missing'] == value['features']['buyer_missing'] == 1
    assert np.isfinite(value['score']) and not value['references']


def test_pin_failure_blocks_new_runs_without_any_fit(client, monkeypatch):
    monkeypatch.setattr(live, 'DEMO_MANIFEST_SHA256', '0'*64)
    assert client.get('/api/operator/live-invoices').json()['state'] == 'unavailable'
    assert client.post('/api/operator/live-invoices/demo-runs', json={}).status_code == 503


def test_numeric_overflow_abstains_and_never_exposes_old_metrics(client):
    old, _ = complete(client, client.post('/api/operator/live-invoices/runs', json={'records': [record('old')]}))
    result = client.post('/api/operator/live-invoices/runs', json={'records': [record('tiny', amount=1e-308),
        record('huge', amount=1e12, timestamp='2024-01-02T12:00:00Z')]})
    assert result.status_code == 200
    identity = result.json()['run_id']
    for _ in range(200):
        state = client.get(f'/api/operator/live-invoices/runs/{identity}').json()
        if state['status'] != 'running': break
        time.sleep(.025)
    assert state['status'] == 'failed' and 'summary' not in state
    assert client.get(f'/api/operator/live-invoices/runs/{identity}/rows').status_code == 409
    assert client.get(f'/api/operator/live-invoices/runs/{identity}/export').status_code == 409
    assert client.get(f'/api/operator/live-invoices/runs/{old}').status_code == 404


def test_busy_requests_and_unknown_rows_filters_do_not_start_extra_work(client):
    runs = client.app.state.live_invoice_runs
    runs.job = {'state': {'run_id': '11111111-1111-1111-1111-111111111111', 'status': 'running'}}
    assert client.post('/api/operator/live-invoices/demo-runs', json={}).status_code == 429
    assert client.get('/api/operator/live-invoices/runs/11111111-1111-1111-1111-111111111111/rows').status_code == 409
    assert client.get('/api/operator/live-invoices/runs/11111111-1111-1111-1111-111111111111/rows?kind=bad').status_code == 422
