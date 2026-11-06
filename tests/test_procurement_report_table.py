"""Published table integrity and arithmetic do not imply ERP/legal validity."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from research_tools import audit_procurement_report_table as table


@pytest.fixture
def data():
    return json.loads(table.FIXTURE.read_text(encoding='utf8'))


def test_known_table_arithmetic_keeps_net_gross_and_total_separate(data):
    result = table.audit(data)
    assert len(result['rows']) == 4
    assert all(r['exact_net_percent_below_ten'] for r in result['rows'])
    assert [r['total_minus_twice_increase_plus_net'] for r in result['rows']] == ['0.00', '-0.01', '-0.01', '0.00']
    # The second published row uses values compatible with truncation, while
    # other rows include nearest rounding. Do not silently rewrite the source.
    checks = result['rows'][1]['percentages']
    assert [p['reported_percent'] for p in checks] == ['43.13', '26.17', '9.21']
    assert all(not p['matches_half_up'] and p['matches_truncated'] for p in checks)
    assert result['rounding_policy_known'] is False
    assert result['legal_validation'] is result['erp_reconstruction'] is False
    assert result['independent_detection_score'] is None
    assert all(r['legal_verdict'] == 'not_determined' for r in result['rows'])


def test_source_rows_do_not_become_contracts_by_filling_missing_metadata(data):
    result = table.audit(data)
    assert all(r['operational_contract_validation'] == 'rejected_missing_required_fields' for r in result['rows'])
    assert all(r['missing_required_fields'] == ['contract_date', 'id'] for r in result['rows'])
    assert 'supplier_id' in data['admission']['missing_operational_fields']
    assert not any(k in data for k in ('orders', 'invoices', 'payments', 'contracts'))


@pytest.mark.parametrize('field', ['erp_reconstruction', 'independent_transaction_gold', 'legal_validation', 'llm_evaluation_performed'])
def test_evidence_cannot_be_promoted_by_metadata_flag(data, field):
    data['admission'][field] = True
    with pytest.raises(ValueError, match='report_evidence_promoted'):
        table.audit(data)


@pytest.mark.parametrize('value', ['1,1', '1234,00', '1.234.00', True, '-1,00', 'NaN', '1,00 TL', '1.234,567'])
def test_ambiguous_or_non_decimal_cells_rejected(value):
    with pytest.raises(ValueError, match='report_number_format'):
        table.number(value)


def test_duplicate_rows_or_changed_column_meanings_rejected(data):
    changed = deepcopy(data)
    changed['table']['rows'].append(changed['table']['rows'][0])
    with pytest.raises(ValueError, match='report_row_shape'):
        table.audit(changed)
    data['table']['column_roles'][1], data['table']['column_roles'][5] = data['table']['column_roles'][5], data['table']['column_roles'][1]
    with pytest.raises(ValueError, match='report_column_meaning'):
        table.audit(data)


def test_zero_denominator_and_added_erp_id_are_rejected(data):
    data['table']['rows'][0]['raw_cells'][0] = '0,00'
    with pytest.raises(ValueError, match='report_zero_denominator'):
        table.audit(data)
    data['table']['rows'][0]['raw_cells'][0] = '66.747.000,00'
    data['table']['rows'][0]['original_order_id'] = 'invented'
    with pytest.raises(ValueError, match='report_row_shape'):
        table.audit(data)


def test_changed_original_pdf_rejected_before_parsing(data, tmp_path):
    pytest.importorskip('pypdf')
    path = tmp_path / 'changed.pdf'
    path.write_bytes(b'%PDF-untrusted')
    with pytest.raises(ValueError, match='report_pdf_changed'):
        table.verify_pdf(data, path)


def test_actual_source_cells_verified_in_order_when_local_document_available(data):
    pytest.importorskip('pypdf')
    path = Path('output/official-tables-20261106/tokat-2024-official-university.pdf')
    if not path.is_file():
        pytest.skip('Original report PDF is a separately downloaded source; no network in tests')
    assert table.verify_pdf(data, path)['numeric_cells_exact_in_order'] == 28
    data['table']['rows'][0]['raw_cells'][1], data['table']['rows'][0]['raw_cells'][5] = data['table']['rows'][0]['raw_cells'][5], data['table']['rows'][0]['raw_cells'][1]
    with pytest.raises(ValueError, match='report_table_cells_or_order_changed'):
        table.verify_pdf(data, path)
