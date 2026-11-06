"""Bounded JSON/XLSX intake. Records stay in memory; no inferred document links."""
from datetime import date, datetime, time
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, BadZipFile
import json

from defusedxml import ElementTree as SafeET
from openpyxl import load_workbook
from openpyxl.utils.cell import range_boundaries, column_index_from_string
from pydantic import ValidationError
from payables_system2.protocol import digest
from .schemas import ReviewRequest, Invoice, Payment, Order, Receipt
from .line_schemas import OrderLine, InvoiceLine, ReceiptLine
from .medical_controls import MEDICAL_CATEGORIES, MEDICAL_REASONS, MEDICAL_CONDITIONS
from . import VERSION

MAX_FILE_BYTES = 1024 * 1024
MAX_EXPANDED_BYTES = 8 * 1024 * 1024
MAX_NORMALIZED_BYTES = 256 * 1024
SHEETS = {
    'Faturalar': ('invoices', Invoice, ['id', 'buyer_id', 'supplier_id', 'invoice_no', 'date', 'amount', 'currency', 'order_id', 'status']),
    'Odemeler': ('payments', Payment, ['id', 'invoice_id', 'date', 'amount', 'currency', 'bank_reference', 'status', 'kind']),
    'Siparisler': ('orders', Order, ['id', 'buyer_id', 'supplier_id', 'date', 'amount', 'currency', 'need_id', 'method', 'status']),
    'Kabuller': ('receipts', Receipt, ['id', 'order_id', 'date', 'accepted']),
    'SiparisKalemleri': ('order_lines', OrderLine, ['id', 'order_id', 'product_id', 'unit', 'quantity', 'unit_price', 'currency', 'price_basis', 'agreement_reference']),
    'FaturaKalemleri': ('invoice_lines', InvoiceLine, ['id', 'invoice_id', 'order_line_id', 'product_id', 'unit', 'quantity', 'unit_price', 'currency', 'price_basis', 'kind']),
    'KabulKalemleri': ('receipt_lines', ReceiptLine, ['id', 'receipt_id', 'order_line_id', 'product_id', 'unit', 'quantity', 'event']),
}
CONTEXT_ROWS = [
    ('audit_date', 'Denetim tarihi', None, 'YYYY-MM-DD. Kayıtlar bu tarihten sonra olamaz.'),
    ('country', 'Ülke kapsamı', 'unknown', 'TR / foreign / unknown'),
    ('institution_type', 'Kurum türü', 'unknown', 'public_hospital / private_hospital / public_entity / private_company / unknown'),
    ('procurement_scope', 'Kamu ihale kapsamı', 'unknown', 'included / exempt / unknown'),
    ('budget_scope', 'Kamu bütçe kapsamı', 'unknown', 'included / exempt / unknown'),
    ('acceptance_scope', 'Mal kabul kapsamı', 'unknown', 'included / exempt / unknown'),
    ('scope_reference', 'Kapsam belgesi', '', 'Kurum statüsü ve istisna değerlendirmesinin belge referansı.'),
    ('acceptance_scope_reference', 'Mal kabul dayanağı', '', 'İhale, sözleşme rejimi ve kısmi kabul belgesi referansı.'),
    ('data_origin', 'Veri kökeni', 'user_supplied', 'user_supplied / synthetic_demo. Sentetik örneği gerçek veri saymayın.'),
    ('receipts_complete', 'Kabul belgeleri tam', False, 'TRUE / FALSE. Yalnız doğrulanan tamlık için TRUE.'),
    ('payments_complete', 'Ödeme geçmişi tam', False, 'TRUE / FALSE. İade ve ters kayıtlar dahil.'),
    ('order_lines_complete', 'Sipariş kalemleri tam', False, 'TRUE / FALSE'),
    ('invoice_lines_complete', 'Fatura kalemleri tam', False, 'TRUE / FALSE. Düzeltmeler dahil.'),
    ('receipt_lines_complete', 'Kabul kalemleri tam', False, 'TRUE / FALSE. İadeler dahil.'),
    ('exception_note', 'Ek açıklama', '', 'Bildirilen açıklama doğrulanmış kanıt sayılmaz.'),
]
HEADERS = {'id': 'Kayıt no', 'buyer_id': 'Alıcı kodu', 'supplier_id': 'Tedarikçi kodu', 'invoice_no': 'Fatura belge no',
    'date': 'Tarih', 'amount': 'Tutar', 'currency': 'Para birimi', 'order_id': 'Sipariş kayıt no', 'invoice_id': 'Fatura kayıt no',
    'bank_reference': 'Banka işlem no', 'status': 'Durum', 'kind': 'Tür', 'need_id': 'İhtiyaç kodu', 'method': 'Alım yöntemi',
    'accepted': 'Kabul onayı', 'product_id': 'Ürün kodu', 'unit': 'Birim', 'quantity': 'Miktar', 'unit_price': 'Birim fiyat',
    'price_basis': 'KDV esası', 'agreement_reference': 'Sözleşme referansı', 'order_line_id': 'Sipariş kalem no',
    'receipt_id': 'Kabul kayıt no', 'event': 'Teslim veya iade', 'credit_for_line_id': 'Asıl fatura kalem no',
    'credit_effect': 'Alacak düzeltme türü', 'approval_date': 'Onay tarihi', 'market_research_date': 'Fiyat araştırması tarihi',
    'approval_reference': 'Onay belgesi referansı', 'market_research_reference': 'Fiyat araştırması referansı',
    'medical_category': 'Tıbbi ürün grubu', 'medical_22f_reason': '22/f gerekçesi', 'medical_reason_reference': 'Tıbbi gerekçe referansı',
    'medical_conditions_recorded': 'Ayrı tıbbi koşul kaydı',
    'medical_stocking_condition': 'Ekonomik olmayan stoklama koşulu', 'medical_stocking_reference': 'Stoklama koşulu dayanağı',
    'medical_emergency_condition': 'Acil kullanım koşulu', 'medical_emergency_reference': 'Acil kullanım dayanağı'}
HEADERS.update({
    'committee_recorded': 'Komisyon kaydı', 'committee_appointed_count': 'Aktif komisyon üye sayısı',
    'committee_chair': 'Başkan görevlendirmesi', 'committee_specialist': 'İşin uzmanı görevlendirmesi',
    'committee_reserves': 'Yedek üye görevlendirmesi',
    'committee_only_interim_inspectors': 'Tüm üyeler ara denetim personeli',
    'committee_appointment_reference': 'Komisyon görevlendirme dayanağı',
    'committee_appointment_date': 'Komisyon görevlendirme tarihi',
    'committee_inspection_date': 'Fiilî muayene tarihi', 'committee_attending_count': 'Fiilen katılan yetkili üye sayısı',
    'committee_attendance_reference': 'Fiilî katılım dayanağı',
    'committee_notice_date': 'İhale ilan veya yazılı duyuru tarihi',
    'committee_notice_reference': 'İlan veya yazılı duyuru dayanağı',
})


ENUM_LABELS = {
    'country': {'TR': 'Türkiye', 'foreign': 'Türkiye dışında', 'unknown': 'Bilinmiyor'},
    'institution_type': {'public_hospital': 'Kamu hastanesi', 'private_hospital': 'Özel hastane', 'public_entity': 'Kamu kurumu', 'private_company': 'Özel işletme', 'unknown': 'Bilinmiyor'},
    'scope': {'included': 'Kapsamda', 'exempt': 'Kapsam dışında', 'unknown': 'Bilinmiyor'},
    'data_origin': {'user_supplied': 'Kullanıcının kayıtları', 'synthetic_demo': 'Sentetik örnek'},
    'status': {'issued': 'Düzenlenmiş', 'cancelled': 'İptal', 'credit': 'Alacak notu', 'completed': 'Tamamlanmış', 'pending': 'Bekliyor', 'reversed': 'Ters kayıt', 'active': 'Aktif'},
    'kind': {'settlement': 'Kesin ödeme', 'advance': 'Avans', 'unknown': 'Bilinmiyor', 'charge': 'Fatura kalemi', 'credit': 'Alacak kalemi'},
    'method': {'direct_22d': 'Doğrudan temin 22/d', 'direct_22f': 'Doğrudan temin 22/f', 'open': 'Açık ihale', 'restricted': 'Belli istekliler arasında ihale', 'negotiated': 'Pazarlık usulü', 'other': 'Diğer', 'unknown': 'Bilinmiyor'},
    'price_basis': {'excluding_vat': 'KDV hariç', 'including_vat': 'KDV dahil', 'unknown': 'Bilinmiyor'},
    'event': {'delivery': 'Teslim', 'return': 'İade'},
    'credit_effect': {'quantity_correction': 'Miktar düzeltmesi', 'price_adjustment': 'Fiyat düzeltmesi', 'unknown': 'Bilinmiyor'},
    'medical_category': MEDICAL_CATEGORIES, 'medical_22f_reason': MEDICAL_REASONS,
    'medical_stocking_condition': MEDICAL_CONDITIONS, 'medical_emergency_condition': MEDICAL_CONDITIONS,
}
for _name in ('committee_chair', 'committee_specialist', 'committee_reserves', 'committee_only_interim_inspectors'):
    ENUM_LABELS[_name] = {'yes': 'Evet', 'no': 'Hayır', 'unknown': 'Bilinmiyor'}


class ImportErrorDetail(ValueError):
    def __init__(self, message, issues=None):
        super().__init__(message); self.issues = issues or []


def issue(message, sheet=None, row=None, field=None):
    return {'sheet': sheet, 'row': row, 'field': field, 'message': message}


def checked_value(cell, field, sheet, row):
    v = cell.value
    if cell.data_type == 'f':
        raise ImportErrorDetail('Formül içeren hücreleri sabit değer olarak aktarın.', [issue('Formül kabul edilmez.', sheet, row, field)])
    if field in ('date', 'audit_date', 'approval_date', 'market_research_date',
                  'committee_appointment_date', 'committee_inspection_date', 'committee_notice_date') and isinstance(v, datetime):
        if v.time() != time(0):
            raise ImportErrorDetail('Tarih alanında saat bulunuyor.', [issue('Yalnız gün bilgisi kullanın; saat sessizce silinmez.', sheet, row, field)])
        v = v.date().isoformat()
    elif isinstance(v, date):
        v = v.isoformat()
    if isinstance(v, str):
        v = v.strip()
        labels = ENUM_LABELS.get('scope' if field.endswith('_scope') else field, {})
        v = {label: code for code, label in labels.items()}.get(v, v)
    if (field.endswith('_complete') or field in ('accepted', 'medical_conditions_recorded', 'committee_recorded')) and isinstance(v, str):
        v = {'TRUE': True, 'FALSE': False, 'Evet': True, 'Hayır': False}.get(v, v)
    return v


def parse_excel(raw):
    try:
        with ZipFile(BytesIO(raw)) as z:
            members = z.infolist()
            if len(members) > 150 or len({m.filename for m in members}) != len(members) or sum(m.file_size for m in members) > MAX_EXPANDED_BYTES:
                raise ImportErrorDetail('Excel dosyasının açılmış içeriği izin verilen sınırı aşıyor.')
            if any('vbaproject' in m.filename.lower() or '/externallinks/' in m.filename.lower() or '/embeddings/' in m.filename.lower() or m.flag_bits & 1 for m in members):
                raise ImportErrorDetail('Makro, dış bağlantı veya şifreli içerik desteklenmiyor.')
            # Validate physical XML rows/cells before spreadsheet dimensions can hide them.
            for m in members:
                if m.filename.endswith('.xml') or m.filename.endswith('.rels'):
                    node = SafeET.fromstring(z.read(m))
                    if m.filename.endswith('.rels') and any(n.get('TargetMode', '').lower() == 'external' for n in node):
                        raise ImportErrorDetail('Dış bağlantı içeren Excel dosyası desteklenmiyor.')
                    if m.filename.startswith('xl/worksheets/') and m.filename.endswith('.xml'):
                        ns = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
                        rows = node.findall('.//'+ns+'row')
                        if len(rows) > 450 or any(int(r.get('r', '0')) > 450 for r in rows):
                            raise ImportErrorDetail('Çalışma sayfası en fazla 450 satır içerebilir.')
                        for r in rows:
                            if len(r.findall(ns+'c')) > 40:
                                raise ImportErrorDetail('Çalışma sayfası en fazla 40 sütun içerebilir.')
                        cells = node.findall('.//'+ns+'c')
                        import re
                        coords = [re.fullmatch(r'([A-Z]+)([1-9][0-9]*)', c.get('r', '')) for c in cells]
                        if any(c is None or column_index_from_string(c[1]) > 40 or int(c[2]) > 450 for c in coords):
                            raise ImportErrorDetail('Excel hücre konumu desteklenen sınırın dışında.')
                        extent = node.find(ns+'dimension')
                        if extent is not None and coords:
                            bounds = range_boundaries(extent.get('ref', 'A1'))
                            if any(not(bounds[0] <= column_index_from_string(c[1]) <= bounds[2] and bounds[1] <= int(c[2]) <= bounds[3]) for c in coords):
                                raise ImportErrorDetail('Excel boyut bilgisi gerçek hücrelerle uyuşmuyor.')
                        if node.findall('.//'+ns+'f'):
                            raise ImportErrorDetail('Excel formülleri kabul edilmez; hesaplanan sonuçları sabit değer olarak aktarın.')
        wb = load_workbook(BytesIO(raw), read_only=True, data_only=False, keep_links=False)
    except ImportErrorDetail:
        raise
    except Exception as exc:
        raise ImportErrorDetail('Excel dosyası okunamadı. Desteklenen şablonu kullanın.') from exc
    data = {'context': {}, 'provider': 'template'}; locations = {}
    try:
        for ws in wb.worksheets:
            ws.calculate_dimension(force=True)
        if 'Kullanim' not in wb.sheetnames or len(wb.sheetnames) != len(set(wb.sheetnames)):
            raise ImportErrorDetail('Kullanim sayfası ve özgün sayfa adları gerekli.')
        for name in wb.sheetnames:
            if name not in SHEETS and name != 'Kullanim':
                raise ImportErrorDetail('Tanınmayan çalışma sayfası var.', [issue('Desteklenen şablon sayfalarını kullanın.', name)])
        ws = wb['Kullanim']
        if ws.max_row > 80 or ws.max_column > 3 or [ws.cell(8, c).value for c in (1, 2)] != ['Alan', 'Değer']:
            raise ImportErrorDetail('Kullanim sayfasının alan düzeni değişmiş.')
        for row, (key, label, default, _) in enumerate(CONTEXT_ROWS, 9):
            if ws.cell(row, 1).value != label:
                raise ImportErrorDetail('Bağlam alanlarının sırası veya adı değişmiş.', [issue(label, 'Kullanim', row, key)])
            v = checked_value(ws.cell(row, 2), key, 'Kullanim', row)
            if v is None or v == '':
                v = default
            if key.endswith('_complete') or key == 'exception_note':
                data[key] = v
            else:
                data['context'][key] = v
        if any(c.value not in (None, '') for row in ws.iter_rows(min_row=9+len(CONTEXT_ROWS)) for c in row):
            raise ImportErrorDetail('Kullanim sayfasında tanınmayan ek veri var.')
        if data['context']['data_origin'] not in ('user_supplied', 'synthetic_demo'):
            raise ImportErrorDetail('Excel veri kökeni user_supplied veya synthetic_demo olmalı.')
        for name, (table, model, _) in SHEETS.items():
            data[table] = []; locations[table] = []
            if name not in wb.sheetnames:
                continue  # Explicit partial extracts are supported, never called complete by inference.
            ws = wb[name]
            if ws.max_column > 40 or ws.max_row > (402 if table.endswith('_lines') else 202):
                raise ImportErrorDetail('Tablo satır/sütun sınırı aşıldı.', [issue('Ana tablolar 200, kalem tabloları 400 kayıtla sınırlı.', name)])
            headers = [c.value for c in next(ws.iter_rows(min_row=1, max_row=1))]
            while headers and headers[-1] is None:
                headers.pop()
            reverse = {HEADERS.get(k, k): k for k in model.model_fields}
            fields = [h if h in model.model_fields else reverse.get(h) for h in headers]
            if not fields or None in fields or len(fields) != len(set(fields)):
                raise ImportErrorDetail('Boş, tekrarlayan veya tanınmayan sütun başlığı.', [issue('Özgün başlıkları veya desteklenen alan kodlarını kullanın.', name, 1)])
            for row, cells in enumerate(ws.iter_rows(min_row=2, max_col=ws.max_column), 2):
                if any(c.value not in (None, '') for c in cells[len(fields):]):
                    raise ImportErrorDetail('Başlığı olmayan sütunda veri var.', [issue('Hiçbir sütun sessizce atlanmaz; sütun başlığını düzeltin.', name, row)])
                values = {key: checked_value(c, key, name, row) for key, c in zip(fields, cells)}
                values = {k: v for k, v in values.items() if v is not None and v != ''}
                if not values:
                    continue
                if table in ('invoices', 'payments', 'orders') and 'status' not in values:
                    raise ImportErrorDetail('Kayıt durumu eksik; durum tahmin edilmez.', [issue('Durum alanını doldurun.', name, row, 'status')])
                data[table].append(values); locations[table].append(row)
    except ImportErrorDetail:
        raise
    except Exception as exc:
        raise ImportErrorDetail('Excel hücreleri okunamadı; özgün şablon düzenini kullanın.') from exc
    finally:
        wb.close()
    return data, locations


def unique_json(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate_key')
        result[key] = value
    return result


def preview(raw, filename):
    if not raw or len(raw) > MAX_FILE_BYTES:
        raise ImportErrorDetail('Dosya boş veya 1 MiB sınırını aşıyor.')
    locations = {}
    if Path(filename or '').suffix.lower() == '.xlsx':
        data, locations = parse_excel(raw)
    elif Path(filename or '').suffix.lower() == '.json':
        if len(raw) > MAX_NORMALIZED_BYTES:
            raise ImportErrorDetail('JSON aktarımı en fazla 256 KiB olabilir.')
        try:
            def nonfinite(_): raise ValueError('nonfinite')
            data = json.loads(raw, object_pairs_hook=unique_json, parse_constant=nonfinite)
        except (ValueError, UnicodeError) as exc:
            raise ImportErrorDetail('JSON biçimi geçersiz; tekrarlayan alan ve NaN/Infinity kullanmayın.') from exc
    else:
        raise ImportErrorDetail('Yalnız .xlsx veya .json dosyası yükleyin.')
    if isinstance(data, dict):
        # JSON uses the same explicit-state requirement as Excel, before Pydantic defaults.
        for table, state_field in [('invoices', 'status'), ('payments', 'status'), ('orders', 'status'), ('invoice_lines', 'kind'), ('receipt_lines', 'event')]:
            rows = data.get(table, [])
            if isinstance(rows, list):
                for index, row in enumerate(rows):
                    if isinstance(row, dict) and not row.get(state_field):
                        sheet = next((name for name, spec in SHEETS.items() if spec[0] == table), table) if locations else table
                        position = locations[table][index] if table in locations else index+1
                        raise ImportErrorDetail('Kayıt durumu veya olay türü eksik; tahmin edilmez.', [issue('Durum/olay türünü açıkça bildirin.', sheet, position, HEADERS.get(state_field, state_field))])
    try:
        body = ReviewRequest.model_validate(data)
    except ValidationError as exc:
        issues = []
        for error in exc.errors(include_input=False, include_context=False)[:40]:
            loc = error['loc']; table = str(loc[0]) if loc else None
            sheet = next((name for name, spec in SHEETS.items() if spec[0] == table), table)
            row = locations.get(table, [])[loc[1]] if len(loc) > 1 and isinstance(loc[1], int) and loc[1] < len(locations.get(table, [])) else None
            field = str(loc[-1]) if loc else None
            if table == 'context' and locations:
                sheet = 'Kullanim'; row = next((i for i, spec in enumerate(CONTEXT_ROWS, 9) if spec[0] == field), None)
            message = error['msg'].removeprefix('Value error, ')
            if error['type'] == 'missing': message = 'Bu alan gerekli.'
            elif error['type'] == 'literal_error': message = 'Desteklenen bir seçenek girin.'
            elif error['type'] == 'string_type': message = 'Kimlik veya kodu metin olarak girin; baştaki sıfırları koruyun.'
            elif error['type'] in ('decimal_parsing', 'decimal_type'): message = 'Geçerli bir sayı girin.'
            elif error['type'] == 'decimal_max_places': message = 'Ondalık basamak sayısı alan sınırını aşıyor.'
            elif error['type'] == 'greater_than': message = 'Değer sıfırdan büyük olmalı.'
            elif error['type'] == 'greater_than_equal': message = 'Değer sıfır veya pozitif olmalı.'
            elif error['type'] == 'too_long': message = 'Kayıt sayısı veya metin uzunluğu alan sınırını aşıyor.'
            elif error['type'] == 'string_pattern_mismatch': message = 'Alan beklenen biçimle eşleşmiyor; şablondaki kuralları kullanın.'
            label = next((r[1] for r in CONTEXT_ROWS if r[0] == field), field) if table == 'context' else HEADERS.get(field, field)
            issues.append(issue(message, sheet, row, label))
        raise ImportErrorDetail('Dosyada düzeltilmesi gereken alanlar var.', issues) from exc
    # Provider is chosen explicitly in the review UI; importing never calls an LLM.
    body.provider = 'template'
    if not body.model_case and not any(getattr(body, spec[0]) for spec in SHEETS.values()):
        raise ImportErrorDetail('İnceleme için en az bir satın alma kaydı yükleyin.')
    normalized = body.model_dump(mode='json', exclude_none=True)
    if len(json.dumps(normalized, ensure_ascii=False).encode()) > MAX_NORMALIZED_BYTES:
        raise ImportErrorDetail('Dönüştürülen kayıtlar 256 KiB inceleme sınırını aşıyor. Dosyayı bölün.')
    warnings = linkage_warnings(body)
    return {'version': VERSION, 'input': normalized, 'input_sha256': digest(normalized),
            'counts': {spec[0]: len(getattr(body, spec[0])) for spec in SHEETS.values()},
            'warnings': warnings[:60], 'warning_count': len(warnings), 'persisted': False, 'llm_called': False}


def linkage_warnings(body):
    ids = {spec[0]: {r.id for r in getattr(body, spec[0])} for spec in SHEETS.values()}
    relationships = {'invoices': [('order_id', 'orders')], 'payments': [('invoice_id', 'invoices')],
        'receipts': [('order_id', 'orders')], 'order_lines': [('order_id', 'orders')],
        'invoice_lines': [('invoice_id', 'invoices'), ('order_line_id', 'order_lines'), ('credit_for_line_id', 'invoice_lines')],
        'receipt_lines': [('receipt_id', 'receipts'), ('order_line_id', 'order_lines')]}
    warnings = []
    for table, links in relationships.items():
        for index, row in enumerate(getattr(body, table)):
            for field, target in links:
                ref = getattr(row, field)
                if ref and ref not in ids[target]:
                    warnings.append(issue('Bağlı kayıt bu aktarımda yok; tam belge eşleşmesi yapılamayabilir.', table, index+1, field))
    if body.context.country == 'unknown' or body.context.institution_type == 'unknown':
        warnings.append(issue('Ülke veya kurum kapsamı bilinmiyor; ilgili mevzuat otomatik uygulanmaz.', 'context'))
    return warnings
