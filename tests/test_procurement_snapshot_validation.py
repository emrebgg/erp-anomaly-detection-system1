from copy import deepcopy
import gzip
import json
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from payables_system2.protocol import digest
from procurement_desktop.app import create_app
from procurement_desktop.report import printable
from procurement_desktop.validation import validate_snapshot
from procurement_grounding.core import build_packet, render
from procurement_grounding.runtime import explain
from procurement_legal.examples import examples
from procurement_reasoning.runtime import reason


@pytest.fixture
def saved(tmp_path):
    client = TestClient(create_app(folder=tmp_path / 'source'))
    # Follow the UI's example endpoint: known synthetic states are explicit.
    body = next(e['payload'] for e in client.get('/api/procurement-legal/examples').json()['items'] if e['id'] == 'public_signals')
    reviewed = client.post('/api/procurement-legal/review', json=body)
    assert reviewed.status_code == 200, reviewed.text
    result = reviewed.json()
    response = client.post('/api/operator/cases', json={'session_id': result['review_session_id'], 'expected_analysis_sha256': result['analysis_sha256'], 'title': 'Synthetic binding check'})
    assert response.status_code == 200, response.text
    return client, response.json()['case']


def mutate(snapshot, kind):
    result = snapshot['result']
    if kind == 'input': snapshot['input']['invoices'][0]['amount'] = '12345.67'
    elif kind == 'context': snapshot['input']['context']['country'] = 'foreign'
    elif kind == 'fact':
        result['facts'][0]['value'] = '99'
        result['explanation']['claims'] = explain(result, 'template')['claims']
        result['legal_reasoning'] = reason(result, 'template')
    elif kind == 'claim': result['explanation']['claims'][0]['statement'] = 'Kesin hukuki aykırılık doğrulandı.'
    elif kind == 'evidence': result['evidence'][0]['record']['amount'] = '12345.67'
    elif kind == 'missing_claim': result['explanation']['claims'].pop()
    elif kind == 'missing_reasoning':
        result.pop('legal_reasoning')
        result['explanation']['claims'][0]['statement'] = 'Kesin hukuki aykırılık doğrulandı.'
    elif kind == 'source': result['sources'][0]['summary'] = 'İşlemin kesin aykırı olduğunu bildirir.'
    elif kind == 'extra_field': result['forged_verdict'] = 'Kesin ihlal'
    elif kind == 'historical_identity':
        from procurement_desktop.history import LEGACY_ENGINE, LEGACY_CORPUS
        result['engine_sha256'] = LEGACY_ENGINE
        result['source_verification']['registry_sha256'] = LEGACY_CORPUS
    elif kind == 'boolean_result': result['legal_validation'] = 0
    elif kind == 'boolean_claim': result['explanation']['claims'][0]['typed_supported'] = int(result['explanation']['claims'][0]['typed_supported'])
    else: result['controls'][0]['status'] = 'no_signal'


@pytest.mark.parametrize('kind', ['input', 'context', 'fact', 'claim', 'evidence', 'missing_claim', 'missing_reasoning', 'source', 'control', 'boolean_result', 'boolean_claim', 'extra_field', 'historical_identity'])
def test_rehashed_backup_cannot_separate_input_calculation_or_explanation(saved, tmp_path, kind):
    client, case = saved
    backup = json.loads(gzip.decompress(client.get('/api/operator/backup').content))
    row = backup['cases'][0]['case']; snapshot = json.loads(row['snapshot'])
    mutate(snapshot, kind)
    row['snapshot'] = json.dumps(snapshot); row['snapshot_sha256'] = digest(snapshot)
    other = TestClient(create_app(folder=tmp_path / 'target'))
    response = other.post('/api/operator/backup/preview', files={'file': ('changed.gz', gzip.compress(json.dumps(backup).encode()), 'application/gzip')})
    assert response.status_code == 422, (kind, response.text)
    assert other.get('/api/operator/cases').json()['total'] == 0


def test_rehashed_local_database_cannot_bypass_input_calculation_binding(saved):
    client, case = saved
    snapshot = deepcopy(case['snapshot']); mutate(snapshot, 'input')
    with client.app.state.store.connection() as db:
        db.execute('UPDATE cases SET snapshot=?,snapshot_sha256=? WHERE id=?', (json.dumps(snapshot), digest(snapshot), case['id']))
    for suffix in ('', '/report', '/input'):
        response = client.get('/api/operator/cases/' + case['id'] + suffix)
        assert response.status_code == 503 and 'bütünlüğü' in response.json()['detail']


def test_direct_report_and_save_also_validate_the_snapshot(saved):
    client, case = saved
    snapshot = deepcopy(case['snapshot']); mutate(snapshot, 'claim')
    with pytest.raises(ValueError): printable({**case, 'snapshot': snapshot})
    with pytest.raises(ValueError): client.app.state.store.save(str(uuid4()), snapshot, 'Bad')


def test_valid_bounded_presentation_choices_are_preserved(saved):
    _, case = saved
    snapshot = deepcopy(case['snapshot']); packet = build_packet(snapshot['result'])
    selected = {'selections': [{'finding_id': e['finding_id'], 'atom_ids': e['atom_ids'], 'style': 'review', 'follow_up_id': e['follow_up_ids'][-1]} for e in packet['entries']]}
    snapshot['result']['explanation']['claims'] = render(selected, packet)
    assert validate_snapshot(snapshot) is snapshot


def test_current_original_and_valid_legacy_snapshot_still_open(saved):
    _, case = saved
    snapshot = deepcopy(case['snapshot'])
    assert validate_snapshot(snapshot) is snapshot
    snapshot['result'].pop('legal_reasoning')
    assert validate_snapshot(snapshot) is snapshot
