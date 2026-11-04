from copy import deepcopy
import pytest
from procurement_legal.corpus import Corpus
from procurement_legal.engine import analyze
from procurement_legal.schemas import ReviewRequest
from procurement_reasoning.core import floor, packet
from tests.test_procurement_budget_v5 import payment_case


@pytest.fixture(scope='module')
def corpus(): return Corpus()


@pytest.mark.parametrize('day,status', [('2007-04-25', 'no_version_at_date'), ('2007-05-03', 'no_version_at_date'),
    ('2007-05-04', 'verified'), ('2016-10-01', 'verified'), ('2026-11-03', 'verified'), ('2026-11-04', 'beyond_verification_date')])
def test_selected_public_loss_definition_uses_publication_date(corpus, day, status):
    assert corpus.resolve('TR-5018-71', day)['status'] == status


@pytest.mark.parametrize('proof', ['5018-71p1', '5018-71p2a', '5018-71p2b', '5018-71-original-a',
    '5018-71-original-b', '5628-4-first', '5628-6', '5628-publication', '5018-71-last-paragraph-703-note', '5018-current-7592'])
def test_removing_any_required_historical_edge_closes_the_basis(corpus, proof):
    changed = deepcopy(corpus); changed.excerpts[proof]['verified'] = False
    assert changed.resolve('TR-5018-71', '2026-10-01')['status'] == 'integrity_failed'


def test_payment_excess_has_a_direct_scoped_basis_without_public_loss_verdict(corpus):
    result = analyze(ReviewRequest.model_validate(payment_case()), corpus=corpus)
    entry = next(e for e in floor(result) if e['control'] == 'payment_repeat')
    argument = next(a for a in entry['arguments'] if a['source_id'] == 'TR-5018-71')
    assert argument['state'] == 'conditional_concern'
    assert [e['id'] for e in argument['source_excerpts']] == ['5018-71p1', '5018-71p2a']
    for condition in ('kusur/ihmal', 'nedensellik', 'kamu kaynağı kaybı', 'avans', 'mahsup'):
        assert condition in argument['conditional_application']
    assert argument['legal_verdict'] == 'not_determined' and result['legal_validation'] is False
    assert any('kusur/ihmal' in q['text'] for q in entry['questions'])


@pytest.mark.parametrize('context', [{'institution_type': 'private_hospital', 'budget_scope': 'exempt'}, {'country': 'foreign'}, {'budget_scope': 'unknown'}, {'budget_scope': 'exempt'}])
def test_public_loss_source_is_not_offered_outside_verified_budget_scope(corpus, context):
    data = payment_case(); data['context'].update(context)
    offered = [a['source_id'] for e in packet(floor(analyze(ReviewRequest.model_validate(data), corpus=corpus)))['entries'] for a in e['arguments']]
    assert 'TR-5018-71' not in offered


def test_absent_erp_acceptance_is_not_evidence_of_no_physical_delivery(corpus):
    result = analyze(ReviewRequest.model_validate(payment_case()), corpus=corpus)
    entries = [e for e in floor(result) if e['control'] == 'acceptance_before_payment']
    assert entries
    for entry in entries:
        argument = next(a for a in entry['arguments'] if a['source_id'] == 'TR-5018-71')
        assert argument['state'] == 'insufficient_basis'
    offered = packet(floor(result))
    acceptance_ids = {e['finding_id'] for e in entries}
    assert all(a['source_id'] != 'TR-5018-71' for e in offered['entries'] if e['finding_id'] in acceptance_ids for a in e['arguments'])
