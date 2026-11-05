"""Conflicting private status must not authorize public-law LLM arguments."""
from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

from procurement_desktop.app import create_app
from procurement_legal.corpus import Corpus
from procurement_legal.engine import analyze
from procurement_legal.examples import examples
from procurement_legal.schemas import ReviewRequest
from procurement_legal.sources import applicability, catalog
from procurement_reasoning.core import floor, packet


def conflict(institution='private_hospital'):
    data = deepcopy(next(e['payload'] for e in examples()['items'] if e['id'] == 'public_signals'))
    data['context'].update(institution_type=institution, procurement_scope='included',
                           budget_scope='exempt', acceptance_scope='included',
                           scope_reference='SYNTHETIC: unresolved institution classification',
                           acceptance_scope_reference='SYNTHETIC: contract regime declaration')
    # User boundaries require explicit states; normalize the developer example.
    return ReviewRequest.model_validate(data).model_dump(mode='json')


@pytest.fixture(scope='module')
def corpus():
    return Corpus()


@pytest.mark.parametrize('institution', ['private_hospital', 'private_company'])
def test_public_provisions_require_resolved_institution_status(corpus, institution):
    request = ReviewRequest.model_validate(conflict(institution))
    for card in catalog(corpus):
        result = applicability(card, request.context, ['2026-10-15'], corpus)
        if card['scope'] in ('procurement', 'goods'):
            assert result['eligibility'] == 'unknown', card['id']
            assert any('Kurum türü' in r for r in result['reasons'])
        elif card['scope'] == 'budget':
            assert result['eligibility'] == 'out_of_scope'
        else:
            assert result['eligibility'] == 'candidate'  # Tax identity context survives.
        assert result['legal_conclusion_allowed'] is False


@pytest.mark.parametrize('institution', ['private_hospital', 'private_company'])
@pytest.mark.parametrize('scope,expected', [('included', 'unknown'), ('unknown', 'unknown'), ('exempt', 'out_of_scope')])
def test_scope_conflict_never_becomes_an_automatic_blanket_exemption(corpus, institution, scope, expected):
    request = ReviewRequest.model_validate(conflict(institution))
    request.context.procurement_scope = request.context.acceptance_scope = scope
    for card in catalog(corpus):
        if card['scope'] in ('procurement', 'goods'):
            assert applicability(card, request.context, ['2026-10-15'], corpus)['eligibility'] == expected


@pytest.mark.parametrize('institution', ['public_hospital', 'public_entity'])
def test_documented_public_scope_still_allows_provisions(corpus, institution):
    request = ReviewRequest.model_validate(conflict(institution))
    for card in catalog(corpus):
        if card['scope'] in ('procurement', 'goods'):
            assert applicability(card, request.context, ['2026-10-15'], corpus)['eligibility'] == 'candidate'


def test_operational_signals_survive_without_public_law_model_permission(corpus):
    result = analyze(ReviewRequest.model_validate(conflict()), corpus=corpus)
    assert {'invoice_repeat', 'payment_repeat', 'split_purchase'} <= {f['control'] for f in result['findings']}
    entries = floor(result)
    split = next(e for e in entries if e['control'] == 'split_purchase')
    assert split['state'] == 'insufficient_basis'
    assert all(a['applicability']['eligibility'] == 'unknown' for a in split['arguments'])
    arguments = [a for e in packet(entries)['entries'] for a in e['arguments']]
    assert {a['source_id'] for a in arguments} == {'TR-213-230'}
    assert all(a['state'] == 'context_only' for a in arguments)


def test_review_import_save_report_and_reopen_keep_scope_uncertainty(tmp_path):
    import json
    data = conflict()
    with TestClient(create_app(folder=tmp_path)) as client:
        preview = client.post('/api/procurement-legal/import-preview',
                              files={'file': ('conflict.json', json.dumps(data).encode(), 'application/json')})
        assert preview.status_code == 200, preview.text
        response = client.post('/api/procurement-legal/review', json=data)
        assert response.status_code == 200, response.text
        result = response.json()
        entry = next(e for e in result['legal_reasoning']['entries'] if e['control'] == 'split_purchase')
        assert entry['state'] == 'insufficient_basis'
        saved = client.post('/api/operator/cases', json={
            'session_id': result['review_session_id'], 'expected_analysis_sha256': result['analysis_sha256'],
            'title': 'SYNTHETIC institution scope conflict'})
        assert saved.status_code == 200, saved.text
        cid = saved.json()['case']['id']
        report = client.get('/api/operator/cases/' + cid + '/report')
        assert report.status_code == 200, report.text
        assert 'Kurum türü' in report.text
        reopened = client.get('/api/operator/cases/' + cid)
        assert reopened.status_code == 200
        assert reopened.json()['snapshot']['result']['legal_reasoning'] == result['legal_reasoning']
