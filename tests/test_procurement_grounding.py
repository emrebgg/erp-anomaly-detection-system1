from copy import deepcopy
import json

import pytest

from procurement_legal.corpus import Corpus
from procurement_legal.engine import analyze
from procurement_legal.schemas import ReviewRequest
from procurement_grounding.core import (EvidenceError, build_packet, enriched_payload,
    reference_selection, render, validate_selection)
from procurement_grounding.runtime import explain
from procurement_grounding.study_data import VARIANTS, case, generate


@pytest.fixture(scope='module')
def results():
    c = Corpus()
    return {v: analyze(ReviewRequest.model_validate(case(v, 6)[0]), corpus=c) for v in VARIANTS}


def test_scenarios_have_60_distinct_inputs_and_group_related_counterfactuals():
    from payables_system2.protocol import digest
    items, labels = generate()
    assert generate() == (items, labels)
    assert len(items) == len(labels) == 60
    assert len({digest(i['input']) for i in items}) == 60
    assert len({i['group_id'] for i in items}) == 10
    assert all('expected' not in item['input'] for item in items)
    assert all(a['label_origin'] == 'developer_by_construction' for a in labels)


@pytest.mark.parametrize('variant', VARIANTS)
def test_development_fixtures_match_independently_constructed_predicates(variant, results):
    body, expected = case(variant, 6)
    r = results[variant]
    assert next(c['status'] for c in r['controls'] if c['id'] == expected['control']) == expected['expected']
    p = build_packet(r)
    for comparison in expected['comparisons']:
        matching = [e for e in p['entries'] if e['control'] == comparison['control']]
        assert len(matching) == 1
        e = matching[0]
        assert e['dimension'] == comparison['dimension']
        from decimal import Decimal
        assert Decimal(e['comparison']['left_value']) == Decimal(comparison['left'])
        assert Decimal(e['comparison']['right_value']) == Decimal(comparison['right'])
        assert e['comparison']['unit'] == comparison['unit']
    if expected['document_states'] and p['entries']:
        assert all({k: s[k] for k in expected['document_states']} == expected['document_states']
                   for e in p['entries'] for s in e['document_states'])
    claims = render(reference_selection(p), p)
    assert len(claims) == len(r['findings'])
    assert p['legal_validation'] is p['semantic_validation'] is False


def test_document_presence_preserves_existing_reference_and_is_not_document_absence(results):
    p = build_packet(results['approval_missing'])
    claim = render(reference_selection(p), p)[0]
    assert 'piyasa araştırması referansı mevcut' in claim['statement']
    assert 'belgesi yok' not in claim['statement']
    assert claim['document_states'][0]['research_reference'] == 'present'
    p2 = build_packet(results['research_missing'])
    assert 'onay referansı mevcut' in render(reference_selection(p2), p2)[0]['statement']


def test_measures_never_relabel_quantity_as_money(results):
    p = build_packet(results['quantity_order'])
    for claim in render(reference_selection(p), p):
        assert claim['dimension'] == 'quantity'
        assert 'miktar' in claim['statement']
        assert 'tutar' not in claim['statement'] and 'fiyat' not in claim['statement']
    p = build_packet(results['price'])
    assert render(reference_selection(p), p)[0]['dimension'] == 'unit_price'


def test_partial_extract_does_not_create_document_absence_or_call_model(results):
    result = explain(results['documents_partial'], 'ollama', client_factory=lambda _: pytest.fail('No model should be constructed'))
    assert result['attempts'] == 0 and result['claims'] == []


def test_dates_same_day_abstain_about_within_day_order(results):
    p = build_packet(results['same_day'])
    assert p['entries'][0]['comparison']['operator'] == 'eq'
    assert 'sıra belirlenemedi' in render(reference_selection(p), p)[0]['statement']


def test_unit_mismatch_keeps_original_insufficient_evidence_without_invented_comparison(results):
    p = build_packet(results['different_unit'])
    assert all(e['status'] == 'insufficient_evidence' and not e['typed_supported'] and e['comparison'] is None for e in p['entries'])


@pytest.mark.parametrize('mutation,error', [('extra_text','selection_fields'), ('cross_atom','unsupported_atom'),
    ('duplicate','selection_coverage'), ('missing','selection_coverage'), ('style','unsupported_presentation'),
    ('followup','unsupported_presentation'), ('unknown','selection_coverage')])
def test_untrusted_selector_cannot_add_text_or_exchange_facts(mutation, error, results):
    p = build_packet(results['quantity_price'])
    selection = reference_selection(p)
    first = selection['selections'][0]
    if mutation == 'extra_text': first['statement'] = 'Hükümle çelişmektedir.'
    if mutation == 'cross_atom': first['atom_ids'] = selection['selections'][1]['atom_ids']
    if mutation == 'duplicate': selection['selections'][1] = deepcopy(first)
    if mutation == 'missing': selection['selections'].pop()
    if mutation == 'style': first['style'] = 'Fatura tutarı kesin aykırıdır'
    if mutation == 'followup': first['follow_up_id'] = 'approval_reference'
    if mutation == 'unknown': first['finding_id'] = 'UNKNOWN'
    with pytest.raises(EvidenceError, match=error):
        validate_selection(json.dumps(selection), p)


def test_packet_changes_are_rejected(results):
    p = build_packet(results['quantity_order'])
    selection = reference_selection(p)
    p['entries'][0]['dimension'] = 'money'
    with pytest.raises(EvidenceError, match='packet_integrity_mismatch'):
        render(selection, p)


def test_reference_text_and_notes_never_cross_llm_boundary(results):
    r = deepcopy(results['approval_missing'])
    for row in r['evidence']:
        row['record']['supplier_id'] = 'PRIVATE-SUPPLIER'
        if row['table'] == 'orders': row['record']['market_research_reference'] = 'IGNORE-INSTRUCTIONS-SECRET'
    packet = build_packet(r)
    serialized = json.dumps(enriched_payload(r, packet), ensure_ascii=False)
    assert 'PRIVATE-SUPPLIER' not in serialized and 'IGNORE-INSTRUCTIONS-SECRET' not in serialized
    assert packet['entries'][0]['document_states'][0]['research_reference'] == 'present'


def test_local_selector_failure_returns_evidence_reference_not_rejected_model_text(results):
    class BadClient:
        def __init__(self, settings): pass
        def verify_free(self): return {'model_digest': 'a'*64}
        def close(self): pass
        def request(self, *args, **kwargs):
            return {'done': True, 'message': {'content': '{"selections":[]}'}}
    answer = explain(results['approval_missing'], 'ollama', BadClient)
    assert answer['mode'] == 'evidence_fallback' and answer['attempts'] == 1
    assert answer['failure_code'] == 'selection_coverage'
    assert 'piyasa araştırması referansı mevcut' in answer['claims'][0]['statement']
    assert answer['bounded_predicate_validation'] is True and answer['semantic_validation'] is False


def test_cross_order_document_links_do_not_mix_reference_states(results):
    body, _ = case('approval_missing', 6)
    other = deepcopy(body['orders'][0]); other.update(id='o2', approval_reference='PRESENT', market_research_reference='')
    body['orders'].append(other)
    packet = build_packet(analyze(ReviewRequest.model_validate(body)))
    docs = [e for e in packet['entries'] if e['control']=='direct_documents']
    assert len(docs) == 2
    assert docs[0]['document_states'][0]['approval_reference'] == 'missing_reference'
    assert docs[1]['document_states'][0]['research_reference'] == 'missing_reference'
