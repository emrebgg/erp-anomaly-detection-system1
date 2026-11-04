"""Annual cap counterexamples from the selected official low-budget provisions."""
from copy import deepcopy
from datetime import date
from decimal import Decimal
import pytest

from procurement_budget.core import compute
from procurement_budget.examples import example
from procurement_budget.sources import limit_at, verify


@pytest.fixture(scope='module')
def source(): return verify()


def calculate(body, source): return compute(body, 'a'*64, source)


def at(result, when='2026-10-04'):
    return next(c for c in result['checks'] if c['date'] == when)


def with_total(total, allocation='100000000', category='goods', location='metropolitan'):
    body = example(); scope = body['scopes'][0]
    scope.update(category=category, limit_location=location)
    scope['appropriations'][0]['amount'] = allocation
    remaining = Decimal(total); rows = []
    while remaining > 0:
        amount = min(remaining, Decimal('250000')); remaining -= amount
        rows.append({**deepcopy(scope['spending'][0]), 'id': f'e-{len(rows)}', 'transaction_key': f'key-{len(rows)}',
                     'category': category, 'spending_date': '2026-10-04', 'amount': str(amount),
                     'procedure': 'direct_22d'})
    scope['spending'] = rows
    return body


def grant(body, **patch):
    s = body['scopes'][0]
    opinion = {'id': 'BOARD', 'budget_owner_id': s['budget_owner_id'], 'year': s['year'], 'category': s['category'],
               'decision_date': '2026-09-01', 'status': 'granted', 'authority': 'public_procurement_board',
               'scope_matches': 'yes', 'approved_annual_total': '15000000',
               'reference': 'DEMO: asıl Kurul kararı', 'scope_reference': 'DEMO: bu kapsamın yıllık toplamını kapsar'}
    opinion.update(patch); s['opinions'].append(opinion)
    return body


@pytest.mark.parametrize('total,allocation,category,location,expected', [
    ('10000000', '100000000', 'goods', 'metropolitan', 'no_signal'),
    ('10000000.01', '100000000', 'goods', 'metropolitan', 'review_candidate'),
    ('2000000', '10000000', 'goods', 'metropolitan', 'no_signal'),
    ('4428335', '10000000', 'services', 'metropolitan', 'no_signal'),
    ('4428335.01', '10000000', 'services', 'metropolitan', 'review_candidate'),
    ('3900000', '4000000', 'goods', 'metropolitan', 'no_signal'),
    ('1010000', '10000000', 'works', 'metropolitan', 'no_signal'),
    ('1021827', '10000000', 'works', 'metropolitan', 'no_signal'),
    ('1021827.01', '10000000', 'works', 'metropolitan', 'review_candidate'),
    ('3800000', '10000000', 'goods', 'other', 'review_candidate'),
    ('3800000', '10000000', 'goods', 'metropolitan', 'no_signal'),
])
def test_percentage_and_both_low_budget_exceptions(source, total, allocation, category, location, expected):
    assert at(calculate(with_total(total, allocation, category, location), source))['status'] == expected


def test_example_each_purchase_is_under_21f_limit_but_annual_sum_exceeds_cap(source):
    result = calculate(example(), source)
    assert at(result)['status'] == 'review_candidate'
    assert at(result, '2026-10-03')['status'] == 'no_signal'
    assert result['legal_validation'] is False


def test_limits_switch_on_february_first_not_january_first(source):
    a = limit_at(source, date(2026, 1, 31), 'metropolitan')
    b = limit_at(source, date(2026, 2, 1), 'metropolitan')
    assert (a['negotiated_21f'], a['direct_22d']) == (Decimal('2668214'), Decimal('800366'))
    assert (b['negotiated_21f'], b['direct_22d']) == (Decimal('3406508'), Decimal('1021827'))


def test_later_appropriation_does_not_erase_prior_candidate(source):
    body = example(); body['scopes'][0]['appropriations'].append({'id': 'LATER', 'effective_date': '2026-10-10', 'amount': '200000000', 'reference': 'DEMO: aktarma'})
    result = calculate(body, source)
    assert at(result)['status'] == 'review_candidate'
    assert at(result, '2026-10-10')['status'] == 'insufficient_evidence'
    assert at(result, '2026-11-03')['status'] == 'no_signal'


def test_same_day_appropriation_uncertainty_only_abstains_when_it_changes_outcome(source):
    body = example(); body['scopes'][0]['appropriations'].append({'id': 'SAME', 'effective_date': '2026-10-04', 'amount': '200000000', 'reference': 'DEMO: aktarma'})
    assert at(calculate(body, source))['status'] == 'insufficient_evidence'
    body['scopes'][0]['appropriations'][-1]['amount'] = '110000000'
    assert at(calculate(body, source))['status'] == 'review_candidate'


def test_prior_in_scope_board_grant_covers_current_total(source):
    assert at(calculate(grant(example()), source))['status'] == 'no_signal'


@pytest.mark.parametrize('patch', [
    {'year': 2025}, {'category': 'services'}, {'budget_owner_id': 'other'},
    {'status': 'pending'}, {'status': 'denied'}, {'authority': 'other'}, {'scope_matches': 'no'},
    {'approved_annual_total': '11000000'},
])
def test_other_year_owner_type_or_non_grant_cannot_clear_candidate(source, patch):
    assert at(calculate(grant(example(), **patch), source))['status'] == 'review_candidate'


@pytest.mark.parametrize('patch', [{'scope_matches': 'unknown'}, {'approved_annual_total': None}, {'reference': ''}, {'authority': 'unknown'}])
def test_ambiguous_potential_grant_requires_evidence(source, patch):
    assert at(calculate(grant(example(), **patch), source))['status'] == 'insufficient_evidence'


def test_late_grant_preserves_history_and_same_day_sequence_is_not_guessed(source):
    body = grant(example(), decision_date='2026-10-10')
    result = calculate(body, source)
    assert at(result)['status'] == 'review_candidate'
    assert at(result, '2026-10-10')['status'] == 'insufficient_evidence'
    assert at(result, '2026-11-03')['status'] == 'no_signal'


def test_other_owner_rows_and_opinions_do_not_change_primary_facts_or_checkpoints(source):
    body = example(); before = calculate(body, source)
    s = body['scopes'][0]
    s['spending'].append({**deepcopy(s['spending'][0]), 'id': 'other', 'budget_owner_id': 'other', 'amount': '99999999'})
    grant(body, budget_owner_id='other', decision_date='2026-07-08')
    after = calculate(body, source)
    assert at(after)['facts'] == at(before)['facts']
    assert [c['date'] for c in after['checks']] == [c['date'] for c in before['checks']]


@pytest.mark.parametrize('patch', [{'currency': 'USD'}, {'vat_basis': 'unknown'}, {'procedure': 'unknown'}, {'status': 'reversal'}, {'transaction_key': None}])
def test_unknown_basis_and_real_record_identity_prevent_confident_annual_comparison(source, patch):
    body = example(); body['scopes'][0]['spending'][0].update(patch)
    assert at(calculate(body, source))['status'] == 'insufficient_evidence'


def test_repeated_real_expense_key_is_not_counted_as_confirmed_extra_spending(source):
    body = example(); s = body['scopes'][0]
    s['spending'].append({**deepcopy(s['spending'][0]), 'id': 'repeat'})
    assert at(calculate(body, source))['status'] == 'insufficient_evidence'


def test_representation_exemption_only_applies_to_22d(source):
    body = example(); s = body['scopes'][0]
    for row in s['spending']:
        row.update(purpose='representation', representation_kind='subsistence', representation_reference='Sentetik temsil/iaşe kapsam belgesi')
    assert at(calculate(body, source))['status'] == 'review_candidate'
    for row in s['spending']: row['procedure'] = 'direct_22d'
    assert at(calculate(body, source))['status'] == 'no_signal'


def test_private_hospital_does_not_receive_public_62i_arguments(source):
    body = example(); body['context'].update(institution_type='private_hospital', procurement_scope='exempt', budget_scope='exempt')
    result = calculate(body, source)
    assert all(c['status'] == 'excluded' for c in result['checks'])
    assert result['entries'] == []
