"""Excel (.xlsx) ledger intake and export in the procurement template layout.

The workbook mirrors procurement_legal/templates/satin-alma-sablonu.xlsx: a ``Kullanim`` sheet with
``Alan``/``Değer`` on row 8 and context rows from row 9, then one sheet per table with Turkish headers.
Reading is strict: no formulas, no macros or external links, no unknown sheets or headers, no data in
unheaded columns and no record without a status. The result is plain JSON that still goes through
``service.parse_ledger``, so Excel and JSON uploads share one validator.
"""
from datetime import date, datetime
from decimal import Decimal
from io import BytesIO
from zipfile import BadZipFile, ZipFile
import json

from defusedxml import ElementTree as SafeET
from openpyxl import Workbook, load_workbook

from procurement_legal.imports import ENUM_LABELS, HEADERS, ImportErrorDetail, checked_value
from procurement_legal.schemas import Context, Invoice, Order, Payment, Receipt

MAX_EXPANDED_BYTES = 400 * 1024 * 1024  # a 60.000-invoice workbook expands to well under this
MAX_MEMBERS = 60
SHEETS = {'Siparisler': ('orders', Order), 'Faturalar': ('invoices', Invoice),
          'Kabuller': ('receipts', Receipt), 'Odemeler': ('payments', Payment)}
# Field labels the shared procurement template does not name.
LOCAL_HEADERS = {
    'vat_basis': 'KDV esası (sipariş)', 'limit_location': 'Limit bölgesi',
    'limit_location_reference': 'Limit bölgesi dayanağı', 'direct_22d_branch': '22/d türü',
    'special_limit_review': 'Özel limit değerlendirmesi', 'limit_basis_reference': 'Limit dayanağı',
    'procurement_documents_complete': 'Alım belgeleri tam',
}
CONTEXT_ROWS = [
    ('audit_date', 'Denetim tarihi', None, 'YYYY-MM-DD. Kayıtlar bu tarihten sonra olamaz.'),
    ('country', 'Ülke kapsamı', 'unknown', 'Türkiye / Türkiye dışında / Bilinmiyor'),
    ('institution_type', 'Kurum türü', 'unknown', 'Kamu hastanesi / Özel hastane / Kamu kurumu / Özel işletme / Bilinmiyor'),
    ('procurement_scope', 'Kamu ihale kapsamı', 'unknown', 'Kapsamda / Kapsam dışında / Bilinmiyor'),
    ('budget_scope', 'Kamu bütçe kapsamı', 'unknown', 'Kapsamda / Kapsam dışında / Bilinmiyor'),
    ('acceptance_scope', 'Mal kabul kapsamı', 'unknown', 'Kapsamda / Kapsam dışında / Bilinmiyor'),
    ('scope_reference', 'Kapsam belgesi', '', 'Kurum statüsü ve istisna değerlendirmesinin belge referansı.'),
    ('acceptance_scope_reference', 'Mal kabul dayanağı', '', 'İhale, sözleşme rejimi ve kısmi kabul belgesi referansı.'),
    ('data_origin', 'Veri kökeni', 'user_supplied', 'Kullanıcının kayıtları / Sentetik örnek'),
    ('receipts_complete', 'Kabul belgeleri tam', False, 'TRUE / FALSE. Yalnız doğrulanan tamlık için TRUE.'),
    ('payments_complete', 'Ödeme geçmişi tam', False, 'TRUE / FALSE. İade ve ters kayıtlar dahil.'),
]
NEEDS_STATUS = ('orders', 'invoices', 'payments')
INT_FIELDS = ('committee_appointed_count', 'committee_attending_count')


def _header(field):
    return LOCAL_HEADERS.get(field) or HEADERS.get(field) or field


def _labels(field):
    return ENUM_LABELS.get('scope' if field.endswith('_scope') else field, {})


def _guard(raw):
    """Zip-level checks before openpyxl touches the file."""
    try:
        with ZipFile(BytesIO(raw)) as z:
            members = z.infolist()
            if len(members) > MAX_MEMBERS or len({m.filename for m in members}) != len(members):
                raise ImportErrorDetail('Excel dosyası beklenmeyen sayıda parça içeriyor.')
            if sum(m.file_size for m in members) > MAX_EXPANDED_BYTES:
                raise ImportErrorDetail('Excel dosyasının açılmış içeriği 400 MB sınırını aşıyor.')
            for m in members:
                name = m.filename.lower()
                if ('vbaproject' in name or '/externallinks/' in name or '/embeddings/' in name
                        or m.flag_bits & 1):
                    raise ImportErrorDetail('Makro, dış bağlantı, gömülü nesne veya şifreli içerik desteklenmiyor.')
                if name.endswith('.rels'):
                    node = SafeET.fromstring(z.read(m))
                    if any(n.get('TargetMode', '').lower() == 'external' for n in node):
                        raise ImportErrorDetail('Dış bağlantı içeren Excel dosyası desteklenmiyor.')
    except BadZipFile:
        raise ImportErrorDetail('Dosya geçerli bir Excel (.xlsx) dosyası değil.') from None


def _value(cell, field, sheet, row):
    v = checked_value(cell, field, sheet, row)
    if isinstance(v, datetime):  # date-like fields other than the shared template's list
        if v.time().isoformat() != '00:00:00':
            raise ImportErrorDetail(f'{sheet} {row}. satır {_header(field)}: tarihte saat bulunuyor.')
        v = v.date().isoformat()
    if field in INT_FIELDS and isinstance(v, float) and v.is_integer():
        v = int(v)
    elif isinstance(v, float):
        v = format(Decimal(repr(v)), 'f')  # amounts typed as numbers; Decimal keeps the written digits
    elif isinstance(v, int) and not isinstance(v, bool) and field not in INT_FIELDS:
        v = str(v)
    if field in ('procurement_documents_complete',) and isinstance(v, str):
        v = {'TRUE': True, 'FALSE': False, 'Evet': True, 'Hayır': False}.get(v, v)
    return v


def read(raw):
    """Parse an .xlsx ledger into the JSON shape ``parse_ledger`` validates. Raises ImportErrorDetail."""
    _guard(raw)
    try:
        wb = load_workbook(BytesIO(raw), read_only=True, data_only=False, keep_links=False)
    except Exception as exc:  # openpyxl raises many types for malformed parts
        raise ImportErrorDetail('Excel dosyası okunamadı. Örnek şablonu kullanın.') from exc
    try:
        names = wb.sheetnames
        if 'Kullanim' not in names:
            raise ImportErrorDetail('Kullanim sayfası gerekli (kurum bağlamı).')
        unknown = [n for n in names if n not in SHEETS and n != 'Kullanim']
        if unknown:
            raise ImportErrorDetail('Tanınmayan çalışma sayfası: ' + ', '.join(unknown)[:200]
                                    + '. Kalem sayfaları bu denetimde kullanılmaz.')
        value = {'context': {}}
        rows = list(wb['Kullanim'].iter_rows(min_row=1, max_row=80, max_col=3))
        if len(rows) < 8 or [rows[7][0].value, rows[7][1].value] != ['Alan', 'Değer']:
            raise ImportErrorDetail('Kullanim sayfasının alan düzeni değişmiş (8. satır: Alan, Değer).')
        for n, (key, label, default, _) in enumerate(CONTEXT_ROWS, 9):
            cells = rows[n - 1] if n - 1 < len(rows) else None
            if not cells or cells[0].value != label:
                raise ImportErrorDetail(f'Kullanim {n}. satır "{label}" olmalı.')
            v = _value(cells[1], key, 'Kullanim', n)
            v = default if v in (None, '') else v
            if key.endswith('_complete'):
                value[key] = v
            else:
                value['context'][key] = v
        for cells in rows[8 + len(CONTEXT_ROWS):]:
            if any(c.value not in (None, '') for c in cells):
                raise ImportErrorDetail('Kullanim sayfasında tanınmayan ek veri var.')
        for sheet, (table, model) in SHEETS.items():
            value[table] = []
            if sheet not in names:
                continue
            it = wb[sheet].iter_rows()
            first = next(it, ())
            headers = [c.value for c in first]
            while headers and headers[-1] in (None, ''):
                headers.pop()
            reverse = {_header(k): k for k in model.model_fields}
            fields = [h if h in model.model_fields else reverse.get(h) for h in headers]
            if not fields or None in fields or len(fields) != len(set(fields)):
                bad = [str(h) for h, f in zip(headers, fields) if f is None][:3]
                raise ImportErrorDetail(f'{sheet}: boş, tekrarlayan veya tanınmayan sütun başlığı '
                                        + (', '.join(bad) if bad else '') + '.')
            for n, cells in enumerate(it, 2):
                if any(c.value not in (None, '') for c in cells[len(fields):]):
                    raise ImportErrorDetail(f'{sheet} {n}. satır: başlığı olmayan sütunda veri var.')
                record = {f: _value(c, f, sheet, n) for f, c in zip(fields, cells)}
                record = {k: v for k, v in record.items() if v not in (None, '')}
                if not record:
                    continue
                if table in NEEDS_STATUS and 'status' not in record:
                    raise ImportErrorDetail(f'{sheet} {n}. satır: Durum boş; durum tahmin edilmez.')
                value[table].append(record)
    except ImportErrorDetail:
        raise
    except Exception as exc:
        raise ImportErrorDetail('Excel hücreleri okunamadı; örnek şablon düzenini kullanın.') from exc
    finally:
        wb.close()
    return value


def _cell(field, v):
    if isinstance(v, bool):
        return 'TRUE' if v else 'FALSE'
    if isinstance(v, str):
        return _labels(field).get(v, v)
    return v


def write(ledger, *, empty=False):
    """A workbook for a ledger already normalised by ``parse_ledger`` (labels are not exported)."""
    wb = Workbook(write_only=True)
    ws = wb.create_sheet('Kullanim')
    ws.append(['Hastane ERP defteri: kurum bağlamı'])
    ws.append(['Her sayfada ilk satır sütun başlığıdır. Tarihleri YYYY-AA-GG, tutarları nokta ondalıkla yazın.'])
    ws.append(['Formül, makro ve dış bağlantı kabul edilmez. Durum alanı boş bırakılamaz.'])
    ws.append(['Etiketler (Düzenlenmiş, Kesin ödeme ...) veya kodlar (issued, settlement ...) kabul edilir.'])
    ws.append([])
    ws.append([])
    ws.append([])
    ws.append(['Alan', 'Değer', 'Açıklama'])
    for key, label, default, hint in CONTEXT_ROWS:
        if empty:
            v = default if key != 'data_origin' else 'user_supplied'
        else:
            v = ledger.get(key, default) if key.endswith('_complete') else ledger['context'].get(key, default)
        ws.append([label, _cell(key, v) if v is not None else None, hint])
    for sheet, (table, model) in SHEETS.items():
        ws = wb.create_sheet(sheet)
        fields = list(model.model_fields)
        ws.append([_header(f) for f in fields])
        for record in ([] if empty else ledger.get(table, [])):
            ws.append([_cell(f, record.get(f)) for f in fields])
    out = BytesIO()
    wb.save(out)
    return out.getvalue()


def is_xlsx(raw):
    return raw[:4] == b'PK\x03\x04'


def to_json(raw):
    """Excel bytes to the JSON bytes ``parse_ledger`` takes."""
    return json.dumps(read(raw), ensure_ascii=False, default=str).encode('utf-8')
