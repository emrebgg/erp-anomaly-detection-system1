"""User-supplied states must survive intake, never come from model defaults."""
import json
from copy import deepcopy
import pytest
from fastapi.testclient import TestClient

from procurement_contract.examples import example
from procurement_contract.schemas import ContractRequest
from procurement_payment.examples import example as payment_example
from procurement_payment.schemas import PaymentRequest
from procurement_budget.examples import example as budget_example
from procurement_budget.schemas import BudgetRequest
from procurement_legal.scenarios import line_case
from procurement_legal.schemas import ReviewRequest
from procurement_desktop.app import create_app


def test_contract_upload_does_not_guess_proposed_for_missing_increase_status(tmp_path):
    body = example()
    for row in body['contracts'][0]['increases']: row.pop('status')
    with TestClient(create_app(folder=tmp_path)) as client:
        response = client.post('/api/operator/contracts/import-preview', files={
            'file': ('unknown-approval.json', json.dumps(body).encode(), 'application/json')})
        assert response.status_code == 422, response.text
        assert 'durum' in response.text.lower()
        assert client.get('/api/operator/cases').json()['total'] == 0


def payload(domain):
    if domain == 'main': model = ReviewRequest.model_validate(line_case())
    elif domain == 'contract': model = ContractRequest.model_validate(example())
    elif domain == 'payment': model = PaymentRequest.model_validate(payment_example())
    else:
        value = budget_example()
        scope = value['scopes'][0]
        scope['opinions'] = [{'id': 'pending-opinion', 'budget_owner_id': scope['budget_owner_id'],
                              'year': 2026, 'category': 'goods', 'decision_date': '2026-10-01', 'status': 'pending'}]
        model = BudgetRequest.model_validate(value)
    return model.model_dump(mode='json', exclude_none=True)


CASES = [('main', ('invoices', 0, 'status')), ('main', ('payments', 0, 'status')),
         ('main', ('orders', 0, 'status')), ('main', ('invoice_lines', 0, 'kind')),
         ('main', ('receipt_lines', 0, 'event')), ('payment', ('invoices', 0, 'status')),
         ('payment', ('payments', 0, 'status')), ('payment', ('bank_transactions', 0, 'status')),
         ('contract', ('contracts', 0, 'increases', 1, 'status')),
         ('budget', ('scopes', 0, 'spending', 1, 'status')),
         ('budget', ('scopes', 0, 'opinions', 0, 'status'))]
ROUTES = {'main': '/api/procurement-legal', 'contract': '/api/operator/contracts',
          'payment': '/api/operator/payments', 'budget': '/api/operator/budgets'}


def remove(body, path):
    row = body
    for key in path[:-1]: row = row[key]
    row.pop(path[-1])


@pytest.mark.parametrize('domain,path', CASES)
@pytest.mark.parametrize('entry', ['import-preview', 'review'])
def test_missing_user_state_rejected_at_every_entry_without_model_or_persistence(tmp_path, monkeypatch, domain, path, entry):
    import procurement_desktop.app as app
    import procurement_contract.api as contracts
    import procurement_payment.api as payments
    import procurement_budget.api as budgets
    def forbidden(*args, **kwargs): raise AssertionError('Missing user state must be rejected before analysis or model work')
    body = payload(domain); remove(body, path); body['provider'] = 'ollama'
    for module in (app, contracts, payments, budgets): monkeypatch.setattr(module, 'analyze', forbidden)
    monkeypatch.setattr(app, 'local_model_client', forbidden)
    with TestClient(create_app(folder=tmp_path)) as client:
        route = ROUTES[domain]+'/'+entry
        if entry == 'review': response = client.post(route, json=body)
        else: response = client.post(route, files={'file': ('missing.json', json.dumps(body).encode(), 'application/json')})
        assert response.status_code == 422, response.text
        assert 'durum' in response.text.lower()
        assert client.get('/api/operator/cases').json()['total'] == 0
        assert not client.app.state.sessions.items


@pytest.mark.parametrize('path', [path for domain,path in CASES if domain=='main'])
def test_standard_json_cannot_bypass_excel_state_rules_through_payment_import(tmp_path, path):
    body = payload('main'); remove(body, path)
    with TestClient(create_app(folder=tmp_path)) as client:
        response = client.post('/api/operator/payments/import-preview', files={
            'file': ('standard.json', json.dumps(body).encode(), 'application/json')})
        assert response.status_code == 422, response.text


@pytest.mark.parametrize('status,expected', [('approved','review_candidate'), ('proposed','no_signal'), ('cancelled','no_signal')])
def test_explicit_contract_decisions_remain_distinct(tmp_path, status, expected):
    body = payload('contract')
    for row in body['contracts'][0]['increases']: row['status'] = status
    with TestClient(create_app(folder=tmp_path)) as client:
        imported = client.post('/api/operator/contracts/import-preview', files={
            'file': ('explicit.json', json.dumps(body).encode(), 'application/json')})
        assert imported.status_code == 200, imported.text
        assert [r['status'] for r in imported.json()['input']['contracts'][0]['increases']] == [status,status]
        reviewed = client.post('/api/operator/contracts/review', json=imported.json()['input'])
        assert reviewed.status_code == 200, reviewed.text
        check = next(c for c in reviewed.json()['contract_review']['checks'] if c['control']=='increase_limit')
        assert check['status'] == expected


@pytest.mark.parametrize('domain', ['main','contract','payment','budget'])
def test_valid_examples_preview_and_review_without_changing_explicit_states(tmp_path, domain):
    body = payload(domain)
    with TestClient(create_app(folder=tmp_path)) as client:
        imported = client.post(ROUTES[domain]+'/import-preview', files={
            'file': ('explicit.json', json.dumps(body).encode(), 'application/json')})
        assert imported.status_code == 200, imported.text
        assert imported.json()['input'] == body
        reviewed = client.post(ROUTES[domain]+'/review', json=body)
        assert reviewed.status_code == 200, reviewed.text


def test_explicit_pending_payment_and_reversed_bank_do_not_become_completed(tmp_path):
    body = payload('payment'); body['payments'][0]['status']='pending'; body['bank_transactions'][0]['status']='reversed'
    with TestClient(create_app(folder=tmp_path)) as client:
        imported = client.post('/api/operator/payments/import-preview', files={
            'file': ('explicit.json', json.dumps(body).encode(), 'application/json')})
        assert imported.status_code == 200, imported.text
        assert imported.json()['input']['payments'][0]['status']=='pending'
        assert imported.json()['input']['bank_transactions'][0]['status']=='reversed'
