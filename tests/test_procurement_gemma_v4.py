"""Narrow observed-defect regressions, not semantic/legal certification."""
from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

from procurement_desktop import history
from procurement_desktop.app import create_app
from procurement_desktop.validation import validate_snapshot
from procurement_reasoning import drafts
from research_tools.model_draft_contract_fixtures import legacy_fixtures
from tests.test_procurement_gemma_v3 import context
from tests.test_procurement_model_drafts import prose


MEDICAL = 'Bildirilen tıbbi ürün grubu ile sunulan acil durum gerekçesi arasındaki uyum kayıt tutarsızlığına işaret etmektedir.'
CONTRACT = 'öngörülemeyen zorunlu iş artışlarının proje içinde kalması ve idareye külfet oluşturmaması şartıyla inceleme yapılmalıdır.'


def contract_context():
    from procurement_contract.core import assemble
    from procurement_contract.examples import example
    from tests.test_procurement_provision_drafts import multiple
    result = multiple()
    result['contract_review'] = assemble(example(), result['analysis_sha256'])
    entry = next(e for e in result['contract_review']['entries'] if e['state'] == 'conditional_concern')
    return drafts.packet(result, 'contract', entry['finding_id'])


def test_observed_medical_summary_reversal_rejected_but_mismatch_allowed():
    packet = context(True)
    value = prose(packet); value['case_summary'] = MEDICAL
    with pytest.raises(ValueError, match='draft_observation_mismatch'):
        drafts.validate_prose(value, packet)
    for description in ('uyumsuzluk', 'uyum sorunu'):
        value['case_summary'] = MEDICAL.replace('uyum kayıt', description+' kayıt')
        assert drafts.validate_prose(value, packet)


def test_observed_contract_condition_rejected_but_inseparability_preserved():
    packet = contract_context()
    assert packet['arguments'][0]['source_id'] == 'TR-4735-24'
    value = prose(packet); value['rule_application'] = drafts.CONDITIONAL_PREFIX+CONTRACT
    with pytest.raises(ValueError, match='draft_contract_condition'):
        drafts.validate_prose(value, packet)
    value['rule_application'] = drafts.CONDITIONAL_PREFIX+'artışın proje içinde kalması ve idareyi külfete sokmaksızın asıl işten ayrılmasının teknik veya ekonomik olarak mümkün olmaması asıl belgelerle incelenmelidir.'
    assert drafts.validate_prose(value, packet)


@pytest.fixture(scope='module')
def originals():
    return legacy_fixtures(gemma_v3=True)


def test_v1120_original_defects_survive_save_report_backup(originals, tmp_path):
    assert len(originals) == 5
    saved = []
    with TestClient(create_app(folder=tmp_path/'source')) as client:
        for row in originals:
            case = row['case']
            assert row['result']['engine_sha256'] == history.GEMMA_LEGACY_ENGINE
            assert row['result']['model_rationales']['version'] == 'procurement_model_drafts_v3'
            assert validate_snapshot(case['snapshot']) == case['snapshot']
            current, _ = client.app.state.store.save(case['id'], deepcopy(case['snapshot']), case['title'])
            assert current['snapshot'] == case['snapshot']
            saved.append(current)
            report = client.get('/api/operator/cases/'+current['id']+'/report')
            assert report.status_code == 200
            if row['example'] == 'medical_22f_review':
                assert MEDICAL in report.text
            if row['section'] == 'contract':
                assert CONTRACT in report.text
        backup = client.get('/api/operator/backup').content
    with TestClient(create_app(folder=tmp_path/'restored')) as client:
        preview = client.post('/api/operator/backup/preview', files={'file': ('old.gz', backup, 'application/gzip')})
        assert preview.status_code == 200, preview.text
        assert client.post('/api/operator/backup/restore', json={'preview_id': preview.json()['preview_id']}).json()['added'] == 5
        for case in saved:
            assert client.get('/api/operator/cases/'+case['id']).json()['snapshot'] == case['snapshot']


def test_corrupt_v1120_archive_rejected(originals, tmp_path, monkeypatch):
    path = tmp_path/'bad.zip'; path.write_bytes(history.GEMMA_LEGACY_ARCHIVE.read_bytes()+b'changed')
    monkeypatch.setattr(history, 'GEMMA_LEGACY_ARCHIVE', path)
    with pytest.raises(ValueError, match='integrity'):
        history.run_historical('validate', originals[0]['case']['snapshot'])
