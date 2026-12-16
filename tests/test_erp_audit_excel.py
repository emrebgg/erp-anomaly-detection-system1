"""Excel ledger round trip and strict intake."""
from io import BytesIO
import json
import zipfile

import pytest
from openpyxl import load_workbook

from erp_audit import excel_ledger, service


@pytest.fixture(scope='module')
def ledger():
    return service.parse_ledger(json.dumps(service.sample(903), ensure_ascii=False).encode())


@pytest.fixture(scope='module')
def book(ledger):
    return excel_ledger.write(ledger)


def _edit(raw, fn):
    wb = load_workbook(BytesIO(raw))
    fn(wb)
    out = BytesIO()
    wb.save(out)
    return out.getvalue()


def test_round_trip_is_exact(ledger, book):
    back = service.parse_any(book)
    for key in ('context', 'orders', 'invoices', 'receipts', 'payments', 'receipts_complete', 'payments_complete'):
        assert back[key] == ledger[key], key
    assert 'labels' not in back


def test_labels_are_turkish_and_codes_still_accepted(book):
    wb = load_workbook(BytesIO(book), read_only=True)
    header = [c.value for c in next(wb['Faturalar'].iter_rows(max_row=1))]
    assert 'Fatura belge no' in header and 'Durum' in header
    statuses = {r[header.index('Durum')] for r in wb['Faturalar'].iter_rows(min_row=2, values_only=True)}
    assert 'Düzenlenmiş' in statuses and 'issued' not in statuses
    raw = _edit(book, lambda wb: setattr(wb['Faturalar'].cell(2, header.index('Durum') + 1), 'value', 'issued'))
    assert service.parse_any(raw)['invoices'][0]['status'] == 'issued'


def test_empty_template_has_headers_only():
    wb = load_workbook(BytesIO(service.example_workbook(901, empty=True)), read_only=True)
    assert wb.sheetnames == ['Kullanim', 'Siparisler', 'Faturalar', 'Kabuller', 'Odemeler']
    assert sum(1 for _ in wb['Faturalar'].iter_rows()) == 1
    rows = {r[0]: r[1] for r in wb['Kullanim'].iter_rows(min_row=9, values_only=True)}
    assert rows['Veri kökeni'] == 'Kullanıcının kayıtları' and rows['Denetim tarihi'] is None


def test_numeric_amount_cells_keep_digits(book):
    raw = _edit(book, lambda wb: setattr(wb['Faturalar'].cell(2, 6), 'value', 1234.5))
    assert service.parse_any(raw)['invoices'][0]['amount'] == '1234.5'


@pytest.mark.parametrize('change, message', [
    (lambda wb: setattr(wb['Faturalar'].cell(2, 6), 'value', '=1+1'), 'Formül'),
    (lambda wb: setattr(wb['Faturalar'].cell(2, 9), 'value', None), 'Durum'),
    (lambda wb: wb.create_sheet('Notlar'), 'Tanınmayan çalışma sayfası'),
    (lambda wb: setattr(wb['Odemeler'].cell(1, 2), 'value', 'Gizli'), 'sütun başlığı'),
    (lambda wb: setattr(wb['Odemeler'].cell(3, 30), 'value', 'x'), 'başlığı olmayan'),
    (lambda wb: setattr(wb['Kullanim'].cell(9, 1), 'value', 'Tarih'), 'Kullanim 9'),
    (lambda wb: wb.create_sheet('FaturaKalemleri'), 'Kalem sayfaları'),
])
def test_rejects_bad_workbooks(book, change, message):
    with pytest.raises(service.LedgerError, match=message):
        service.parse_any(_edit(book, change))


def test_record_errors_are_marked_as_excel(book):
    raw = _edit(book, lambda wb: setattr(wb['Faturalar'].cell(2, 5), 'value', '2030-01-01'))
    with pytest.raises(service.LedgerError, match='^Excel: '):
        service.parse_any(raw)


def test_macro_and_external_parts_rejected(book):
    for part in ('xl/vbaProject.bin', 'xl/externalLinks/externalLink1.xml'):
        out = BytesIO()
        with zipfile.ZipFile(BytesIO(book)) as src, zipfile.ZipFile(out, 'w') as dst:
            for item in src.infolist():
                dst.writestr(item, src.read(item))
            dst.writestr(part, b'<x/>')
        with pytest.raises(service.LedgerError, match='Makro'):
            service.parse_any(out.getvalue())


def test_not_a_zip_falls_back_to_json_error():
    with pytest.raises(service.LedgerError, match='JSON'):
        service.parse_any(b'not json')


def test_api_routes(book):
    from fastapi.testclient import TestClient
    from procurement_desktop.app import create_app
    client = TestClient(create_app())
    r = client.get('/api/erp-audit/sample.xlsx', params={'seed': 901, 'empty': True})
    assert r.status_code == 200 and r.content[:2] == b'PK'
    assert 'bos-defter-sablonu.xlsx' in r.headers['content-disposition']
    assert client.get('/api/erp-audit/sample.xlsx', params={'seed': 5}).status_code == 422
    up = client.post('/api/erp-audit/runs/upload', files={'file': ('d.xlsx', book)})
    assert up.status_code == 200, up.text
