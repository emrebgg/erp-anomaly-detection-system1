"""Fresh isolated API fixtures for the browser contract; never calls a real model."""
from importlib import import_module
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient
from procurement_desktop.app import create_app
from procurement_reasoning.drafts import SECTIONS
from tests.test_procurement_model_drafts import FakeClient, body


def fixtures():
    rows = []
    with TemporaryDirectory(prefix='model-draft-contract-') as directory:
        with patch('procurement_desktop.app.local_model_client', FakeClient), TestClient(create_app(folder=Path(directory))) as client:
            for section in SECTIONS:
                if section == 'main':
                    payload, endpoint = body(), '/api/procurement-legal/review'
                else:
                    payload = import_module('procurement_'+section+'.examples').example()
                    endpoint = '/api/operator/'+{'tender':'tenders','contract':'contracts','budget':'budgets'}[section]+'/review'
                response = client.post(endpoint, json=payload)
                assert response.status_code == 200, response.text
                before = response.json()
                entry = next(e for e in before[SECTIONS[section]]['entries'] if e['state'] == 'conditional_concern')
                response = client.post('/api/operator/model-rationales', json={
                    'session_id': before['review_session_id'], 'expected_analysis_sha256': before['analysis_sha256'],
                    'section': section, 'finding_id': entry['finding_id']})
                assert response.status_code == 200, response.text
                result = response.json()
                save = {'session_id':result['review_session_id'], 'expected_analysis_sha256':result['analysis_sha256'],
                        'expected_model_rationales_sha256':result['model_rationales']['bundle_sha256'],
                        'title':'SYNTHETIC browser contract '+section}
                if section != 'main': save['expected_'+section+'_sha256'] = result[SECTIONS[section]]['review_sha256']
                response = client.post('/api/operator/cases', json=save)
                assert response.status_code == 200, response.text
                rows.append({'section':section, 'finding_id':entry['finding_id'], 'before':before, 'result':result, 'case':response.json()['case']})
    return rows


if __name__ == '__main__':
    print(json.dumps(fixtures(), ensure_ascii=True, allow_nan=False))
