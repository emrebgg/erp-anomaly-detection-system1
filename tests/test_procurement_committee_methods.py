"""Explicit tender methods share the selected goods rule, never infer 21/f."""
from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from fastapi.testclient import TestClient
from openpyxl import load_workbook
import pytest

from procurement_desktop import history
from procurement_desktop.app import create_app
from procurement_desktop.validation import validate_snapshot
from procurement_legal.imports import ENUM_LABELS, preview
from procurement_reasoning.core import floor
from research_tools.committee_method_templates import extended
from tests.test_procurement_committees import case, run, states

METHODS = ['open', 'restricted', 'negotiated']


@pytest.mark.parametrize('method', METHODS)
@pytest.mark.parametrize('patch,expected', [({}, 'no_signal'),
    ({'committee_chair': 'no', 'committee_attending_count': 1}, 'review_candidate'),
    ({'committee_appointed_count': None, 'committee_attending_count': None}, 'insufficient_evidence')])
def test_known_methods_share_formation_and_attendance_conditions(method, patch, expected):
    value = case(**patch)
    value['orders'][0]['method'] = method
    result = run(value)
    assert states(result)['goods_committee_formation'] == expected
    assert states(result)['goods_committee_attendance'] == expected
    if expected != 'no_signal':
        assert any(f['label'] == 'Bildirilen ihale usulü' and f['value'] == ENUM_LABELS['method'][method]
                   for f in result['facts'])
    if expected == 'review_candidate':
        entries = [e for e in floor(result) if e['control'].startswith('goods_committee_')]
        assert {a['source_id'] for e in entries for a in e['arguments']} == {
            'TR-GOODS-COMMITTEE-6', 'TR-GOODS-COMMITTEE-7B'}
        assert all(e['state'] == 'conditional_concern' for e in entries)
        assert result['confirmed_violation_count'] is None


@pytest.mark.parametrize('method', METHODS)
@pytest.mark.parametrize('context,receipt', [
    ({'institution_type': 'private_hospital', 'procurement_scope': 'exempt', 'budget_scope': 'exempt'}, {}),
    ({'country': 'foreign'}, {}), ({'acceptance_scope': 'unknown'}, {}),
    ({'acceptance_scope_reference': ''}, {}), ({'procurement_scope': 'unknown'}, {}),
    ({'audit_date': '2026-11-06'}, {'committee_inspection_date': '2026-11-02'}),
])
def test_method_selection_never_bypasses_scope_or_source_date(method, context, receipt):
    value = case(committee_attending_count=1, **receipt)
    value['orders'][0]['method'] = method
    value['context'].update(context)
    result = run(value)
    assert states(result)['goods_committee_attendance'] != 'review_candidate'


@pytest.mark.parametrize('method', ['restricted', 'negotiated'])
def test_cancelled_tender_and_inactive_method_specific_facts_cannot_trigger_direct_controls(method):
    value = case(committee_attending_count=1)
    value['orders'][0].update(method=method, medical_category='medicine', medical_22f_reason='emergency',
        medical_reason_reference='PRESERVED-OLD-FIELD', approval_reference='PRESERVED-APPROVAL',
        approval_date='2024-06-01', market_research_date='2024-06-02', procurement_documents_complete=True)
    result = run(value)
    assert states(result)['goods_committee_attendance'] == 'review_candidate'
    assert not [f for f in result['findings'] if f['control'] in (
        'medical_22f_basis', 'approval_research_sequence', 'direct_22d_limit', 'purchase_splitting', 'procurement_documents')]
    value['orders'][0]['status'] = 'cancelled'
    assert not [f for f in run(value)['findings'] if f['control'].startswith('goods_committee_')]


@pytest.mark.parametrize('method', ['restricted', 'negotiated'])
def test_json_import_preserves_explicit_method_and_does_not_infer_from_other(method):
    value = case()
    value['orders'][0]['method'] = method
    parsed = preview(json.dumps(value).encode(), 'methods.json')
    assert parsed['input']['orders'][0]['method'] == method
    assert parsed['llm_called'] is False
    value['orders'][0]['method'] = 'other'
    parsed = preview(json.dumps(value).encode(), 'methods.json')
    assert parsed['input']['orders'][0]['method'] == 'other'


@pytest.mark.parametrize('method', ['restricted', 'negotiated'])
@pytest.mark.parametrize('friendly', [True, False])
def test_excel_accepts_explicit_method_code_or_label(method, friendly):
    book = load_workbook('procurement_legal/templates/satin-alma-sentetik-ornek.xlsx')
    book['Siparisler']['H2'] = ENUM_LABELS['method'][method] if friendly else method
    stream = BytesIO()
    book.save(stream)
    book.close()
    assert preview(stream.getvalue(), 'methods.xlsx')['input']['orders'][0]['method'] == method


def test_new_dropdown_preserves_every_original_cell_and_all_old_controls():
    raw = history.verified_archive((history.COMMITTEE_V1_LEGACY_ENGINE, history.V7_CORPUS))
    with ZipFile(BytesIO(raw)) as archive:
        registry = json.loads(archive.read('procurement_legal/templates/registry.json'))
        for entry in registry.values():
            before_raw = archive.read('procurement_legal/templates/' + entry['file'])
            after_raw = extended(before_raw)
            assert after_raw == extended(before_raw)
            assert after_raw == (Path('procurement_legal/templates') / entry['file']).read_bytes()
            before = load_workbook(BytesIO(before_raw))
            after = load_workbook(BytesIO(after_raw))
            for name in before.sheetnames:
                for row in before[name]:
                    for cell in row:
                        assert cell.value == after[name].cell(cell.row, cell.column).value
                old = [v.to_tree().attrib | {'formula': v.formula1} for v in before[name].data_validations.dataValidation]
                new = [v.to_tree().attrib | {'formula': v.formula1} for v in after[name].data_validations.dataValidation]
                assert new[:len(old)] == old
            validation = next(v for v in after['Siparisler'].data_validations.dataValidation if 'H2' in v)
            assert all(label in validation.formula1 for label in ENUM_LABELS['method'].values())
            assert len(validation.formula1) <= 255
            before.close()
            after.close()


def test_v1140_original_and_both_new_methods_survive_mixed_backup_and_reports(tmp_path):
    script = '''
import json,sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from fastapi.testclient import TestClient
from procurement_desktop.app import create_app
from procurement_legal.examples import examples
payload=next(e['payload'] for e in examples()['items'] if e['id']=='committee_signals')
with TestClient(create_app(folder=Path(sys.argv[1])/'data')) as client:
 r=client.post('/api/procurement-legal/review',json=payload);assert r.status_code==200,r.text
 v=r.json()
 r=client.post('/api/operator/cases',json={'session_id':v['review_session_id'],'expected_analysis_sha256':v['analysis_sha256'],'title':'SYNTHETIC original1.14.0'})
 assert r.status_code==200,r.text
 print(json.dumps(r.json()['case'],ensure_ascii=True))
'''
    with TemporaryDirectory(prefix='sealed-1140-') as directory:
        with ZipFile(BytesIO(history.verified_archive((history.COMMITTEE_V1_LEGACY_ENGINE, history.V7_CORPUS)))) as z:
            z.extractall(directory)
        response = subprocess.run([sys.executable, '-I', '-c', script, directory], capture_output=True,
            encoding='utf8', cwd=directory, timeout=90)
        assert response.returncode == 0, response.stderr
        original = json.loads(response.stdout)
    assert original['snapshot']['app_version'] == '1.14.0'
    assert original['snapshot']['result']['engine_sha256'] == history.COMMITTEE_V1_LEGACY_ENGINE
    assert validate_snapshot(original['snapshot']) == original['snapshot']
    saved = []
    with TestClient(create_app(folder=tmp_path/'source')) as client:
        current, _ = client.app.state.store.save(original['id'], deepcopy(original['snapshot']), original['title'])
        assert current['snapshot'] == original['snapshot']
        saved.append(current)
        for method in ['restricted', 'negotiated']:
            value = case(committee_attending_count=1)
            value['orders'][0]['method'] = method
            response = client.post('/api/procurement-legal/review', json=value)
            assert response.status_code == 200, response.text
            result = response.json()
            response = client.post('/api/operator/cases', json={'session_id': result['review_session_id'],
                'expected_analysis_sha256': result['analysis_sha256'], 'title': 'SYNTHETIC '+method})
            assert response.status_code == 200, response.text
            saved.append(response.json()['case'])
        backup = client.get('/api/operator/backup').content
        coverage = client.get('/api/operator/coverage').json()
        assert coverage['version'] == 'procurement_topic_scope_v7'
        assert any('belli istekliler' in text for stage in coverage['supported_stages'] for text in stage['controls'])
        assert coverage['legal_validation'] is False
    with TestClient(create_app(folder=tmp_path/'restore')) as client:
        p = client.post('/api/operator/backup/preview', files={'file': ('mixed.gz', backup, 'application/gzip')})
        assert p.status_code == 200, p.text
        r = client.post('/api/operator/backup/restore', json={'preview_id': p.json()['preview_id']})
        assert r.status_code == 200 and r.json()['added'] == 3, r.text
        for row in saved:
            assert client.get('/api/operator/cases/'+row['id']).json()['snapshot'] == row['snapshot']
            assert client.get('/api/operator/cases/'+row['id']+'/report').status_code == 200


def test_tampered_v1140_archive_is_rejected(tmp_path, monkeypatch):
    path = tmp_path/'changed.zip'
    path.write_bytes(history.COMMITTEE_V1_LEGACY_ARCHIVE.read_bytes()+b'changed')
    monkeypatch.setattr(history, 'COMMITTEE_V1_LEGACY_ARCHIVE', path)
    with pytest.raises(ValueError, match='integrity'):
        history.verified_archive((history.COMMITTEE_V1_LEGACY_ENGINE, history.V7_CORPUS))
