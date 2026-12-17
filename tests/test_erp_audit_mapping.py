"""Flat ERP exports (own column names, own date/decimal formats) to a validated ledger."""
import json

import pytest

from erp_audit import mapping, service

SPEC = {
    'context': {'audit_date': '2025-12-31', 'country': 'TR'},
    'decimal': 'comma',
    'date_format': '%Y%m%d',
    'orders': {
        'columns': {'id': 'EBELN', 'buyer_id': 'BUKRS', 'supplier_id': 'LIFNR', 'date': 'BEDAT',
                    'amount': 'NETWR', 'currency': 'WAERS', 'approval_date': 'ONAY'},
        'values': {'status': {'column': 'LOEKZ', 'map': {'L': 'cancelled'}, 'default': 'active'}},
    },
    'invoices': {
        'columns': {'id': 'BELNR', 'buyer_id': 'BUKRS', 'supplier_id': 'LIFNR', 'invoice_no': 'XBLNR',
                    'date': 'BLDAT', 'amount': 'RMWWR', 'currency': 'WAERS', 'order_id': 'EBELN'},
    },
    'payments': {
        'columns': {'id': 'ODEME', 'invoice_id': 'BELNR', 'date': 'AUGDT', 'amount': 'DMBTR', 'currency': 'WAERS'},
        'defaults': {'kind': 'settlement'},
    },
    'receipts': {
        'columns': {'id': 'MBLNR', 'order_id': 'EBELN', 'date': 'BUDAT'},
        'defaults': {'accepted': True},
    },
}
ORDERS = [{'EBELN': '4500001', 'BUKRS': 'HAST', 'LIFNR': 'T1', 'BEDAT': '20250110', 'NETWR': '1.234,50',
           'WAERS': 'TRY', 'ONAY': '00000000', 'LOEKZ': ''},
          {'EBELN': '4500002', 'BUKRS': 'HAST', 'LIFNR': 'T2', 'BEDAT': '20250111', 'NETWR': '99,00',
           'WAERS': 'TRY', 'ONAY': '20250109', 'LOEKZ': 'L'}]
INVOICES = [{'BELNR': 'F1', 'BUKRS': 'HAST', 'LIFNR': 'T1', 'XBLNR': 'A-001', 'BLDAT': '20250115',
             'RMWWR': '1.234,50', 'WAERS': 'TRY', 'EBELN': '4500001'}]
PAYMENTS = [{'ODEME': 'P1', 'BELNR': 'F1', 'AUGDT': '20250120', 'DMBTR': '1.234,50', 'WAERS': 'TRY'}]
RECEIPTS = [{'MBLNR': 'K1', 'EBELN': '4500001', 'BUDAT': '20250112'}]
TABLES = {'orders': ORDERS, 'invoices': INVOICES, 'payments': PAYMENTS, 'receipts': RECEIPTS}


def _spec(**changes):
    return {**json.loads(json.dumps(SPEC)), **changes}


def test_maps_names_formats_and_status_into_a_valid_ledger():
    ledger = mapping.build_ledger(TABLES, SPEC)
    assert [o['amount'] for o in ledger['orders']] == ['1234.50', '99.00']
    assert [o['status'] for o in ledger['orders']] == ['active', 'cancelled']
    assert ledger['orders'][0]['date'] == '2025-01-10'
    assert 'approval_date' not in ledger['orders'][0]  # SAP's 00000000 is "empty", not a date
    assert ledger['orders'][1]['approval_date'] == '2025-01-09'
    assert ledger['invoices'][0]['invoice_no'] == 'A-001' and ledger['invoices'][0]['order_id'] == '4500001'
    assert ledger['payments'][0]['kind'] == 'settlement' and ledger['receipts'][0]['accepted'] is True
    service.parse_ledger(json.dumps(ledger).encode())  # the one shared validator accepts it


def test_mapped_ledger_runs_through_a_full_scan():
    ledger = service.parse_ledger(json.dumps(mapping.build_ledger(TABLES, SPEC)).encode())
    result = service.scan(ledger, service.Matcher(), service.SupplementedCorpus())
    assert 'alerts' in result


def test_bad_row_names_table_row_and_field_and_nothing_is_skipped():
    rows = [dict(ORDERS[0]), dict(ORDERS[1], BEDAT='31.02.2025')]
    with pytest.raises(mapping.MappingError, match=r'orders.*2.*date'):
        mapping.build_ledger({**TABLES, 'orders': rows}, _spec(date_format='auto'))


def test_slash_dates_need_an_explicit_format():
    rows = [dict(ORDERS[0], BEDAT='01/02/2025')]
    orders_only = {'context': SPEC['context'], 'decimal': 'comma', 'orders': SPEC['orders']}
    with pytest.raises(mapping.MappingError, match='date'):
        mapping.build_ledger({'orders': rows}, {**orders_only, 'date_format': 'auto'})
    ok = mapping.build_ledger({'orders': rows}, {**orders_only, 'date_format': '%d/%m/%Y'})
    assert ok['orders'][0]['date'] == '2025-02-01'


@pytest.mark.parametrize('amount', ['0', '-5,00', '10,555', 'abc', ''])
def test_amount_must_be_positive_with_at_most_two_decimals(amount):
    rows = [dict(ORDERS[0], NETWR=amount)]
    with pytest.raises(mapping.MappingError, match='amount'):
        mapping.build_ledger({**TABLES, 'orders': rows}, SPEC)


def test_spec_errors_are_caught_before_any_row_is_read():
    unknown = _spec(orders={**SPEC['orders'], 'columns': {**SPEC['orders']['columns'], 'nonsense': 'X'}})
    with pytest.raises(mapping.MappingError, match='nonsense'):
        mapping.build_ledger(TABLES, unknown)
    missing = json.loads(json.dumps(SPEC))
    del missing['orders']['columns']['amount']
    with pytest.raises(mapping.MappingError, match='amount'):
        mapping.build_ledger(TABLES, missing)
    with pytest.raises(mapping.MappingError, match='EBELN'):
        mapping.build_ledger({**TABLES, 'orders': [{'X': '1'}]}, SPEC)


def test_unmapped_status_value_is_an_error_not_a_default():
    rows = [dict(ORDERS[0], LOEKZ='Z')]
    spec = _spec()
    spec['orders']['values']['status'] = {'column': 'LOEKZ', 'map': {'L': 'cancelled', '': 'active'}}
    with pytest.raises(mapping.MappingError, match='status'):
        mapping.build_ledger({**TABLES, 'orders': rows}, spec)


def test_csv_reader_detects_delimiter_and_turkish_codepage(tmp_path):
    text = 'EBELN;NETWR;LIFNR\n4500001;1.234,50;Çağdaş İlaç\n'
    path = tmp_path / 'orders.csv'
    path.write_bytes(text.encode('cp1254'))
    assert mapping.read_csv(path) == [{'EBELN': '4500001', 'NETWR': '1.234,50', 'LIFNR': 'Çağdaş İlaç'}]
