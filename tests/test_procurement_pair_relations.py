"""Semantic safety boundaries of the development relation aggregator."""
from itertools import product
import json

import pytest

from research_tools import procurement_pair_cases as cases
from research_tools import procurement_pair_relations as pair


@pytest.mark.parametrize('raw', [
    '{"relation":"entails","relation":"contradicts"}',
    '{"relation":"supported"}', '{"relation":true}',
    '{"relation":"entails","evidence_ids":["F1"]}',
    '[]', '{"relation":["entails"]}',
])
def test_unbound_or_duplicate_output_rejected(raw):
    with pytest.raises(ValueError):
        pair.validate(raw)


def test_same_relation_has_different_truth_for_fact_and_claim():
    row = {'premise_id': 'p', 'kind': 'facts', 'relation': 'entails'}
    assert pair.merge([row])['value'] == 'true'
    claim = pair.merge([{**row, 'kind': 'party_claims'}])
    assert claim['value'] == 'unknown' and claim['claims'][0]['relation'] == 'entails'
    assert claim['legal_validation'] is False and claim['semantic_validation'] is False


def test_claim_cannot_erase_or_conflict_with_a_fact():
    rows = [{'premise_id': 'F1', 'kind': 'facts', 'relation': 'entails'},
            {'premise_id': 'C1', 'kind': 'party_claims', 'relation': 'contradicts'}]
    merged = pair.merge(rows)
    assert merged['value'] == 'true'
    assert merged['claims'] == [rows[1]]
    assert merged['fact_relations']['contradicts'] == []


def test_conflicting_facts_keep_both_ids_and_do_not_use_last_sentence():
    rows = [{'premise_id': 'F1', 'kind': 'facts', 'relation': 'entails'},
            {'premise_id': 'F2', 'kind': 'facts', 'relation': 'contradicts'}]
    a, b = pair.merge(rows), pair.merge(list(reversed(rows)))
    assert a == b and a['value'] == 'conflict'
    assert a['fact_relations']['entails'] == ['F1']
    assert a['fact_relations']['contradicts'] == ['F2']
    with pytest.raises(ValueError, match='pair_merge_row'):
        pair.merge(rows + [rows[0]])


def test_missing_relation_is_not_negative():
    assert pair.merge([])['value'] == 'unknown'
    assert pair.merge([{'premise_id': 'F1', 'kind': 'facts', 'relation': 'undetermined'}])['value'] == 'unknown'


@pytest.mark.parametrize('stocking,emergency', list(product(('true', 'false', 'unknown'), repeat=2)))
def test_medical_or_preserves_unknown(stocking, emergency):
    expected = ('no_concern_in_given_scope' if 'true' in (stocking, emergency)
                else 'conditional_concern' if stocking == emergency == 'false' else 'insufficient_basis')
    assert pair.state('medical_medicines', {'M0': 'true', 'M1': 'true', 'M2': stocking, 'M3': emergency}) == expected


def test_positive_exception_polarity_and_unknown_authorization():
    base = {'A1': 'true', 'A2': 'true', 'A3': 'false', 'A4': 'false'}
    assert pair.state('annual_budget', base) == 'conditional_concern'
    assert pair.state('annual_budget', {**base, 'A3': 'true'}) == 'no_concern_in_given_scope'
    assert pair.state('annual_budget', {**base, 'A4': 'unknown'}) == 'insufficient_basis'


def test_reference_relations_reproduce_separately_declared_case_values_and_states():
    items = cases.items()
    for case in cases.cases():
        values = {atom: pair.merge([{'premise_id': x['premise_id'], 'kind': x['kind'], 'relation': x['reference_relation']}
            for x in items if x['case_id'] == case['id'] and x['atom'] == atom])['value'] for atom in case['reference_values']}
        assert values == case['reference_values'], case['name']
        assert pair.state(case['given_family'], values) == case['reference_state'], case['name']


def test_requests_do_not_leak_reference_family_names_or_provenance():
    items = cases.items()
    for item in items:
        request = pair.request(item['payload'], next(iter(pair.MODELS)))
        user = json.loads(request['messages'][1]['content'])
        assert set(user) == {'premise', 'hypothesis'}
        assert 'reference_relation' not in user and 'kind' not in user and 'case_id' not in user
    claim = next(x for x in items if x['case_id'] == 'G19' and x['premise_id'] == 'C1' and x['atom'] == 'M3')
    fact = next(x for x in items if x['case_id'] == 'G20' and x['premise_id'] == 'F3' and x['atom'] == 'M3')
    assert claim['payload'] == fact['payload'] and claim['pair_sha256'] == fact['pair_sha256']
    assert claim['reference_relation'] == fact['reference_relation'] == 'entails'
