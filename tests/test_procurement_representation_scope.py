"""General representation labels cannot prove the narrow 22/d annual exemption."""
from copy import deepcopy
from datetime import date, timedelta
from io import BytesIO
import json

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from pydantic import ValidationError

from procurement_budget.core import compute
from procurement_budget.examples import example
from procurement_budget.imports import preview, template
from procurement_budget.schemas import BudgetRequest


def representation_case():
    body = example()
    seed = deepcopy(body['scopes'][0]['spending'][0])
    body['scopes'][0]['spending'] = [{**seed, 'id': f'row-{i}', 'transaction_key': f'ERP-{i}',
        'amount': '600000', 'procedure': 'direct_22d', 'purpose': 'representation',
        'spending_date': str(date(2026, 9, 1)+timedelta(days=i)),
        'reference': f'Sentetik genel temsil gider belgesi {i}'} for i in range(20)]
    return body


def test_general_representation_label_does_not_silently_remove_all_annual_spending():
    result = compute(representation_case(), '0'*64)
    final = result['checks'][-1]
    assert final['status'] == 'insufficient_evidence'
    assert any('konaklama' in missing for missing in final['missing_information'])


def qualify(body, kind='subsistence', reference='Sentetik kapsam ve gider türü belgesi'):
    for row in body['scopes'][0]['spending']:
        row.update(representation_kind=kind, representation_reference=reference)
    return body


@pytest.mark.parametrize('kind', ['accommodation', 'travel', 'subsistence'])
def test_only_documented_narrow_representation_types_are_excluded(kind):
    body = qualify(representation_case(), kind)
    # The monetary per-purchase cap does not govern this qualified exception.
    for row in body['scopes'][0]['spending']: row['amount'] = '2000000'
    final = compute(body, '0'*64)['checks'][-1]
    assert final['status'] == 'no_signal'
    assert final['facts'][2]['value'] == '0.00 TRY'
    assert 'istisnası: 20' in final['facts'][-1]['value']


@pytest.mark.parametrize('reference', ['', '   '])
def test_narrow_type_alone_does_not_prove_scope(reference):
    final = compute(qualify(representation_case(), reference=reference), '0'*64)['checks'][-1]
    assert final['status'] == 'insufficient_evidence'
    assert final['facts'][2]['value'] == 'Hesaplanmadı'


def test_other_representation_spending_remains_in_annual_monetary_total():
    final = compute(qualify(representation_case(), 'other', ''), '0'*64)['checks'][-1]
    assert final['status'] == 'review_candidate'
    assert final['facts'][2]['value'] == '12000000.00 TRY'
    assert 'Diğer tür beyanı: 20' in final['facts'][-1]['value']


@pytest.mark.parametrize('purpose,procedure,expected', [
    ('representation', 'negotiated_21f', 'review_candidate'),
    ('ordinary', 'direct_22d', 'review_candidate'),
    ('unknown', 'direct_22d', 'insufficient_evidence'),
])
def test_kind_does_not_override_other_method_or_missing_purpose(purpose, procedure, expected):
    body = qualify(representation_case())
    for row in body['scopes'][0]['spending']: row.update(purpose=purpose, procedure=procedure)
    assert compute(body, '0'*64)['checks'][-1]['status'] == expected


@pytest.mark.parametrize('change', [
    {'status': 'unknown'}, {'status': 'reversal'}, {'category': 'unknown'},
    {'transaction_key': None}, {'reference': ''}, {'transaction_key': 'ERP-1'},
])
def test_exception_does_not_hide_unreconciled_or_untraceable_records(change):
    body = qualify(representation_case())
    body['scopes'][0]['spending'][0].update(change)
    assert compute(body, '0'*64)['checks'][-1]['status'] == 'insufficient_evidence'


@pytest.mark.parametrize('change', [
    {'budget_owner_id': 'other-owner'}, {'category': 'services'}, {'spending_date': '2025-09-01'},
])
def test_outside_scope_unknown_representation_does_not_change_facts(change):
    body = qualify(representation_case(), 'other', '')
    expected = compute(body, '0'*64)['checks'][-1]
    extra = {**body['scopes'][0]['spending'][0], 'id': 'outside', 'transaction_key': 'outside',
             'representation_kind': 'unknown', **change}
    body['scopes'][0]['spending'].append(extra)
    actual = compute(body, '0'*64)['checks'][-1]
    assert actual['status'] == expected['status']
    assert actual['facts'] == expected['facts']


def test_later_ambiguous_representation_does_not_erase_earlier_candidate():
    body = qualify(representation_case(), 'other', '')
    body['scopes'][0]['spending'][-1]['representation_kind'] = 'unknown'
    checks = compute(body, '0'*64)['checks']
    assert next(c for c in checks if c['date'] == '2026-09-19')['status'] == 'review_candidate'
    assert checks[-1]['status'] == 'insufficient_evidence'


@pytest.mark.parametrize('change', [{'representation_kind': 'gift'}, {'representation_reference': 'x'*501}, {'representation_reference': 5}])
def test_new_fields_are_typed_and_bounded(change):
    body = representation_case(); body['scopes'][0]['spending'][0].update(change)
    with pytest.raises(ValidationError): BudgetRequest.model_validate(body)


@pytest.mark.parametrize('label,kind', [('Konaklama','accommodation'), ('Seyahat','travel'), ('İaşe','subsistence'), ('Diğer','other'), ('Bilinmiyor','unknown')])
def test_excel_representation_columns_preserve_turkish_types_and_legacy_unknown(label, kind):
    book = load_workbook(BytesIO(template(True)))
    page = book['Harcamalar']; headers = {c.value:c.column for c in page[1]}
    for row in range(2, page.max_row+1):
        page.cell(row, headers['Alım yöntemi'], '22/d')
        page.cell(row, headers['Tutar'], '600000')
        page.cell(row, headers['Alım amacı'], 'Temsil ve ağırlama')
        page.cell(row, headers['Temsil gideri türü'], label)
        page.cell(row, headers['Temsil istisnası dayanağı'], 'Sentetik kapsam dayanağı')
    raw = BytesIO(); book.save(raw)
    imported = preview(raw.getvalue(), 'scope.xlsx')
    assert all(r['representation_kind'] == kind for r in imported['input']['scopes'][0]['spending'])
    assert not imported['persisted'] and not imported['llm_called']
    for column in sorted([headers['Temsil gideri türü'], headers['Temsil istisnası dayanağı']], reverse=True): page.delete_cols(column)
    legacy = BytesIO(); book.save(legacy); book.close()
    old = preview(legacy.getvalue(), 'legacy.xlsx')
    assert all(r['representation_kind'] == 'unknown' and r['representation_reference'] == '' for r in old['input']['scopes'][0]['spending'])
    assert compute(old['input'], '0'*64)['checks'][-1]['status'] == 'insufficient_evidence'


@pytest.mark.parametrize('mutation', ['qualification', 'fact'])
def test_saved_representation_snapshot_cannot_be_rehashed_to_change_meaning(tmp_path, mutation):
    from procurement_desktop.validation import validate_snapshot
    from procurement_desktop.store import digest
    from procurement_desktop.app import create_app
    with TestClient(create_app(folder=tmp_path)) as client:
        result = client.post('/api/operator/budgets/review', json=qualify(representation_case(), 'other', '')).json()
        snapshot = deepcopy(client.app.state.sessions.get(result['review_session_id']))
    budget = snapshot['result']['budget_review']
    if mutation == 'qualification':
        budget['input']['scopes'][0]['spending'][0]['representation_kind'] = 'subsistence'
        budget['input_sha256'] = digest(budget['input'])
    else: budget['checks'][-1]['facts'][-1]['value'] = 'Forged exemption'
    budget['review_sha256'] = digest({k:v for k,v in budget.items() if k!='review_sha256'})
    with pytest.raises(ValueError): validate_snapshot(snapshot)
