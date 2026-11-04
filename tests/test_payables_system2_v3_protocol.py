import json
import pytest
from tests.test_payables_system2_v2_protocol import base,verdict
from payables_system2_v3.protocol import validate,audit_verdict


def clean():
    result=verdict();result['summary']='Kaynaklar tutar benzerliği gösteriyor.'
    result['claims'][0]['statement']='Aday tutar 1000.00 TRY olarak verilmiştir.'
    return result


def test_literals_are_scoped_to_cited_sources_and_not_other_payload_records():
    p=base();p['records'][0]['fields']['currency']='TRY'
    assert validate(json.dumps(clean()),p)['classification']=='invoice_repeat'
    p['records'].append({'evidence_alias':'R099','fields':{'amount':'8888.77','currency':'CAD'}})
    result=clean();result['claims'][0]['statement']='Tutar 8888.77 CAD.'
    with pytest.raises(ValueError,match='unsupported_currency'):validate(json.dumps(result),p)


def test_in_text_fact_code_must_match_structured_citation():
    result=verdict();result['claims'][0]['statement']='F002 bu karşılaştırmayı destekliyor.'
    with pytest.raises(ValueError,match='text_reference_mismatch'):validate(json.dumps(result),base())


def test_dates_and_accounts_must_occur_in_cited_records():
    p=base();p['records'][0]['fields'].update(payment_date='2026-01-02',bank_account_id='ID_123456789abc')
    result=verdict();result['summary']='Kaynak hesap ve tarih kontrolü.'
    result['claims'][0]['statement']='2026-01-02 tarihinde ID_123456789abc hesabı kayıtlıdır.'
    assert validate(json.dumps(result),p)
    result['claims'][0]['statement']='2026-02-02 tarihinde ID_123456789abc hesabı kayıtlıdır.'
    with pytest.raises(ValueError,match='unsupported_date'):validate(json.dumps(result),p)


def test_decimal_rounding_is_allowed_but_invented_percent_is_rejected():
    p=base();p['computed_facts'][0]['value']={'relative_difference':0.8134,'days':5.5956}
    result=verdict();result['summary']='Yakın tutarlı işlem adayı.'
    result['claims'][0]['statement']='Fark %0,81; aralık 5,6 gün.'
    assert validate(json.dumps(result),p)
    result['claims'][0]['statement']='Fark %0,91; aralık 5,6 gün.'
    with pytest.raises(ValueError,match='unsupported_number'):validate(json.dumps(result),p)


def test_audit_never_claims_semantic_or_legal_validation_and_handles_large_literals():
    result=verdict();result['claims'][0]['statement']='Tutar '+('9'*80)+'.'
    audit=audit_verdict(result,base())
    assert not audit['passed'] and audit['semantic_validation'] is False and audit['legal_validation'] is False
