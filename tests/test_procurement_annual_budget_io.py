from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from procurement_budget.examples import example
from procurement_budget.imports import preview, template
from procurement_budget.schemas import BudgetRequest
from procurement_legal.imports import ImportErrorDetail
from procurement_desktop.app import create_app
from procurement_desktop.store import digest


def rewrite_xlsx(raw, filename, change):
    result = BytesIO()
    with ZipFile(BytesIO(raw)) as old, ZipFile(result, 'w', ZIP_DEFLATED) as new:
        for member in old.infolist():
            data = old.read(member)
            new.writestr(member, change(data) if member.filename == filename else data)
    return result.getvalue()


def test_filled_excel_and_json_have_identical_explicit_records():
    expected = BudgetRequest.model_validate(example()).model_dump(mode='json', exclude_none=True)
    excel = preview(template(True), 'example.xlsx')
    encoded = json.dumps(expected).encode()
    parsed = preview(encoded, 'example.json')
    assert excel['input'] == parsed['input'] == expected
    assert excel['counts'] == {'budgets': 1, 'appropriations': 1, 'spending': 4, 'opinions': 0}
    assert excel['persisted'] is False and excel['llm_called'] is False


def test_import_always_requires_an_explicit_model_choice_after_loading():
    data = example(); data['provider'] = 'ollama'
    assert preview(json.dumps(data).encode(), 'file.json')['input']['provider'] == 'template'


def test_record_status_is_not_filled_from_defaults():
    data = example(); data['scopes'][0]['spending'][0].pop('status')
    with pytest.raises(ImportErrorDetail, match='durumunu'):
        preview(json.dumps(data).encode(), 'file.json')


@pytest.mark.parametrize('raw', [b'{"scopes":[],"scopes":[]}', b'{"value":NaN}', b'not json'])
def test_duplicate_fields_nonfinite_values_and_bad_json_are_rejected(raw):
    with pytest.raises(ImportErrorDetail): preview(raw, 'file.json')


@pytest.mark.parametrize('change', [
    lambda b: b.replace(b'r="1"', b'r="99999"', 1),
    lambda b: b.replace(b'r="A1"', b'r="XFD1"', 1),
    lambda b: b.replace(b'<sheetData>', b'<sheetData><row r="1"><c r="A1"><f>1+1</f><v>2</v></c></row>', 1),
    lambda b: b.replace(b'<sheetData>', b'<sheetData><row r="1"><c r="A1"><v>2</v></c></row>', 1),
    lambda b: b'<broken xml',
])
def test_physical_xml_rows_cells_and_formulas_cannot_hide_behind_dimensions(change):
    raw = rewrite_xlsx(template(True), 'xl/worksheets/sheet1.xml', change)
    with pytest.raises(ImportErrorDetail): preview(raw, 'file.xlsx')


def test_external_relationships_are_rejected():
    raw = rewrite_xlsx(template(True), '_rels/.rels', lambda b: b.replace(b'</Relationships>', b'<Relationship Id="evil" Type="x" Target="https://example.invalid" TargetMode="External"/></Relationships>'))
    with pytest.raises(ImportErrorDetail): preview(raw, 'file.xlsx')


def test_missing_workbook_and_unknown_worksheets_fail_as_import_errors():
    raw = BytesIO()
    with ZipFile(raw, 'w') as z: z.writestr('unrelated.xml', '<root/>')
    with pytest.raises(ImportErrorDetail): preview(raw.getvalue(), 'file.xlsx')
    workbook = load_workbook(BytesIO(template(True))); workbook.create_sheet('UnmappedData')
    raw = BytesIO(); workbook.save(raw); workbook.close()
    with pytest.raises(ImportErrorDetail, match='Şablon dışı'): preview(raw.getvalue(), 'file.xlsx')


def test_excel_child_rows_must_link_to_an_actual_budget_group():
    workbook = load_workbook(BytesIO(template(True)))
    workbook['Harcamalar']['A2'] = 'missing-budget'
    raw = BytesIO(); workbook.save(raw); workbook.close()
    with pytest.raises(ImportErrorDetail, match='Bağlı bütçe'): preview(raw.getvalue(), 'file.xlsx')


def test_api_review_save_report_and_backup_restore(tmp_path):
    with TestClient(create_app(folder=tmp_path/'first')) as client:
        assert client.get('/api/operator/health').json()['sources']['ready'] is True
        uploaded = client.post('/api/operator/budgets/import-preview', files={'file': ('example.xlsx', template(True), 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')})
        assert uploaded.status_code == 200, uploaded.text
        response = client.post('/api/operator/budgets/review', json=uploaded.json()['input'])
        assert response.status_code == 200, response.text
        value = response.json(); budget = value['budget_review']
        assert budget['mode'] == 'template' and budget['legal_validation'] is False
        assert len(budget['entries']) == 2
        assert client.get('/api/operator/cases').json()['total'] == 0
        body = {'session_id': value['review_session_id'], 'expected_analysis_sha256': value['analysis_sha256'], 'title': 'Synthetic annual cap', 'expected_budget_sha256': budget['review_sha256']}
        assert client.post('/api/operator/cases', json={**body, 'expected_budget_sha256': '0'*64}).status_code == 409
        saved = client.post('/api/operator/cases', json=body)
        assert saved.status_code == 200, saved.text
        identity = saved.json()['case']['id']
        opened = client.get('/api/operator/cases/'+identity).json()
        assert opened['snapshot']['result']['budget_review'] == budget
        exported = client.get('/api/operator/cases/'+identity+'/input').json()
        assert exported['budget_input'] == budget['input']
        assert exported['input'] == opened['snapshot']['input']
        report = client.get('/api/operator/cases/'+identity+'/report')
        assert report.status_code == 200 and '62/1-(ı)' in report.text and '12000000.00 TRY' in report.text
        assert 'İnceleme adayı: 2' in report.text
        backup = client.get('/api/operator/backup').content
    with TestClient(create_app(folder=tmp_path/'restored')) as client:
        response = client.post('/api/operator/backup/preview', files={'file': ('backup.gz', backup, 'application/gzip')})
        assert response.status_code == 200, response.text
        assert client.post('/api/operator/backup/restore', json={'preview_id': response.json()['preview_id']}).json()['added'] == 1
        assert client.get('/api/operator/cases/'+identity).json()['snapshot'] == opened['snapshot']


@pytest.mark.parametrize('mutation', ['fact', 'source', 'context', 'check'])
def test_rehashed_budget_snapshot_cannot_change_calculations_or_sources(tmp_path, mutation):
    from procurement_desktop.validation import validate_snapshot
    with TestClient(create_app(folder=tmp_path)) as client:
        response = client.post('/api/operator/budgets/review', json=example()).json()
        snapshot = deepcopy(client.app.state.sessions.get(response['review_session_id']))
        budget = snapshot['result']['budget_review']
        if mutation == 'fact': budget['entries'][0]['facts'][0]['value'] = 'forged'
        elif mutation == 'source': budget['source']['excerpts'][0]['text'] = 'forged'
        elif mutation == 'context': budget['input']['context']['scope_reference'] = 'forged'
        else: budget['checks'][0]['status'] = 'review_candidate'
        budget['review_sha256'] = digest({k:v for k,v in budget.items() if k!='review_sha256'})
        with pytest.raises(ValueError): validate_snapshot(snapshot)


def test_untrusted_source_bytes_disable_health_and_budget_review(tmp_path, monkeypatch):
    import procurement_budget.sources as sources
    isolated = tmp_path/'broken'; isolated.mkdir()
    (isolated/'source_registry.json').write_bytes((sources.ROOT/'source_registry.json').read_bytes()+b'changed')
    monkeypatch.setattr(sources, 'ROOT', isolated)
    with TestClient(create_app(folder=tmp_path/'store')) as client:
        assert client.get('/api/operator/health').json()['sources']['ready'] is False
        assert client.get('/api/operator/budgets/source').status_code == 503
        assert client.post('/api/operator/budgets/review', json=example()).status_code == 503


def test_colon_identifiers_in_different_scopes_cannot_collide_in_evidence():
    from procurement_budget.core import compute
    data = example(); s = data['scopes'][0]; s['id'] = 'x'; s['spending'][0]['id'] = 'y'
    other = deepcopy(s); other['id'] = 'x:spending:y'; other['budget_owner_id'] = 'other-owner'
    for row in other['spending']: row['budget_owner_id'] = 'other-owner'
    data['scopes'].append(other)
    result = compute(data, 'a'*64)
    ids = [e['id'] for e in result['evidence']]
    assert len(set(ids)) == len(ids)
