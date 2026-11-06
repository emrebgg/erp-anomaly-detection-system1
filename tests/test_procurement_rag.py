"""Retrieval/gate regression checks; no independent legal-relevance labels."""
from copy import deepcopy
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from payables_system2.protocol import digest
from procurement_desktop.app import create_app
from procurement_legal.corpus import Corpus, CorpusError
from procurement_rag.retrieval import RetrievalRequest, rank, retrieve, tokens


@pytest.fixture(scope='module')
def corpus():
    return Corpus()


def body(**updates):
    value = {'query': 'ilaç stoklanması ekonomik acil', 'operation': 'direct_22f', 'transaction_date': '2026-10-30',
             'context': {'country': 'TR', 'institution_type': 'public_hospital', 'procurement_scope': 'included',
                         'budget_scope': 'included', 'acceptance_scope': 'included', 'scope_reference': 'SYNTHETIC kapsam beyanı',
                         'acceptance_scope_reference': 'SYNTHETIC mal alımı dayanağı', 'audit_date': '2026-11-06'}}
    value.update(updates)
    return value


def search(corpus, **updates):
    return retrieve(RetrievalRequest.model_validate(body(**updates)), corpus)


def test_query_retrieves_original_not_paraphrased_provision(corpus):
    result = search(corpus)
    assert result['status'] == 'retrieved'
    assert result['matches'][0]['source_id'] == 'TR-4734-22F'
    assert result['matches'][0]['excerpts'][0]['text'] == corpus.excerpts['4734-22f']['text']
    assert result['matches'][0]['excerpts'][0]['id'] == '4734-22f'
    assert result['legal_validation'] is result['semantic_validation'] is result['model_called'] is False
    assert result['scope_basis'] == 'user_declared_context_and_operation'
    assert result['retrieval_sha256'] == digest({k: v for k, v in result.items() if k != 'retrieval_sha256'})


@pytest.mark.parametrize('updates', [
    {'country': 'foreign'}, {'country': 'unknown'}, {'institution_type': 'unknown'},
    {'institution_type': 'private_hospital'}, {'institution_type': 'private_company'},
    {'procurement_scope': 'unknown'}, {'procurement_scope': 'exempt'}, {'scope_reference': ''},
])
def test_institution_gate_remains_independent_from_relevance_and_date(corpus, updates):
    context = body()['context'] | updates
    if context['institution_type'].startswith('private_'):
        context['budget_scope'] = 'exempt'
    assert search(corpus, context=context)['matches'] == []


@pytest.mark.parametrize('operation', ['unknown', 'invoice', 'payment', 'goods_tender', 'direct_22d', 'procurement'])
def test_medical_clause_does_not_leak_to_other_operation_types(corpus, operation):
    result = search(corpus, operation=operation)
    assert 'TR-4734-22F' not in {row['source_id'] for row in result['matches']}
    if operation == 'unknown':
        assert result['matches'] == [] and result['status'] == 'abstained'


@pytest.mark.parametrize(('transaction_date', 'expected'), [('2025-06-01', 'limit-2025-22d'), ('2026-06-01', 'limit-2026-22d')])
def test_only_primary_excerpt_in_resolved_year_can_be_retrieved(corpus, transaction_date, expected):
    result = search(corpus, transaction_date=transaction_date, operation='direct_22d', query=corpus.excerpts[expected]['text'])
    row = next(row for row in result['matches'] if row['source_id'] == 'TR-LIMIT-22D')
    assert [e['id'] for e in row['excerpts']] == [expected]


def test_source_observation_limit_is_not_extended_to_audit_day(corpus):
    result = search(corpus, transaction_date='2026-11-04')
    assert result['matches'] == []
    assert 'date_unverified' in next(x for x in result['excluded'] if x['source_id'] == 'TR-4734-22F')['reasons']


def test_early_calendar_date_abstains_without_missing_resolution_crash(corpus):
    assert search(corpus, transaction_date='1900-01-01')['status'] == 'abstained'


def test_broken_enactment_proof_blocks_intact_primary_clause(corpus):
    changed = deepcopy(corpus)
    changed.excerpts['5812-8f']['verified'] = False
    assert changed.excerpts['4734-22f']['verified'] is True
    result = search(changed)
    assert result['matches'] == []
    assert 'date_integrity_failed' in next(x for x in result['excluded'] if x['source_id'] == 'TR-4734-22F')['reasons']


def test_unknown_topic_and_stopwords_do_not_force_a_source(corpus):
    for query in ('quuxzyxwv', 've ile için'):
        result = search(corpus, query=query)
        assert result['status'] == 'abstained' and result['matches'] == []
        assert result['eligible_sources'] > 0


def test_goods_sources_need_separate_acceptance_scope_reference(corpus):
    result = search(corpus, operation='goods_tender', query='komisyon üyeleri muayenede hazır')
    assert 'TR-GOODS-COMMITTEE-7B' in {r['source_id'] for r in result['matches']}
    result = search(corpus, operation='goods_tender', query='komisyon üyeleri muayenede hazır',
                    context=body()['context'] | {'acceptance_scope_reference': ''})
    assert not any(r['source_id'].startswith('TR-GOODS') for r in result['matches'])


def test_bm25_word_matching_has_deterministic_ties_and_turkish_case():
    assert tokens('İLAÇ STOKLANMASI') == tokens('ilaç stoklanması')
    rows = rank('ilaç', [{'source_id': 'B', 'search_text': 'ilaç'}, {'source_id': 'A', 'search_text': 'ilaç'}])
    assert [row[1] for row in rows] == ['A', 'B']


@pytest.mark.parametrize('update', [
    {'limit': True}, {'limit': 6}, {'limit': '3'}, {'operation': 'invented'},
    {'transaction_date': 1793318400}, {'transaction_date': datetime(2026, 10, 30)},
    {'transaction_date': '2026-10-30T00:00:00'}, {'transaction_date': '2026-11-07'},
    {'query': '  '}, {'query': 'a' * 2001}, {'extra': 'field'},
])
def test_malformed_or_future_inputs_rejected_before_source_loading(update):
    with pytest.raises(ValidationError):
        RetrievalRequest.model_validate(body(**update))


def test_api_retrieval_does_not_create_or_modify_cases(tmp_path):
    with TestClient(create_app(folder=tmp_path / 'cases')) as client:
        before = client.get('/api/operator/cases').json()
        result = client.post('/api/procurement-rag/retrieve', json=body())
        assert result.status_code == 200, result.text
        assert result.json()['matches'][0]['source_id'] == 'TR-4734-22F'
        assert client.get('/api/operator/cases').json() == before
        assert client.post('/api/procurement-rag/retrieve', json=body(transaction_date='2026-11-07')).status_code == 422


def test_api_corpus_failure_is_visible_without_returning_fragments(tmp_path, monkeypatch):
    def broken(request):
        raise CorpusError('registry_hash_mismatch')
    monkeypatch.setattr('procurement_rag.service.retrieve', broken)
    with TestClient(create_app(folder=tmp_path / 'cases')) as client:
        result = client.post('/api/procurement-rag/retrieve', json=body())
        assert result.status_code == 503
        assert 'matches' not in result.json()
