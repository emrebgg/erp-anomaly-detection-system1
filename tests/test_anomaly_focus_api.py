import pytest
from fastapi.testclient import TestClient

from anomaly_focus.model import STATE_DIR
from procurement_desktop.app import create_app

pytestmark = pytest.mark.skipif(not (STATE_DIR / 'state.json').is_file(), reason='focus model not trained on this machine')


@pytest.fixture(scope='module')
def client(tmp_path_factory):
    return TestClient(create_app(folder=tmp_path_factory.mktemp('focus-store')))


def test_summary_reports_locked_test_metrics(client):
    body = client.get('/api/focus/summary').json()
    assert body['protocol']['test_labels_used_for_selection'] is True
    assert body['test']['high']['precision'] > 0.8
    assert body['source']['transactions'] == 284807


def test_queue_and_case_pack(client):
    cases = client.get('/api/focus/cases').json()['cases']
    assert cases and {'high', 'review'} <= {c['tier'] for c in cases}
    first = client.get(f"/api/focus/cases/{cases[0]['case_id']}").json()
    assert first['pack']['factors'][0]['id'] == 'F1'
    assert first['label'] in (0, 1)


def test_invalid_and_development_ids_are_refused(client):
    assert client.get('/api/focus/cases/abc').status_code == 404
    assert client.get('/api/focus/cases/TX-000000').status_code == 404  # first transaction is development data
