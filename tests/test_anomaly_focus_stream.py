"""Live stream path: online features equal the batch pipeline; replay equals the locked test."""
import time

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from anomaly_focus.data import FEATURES, RAW, V, add_features
from anomaly_focus.model import STATE_DIR
from anomaly_focus.stream import PastFeatures, StreamManager, parse_upload, rates

TRAINED = (STATE_DIR / 'state.json').is_file() and RAW.is_file()


def synthetic(n=900, seed=1):
    rng = np.random.default_rng(seed)
    frame = pd.DataFrame(rng.normal(size=(n, 28)), columns=V)
    frame['Time'] = np.sort(rng.integers(0, 9000, n)).astype(float)
    frame['Amount'] = np.round(rng.choice([1.0, 9.99, 25.0], n) * rng.integers(1, 4, n), 2)
    frame['Class'] = (rng.random(n) < 0.03).astype(int)
    frame.insert(0, 'tx_id', np.arange(n))
    return frame


@pytest.mark.parametrize('sizes', [[1] * 40 + [860], [7, 333, 1, 559], [900]])
def test_online_features_equal_batch_features_for_any_batching(sizes):
    frame = synthetic()
    batch = add_features(frame, scale_rows=150, window=60, horizon=500, batch=13)
    scale = batch.attrs['scale']
    engine = PastFeatures(scale['mu'], scale['sd'], window=60, horizon=500)
    parts = []; start = 0
    for size in sizes:
        part = frame.iloc[start:start + size]; start += size
        parts.append(engine.push(part['Time'].to_numpy(), part[V].to_numpy(np.float64), part['Amount'].to_numpy(np.float64)))
    online = np.vstack(parts)
    expected = batch[FEATURES].to_numpy(np.float32)
    assert online.shape == expected.shape
    np.testing.assert_array_equal(online, expected)  # bit-exact, NaN positions included


def test_online_engine_refuses_out_of_order_time():
    frame = synthetic(50)
    scale = add_features(frame, scale_rows=20).attrs['scale']
    engine = PastFeatures(scale['mu'], scale['sd'])
    engine.push(frame['Time'].to_numpy()[10:], frame[V].to_numpy()[10:], frame['Amount'].to_numpy()[10:])
    with pytest.raises(ValueError):
        engine.push(frame['Time'].to_numpy()[:10], frame[V].to_numpy()[:10], frame['Amount'].to_numpy()[:10])


def test_upload_validation_and_order():
    frame = synthetic(30).drop(columns='tx_id').iloc[::-1]
    parsed = parse_upload(frame.to_csv(index=False).encode())
    assert parsed['labelled'] and list(parsed['frame']['Time']) == sorted(frame['Time'])
    with pytest.raises(ValueError, match='Eksik'):
        parse_upload(frame.drop(columns=['V7']).to_csv(index=False).encode())
    bad = frame.copy(); bad['Class'] = 2
    with pytest.raises(ValueError, match='Class'):
        parse_upload(bad.to_csv(index=False).encode())
    unlabelled = parse_upload(frame.drop(columns=['Class']).to_csv(index=False).encode())
    assert unlabelled['labelled'] is False


def test_upload_rejects_fractional_ids_and_duplicate_columns():
    frame = synthetic(10)
    bad = frame.astype({'tx_id': float}); bad.loc[0, 'tx_id'] = 1.5
    with pytest.raises(ValueError, match='tx_id'):
        parse_upload(bad.to_csv(index=False).encode())
    text = frame.to_csv(index=False).replace('Time', 'Time ', 1).replace('V1,', 'Time,', 1)
    with pytest.raises(ValueError, match='sütun'):
        parse_upload(text.encode())


def test_rates_handle_empty_counts():
    assert rates({'tp': 0, 'fp': 0, 'fn': 0, 'tn': 5})['precision'] is None
    assert rates({'tp': 0, 'fp': 2, 'fn': 3, 'tn': 5})['f1'] == 0.0
    r = rates({'tp': 3, 'fp': 1, 'fn': 1, 'tn': 5})
    assert r['precision'] == 0.75 and r['recall'] == 0.75 and r['flagged'] == 4


def wait(manager, sid, seconds=240):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        status = manager.status(sid, after=10**9)
        if status['state'] in ('done', 'failed', 'stopped'):
            return status
        time.sleep(0.5)
    raise AssertionError('stream did not finish')


@pytest.mark.skipif(not TRAINED, reason='focus model or raw data missing on this machine')
def test_replay_reproduces_locked_test_exactly(tmp_path):
    import json
    import shutil
    from anomaly_focus.stream import replay_source
    for name in ('state.json', 'frame.npz', 'feature_scale.json'):
        if (STATE_DIR / name).is_file():
            shutil.copy(STATE_DIR / name, tmp_path / name)
    manager = StreamManager(state_dir=tmp_path)
    session = manager.start(replay_source(), 0)
    status = wait(manager, session.id)
    assert status['state'] == 'done', status['error']
    check = status['summary']['locked_test_check']
    assert check['equal'] and check['tier_mismatches'] == 0
    locked = json.loads((STATE_DIR / 'state.json').read_text(encoding='utf-8'))['test']
    for tier in ('high', 'review'):
        for key in ('tp', 'fp', 'fn', 'tn'):
            assert status['tiers'][tier][key] == locked[tier][key]
    assert abs(status['summary']['average_precision'] - locked['average_precision']) < 1e-9
    assert list((tmp_path / 'stream_runs').glob('*.json'))


@pytest.mark.skipif(not TRAINED, reason='focus model or raw data missing on this machine')
def test_stream_api_upload_case_and_refusals(tmp_path_factory):
    from procurement_desktop.app import create_app
    client = TestClient(create_app(folder=tmp_path_factory.mktemp('stream-store')))
    sample = client.get('/api/focus/stream/sample.csv', params={'limit': 3000})
    assert sample.status_code == 200 and sample.text.startswith('tx_id,Time,V1')
    started = client.post('/api/focus/stream/upload', params={'speed': 0},
                          files={'file': ('ornek.csv', sample.content, 'text/csv')})
    assert started.status_code == 200, started.text
    sid = started.json()['id']
    deadline = time.monotonic() + 120
    while (status := client.get(f'/api/focus/stream/{sid}').json())['state'] not in ('done', 'failed', 'stopped'):
        assert time.monotonic() < deadline
        time.sleep(0.3)
    assert status['state'] == 'done' and status['processed'] == 3000
    assert status['history_rows'] > 0 and status['excluded_training_rows'] == 0
    if status['alerts']:
        case = status['alerts'][0]['case_id']
        detail = client.get(f'/api/focus/stream/{sid}/cases/{case}').json()
        assert detail['pack']['case_id'] == case and detail['pack']['factors'][0]['id'] == 'F1'
    assert client.get(f'/api/focus/stream/{sid}/cases/TX-999999').status_code == 404
    assert client.get('/api/focus/stream/nope').status_code == 404
    bad = client.post('/api/focus/stream/upload', files={'file': ('x.csv', b'a,b\n1,2\n', 'text/csv')})
    assert bad.status_code == 422
    assert client.get('/api/focus/stream/latest').json()['live']['id'] == sid


@pytest.mark.skipif(not TRAINED, reason='focus model or raw data missing on this machine')
def test_pack_with_missing_past_features_is_valid_json():
    import json
    from anomaly_focus.evidence import focus
    f = focus()
    row = f.cut + 10
    x = f.x[row].copy()
    for name in ('prev_nn1', 'prev_nn5'):
        x[FEATURES.index(name)] = np.nan
    from anomaly_focus.stream import scorer
    margin = float(scorer().margin(x[None])[0])
    pack = f.pack_of('TX-000001', 1, x, margin, float(f.amount[row]), float(f.time[row]))
    json.dumps(pack, allow_nan=False)  # raises on NaN


@pytest.mark.skipif(not TRAINED, reason='focus model or raw data missing on this machine')
def test_training_rows_in_upload_are_not_explained_and_neighbours_respect_time(tmp_path_factory):
    from anomaly_focus.evidence import focus
    from anomaly_focus.stream import development
    from procurement_desktop.app import create_app
    frame, cut = development()
    f = focus()
    early = f.neighbours_of(f.x[cut - 1], before=float(f.time[5000]))
    assert all(f.position[n['tx_id']] < 5000 for n in early['nearest_known_frauds'])
    client = TestClient(create_app(folder=tmp_path_factory.mktemp('stream-train')))
    part = frame.iloc[cut - 1500:cut + 500].drop(columns=['tx_id'])
    part = pd.concat([part, frame[frame['Class'] == 1].iloc[-120:-100].drop(columns=['tx_id'])]).sort_values('Time')
    started = client.post('/api/focus/stream/upload', params={'speed': 0},
                          files={'file': ('karisik.csv', part.to_csv(index=False).encode(), 'text/csv')}).json()
    deadline = time.monotonic() + 120
    while (status := client.get(f"/api/focus/stream/{started['id']}").json())['state'] not in ('done', 'failed', 'stopped'):
        assert time.monotonic() < deadline
        time.sleep(0.3)
    assert status['state'] == 'done' and status['excluded_training_rows'] >= 1500
    trained = [a for a in status['alerts'] if a['seen_in_training']]
    assert trained  # the added development frauds are alerted, so the refusal is exercised
    for alert in trained[:3]:
        assert client.get(f"/api/focus/stream/{started['id']}/cases/{alert['case_id']}").status_code == 404
