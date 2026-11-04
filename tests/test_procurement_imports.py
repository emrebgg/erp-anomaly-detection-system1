from copy import deepcopy
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib
import json
import shutil
import xml.etree.ElementTree as ET

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from ledger_api.invoice_controls import InvoiceJSONLimit
from procurement_legal.imports import preview, ImportErrorDetail, MAX_FILE_BYTES, MAX_EXPANDED_BYTES
from procurement_legal.imports import checked_value, HEADERS
from procurement_legal.schemas import ReviewRequest
from procurement_legal.scenarios import line_case
from procurement_legal.service import router

TEMPLATES = Path(__file__).resolve().parents[1]/'procurement_legal/templates'
EXAMPLE = TEMPLATES/'satin-alma-sentetik-ornek.xlsx'
NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'


def case(): return ReviewRequest.model_validate(line_case()).model_dump(mode='json', exclude_none=True)


def edited(raw, member, fn):
    out = BytesIO()
    with ZipFile(BytesIO(raw)) as src, ZipFile(out, 'w', ZIP_DEFLATED) as dst:
        for name in src.namelist():
            data = src.read(name)
            if name == member:
                root = ET.fromstring(data); fn(root); data = ET.tostring(root, encoding='utf-8')
            dst.writestr(name, data)
    return out.getvalue()


def cell(root, ref): return next(c for c in root.findall('.//'+NS+'c') if c.get('r') == ref)


def text(root, ref, value):
    c = cell(root, ref); c.clear(); c.set('r', ref); c.set('t', 'inlineStr')
    ET.SubElement(ET.SubElement(c, NS+'is'), NS+'t').text = value


def test_excel_example_roundtrips_exact_record_links_dates_and_decimals():
    result = preview(EXAMPLE.read_bytes(), EXAMPLE.name)
    body = result['input']
    assert result['counts'] == {'invoices': 1, 'payments': 1, 'orders': 1, 'receipts': 2, 'order_lines': 1, 'invoice_lines': 1, 'receipt_lines': 2}
    assert body['context']['audit_date'] == '2026-10-31'
    assert body['invoices'][0]['date'] == '2026-10-02'
    assert body['order_lines'][0]['quantity'] == '10'
    assert body['payments'][0]['bank_reference'] == 'DEMO-BANK-1'
    assert body['context']['data_origin'] == 'synthetic_demo'
    assert body['provider'] == 'template' and result['llm_called'] is result['persisted'] is False
    assert not result['warnings']


def test_blank_template_does_not_invent_audit_date_or_normal_case():
    with pytest.raises(ImportErrorDetail) as caught:
        preview((TEMPLATES/'satin-alma-sablonu.xlsx').read_bytes(), 'blank.xlsx')
    assert caught.value.issues[0]['sheet'] == 'Kullanim' and caught.value.issues[0]['row'] == 9


def test_same_json_contract_and_provider_never_auto_invoked():
    data = case(); data['provider'] = 'ollama'
    result = preview(json.dumps(data).encode(), 'records.JSON')
    assert result['input']['provider'] == 'template'
    assert result['input']['invoices'] == data['invoices']


@pytest.mark.parametrize('field', ['approval_date', 'market_research_date'])
def test_optional_document_dates_accept_excel_midnight_and_reject_hours(field):
    from datetime import datetime
    assert checked_value(SimpleNamespace(value=datetime(2026, 10, 8), data_type='d'), field, 'Siparisler', 2) == '2026-10-08'
    with pytest.raises(ImportErrorDetail, match='saat'):
        checked_value(SimpleNamespace(value=datetime(2026, 10, 8, 13), data_type='d'), field, 'Siparisler', 2)


def test_new_medical_and_credit_fields_roundtrip_without_guessing_links():
    from procurement_legal.examples import examples
    for name in ('medical_22f_review', 'approval_sequence', 'linked_quantity_credit'):
        data = next(e['payload'] for e in examples()['items'] if e['id'] == name)
        data = ReviewRequest.model_validate(data).model_dump(mode='json', exclude_none=True)
        imported = preview(json.dumps(data).encode(), 'records.json')['input']
        assert imported['orders'] == data['orders'] and imported['invoice_lines'] == data['invoice_lines']
    data['invoice_lines'][-1]['credit_for_line_id'] = 'missing-original'
    p = preview(json.dumps(data).encode(), 'records.json')
    assert any(w['field'] == 'credit_for_line_id' for w in p['warnings'])
    assert HEADERS['medical_category'] == 'Tıbbi ürün grubu'


@pytest.mark.parametrize('table,field', [('invoices', 'status'), ('payments', 'status'), ('orders', 'status'), ('invoice_lines', 'kind'), ('receipt_lines', 'event')])
def test_missing_state_is_rejected_instead_of_assumed(table, field):
    data = case(); del data[table][0][field]
    with pytest.raises(ImportErrorDetail, match='tahmin edilmez'):
        preview(json.dumps(data).encode(), 'records.json')


def test_partial_extract_warns_without_guessing_missing_order():
    data = case(); data['invoices'][0]['order_id'] = 'not-in-extract'
    r = preview(json.dumps(data).encode(), 'records.json')
    assert r['input']['invoices'][0]['order_id'] == 'not-in-extract'
    assert r['warning_count'] == 1 and r['warnings'][0]['field'] == 'order_id'


@pytest.mark.parametrize('raw', [b'{"context":{},"context":{}}', b'{"context":{"x":NaN}}', b'{'])
def test_duplicate_nonfinite_and_malformed_json_rejected(raw):
    with pytest.raises(ImportErrorDetail): preview(raw, 'records.json')


def test_formula_rejected_even_with_a_cached_value():
    def patch(root):
        c = cell(root, 'F2'); c.attrib.pop('t', None)
        for child in list(c): c.remove(child)
        ET.SubElement(c, NS+'f').text = '1+1'; ET.SubElement(c, NS+'v').text = '2'
    raw = edited(EXAMPLE.read_bytes(), 'xl/worksheets/sheet2.xml', patch)
    with pytest.raises(ImportErrorDetail, match='formül'): preview(raw, 'records.xlsx')


def test_hidden_data_after_trailing_empty_header_is_not_dropped():
    def clear(root):
        c = cell(root, 'I1'); c.clear(); c.set('r', 'I1')
    raw = edited(EXAMPLE.read_bytes(), 'xl/worksheets/sheet2.xml', clear)
    with pytest.raises(ImportErrorDetail, match='Başlığı olmayan'): preview(raw, 'records.xlsx')


def test_duplicate_headers_rejected():
    raw = edited(EXAMPLE.read_bytes(), 'xl/worksheets/sheet2.xml', lambda root: text(root, 'B1', 'Kayıt no'))
    with pytest.raises(ImportErrorDetail, match='sütun başlığı'): preview(raw, 'records.xlsx')


def test_declared_dimension_cannot_hide_later_rows():
    def patch(root):
        old = root.find(NS+'dimension')
        if old is not None: root.remove(old)
        ET.SubElement(root, NS+'dimension', {'ref': 'A1:I1'})
    raw = edited(EXAMPLE.read_bytes(), 'xl/worksheets/sheet2.xml', patch)
    with pytest.raises(ImportErrorDetail, match='boyut bilgisi'): preview(raw, 'records.xlsx')


def test_time_component_not_silently_truncated():
    def patch(root):
        c = cell(root, 'B9'); node = c.find(NS+'v'); node.text = str(float(node.text)+1/24)
    raw = edited(EXAMPLE.read_bytes(), 'xl/worksheets/sheet1.xml', patch)
    with pytest.raises(ImportErrorDetail, match='saat bulunuyor'): preview(raw, 'records.xlsx')


def test_numeric_identifier_rejected_and_string_leading_zero_preserved():
    def numeric(root):
        c = cell(root, 'A2'); c.clear(); c.set('r', 'A2'); c.set('t', 'n'); ET.SubElement(c, NS+'v').text = '42'
    raw = edited(EXAMPLE.read_bytes(), 'xl/worksheets/sheet2.xml', numeric)
    with pytest.raises(ImportErrorDetail): preview(raw, 'records.xlsx')
    raw = EXAMPLE.read_bytes()
    for sheet, ref in [('sheet2', 'A2'), ('sheet3', 'B2'), ('sheet7', 'B2')]:
        raw = edited(raw, f'xl/worksheets/{sheet}.xml', lambda root, ref=ref: text(root, ref, '00042'))
    result = preview(raw, 'records.xlsx')
    assert result['input']['invoices'][0]['id'] == result['input']['payments'][0]['invoice_id'] == '00042'


def test_external_relationship_is_rejected_without_fetching():
    def patch(root):
        ET.SubElement(root, '{http://schemas.openxmlformats.org/package/2006/relationships}Relationship', {'Id': 'evil', 'TargetMode': 'External', 'Target': 'https://example.invalid/file', 'Type': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/externalLink'})
    raw = edited(EXAMPLE.read_bytes(), 'xl/_rels/workbook.xml.rels', patch)
    with pytest.raises(ImportErrorDetail, match='Dış bağlantı'): preview(raw, 'records.xlsx')


def test_zip_bomb_and_file_size_limits():
    out = BytesIO()
    with ZipFile(out, 'w', ZIP_DEFLATED) as z: z.writestr('payload.bin', b'0'*(MAX_EXPANDED_BYTES+1))
    with pytest.raises(ImportErrorDetail, match='açılmış içeriği'): preview(out.getvalue(), 'records.xlsx')
    with pytest.raises(ImportErrorDetail, match='1 MiB'): preview(b'0'*(MAX_FILE_BYTES+1), 'records.xlsx')


@pytest.fixture
def api(tmp_path):
    app = FastAPI(); app.state.workspace = SimpleNamespace(root=tmp_path)
    app.add_middleware(InvoiceJSONLimit); app.include_router(router)
    return TestClient(app)


def test_api_excel_upload_and_preflight_only(api):
    r = api.post('/api/procurement-legal/import-preview', files={'file': (EXAMPLE.name, EXAMPLE.read_bytes())})
    assert r.status_code == 200 and r.json()['persisted'] is False and r.json()['llm_called'] is False
    reviewed = api.post('/api/procurement-legal/review', json=r.json()['input'])
    assert reviewed.status_code == 200
    assert all(c['status'] == 'no_signal' for c in reviewed.json()['controls'] if c['id'].startswith('line_'))


def test_multipart_limit_precedes_file_parser(api):
    r = api.post('/api/procurement-legal/import-preview', content=b'x'*(1024*1024+65537), headers={'Content-Type': 'multipart/form-data; boundary=no'})
    assert r.status_code == 413


def test_download_template_hash_and_tamper_fail_closed(api, monkeypatch, tmp_path):
    import procurement_legal.service as service
    shutil.copytree(TEMPLATES, tmp_path/'templates'); monkeypatch.setattr(service, '__file__', str(tmp_path/'service.py'))
    r = api.get('/api/procurement-legal/templates/example')
    assert r.status_code == 200 and r.content == EXAMPLE.read_bytes()
    p = tmp_path/'templates'/EXAMPLE.name; p.write_bytes(p.read_bytes()+b'changed')
    assert api.get('/api/procurement-legal/templates/example').status_code == 503


def test_model_queue_strips_publisher_answers(api, monkeypatch):
    from procurement_legal import model_browser
    monkeypatch.setattr(model_browser, 'browse', lambda *args: {'total': 1, 'prediction_lock_sha256': 'a'*64, 'rows': [
        {'cohort': 'synb2b_2026103731', 'case_id': 'id', 'score': .8, 'predicted_class': 'invoice_repeat', 'alarm': True, 'actual_class': 'normal', 'evaluation': 'fp'}]})
    r = api.get('/api/procurement-legal/model-cases')
    assert r.status_code == 200
    assert set(r.json()['rows'][0]) == {'cohort', 'case_id', 'score', 'predicted_class', 'alarm'}


def test_data_inventory_does_not_promote_synthetic_to_real_or_legal_labels(api):
    r = api.get('/api/procurement-legal/datasets').json()
    assert r['turkish_legal_gold_standard_available'] is False
    assert all(s['legal_labels_available'] is False for s in r['sources'])
    bpi = next(s for s in r['sources'] if s['id'] == 'bpi2019')
    assert bpi['availability'] == 'unavailable' and bpi['source_sha256'] is None


def test_changed_public_source_or_manifest_cannot_keep_verified_status(tmp_path, monkeypatch):
    from procurement_legal import datasets
    raw = tmp_path/'data/bpi2019/raw/BPI_Challenge_2019.xes'; raw.parent.mkdir(parents=True)
    manifest = tmp_path/'data/bpi2019/normalized/manifest.json'; manifest.parent.mkdir(parents=True)
    raw.write_bytes(b'<log/>')
    checksum = hashlib.sha256(raw.read_bytes()).hexdigest()
    monkeypatch.setattr(datasets, 'BPI_SHA256', checksum)
    meta = {'sha256': checksum, 'doi': datasets.BPI_DOI, 'license': 'CC BY 4.0', 'labels_available': False,
            'cases': 251734, 'events': 1595923, 'purchase_documents': 76349}
    manifest.write_text(json.dumps(meta), encoding='utf-8')
    def status(): return next(s for s in datasets.catalog(tmp_path)['sources'] if s['id'] == 'bpi2019')['availability']
    assert status() == 'verified'
    raw.write_bytes(b'<changed/>')
    assert status() == 'integrity_failed'
    raw.write_bytes(b'<log/>'); meta['events'] = 1
    manifest.write_text(json.dumps(meta), encoding='utf-8')
    assert status() == 'integrity_failed'
