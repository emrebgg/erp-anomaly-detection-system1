from copy import deepcopy
import gzip
import json
from fastapi.testclient import TestClient
import pytest
from payables_system2.protocol import digest
from procurement_legal.corpus import Corpus
from procurement_payment.core import assemble, validate_review, packet, default_selection, validate_selection
from procurement_payment.examples import example
from procurement_payment.runtime import review
from procurement_payment.schemas import PaymentRequest
from procurement_desktop.app import create_app


@pytest.fixture(scope='module')
def corpus(): return Corpus()


def checks(data, corpus, control):
    return [r for r in assemble(data, 'a' * 64, corpus)['checks'] if r['control'] == control]


def split_bank(data, same_invoice=False):
    first = data['bank_transactions'][0]
    second = deepcopy(first)
    second.update(id='BANKA-02', account_id='HESAP-02', transaction_key='GERCEK-HAREKET-02', amount='400.00')
    first['amount'] = '600.00'
    data['bank_transactions'].append(second)
    data['allocations'][1]['bank_transaction_id'] = second['id']
    if same_invoice:
        data['payments'][1].update(invoice_id='FATURA-01', amount='600.00')
        second['amount'] = '600.00'
    return data


def test_legitimate_one_bank_transfer_many_invoices_is_not_duplicate(corpus):
    value = assemble(example('balanced'), 'a' * 64, corpus)
    assert all(c['status'] == 'no_signal' for c in value['checks'])
    assert value['entries'] == [] and value['confirmed_violation_count'] is None


def test_same_reference_on_distinct_accounts_is_scoped(corpus):
    data = split_bank(example('balanced'))
    assert all(c['status'] == 'no_signal' for c in assemble(data, 'a' * 64, corpus)['checks'])
    data['bank_transactions'][1]['account_id'] = 'HESAP-01'
    assert all(c['status'] == 'no_signal' for c in assemble(data, 'a' * 64, corpus)['checks'])


def test_two_individually_reconciled_bank_transfers_can_overpay_one_invoice(corpus):
    data = split_bank(example('balanced'), same_invoice=True)
    assert all(c['status'] == 'no_signal' for c in checks(data, corpus, 'allocation_amount'))
    assert checks(data, corpus, 'invoice_payment_total')[0]['status'] == 'review_candidate'
    data['payments'][1]['amount'] = data['bank_transactions'][1]['amount'] = '0.01'
    assert checks(data, corpus, 'invoice_payment_total')[0]['status'] == 'review_candidate'


@pytest.mark.parametrize('second,total,expected', [('199.99', '799.99', 'no_signal'), ('200.00', '800.00', 'no_signal'), ('200.01', '800.01', 'review_candidate')])
def test_invoice_installment_boundary_uses_exact_decimals(corpus, second, total, expected):
    data = split_bank(example('balanced'), same_invoice=True)
    data['invoices'][0]['amount'] = '800.00'
    data['payments'][1]['amount'] = data['bank_transactions'][1]['amount'] = second
    assert checks(data, corpus, 'invoice_payment_total')[0]['status'] == expected


@pytest.mark.parametrize('amount,expected', [('999.99', 'review_candidate'), ('1000.00', 'no_signal'), ('1000.01', 'review_candidate')])
def test_bank_allocation_decimal_boundary(corpus, amount, expected):
    data = example('balanced')
    data['bank_transactions'][0]['amount'] = amount
    assert checks(data, corpus, 'allocation_amount')[0]['status'] == expected


@pytest.mark.parametrize('field', ['payments_complete', 'allocations_complete', 'bank_extract_complete'])
def test_completeness_gaps_are_not_promoted(corpus, field):
    data = example()
    data[field] = False
    assert checks(data, corpus, 'allocation_amount')[0]['status'] == 'insufficient_evidence'
    assert not any(e['legal_state'] == 'conditional_concern' for e in assemble(data, 'a' * 64, corpus)['entries'])


@pytest.mark.parametrize('field', ['account_id', 'transaction_key', 'bank_reference', 'source_reference'])
def test_missing_bank_identity_prevents_supported_reconciliation(corpus, field):
    data = example('balanced')
    data['bank_transactions'][0][field] = ''
    assert checks(data, corpus, 'allocation_amount')[0]['status'] == 'insufficient_evidence'


def test_duplicate_real_bank_key_not_double_counted_as_distinct_cash(corpus):
    data = split_bank(example('balanced'))
    data['bank_transactions'][1].update(account_id='HESAP-01', transaction_key='GERCEK-HAREKET-01')
    assert all(c['status'] == 'insufficient_evidence' for c in checks(data, corpus, 'allocation_amount'))


def test_pending_version_of_same_bank_key_does_not_invalidate_posted_transfer(corpus):
    data = example('balanced')
    pending = deepcopy(data['bank_transactions'][0])
    pending.update(id='BANKA-BEKLEYEN', status='pending')
    data['bank_transactions'].append(pending)
    assert checks(data, corpus, 'allocation_amount')[0]['status'] == 'no_signal'
    assert checks(data, corpus, 'shared_reference')[0]['status'] == 'no_signal'


def test_mixed_pending_and_posted_reference_not_accused_of_duplicate_reference(corpus):
    data = split_bank(example('balanced'))
    data['bank_transactions'][1]['status'] = 'pending'
    assert checks(data, corpus, 'shared_reference')[0]['status'] == 'no_signal'
    # Completed ERP payment linked to pending cash still lacks a settled bank basis.
    assert any(c['status'] == 'insufficient_evidence' for c in checks(data, corpus, 'invoice_payment_total'))


def test_explicit_bank_reversal_blocks_unnetted_amount_and_invoice_promotion(corpus):
    data = example('balanced')
    reverse = deepcopy(data['bank_transactions'][0])
    reverse.update(id='IADE-01', direction='credit', reversal_of_id='BANKA-01')
    data['bank_transactions'].append(reverse)
    assert checks(data, corpus, 'allocation_amount')[0]['status'] == 'insufficient_evidence'
    assert all(c['status'] == 'insufficient_evidence' for c in checks(data, corpus, 'invoice_payment_total'))


def test_erp_reverse_blocks_unnetted_invoice_total(corpus):
    data = example('balanced')
    p = deepcopy(data['payments'][0]); p.update(id='TERS-01', status='reversed')
    data['payments'].append(p)
    assert checks(data, corpus, 'allocation_amount')[0]['status'] == 'insufficient_evidence'


def test_dangling_bank_reversal_is_visible(corpus):
    data = example('balanced')
    reverse = deepcopy(data['bank_transactions'][0])
    reverse.update(id='IADE-01', direction='credit', reversal_of_id='EKSIK-HAREKET')
    data['bank_transactions'].append(reverse)
    assert checks(data, corpus, 'bank_reversal_link')[0]['status'] == 'insufficient_evidence'


def test_preinvoice_payment_requires_advance_reconciliation(corpus):
    data = example('balanced')
    data['invoices'][0]['date'] = '2026-10-06'
    assert checks(data, corpus, 'allocation_amount')[0]['status'] == 'insufficient_evidence'


@pytest.mark.parametrize('patch', [{'direction': 'credit'}, {'status': 'pending'}, {'status': 'reversed'}, {'purpose': 'other'}, {'transaction_type': 'batch'}])
def test_unsupported_or_inactive_bank_rows_are_excluded(corpus, patch):
    data = example('balanced')
    data['bank_transactions'][0].update(patch)
    assert all(c['status'] == 'excluded' for c in checks(data, corpus, 'allocation_amount'))


@pytest.mark.parametrize('patch', [{'direction': 'unknown'}, {'purpose': 'unknown'}, {'transaction_type': 'unknown'}])
def test_unknown_bank_metadata_is_insufficient_not_excluded(corpus, patch):
    data = example('balanced')
    data['bank_transactions'][0].update(patch)
    assert checks(data, corpus, 'allocation_amount')[0]['status'] == 'insufficient_evidence'


def test_payee_mismatch_needs_canonical_mapping_reference(corpus):
    data = example('wrong_payee')
    assert checks(data, corpus, 'allocation_parties')[0]['status'] == 'review_candidate'
    data['bank_transactions'][0]['party_mapping_reference'] = ''
    assert checks(data, corpus, 'allocation_parties')[0]['status'] == 'insufficient_evidence'


@pytest.mark.parametrize('kind', ['advance', 'unknown'])
def test_advance_or_unknown_payment_not_promoted_as_settlement(corpus, kind):
    data = example()
    data['payments'][0]['kind'] = kind
    assert checks(data, corpus, 'allocation_amount')[0]['status'] == 'insufficient_evidence'
    assert all(c['status'] == 'insufficient_evidence' for c in checks(data, corpus, 'invoice_payment_total'))


def test_cross_currency_does_not_add_incompatible_amounts(corpus):
    data = example()
    data['payments'][0]['currency'] = 'USD'
    value = assemble(data, 'a' * 64, corpus)
    e = next(e for e in value['entries'] if e['control'] == 'allocation_amount')
    assert e['status'] == 'insufficient_evidence'
    assert any(f['value'] == 'Karşılaştırılmadı' for f in e['facts'])
    invoice = next(e for e in value['entries'] if e['control'] == 'invoice_payment_total')
    assert any('karşılaştırılmadı' in f['value'] for f in invoice['facts'])


def test_missing_and_dangling_links_remain_visible_with_noncolliding_ids(corpus):
    data = example('unresolved')
    data['payments'][0]['id'] = 'A:X'
    data['allocations'] = [{'id': 'X', 'payment_id': 'EKSIK-ODEME', 'bank_transaction_id': 'EKSIK-BANKA'}]
    value = assemble(data, 'a' * 64, corpus)
    assert len({c['id'] for c in value['checks']}) == len(value['checks'])
    assert len([c for c in value['checks'] if c['control'] == 'payment_link']) == 3
    assert any('bulunamadı' in e['observation'] for e in value['entries'])


def test_missing_invoice_not_invented_or_silently_ignored(corpus):
    data = example('balanced'); data['invoices'] = []
    assert all(c['status'] == 'insufficient_evidence' for c in checks(data, corpus, 'allocation_amount'))


def test_unmatched_declared_procurement_bank_row_requires_complete_extraction(corpus):
    data = example('balanced'); data['allocations'] = []
    assert checks(data, corpus, 'bank_link')[0]['status'] == 'review_candidate'
    data['allocations_complete'] = False
    assert checks(data, corpus, 'bank_link')[0]['status'] == 'insufficient_evidence'


@pytest.mark.parametrize('bad', ['duplicate_payment', 'duplicate_bank', 'double_allocation', 'bool_amount', 'zero_amount', 'negative_amount', 'nonfinite', 'future', 'timestamp', 'self_reversal', 'debit_reversal', 'extra', 'empty'])
def test_schema_rejects_corrupt_input(bad):
    data = example()
    if bad == 'duplicate_payment': data['payments'][1]['id'] = data['payments'][0]['id']
    elif bad == 'duplicate_bank': data['bank_transactions'].append(deepcopy(data['bank_transactions'][0]))
    elif bad == 'double_allocation': data['allocations'][1]['payment_id'] = data['allocations'][0]['payment_id']
    elif bad == 'bool_amount': data['bank_transactions'][0]['amount'] = True
    elif bad == 'zero_amount': data['bank_transactions'][0]['amount'] = '0'
    elif bad == 'negative_amount': data['payments'][0]['amount'] = '-1'
    elif bad == 'nonfinite': data['bank_transactions'][0]['amount'] = 'NaN'
    elif bad == 'future': data['bank_transactions'][0]['date'] = '2026-11-04'
    elif bad == 'timestamp': data['bank_transactions'][0]['date'] = '2026-10-05T00:00:00'
    elif bad == 'self_reversal': data['bank_transactions'][0].update(direction='credit', reversal_of_id='BANKA-01')
    elif bad == 'debit_reversal': data['bank_transactions'][0]['reversal_of_id'] = 'OTHER'
    elif bad == 'extra': data['patient_records'] = []
    else: data.update(payments=[], bank_transactions=[])
    with pytest.raises(ValueError): PaymentRequest.model_validate(data)


def test_results_and_evidence_links_stable_under_record_permutation(corpus):
    data = example()
    first = assemble(data, 'a' * 64, corpus)
    for key in ('invoices', 'payments', 'bank_transactions', 'allocations'): data[key].reverse()
    second = assemble(data, 'a' * 64, corpus)
    assert first['checks'] == second['checks'] and first['entries'] == second['entries']
    ids = {r['id'] for r in first['evidence']}
    assert all(set(f['evidence_ids']) <= ids for e in first['entries'] for f in e['facts'])


def test_source_gap_and_scope_are_never_turned_into_legal_verdict(corpus):
    data = example()
    value = assemble(data, 'a' * 64, corpus)
    assert value['source_promotion_allowed'] is False and value['confirmed_violation_count'] is None
    assert all(e['legal_state'] == 'insufficient_basis' for e in value['entries'])
    data['context'].update(institution_type='private_hospital', budget_scope='exempt')
    value = assemble(data, 'a' * 64, corpus)
    assert all(e['legal_state'] == 'no_legal_basis' for e in value['entries'])
    assert any(c['status'] == 'review_candidate' for c in value['checks'])


def test_selection_rejects_omitted_facts_foreign_questions_and_legal_promotion(corpus):
    payload = packet(assemble(example(), 'a' * 64, corpus)['entries'])
    assert payload['law_selection_allowed'] is False
    for bad in ('facts', 'question', 'verdict'):
        selected = default_selection(payload)
        if bad == 'facts': selected['selections'][0]['fact_ids'] = []
        elif bad == 'question': selected['selections'][0]['question_ids'] = ['OTHER:Q1']
        else: selected['verdict'] = 'guilty'
        with pytest.raises(ValueError): validate_selection(selected, payload)


def test_bounded_model_selection_and_no_call_for_balanced_input(corpus):
    calls = []
    class Fake:
        def __init__(self, settings): pass
        def verify_free(self): return {'model_digest': 'a' * 64}
        def close(self): pass
        def request(self, *args, **kwargs):
            calls.append(kwargs['json'])
            payload = json.loads(kwargs['json']['messages'][1]['content'])
            return {'done': True, 'message': {'content': json.dumps({'priorities': [{'case': e['case'], 'questions': [1]} for e in payload['cases']]})}}
    data = example(); data['provider'] = 'ollama'
    value = review(PaymentRequest.model_validate(data), 'a' * 64, corpus, Fake)
    assert value['mode'] == 'llm_selection' and len(calls) == 1
    validate_review(value, 'a' * 64)
    data = example('balanced'); data['provider'] = 'ollama'
    assert review(PaymentRequest.model_validate(data), 'a' * 64, corpus, Fake)['mode'] == 'no_findings'
    assert len(calls) == 1


def test_rehashed_forged_legal_verdict_base_and_context_rejected(corpus):
    value = assemble(example(), 'a' * 64, corpus)
    value['entries'][0]['legal_verdict'] = 'confirmed'
    value['review_sha256'] = digest({k: v for k, v in value.items() if k != 'review_sha256'})
    with pytest.raises(ValueError): validate_review(value, 'a' * 64)
    correct = assemble(example(), 'a' * 64, corpus)
    with pytest.raises(ValueError): validate_review(correct, 'b' * 64)
    ctx = PaymentRequest.model_validate(example()).context.model_dump(mode='json'); ctx['country'] = 'foreign'
    with pytest.raises(ValueError): validate_review(correct, 'a' * 64, ctx)


def test_save_report_reopen_backup_and_forged_restore_rejected(tmp_path):
    client = TestClient(create_app(folder=tmp_path / 'records'))
    data = example(); data['bank_transactions'][0]['source_reference'] = '<img src=x onerror=alert(1)>'
    r = client.post('/api/operator/payments/review', json=data)
    assert r.status_code == 200, r.text
    value = r.json()
    assert client.get('/api/operator/cases').json()['total'] == 0
    save = {'session_id': value['review_session_id'], 'expected_analysis_sha256': value['analysis_sha256'], 'title': 'Mutabakat denemesi'}
    assert client.post('/api/operator/cases', json=save).status_code == 409
    save['expected_payment_sha256'] = value['payment_review']['review_sha256']
    saved = client.post('/api/operator/cases', json=save)
    assert saved.status_code == 200, saved.text
    identity = saved.json()['case']['id']
    html = client.get(f'/api/operator/cases/{identity}/report')
    assert html.status_code == 200 and '1000.00' in html.text and '900.00' in html.text
    assert '<img src=x' not in html.text and '&lt;img' in html.text
    assert 'İnceleme bulgusu oluşmadı' not in html.text
    assert client.get(f'/api/operator/cases/{identity}/input').json()['payment_input']['format'] == 'procurement_payment_v1'
    backup = client.get('/api/operator/backup').content
    other = TestClient(create_app(folder=tmp_path / 'restore'))
    preview = other.post('/api/operator/backup/preview', files={'file': ('backup.gz', backup, 'application/gzip')})
    assert preview.status_code == 200, preview.text
    assert other.post('/api/operator/backup/restore', json={'preview_id': preview.json()['preview_id']}).json()['added'] == 1
    assert other.get(f'/api/operator/cases/{identity}').json()['snapshot']['result']['payment_review']['review_sha256'] == save['expected_payment_sha256']
    bad = json.loads(gzip.decompress(backup)); snap = json.loads(bad['cases'][0]['case']['snapshot'])
    snap['result']['payment_review']['source_promotion_allowed'] = True
    bad['cases'][0]['case']['snapshot'] = json.dumps(snap); bad['cases'][0]['case']['snapshot_sha256'] = digest(snap)
    assert other.post('/api/operator/backup/preview', files={'file': ('bad.gz', gzip.compress(json.dumps(bad).encode()), 'application/gzip')}).status_code == 422


def test_import_duplicate_keys_standard_file_conversion_and_example_shapes(tmp_path):
    client = TestClient(create_app(folder=tmp_path / 'records'))
    assert client.post('/api/operator/payments/import-preview', files={'file': ('x.json', b'{"format":1,"format":2}', 'application/json')}).status_code == 422
    data = example('balanced')
    standard = {k: data[k] for k in ('context', 'invoices', 'payments', 'payments_complete')}
    result = client.post('/api/operator/payments/import-preview', files={'file': ('standard.json', json.dumps(standard).encode(), 'application/json')})
    assert result.status_code == 200, result.text
    assert result.json()['input']['bank_transactions'] == [] and len(result.json()['notices']) == 2
    for kind in ('balanced', 'overallocated', 'unresolved', 'wrong_payee'):
        response = client.get('/api/operator/payments/example?kind=' + kind)
        assert response.status_code == 200
        PaymentRequest.model_validate(response.json())


def test_standard_excel_import_uses_existing_verified_template(tmp_path):
    client = TestClient(create_app(folder=tmp_path / 'records'))
    template = client.get('/api/procurement-legal/templates/example')
    assert template.status_code == 200
    result = client.post('/api/operator/payments/import-preview', files={'file': ('example.xlsx', template.content, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')})
    assert result.status_code == 200, result.text
    assert result.json()['input']['payments'] and len(result.json()['notices']) == 2


def test_provider_failure_uses_grounded_questions(corpus):
    from payables_system2.client import ProviderError
    class Offline:
        def __init__(self, settings): pass
        def verify_free(self): raise ProviderError('local_unavailable')
        def close(self): pass
    data = example(); data['provider'] = 'ollama'
    value = review(PaymentRequest.model_validate(data), 'a' * 64, corpus, Offline)
    assert value['mode'] == 'fallback' and value['attempts'] == 0
    assert value['entries'] and value['source_promotion_allowed'] is False
    validate_review(value, 'a' * 64)


@pytest.mark.parametrize('bad', ['bool_case', 'duplicate_case', 'bool_question', 'foreign_question', 'extra_verdict', 'duplicate_question'])
def test_compact_model_indices_cannot_change_facts_or_escape_case_questions(corpus, bad):
    from procurement_payment.runtime import expand_selection
    payload = packet(assemble(example(), 'a' * 64, corpus)['entries'])
    rows = [{'case': i, 'questions': [1]} for i in range(1, len(payload['entries']) + 1)]
    value = {'priorities': rows}
    if bad == 'bool_case': rows[0]['case'] = True
    elif bad == 'duplicate_case': rows[1]['case'] = rows[0]['case']
    elif bad == 'bool_question': rows[0]['questions'] = [True]
    elif bad == 'foreign_question': rows[0]['questions'] = [len(payload['entries'][0]['questions']) + 1]
    elif bad == 'extra_verdict': value['verdict'] = 'guilty'
    else: rows[0]['questions'] = [1, 1]
    with pytest.raises(ValueError): expand_selection(json.dumps(value), payload)


def test_compact_selection_reconstructs_all_original_fact_ids(corpus):
    from procurement_payment.runtime import expand_selection
    payload = packet(assemble(example(), 'a' * 64, corpus)['entries'])
    raw = {'priorities': [{'case': i, 'questions': [2, 1]} for i in reversed(range(1, len(payload['entries']) + 1))]}
    selected = expand_selection(json.dumps(raw), payload)
    for row, entry in zip(selected['selections'], payload['entries']):
        assert row['finding_id'] == entry['finding_id']
        assert row['fact_ids'] == [f['id'] for f in entry['facts']]
        assert row['question_ids'] == [entry['questions'][1]['id'], entry['questions'][0]['id']]
