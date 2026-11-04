from copy import deepcopy
import gzip

import pytest

from procurement_legal.corpus import Corpus
from procurement_legal.engine import analyze
from procurement_legal.schemas import ReviewRequest
from procurement_reasoning.core import assemble, floor, packet


@pytest.fixture(scope='module')
def corpus():
    return Corpus()


def payment_case():
    return {'context': {'country': 'TR', 'institution_type': 'public_hospital', 'procurement_scope': 'included',
                        'budget_scope': 'included', 'scope_reference': 'SENTETIK-KAPSAM', 'audit_date': '2026-11-03',
                        'data_origin': 'synthetic_demo'},
            'payments_complete': True,
            'invoices': [{'id': 'I1', 'buyer_id': 'B', 'supplier_id': 'S', 'invoice_no': 'F1',
                          'date': '2026-10-01', 'amount': '100.00', 'currency': 'TRY'}],
            'payments': [{'id': 'P1', 'invoice_id': 'I1', 'date': '2026-10-02', 'amount': '100.00',
                          'currency': 'TRY', 'kind': 'settlement', 'bank_reference': 'BANK-1'},
                         {'id': 'P2', 'invoice_id': 'I1', 'date': '2026-10-03', 'amount': '50.00',
                          'currency': 'TRY', 'kind': 'settlement', 'bank_reference': 'BANK-2'}]}


@pytest.mark.parametrize('day,expected', [('2005-12-31', 'no_version_at_date'), ('2006-01-01', 'verified'),
                                         ('2026-11-03', 'verified'), ('2026-11-04', 'beyond_verification_date')])
def test_budget_commencement_and_observation_bounds(corpus, day, expected):
    result = corpus.resolve('TR-5018-33', day)
    assert result['status'] == expected
    if expected == 'verified':
        assert len(result['document_sha256']) == 3
        assert '5018-33p1-current' in result['excerpt_ids']


def test_refreshing_budget_does_not_refresh_other_provisions(corpus):
    for source in ('TR-4734-5', 'TR-213-230', 'TR-KGT-22-REPEALED'):
        assert corpus.resolve(source, '2026-11-02')['status'] == 'beyond_verification_date'


def test_official_utf8_transport_is_not_decoded_using_obsolete_word_meta(corpus):
    document = corpus.data['documents']['uyap-5018-2026']
    raw = gzip.decompress((corpus.root / document['file']).read_bytes())
    assert b'charset=Windows-1254' in raw
    assert 'Bütçelerden' in raw.decode('utf-8', errors='strict')
    with pytest.raises(UnicodeDecodeError): raw.decode('cp1254', errors='strict')
    text = corpus.excerpts['5018-33p1-current']['text']
    assert 'Bütçelerden' in text and '\ufffd' not in text and 'BÃ' not in text


def test_payment_concern_has_current_scoped_non_final_budget_argument(corpus):
    result = analyze(ReviewRequest.model_validate(payment_case()), corpus=corpus)
    entry = next(e for e in floor(result) if e['control'] == 'payment_repeat')
    assert entry['state'] == 'conditional_concern'
    argument = entry['arguments'][0]
    assert argument['source_id'] == 'TR-5018-33'
    assert argument['source_excerpts'][0]['id'] == '5018-33p1-current'
    assert 'm.33/1' in argument['conditional_application']
    assert entry['questions'] and entry['counterpoints']
    assert assemble(result)['confirmed_violation_count'] is None
    assert any(a['source_id'] == 'TR-5018-33' for e in packet(floor(result))['entries'] for a in e['arguments'])


@pytest.mark.parametrize('patch', [{'country': 'foreign'}, {'budget_scope': 'unknown'},
                                  {'institution_type': 'private_hospital', 'budget_scope': 'exempt'},
                                  {'scope_reference': ''}])
def test_current_source_does_not_override_institution_scope(corpus, patch):
    data = payment_case(); data['context'].update(patch)
    entry = next(e for e in floor(analyze(ReviewRequest.model_validate(data), corpus=corpus)) if e['control'] == 'payment_repeat')
    assert entry['state'] == 'insufficient_basis'


@pytest.mark.parametrize('missing', ['5018-33p1-current', '5018-original-first-sentence', '5436-10a9', '5436-18-f', '5018-current-7592'])
def test_each_amendment_or_current_text_evidence_is_required(corpus, missing):
    damaged = deepcopy(corpus)
    damaged.excerpts[missing]['verified'] = False
    assert damaged.resolve('TR-5018-33', '2026-10-01')['status'] == 'integrity_failed'


def test_current_text_must_still_match_reconstructed_first_paragraph(corpus):
    damaged = deepcopy(corpus)
    damaged.excerpts['5018-33p1-current']['text'] = 'Başka bir hüküm'
    assert damaged.resolve('TR-5018-33', '2026-10-01')['status'] == 'integrity_failed'


def test_shared_reference_across_invoices_requires_allocation_but_legitimate_bulk_payment_is_clean(corpus):
    from procurement_payment.examples import example
    from procurement_payment.core import compute
    data = example('balanced')
    base = {k: data[k] for k in ('context', 'invoices', 'payments', 'payments_complete')}
    result = analyze(ReviewRequest.model_validate(base), corpus=corpus)
    findings = [f for f in result['findings'] if f['control'] == 'payment_repeat']
    assert len(findings) == 2 and all(f['status'] == 'insufficient_evidence' for f in findings)
    assert all('belgeli dağıtım' in ' '.join(f['missing_information']) for f in findings)
    assert compute(data, result['analysis_sha256'], corpus)['entries'] == []


def test_reversal_with_its_own_bank_reference_cannot_be_ignored(corpus):
    data = payment_case()
    data['payments'].append({**data['payments'][1], 'id': 'R1', 'status': 'reversed', 'bank_reference': 'REVERSAL-OWN-REF'})
    result = analyze(ReviewRequest.model_validate(data), corpus=corpus)
    finding = next(f for f in result['findings'] if f['control'] == 'payment_repeat')
    assert finding['status'] == 'insufficient_evidence'
    assert 'referansı farklı' in ' '.join(finding['missing_information'])
