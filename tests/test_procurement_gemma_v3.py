"""Observed prose defects are rejected; historical defects remain original."""
from copy import deepcopy
import re

import pytest
from fastapi.testclient import TestClient
from procurement_desktop import history
from procurement_desktop.app import create_app
from procurement_desktop.validation import validate_snapshot
from procurement_legal.explanation import MODEL
from procurement_legal.engine import analyze
from procurement_legal.schemas import ReviewRequest
from procurement_desktop.reasoning import reason
from procurement_reasoning import drafts
from research_tools.model_draft_contract_fixtures import legacy_fixtures
from tests.test_procurement_model_drafts import body, prose
from tests.test_procurement_provision_drafts import multiple


def context(medical=False):
    if not medical:
        return drafts.packet(multiple(), 'main', 'A2')
    result = analyze(ReviewRequest.model_validate(body('medical_22f_review')))
    result['legal_reasoning'] = reason(result)
    return drafts.packet(result, 'main', 'A1')


def test_default_model_is_the_measured_gemma_candidate():
    assert MODEL == 'gemma4:12b-it-q4_K_M'
    assert drafts.VERSION == 'procurement_model_drafts_v4'


def test_stop_reason_cannot_make_a_midword_sentence_acceptable():
    packet = context()
    value = prose(packet)
    value['rule_application'] = drafts.CONDITIONAL_PREFIX + 'bildirilen artışın s'
    with pytest.raises(ValueError, match='draft_sentence_end'):
        drafts.validate_prose(value, packet)
    assert not re.fullmatch(drafts.schema(packet)['properties']['rule_application']['pattern'], value['rule_application'])
    for end in ('incelenmelidir.', 'incelenebilir?', 'incelenmelidir!'):
        assert re.fullmatch(drafts.schema(packet)['properties']['rule_application']['pattern'], drafts.CONDITIONAL_PREFIX + end)


@pytest.mark.parametrize('claim', ['Birikimli artış % sınırını aşarak kayıt tutarsızlığı göstermektedir.',
                                   'Birikimli artış yüzde yirmi sınırını aşarak kayıt tutarsızlığı göstermektedir.'])
def test_percentage_prose_is_not_accepted_as_digit_free_grounding(claim):
    packet = context(); value = prose(packet); value['case_summary'] = claim
    with pytest.raises(ValueError, match='draft_percentage_prose'):
        drafts.validate_prose(value, packet)


@pytest.mark.parametrize('application', [
    'ürün niteliğinin seçili benti karşılaması durumundaki aykırılık şüphesi incelenmelidir.',
    'somut ürün kabul edilerek doğrudan temin yoluyla alımı mümkün hale gelebilir.',
])
def test_medical_condition_cannot_be_reversed_to_a_positive_procurement_basis(application):
    packet = context(True); value = prose(packet)
    value['rule_application'] = drafts.CONDITIONAL_PREFIX + application
    with pytest.raises(ValueError, match='draft_condition_reversal'):
        drafts.validate_prose(value, packet)


def test_uncertainty_about_appropriateness_is_not_a_positive_verdict():
    packet = context(True); value = prose(packet)
    value['uncertainty'] = 'Asıl belgelerdeki gerekçe detayları veya ürünün teknik özellikleri farklılık gösterirse alımın uygunluk durumu değişebilir.'
    assert drafts.validate_prose(value, packet)


def test_new_budget_formula_cannot_be_invented():
    from procurement_budget.core import assemble
    from procurement_budget.examples import example
    result = multiple(); result['budget_review'] = assemble(example(), result['analysis_sha256'])
    packet = drafts.packet(result, 'budget', 'B1:2026-10-04', 'B1:2026-10-04:law')
    for statement in ('Harcama ortalama ödenek üzerinden hesaplanan sınırı aşmaktadır.',
                      'Harcama ödenek oranının belirlenen sınırını aşmaktadır.'):
        value = prose(packet); value['case_summary'] = statement
        with pytest.raises(ValueError, match='draft_budget_basis'):
            drafts.validate_prose(value, packet)


@pytest.fixture(scope='module')
def originals():
    return legacy_fixtures(runtime_v2=True)


def test_v1111_originals_and_their_unfinished_text_survive_backup_reports(originals, tmp_path):
    saved = []
    with TestClient(create_app(folder=tmp_path/'source')) as client:
        for row in originals:
            case = row['case']
            assert row['result']['engine_sha256'] == history.RUNTIME_LEGACY_ENGINE
            assert validate_snapshot(case['snapshot']) == case['snapshot']
            current, _ = client.app.state.store.save(case['id'], deepcopy(case['snapshot']), case['title'])
            assert current['snapshot'] == case['snapshot']
            saved.append(current)
            assert client.get('/api/operator/cases/'+current['id']+'/report').status_code == 200
        old = next(r for r in originals if r['section'] == 'contract')['result']['model_rationales']['attempts'][0]
        assert old['mode'] == 'llm_draft' and old['body']['rule_application'].endswith('artışın s')
        backup = client.get('/api/operator/backup').content
    with TestClient(create_app(folder=tmp_path/'restored')) as client:
        preview = client.post('/api/operator/backup/preview', files={'file': ('old.gz', backup, 'application/gzip')})
        assert preview.status_code == 200, preview.text
        assert client.post('/api/operator/backup/restore', json={'preview_id': preview.json()['preview_id']}).json()['added'] == 4
        for case in saved:
            assert client.get('/api/operator/cases/'+case['id']).json()['snapshot'] == case['snapshot']


def test_corrupted_v1111_archive_is_rejected(originals, tmp_path, monkeypatch):
    archive = tmp_path/'bad.zip'; archive.write_bytes(history.RUNTIME_LEGACY_ARCHIVE.read_bytes()+b'changed')
    monkeypatch.setattr(history, 'RUNTIME_LEGACY_ARCHIVE', archive)
    with pytest.raises(ValueError, match='integrity'):
        history.run_historical('validate', originals[0]['case']['snapshot'])


def test_old_experiment_replays_its_sealed_policy_not_current_prose_guards(originals):
    from hashlib import sha256
    from io import BytesIO
    from zipfile import ZipFile
    import json
    from research_tools.frozen_draft_policy import validate_many
    with ZipFile(BytesIO(history.verified_archive((history.RUNTIME_LEGACY_ENGINE, history.V6_CORPUS)))) as archive:
        checksum = sha256(archive.read('procurement_reasoning/drafts.py')).hexdigest()
    row = next(r for r in originals if r['section'] == 'contract')
    attempt = row['result']['model_rationales']['attempts'][0]
    items = [{'raw': attempt['raw_reply'], 'context': json.loads(attempt['request']['messages'][1]['content'])}]
    assert validate_many(items, checksum) == [{'valid': True}]
    with pytest.raises(ValueError, match='unsupported_frozen_draft_policy'):
        validate_many(items, '0'*64)
