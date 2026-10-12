"""SALT API remains independent of the accounting model and exposes no fake truth."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ledger_api.main import create_app
from salt_audit.service import SalesDocumentNotFound


def test_missing_sales_outputs_are_reported_without_blocking_health(tmp_path):
    app = create_app(tmp_path, tmp_path / 'reviews.sqlite')
    client = TestClient(app)
    response = client.get('/api/sales-real/meta')
    assert response.status_code == 503
    assert 'salt_audit.pipeline' in response.json()['detail']
    assert client.get('/api/health').status_code == 200


def test_sales_routes_do_not_load_accounting_or_publish_labels(tmp_path, monkeypatch):
    class Service:
        def __init__(self, root):
            self.output_dir = root
        def assert_unchanged(self):
            pass
        def meta(self):
            return {'analysis_id': 'version', 'real_precision': None, 'real_recall': None}
        def candidates(self, channel, q, page, page_size):
            if channel != 'all':
                raise ValueError('Unknown candidate channel')
            return {'items': [], 'total': 0, 'page': page, 'page_size': page_size}
        def evidence(self, document_id):
            raise SalesDocumentNotFound(document_id)
        def review_sample(self):
            return {'analysis_id': 'version', 'total': 1, 'items': [{'document_id': '10', 'partition': 'test'}]}
        def sample_evidence(self, document_id):
            if document_id != '10':
                raise SalesDocumentNotFound(document_id)
            return {'document_id': '10', 'blinded_review': True, 'header': {'SALESDOCUMENT': 10}}
        def export_csv(self, channel, q):
            return 'document_id\n'
    monkeypatch.setattr('salt_audit.service.SalesAuditService', Service)
    app = create_app(tmp_path, tmp_path / 'reviews.sqlite')
    monkeypatch.setattr(app.state.workspace, 'ensure', lambda: pytest.fail('Accounting model must not load'))
    client = TestClient(app)
    assert client.get('/api/sales-real/meta').json()['real_precision'] is None
    assert client.get('/api/sales-real/candidates').status_code == 200
    assert client.get('/api/sales-real/candidates?channel=fraud').status_code == 400
    assert client.get('/api/sales-real/candidates?page_size=1000').status_code == 422
    assert client.get('/api/sales-real/documents/10/evidence').status_code == 404
    assert client.get('/api/sales-real/review-sample').json()['total'] == 1
    packet = client.get('/api/sales-real/review-sample/10/evidence').json()
    assert packet['blinded_review'] is True and 'candidate' not in packet and 'score' not in packet
    assert client.get('/api/sales-real/review-sample/11/evidence').status_code == 404
    assert client.get('/api/sales-real/export.csv').status_code == 200
