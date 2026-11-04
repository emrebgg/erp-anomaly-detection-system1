from copy import deepcopy
import gzip
import json

from fastapi.testclient import TestClient
import pytest

from payables_system2.protocol import digest
from procurement_contract.core import assemble, validate_review
from procurement_contract.examples import example
from procurement_contract.runtime import review
from procurement_contract.schemas import ContractRequest
from procurement_contract.sources import verify
from procurement_desktop.app import create_app
from procurement_reasoning.core import default_selection


@pytest.fixture(scope='module')
def source():
    return verify()


def check(data, control, source):
    return [c for c in assemble(data, 'a' * 64, source)['checks'] if c['control'] == control]


@pytest.mark.parametrize('second,expected', [('79999.99', 'no_signal'), ('80000.00', 'no_signal'),
                                               ('80000.01', 'review_candidate'), ('100000.00', 'review_candidate')])
def test_exact_cumulative_twenty_percent_boundary(source, second, expected):
    data = example()
    data['contracts'][0]['increases'][1]['amount'] = second
    assert check(data, 'increase_limit', source)[0]['status'] == expected
    value = assemble(data, 'a' * 64, source)
    assert value['legal_validation'] is False and value['confirmed_violation_count'] is None
    assert value['semantic_validation'] is False


@pytest.mark.parametrize('status', ['proposed', 'cancelled'])
def test_unapproved_changes_do_not_inflate_the_total(source, status):
    data = example()
    data['contracts'][0]['increases'][1]['status'] = status
    assert check(data, 'increase_limit', source)[0]['status'] == 'no_signal'


@pytest.mark.parametrize('patch', [{'increases_complete': False}, {'amount_basis': 'unknown'},
                                  {'reference': ''}, {'scope_reference': ''}, {'special_regime': 'unknown'}])
def test_unknown_basis_never_promoted_to_legal_concern(source, patch):
    data = example()
    data['contracts'][0].update(patch)
    value = assemble(data, 'a' * 64, source)
    c = next(c for c in value['checks'] if c['control'] == 'increase_limit')
    assert c['status'] == 'insufficient_evidence'
    entry = next(e for e in value['entries'] if e['control'] == 'increase_limit')
    assert entry['state'] == 'insufficient_basis'
    # A mechanical lower-bound observation remains visible; it is not a legal verdict.
    assert entry['mechanical_signal'] in (True, False)


def test_mixed_currency_is_not_summed_or_promoted(source):
    data = example()
    data['contracts'][0]['increases'][0]['currency'] = 'USD'
    value = assemble(data, 'a' * 64, source)
    entry = next(e for e in value['entries'] if e['control'] == 'increase_limit')
    assert entry['state'] == 'insufficient_basis' and entry['mechanical_signal'] is False
    assert any('toplam karşılaştırılmadı' in f['value'] for f in entry['facts'])


@pytest.mark.parametrize('field', ['unforeseen_necessity', 'within_original_project', 'inseparable', 'same_contractor'])
def test_under_cap_increase_can_still_fail_a_required_condition(source, field):
    data = example()
    c = data['contracts'][0]
    c['increases'] = c['increases'][:1]
    c['increases'][0][field] = 'not_met'
    assert check(data, 'increase_limit', source)[0]['status'] == 'no_signal'
    assert check(data, 'increase_conditions', source)[0]['status'] == 'review_candidate'
    c['increases'][0][field] = 'unknown'
    assert check(data, 'increase_conditions', source)[0]['status'] == 'insufficient_evidence'


@pytest.mark.parametrize('patch', [{'pricing': 'lump_sum'}, {'pricing': 'mixed'}, {'subject': 'construction'},
                                  {'special_regime': 'present'}, {'contract_scope': 'exempt'}, {'procurement_method': 'direct'}])
def test_unsupported_contract_regimes_are_excluded(source, patch):
    data = example()
    data['contracts'][0].update(patch)
    assert all(c['status'] == 'excluded' for c in assemble(data, 'a' * 64, source)['checks'])


@pytest.mark.parametrize('patch', [{'country': 'foreign'}, {'institution_type': 'private_hospital'},
                                  {'procurement_scope': 'exempt'}])
def test_public_rules_not_applied_to_excluded_context(source, patch):
    data = example()
    data['context'].update(patch)
    assert all(c['status'] == 'excluded' for c in assemble(data, 'a' * 64, source)['checks'])


def test_source_window_uses_transaction_dates_not_audit_date(source):
    data = example()
    data['context']['audit_date'] = '2027-01-01'
    assert check(data, 'increase_limit', source)[0]['status'] == 'review_candidate'
    data['contracts'][0]['increases'][1]['decision_date'] = '2026-11-04'
    assert check(data, 'increase_limit', source)[0]['status'] == 'insufficient_evidence'
    data = example()
    data['contracts'][0]['contract_date'] = '2003-08-14'
    assert check(data, 'increase_limit', source)[0]['status'] == 'insufficient_evidence'


@pytest.mark.parametrize('permission_date,expected', [('2026-10-19', 'no_signal'), ('2026-10-20', 'insufficient_evidence'),
                                                    ('2026-10-21', 'review_candidate'), ('2026-08-31', 'insufficient_evidence')])
def test_transfer_permission_date_order_and_same_day_abstention(source, permission_date, expected):
    data = example()
    data['contracts'][0]['transfers'][0].update(written_permission='met', permission_date=permission_date, permission_reference='IZIN-01')
    assert check(data, 'transfer_conditions', source)[0]['status'] == expected


def test_transfer_unknown_and_contradictory_records_require_evidence(source):
    data = example()
    assert check(data, 'transfer_conditions', source)[0]['status'] == 'review_candidate'
    data['contracts'][0]['transfers'][0]['written_permission'] = 'unknown'
    assert check(data, 'transfer_conditions', source)[0]['status'] == 'insufficient_evidence'
    data['contracts'][0]['transfers'][0].update(written_permission='not_met', permission_reference='IZIN-01')
    assert check(data, 'transfer_conditions', source)[0]['status'] == 'insufficient_evidence'


def test_empty_extract_is_no_signal_only_when_completeness_declared(source):
    data = example()
    data['contracts'][0].update(increases=[], transfers=[])
    assert all(c['status'] == 'no_signal' for c in assemble(data, 'a' * 64, source)['checks'])
    data['contracts'][0].update(increases_complete=False, transfer_documents_complete=False)
    assert all(c['status'] == 'insufficient_evidence' for c in assemble(data, 'a' * 64, source)['checks'])


@pytest.mark.parametrize('bad', ['bool', 'negative', 'zero', 'nonfinite', 'duplicate', 'future', 'timestamp', 'before_contract', 'unknown_field'])
def test_schema_rejects_malformed_or_ambiguous_input(bad):
    data = example()
    r = data['contracts'][0]['increases'][0]
    if bad == 'bool': r['amount'] = True
    elif bad == 'negative': r['amount'] = '-1'
    elif bad == 'zero': r['amount'] = '0'
    elif bad == 'nonfinite': r['amount'] = 'NaN'
    elif bad == 'duplicate': data['contracts'][0]['increases'][1]['id'] = r['id']
    elif bad == 'future': r['decision_date'] = '2026-11-04'
    elif bad == 'timestamp': r['decision_date'] = '2026-10-01T00:00:00'
    elif bad == 'before_contract': r['decision_date'] = '2026-08-31'
    else: data['patient_records'] = []
    with pytest.raises(ValueError): ContractRequest.model_validate(data)


def test_evidence_links_and_record_permutation_are_preserved(source):
    data = example()
    first = assemble(data, 'a' * 64, source)
    data['contracts'][0]['increases'].reverse()
    second = assemble(data, 'a' * 64, source)
    assert first['entries'] == second['entries'] and first['checks'] == second['checks']
    ids = {r['id'] for r in first['evidence']}
    assert all(set(f['evidence_ids']) <= ids for e in first['entries'] for f in e['facts'])


def test_rehashed_forged_reason_and_context_mismatch_rejected(source):
    value = assemble(example(), 'a' * 64, source)
    value['entries'][0]['arguments'][0]['conditional_application'] = 'Kesin ihlal.'
    value['review_sha256'] = digest({k: v for k, v in value.items() if k != 'review_sha256'})
    with pytest.raises(ValueError): validate_review(value, 'a' * 64)
    with pytest.raises(ValueError): validate_review(assemble(example(), 'a' * 64, source), 'b' * 64)
    ctx = ContractRequest.model_validate(example()).context.model_dump(mode='json')
    ctx['country'] = 'foreign'
    with pytest.raises(ValueError): validate_review(assemble(example(), 'a' * 64, source), 'a' * 64, ctx)


def test_model_selection_is_linked_and_ineligible_cases_do_not_call_model(source):
    calls = []
    class Fake:
        def __init__(self, settings): pass
        def verify_free(self): return {'model_digest': 'a' * 64}
        def close(self): pass
        def request(self, *args, **kwargs):
            calls.append(kwargs['json'])
            payload = json.loads(kwargs['json']['messages'][1]['content'])
            return {'done': True, 'message': {'content': json.dumps(default_selection(payload))}}
    data = example()
    data['provider'] = 'ollama'
    value = review(ContractRequest.model_validate(data), 'a' * 64, source, Fake)
    assert value['mode'] == 'llm_selection' and value['attempts'] == len(calls) == 1
    validate_review(value, 'a' * 64)
    data['context']['country'] = 'foreign'
    assert review(ContractRequest.model_validate(data), 'a' * 64, source, Fake)['mode'] == 'no_eligible_basis'
    assert len(calls) == 1


def test_model_hallucination_falls_back_to_grounded_reason(source):
    class Bad:
        def __init__(self, settings): pass
        def verify_free(self): return {'model_digest': 'a' * 64}
        def close(self): pass
        def request(self, *args, **kwargs): return {'done': True, 'message': {'content': '{"selections":[],"verdict":"guilty"}'}}
    data = example()
    data['provider'] = 'ollama'
    value = review(ContractRequest.model_validate(data), 'a' * 64, source, Bad)
    assert value['mode'] == 'fallback' and value['legal_validation'] is False
    assert value['entries'] and all(e['legal_verdict'] == 'not_determined' for e in value['entries'])


def test_api_save_report_backup_restore_and_reopen(tmp_path):
    client = TestClient(create_app(folder=tmp_path / 'records'))
    response = client.post('/api/operator/contracts/review', json=example())
    assert response.status_code == 200, response.text
    value = response.json()
    assert client.get('/api/operator/cases').json()['total'] == 0
    save = {'session_id': value['review_session_id'], 'expected_analysis_sha256': value['analysis_sha256'], 'title': 'Sözleşme denemesi'}
    assert client.post('/api/operator/cases', json=save).status_code == 409
    save['expected_contract_sha256'] = value['contract_review']['review_sha256']
    response = client.post('/api/operator/cases', json=save)
    assert response.status_code == 200, response.text
    identity = response.json()['case']['id']
    html = client.get(f'/api/operator/cases/{identity}/report')
    assert html.status_code == 200 and 'm. 24' in html.text and 'm. 16' in html.text
    assert 'İnceleme bulgusu oluşmadı' not in html.text and '220000.00' in html.text
    saved_input = client.get(f'/api/operator/cases/{identity}/input').json()
    assert saved_input['contract_input']['format'] == 'procurement_contract_v1'
    other = TestClient(create_app(folder=tmp_path / 'restore'))
    backup = client.get('/api/operator/backup').content
    preview = other.post('/api/operator/backup/preview', files={'file': ('backup.gz', backup, 'application/gzip')})
    assert preview.status_code == 200, preview.text
    assert other.post('/api/operator/backup/restore', json={'preview_id': preview.json()['preview_id']}).json()['added'] == 1
    assert other.get(f'/api/operator/cases/{identity}').json()['snapshot']['result']['contract_review']['review_sha256'] == save['expected_contract_sha256']
    bad = json.loads(gzip.decompress(backup))
    snap = json.loads(bad['cases'][0]['case']['snapshot'])
    snap['result']['contract_review']['legal_validation'] = True
    bad['cases'][0]['case']['snapshot'] = json.dumps(snap)
    bad['cases'][0]['case']['snapshot_sha256'] = digest(snap)
    assert other.post('/api/operator/backup/preview', files={'file': ('bad.gz', gzip.compress(json.dumps(bad).encode()), 'application/gzip')}).status_code == 422


def test_source_integrity_and_import_validation(tmp_path, monkeypatch):
    client = TestClient(create_app(folder=tmp_path / 'store'))
    assert client.get('/api/operator/contracts/source').status_code == 200
    assert client.post('/api/operator/contracts/import-preview', files={'file': ('x.json', b'{"format":1,"format":2}', 'application/json')}).status_code == 422
    data = example()
    data['contracts'][0]['reference'] = '<script>alert(1)</script>'
    assert client.post('/api/operator/contracts/import-preview', files={'file': ('x.json', json.dumps(data).encode(), 'application/json')}).status_code == 200
    from procurement_contract import sources
    monkeypatch.setattr(sources, 'REGISTRY_SHA256', '0' * 64)
    assert client.get('/api/operator/contracts/source').status_code == 503
    assert client.post('/api/operator/contracts/review', json=example()).status_code == 503
