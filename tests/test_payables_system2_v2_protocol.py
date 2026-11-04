import copy
import json

import pytest
from pydantic import ValidationError

from payables_system2_v2.protocol import explanation_quality, messages, schema_for, validate

FAMILIES = ['invoice_repeat', 'payment_validity', 'payment_balance', 'account_matching', 'outside']


def base(source='finrca', families=None):
    return {
        'source': source,
        'primary_record': {'entity_type': 'invoice', 'evidence_aliases': ['R001']},
        'source_task_contract': {'supported_families': families or FAMILIES},
        'records': [
            {'evidence_alias': 'R001', 'table': 'invoices', 'role': 'primary',
             'fields': {'invoice_id': 'MASK-1', 'invoice_total': '1000.00'}},
            {'evidence_alias': 'R002', 'table': 'invoices', 'role': 'candidate',
             'fields': {'invoice_id': 'MASK-2', 'invoice_total': '1000.00'}},
            {'evidence_alias': 'R003', 'table': 'payments', 'role': 'linked',
             'fields': {'payment_id': 'MASK-3', 'payment_amount': '1000.00'}}],
        'computed_facts': [
            {'id': 'F001', 'kind': 'exact_amount_match', 'value': 1000.0, 'unit': 'TRY', 'evidence_aliases': ['R001', 'R002'], 'description': 'Tutarlar birebir aynı.'},
            {'id': 'F002', 'kind': 'residual', 'value': 0.0, 'unit': 'TRY', 'evidence_aliases': ['R003'], 'description': 'Ödeme farkı yok.'}],
        'search_coverage': {'invoices': 'complete', 'payments': 'partial'},
        'policy_cards': [{'id': 'P001', 'title': 'Yöntem', 'source_kind': 'project_method_not_legal_authority',
                          'text': 'Tekrarı yalnız operasyonel kanıtla değerlendir.'}],
    }


def verdict(**overrides):
    value = {
        'classification': 'invoice_repeat',
        'summary': 'R002, R001 ile aynı tedarikçi ve tutardadır; ayrı bir işlem olduğu kanıtlanmadı.',
        'claims': [{'statement': 'R002 aynı tutarlı aday faturadır.', 'fact_ids': ['F001'],
                    'evidence_aliases': ['R001', 'R002'], 'policy_ids': ['P001']}],
        'counterevidence': [{'statement': 'Ödeme tarafında fark görünmüyor.', 'fact_ids': ['F002'],
                             'evidence_aliases': ['R003'], 'policy_ids': []}],
        'missing_information': ['Faturaların düzenlenme zamanı doğrulanmalı.'],
        'recommended_actions': ['İki faturayı kaynak sistemde karşılaştır.']}
    value.update(overrides)
    return value


def test_schema_injects_payload_ids_and_never_empty_enum():
    schema = schema_for(base())
    claim = schema['$defs']['Claim']['properties']
    assert claim['evidence_aliases']['items']['enum'] == ['R001', 'R002', 'R003']
    assert claim['fact_ids']['items']['enum'] == ['F001', 'F002']
    assert claim['policy_ids']['items']['enum'] == ['P001']
    assert schema['properties']['classification']['enum'] == [
        'normal', 'invoice_repeat', 'payment_validity', 'payment_balance', 'account_matching', 'outside',
        'insufficient_evidence']
    assert '"enum": []' not in json.dumps(schema, ensure_ascii=False)
    blind = base()
    blind['computed_facts'] = []
    blind.pop('policy_cards')
    props = schema_for(blind)['$defs']['Claim']['properties']
    for name in ('fact_ids', 'policy_ids'):
        assert props[name]['maxItems'] == 0
        assert 'items' not in props[name] and 'enum' not in props[name]


def test_validate_rejects_unknown_ids_and_unsupported_class():
    payload, bad = base(), verdict()
    bad['claims'][0]['evidence_aliases'] = ['R001', 'R999']
    with pytest.raises(ValueError, match='unsupplied record'):
        validate(json.dumps(bad), payload)
    bad = verdict()
    bad['claims'][0]['fact_ids'] = ['F999']
    with pytest.raises(ValueError, match='unsupplied fact'):
        validate(json.dumps(bad), payload)
    bad = verdict()
    bad['claims'][0]['policy_ids'] = ['P999']
    with pytest.raises(ValueError, match='unsupplied policy'):
        validate(json.dumps(bad), payload)
    with pytest.raises(ValueError, match='not supported'):
        validate(json.dumps(verdict(classification='payment_validity')), base(families=['invoice_repeat']))


def test_claims_need_supplied_records_and_facts_must_be_covered():
    payload = base()
    bad = verdict()
    bad['claims'][0]['evidence_aliases'] = []
    with pytest.raises(ValueError, match='record reference'):
        validate(json.dumps(bad), payload)
    bad = verdict()
    bad['claims'][0]['evidence_aliases'] = ['R001']
    with pytest.raises(ValueError, match='not grounded'):
        validate(json.dumps(bad), payload)
    for field, value in [('statement', 'x' * 601), ('extra', 'nope')]:
        bad = verdict()
        bad['claims'][0][field] = value
        with pytest.raises(ValidationError):
            validate(json.dumps(bad), payload)


def test_hidden_labels_and_hypothesis_answers_are_rejected():
    payload = base()
    payload['records'][0]['fields']['actual_class'] = 'invoice_repeat'
    with pytest.raises(ValueError, match='Evaluator answer'):
        messages(payload)
    payload = base()
    payload['ml_hypothesis'] = {'predicted_class': 'normal', 'actual_label': 'normal',
                                'score': 0.4, 'threshold': 0.5, 'alarm': False}
    with pytest.raises(ValueError, match='label key'):
        schema_for(payload)
    payload['ml_hypothesis'] = {'predicted_class': 'normal', 'label': 'normal',
                                'score': 0.4, 'threshold': 0.5, 'alarm': False}
    with pytest.raises(ValueError, match='label key'):
        messages(payload)


def test_ml_hypothesis_is_optional_and_not_treated_as_gold():
    blind = base()
    system, user = messages(blind)
    assert 'ml_hypothesis' not in user['content'] and 'unverified' in system['content']
    assisted = copy.deepcopy(blind)
    assisted['ml_hypothesis'] = {'predicted_class': 'normal', 'score': 0.9, 'threshold': 0.5, 'alarm': False}
    assert validate(json.dumps(verdict()), assisted)['classification'] == 'invoice_repeat'
    assert '"ml_hypothesis"' in messages(assisted)[1]['content']


def test_valid_verdict_quality_is_explicitly_non_semantic():
    result = validate(json.dumps(verdict()), base())
    assert result == verdict()
    quality = explanation_quality(result, base())
    assert quality['claim_count'] == 2 and quality['citation_count'] == 3
    assert quality['citation_validity'] == 1.0 and quality['supported_reference_count'] == 3
    assert quality['fact_linked_claims'] == 2 and quality['fact_link_coverage'] == 1.0
    assert quality['semantic_validation'] is False and quality['legal_validation'] is False
