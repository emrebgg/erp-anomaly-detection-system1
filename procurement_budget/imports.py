"""Excel/JSON intake for explicit budget groups; no inferred states or links."""
from datetime import date, datetime, time
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, BadZipFile
from xml.etree.ElementTree import ParseError
import json

from defusedxml import ElementTree as SafeET
from defusedxml.common import DefusedXmlException
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils.cell import coordinate_from_string, column_index_from_string
from pydantic import ValidationError
from payables_system2.protocol import digest
from procurement_legal.schemas import Context
from procurement_legal.imports import ImportErrorDetail, issue, unique_json
from .schemas import BudgetRequest, BudgetScope, Appropriation, Spending, Opinion
from .examples import example

MAX_FILE_BYTES = 1024*1024
MAX_NORMALIZED_BYTES = 256*1024
MAX_EXPANDED_BYTES = 8*1024*1024
TABLES = {'Butceler': ('scopes', BudgetScope), 'Odenekler': ('appropriations', Appropriation),
          'Harcamalar': ('spending', Spending), 'KurulGorusleri': ('opinions', Opinion)}
LABELS = {
    'id': 'Kayıt kimliği', 'budget_id': 'Bütçe grubu kimliği', 'budget_owner_id': 'Bütçe sahibi kodu',
    'spending_unit_id': 'Harcama birimi kodu', 'transaction_key': 'Asıl gider hareketi anahtarı',
    'year': 'Bütçe yılı', 'category': 'Alım türü', 'budget_holder_confirmed': 'Bütçe sahibi doğrulandı',
    'budget_kind': 'Bütçe türü', 'scope_reference': 'Kapsam dayanağı', 'standard_regime': 'Standart rejim',
    'limit_location': 'Limit konumu', 'location_reference': 'Konum dayanağı',
    'calculation_basis_reference': 'Hesaplama esası dayanağı', 'appropriations_complete': 'Ödenek geçmişi tam',
    'spending_complete': 'Yıllık harcama geçmişi tam', 'opinions_complete': 'Kurul görüşü geçmişi tam',
    'effective_date': 'Ödenek başlangıç tarihi', 'amount': 'Tutar', 'reference': 'Belge referansı',
    'start_of_day_confirmed': 'Gün başından geçerli olduğu doğrulandı', 'spending_date': 'Harcama tarihi',
    'currency': 'Para birimi', 'procedure': 'Alım yöntemi', 'purpose': 'Alım amacı', 'status': 'Kayıt durumu',
    'representation_kind': 'Temsil gideri türü', 'representation_reference': 'Temsil istisnası dayanağı',
    'vat_basis': 'KDV esası', 'decision_date': 'Kurul kararı tarihi', 'authority': 'Karar makamı',
    'scope_matches': 'Görüş kapsamı eşleşiyor', 'approved_annual_total': 'Görüşün kapsadığı yıllık toplam tavan',
    'before_same_day_spending_confirmed': 'Aynı gün harcamalarından önce olduğu doğrulandı',
    'timing_reference': 'Sıra dayanağı',
}
ENUMS = {
    'category': {'goods': 'Mal', 'services': 'Hizmet', 'works': 'Yapım', 'unknown': 'Bilinmiyor'},
    'budget_kind': {'public_budget': 'Kamu bütçesi', 'separate_revolving_fund': 'Bağımsız döner sermaye bütçesi', 'other': 'Diğer', 'unknown': 'Bilinmiyor'},
    'limit_location': {'metropolitan': 'Büyükşehir', 'other': 'Diğer', 'unknown': 'Bilinmiyor'},
    'procedure': {'negotiated_21f': '21/f', 'direct_22d': '22/d', 'other': 'Diğer', 'unknown': 'Bilinmiyor'},
    'purpose': {'ordinary': 'Parasal alım', 'representation': 'Temsil ve ağırlama', 'unknown': 'Bilinmiyor'},
    'representation_kind': {'accommodation': 'Konaklama', 'travel': 'Seyahat', 'subsistence': 'İaşe', 'other': 'Diğer', 'unknown': 'Bilinmiyor'},
    'vat_basis': {'excluding_vat': 'KDV hariç', 'including_vat': 'KDV dahil', 'unknown': 'Bilinmiyor'},
    'authority': {'public_procurement_board': 'Kamu İhale Kurulu', 'other': 'Diğer', 'unknown': 'Bilinmiyor'},
}
ANSWERS = {'yes': 'Evet', 'no': 'Hayır', 'unknown': 'Bilinmiyor'}
BOOL_FIELDS = {'appropriations_complete', 'spending_complete', 'opinions_complete', 'start_of_day_confirmed', 'before_same_day_spending_confirmed'}
CONTEXT_LABELS = {'audit_date': 'Denetim tarihi', 'country': 'Ülke', 'institution_type': 'Kurum türü',
                  'procurement_scope': 'Kamu ihale kapsamı', 'budget_scope': '5018 kapsamı',
                  'scope_reference': 'Kurum kapsam dayanağı', 'data_origin': 'Veri kökeni'}


def fields(sheet):
    table, model = TABLES[sheet]
    names = [k for k in model.model_fields if k not in ('appropriations', 'spending', 'opinions')]
    return names if table == 'scopes' else ['budget_id', *names]


def validate_container(raw):
    try:
        with ZipFile(BytesIO(raw)) as archive:
            members = archive.infolist()
            if len(members) > 150 or len({m.filename for m in members}) != len(members) or sum(m.file_size for m in members) > MAX_EXPANDED_BYTES:
                raise ValueError('Açılmış Excel içeriği veya dosya sayısı sınırı aşıldı.')
            for member in members:
                low = member.filename.lower()
                if member.flag_bits & 1 or any(s in low for s in ('vbaproject', '/externallinks/', '/embeddings/', '/macrosheets/', '/activex/')):
                    raise ValueError('Şifreli, makrolu veya dış bağlantılı içerik desteklenmiyor.')
                if not low.endswith(('.xml', '.rels')): continue
                node = SafeET.fromstring(archive.read(member))
                if low.endswith('.rels') and any(n.get('TargetMode', '').lower() == 'external' for n in node):
                    raise ValueError('Dış bağlantı kabul edilmez.')
                if low.startswith('xl/worksheets/') and low.endswith('.xml'):
                    ns = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
                    rows = node.findall('.//'+ns+'row'); seen = set(); row_numbers = []
                    if len(rows) > 2001: raise ValueError('Bir sayfada en fazla 2000 veri satırı olabilir.')
                    for row in rows:
                        number = int(row.get('r', '0')); row_numbers.append(number)
                        if not 1 <= number <= 2001: raise ValueError('Çalışma sayfası satır sınırını aşıyor.')
                        for cell in row.findall(ns+'c'):
                            ref = cell.get('r', '')
                            column, position = coordinate_from_string(ref)
                            if position != number or column_index_from_string(column) > 64 or ref in seen:
                                raise ValueError('Gizlenmiş, yinelenmiş veya sınır dışı hücre bulundu.')
                            seen.add(ref)
                            if cell.find(ns+'f') is not None: raise ValueError('Formülleri sabit değere dönüştürün.')
                    if len(set(row_numbers)) != len(row_numbers): raise ValueError('Yinelenmiş fiziksel satır bulundu.')
    except (OSError, ValueError, BadZipFile, DefusedXmlException, ParseError) as exc:
        raise ImportErrorDetail('Excel kapsayıcısı okunamadı: '+str(exc)) from exc


def cell_value(cell, field):
    value = cell.value
    if cell.data_type == 'f': raise ImportErrorDetail('Formülleri sabit değere dönüştürün.')
    if isinstance(value, datetime):
        if not field.endswith('_date') or value.time() != time(0): raise ImportErrorDetail('Tarih alanlarında yalnız gün bilgisi kullanın.')
        value = value.date().isoformat()
    elif isinstance(value, date): value = value.isoformat()
    if isinstance(value, str):
        value = value.strip()
        choices = ANSWERS if field in ('budget_holder_confirmed', 'standard_regime', 'scope_matches') else ENUMS.get(field, {})
        value = {label: key for key, label in choices.items()}.get(value, value)
        if field in BOOL_FIELDS: value = {'Evet': True, 'Hayır': False, 'TRUE': True, 'FALSE': False}.get(value, value)
    return value


def parse_excel(raw):
    validate_container(raw)
    try: workbook = load_workbook(BytesIO(raw), data_only=False, keep_links=False)
    except (OSError, ValueError, KeyError, IndexError, TypeError, ParseError) as exc:
        raise ImportErrorDetail('Excel çalışma kitabı okunamadı.') from exc
    try:
        allowed = {'Baglam', 'Aciklama', *TABLES}
        if set(workbook.sheetnames)-allowed: raise ImportErrorDetail('Şablon dışı sayfalar var; hiçbir veri sessizce atlanmadı.')
        if 'Baglam' not in workbook or 'Butceler' not in workbook: raise ImportErrorDetail('Baglam ve Butceler sayfaları gerekli.')
        context = {}; reverse_context = {v:k for k,v in CONTEXT_LABELS.items()}
        for row in workbook['Baglam'].iter_rows(min_row=2):
            if not any(c.value is not None for c in row): continue
            if len(row) > 2 and any(c.value is not None for c in row[2:]): raise ImportErrorDetail('Baglam sayfası iki sütun içerir.')
            field = reverse_context.get(row[0].value, row[0].value)
            if field not in Context.model_fields or field in context: raise ImportErrorDetail('Bilinmeyen veya yinelenen kurum bağlamı alanı.')
            if len(row) > 1 and row[1].value is not None: context[field] = cell_value(row[1], field)
        data = {'format': 'procurement_annual_budget_v1', 'context': context, 'provider': 'template', 'scopes': []}
        by_id = {}; pending = []
        for sheet, (table, _) in TABLES.items():
            if sheet not in workbook: continue
            page = workbook[sheet]; names = fields(sheet); reverse = {LABELS.get(n,n):n for n in names}
            headers = [reverse.get(c.value, c.value) for c in page[1]]
            while headers and headers[-1] is None: headers.pop()
            if not headers or any(h not in names for h in headers) or len(set(headers)) != len(headers):
                raise ImportErrorDetail('Bilinmeyen veya yinelenen sütun.', [issue('Şablon sütunlarını kullanın.', sheet, 1)])
            for row in page.iter_rows(min_row=2):
                if not any(c.value is not None for c in row): continue
                if any(c.value is not None for c in row[len(headers):]): raise ImportErrorDetail('Başlıksız sütunda veri var.')
                value = {field: cell_value(cell, field) for field, cell in zip(headers, row) if cell.value is not None}
                if table == 'scopes':
                    if value.get('id') in by_id: raise ImportErrorDetail('Bütçe grubu kimliği yineleniyor.', [issue('Kimlik benzersiz olmalı.', sheet, row[0].row, 'id')])
                    value.update(appropriations=[], spending=[], opinions=[]); data['scopes'].append(value); by_id[value.get('id')] = value
                else: pending.append((table, value, sheet, row[0].row))
        for table, value, sheet, position in pending:
            budget_id = value.pop('budget_id', None)
            if budget_id not in by_id: raise ImportErrorDetail('Bağlı bütçe grubu yok.', [issue('Bütçe grubu kimliğini düzeltin.', sheet, position, 'budget_id')])
            by_id[budget_id][table].append(value)
        return data
    finally: workbook.close()


def preview(raw, filename):
    if not raw or len(raw) > MAX_FILE_BYTES: raise ImportErrorDetail('Dosya boş veya 1 MiB sınırını aşıyor.')
    if Path(filename or '').suffix.lower() == '.xlsx': data = parse_excel(raw)
    elif Path(filename or '').suffix.lower() == '.json':
        try:
            def nonfinite(_): raise ValueError('NaN/Infinity')
            data = json.loads(raw, object_pairs_hook=unique_json, parse_constant=nonfinite)
        except (ValueError, UnicodeError) as exc: raise ImportErrorDetail('JSON okunamadı; yinelenen alan ve sonlu olmayan sayı kullanmayın.') from exc
    else: raise ImportErrorDetail('Yalnız Excel .xlsx veya JSON dosyası yükleyin.')
    if type(data) is dict and type(data.get('scopes')) is list:
        for i, scope in enumerate(data['scopes'], 1):
            if type(scope) is not dict: continue
            for table in ('spending', 'opinions'):
                for j, row in enumerate(scope.get(table, []) if type(scope.get(table, [])) is list else [], 1):
                    if type(row) is dict and 'status' not in row:
                        raise ImportErrorDetail('Kayıt durumunu açıkça bildirin; tahmin edilmez.', [issue('Durum gerekli.', table, j, f'scopes[{i}].status')])
    try: body = BudgetRequest.model_validate(data)
    except ValidationError as exc:
        errors = [issue(e['msg'].removeprefix('Value error, '), ' / '.join(str(v) for v in e['loc'][:-1]), None, str(e['loc'][-1]) if e['loc'] else None)
                  for e in exc.errors(include_input=False, include_context=False)[:40]]
        raise ImportErrorDetail('Dosyada düzeltilmesi gereken alanlar var.', errors) from exc
    body.provider = 'template'
    normalized = body.model_dump(mode='json', exclude_none=True)
    if len(json.dumps(normalized, ensure_ascii=False).encode()) > MAX_NORMALIZED_BYTES:
        raise ImportErrorDetail('Dönüştürülen kayıtlar 256 KiB sınırını aşıyor. Tam yıllık bütçe gruplarını ayrı dosyalara ayırın.')
    return {'input': normalized, 'input_sha256': digest(normalized), 'counts': {'budgets': len(body.scopes),
            **{table: sum(len(getattr(s, table)) for s in body.scopes) for table in ('appropriations', 'spending', 'opinions')}},
            'persisted': False, 'llm_called': False}


def template(filled=False):
    data = BudgetRequest.model_validate(example()).model_dump(mode='json', exclude_none=True)
    workbook = Workbook(); instructions = workbook.active; instructions.title = 'Aciklama'
    notes = [
        'Yıllık 21/f ve 22/d ödenek incelemesi · boş şablon' if not filled else 'SENTETİK ÖRNEK · gerçek kurum verisi değildir',
        'Mal, hizmet ve yapım gruplarını ayrı satırlarda; bağımsız bütçe sahiplerini ayrı kodlarla gösterin.',
        'Tutarlar TRY; harcamalar KDV hariç, ödenekler ilgili alım türünün onaylı yıllık toplamı olmalıdır. Esasları belgeleyin.',
        'Ödenek satırları değişiklik farkı değil, o tarihte geçerli TOPLAM tutardır. Aynı gün sırası doğrulanmazsa belirsizlik korunur.',
        'Yılbaşından denetim tarihine tüm bağlı birim kayıtlarını verin. Gerçek ERP gider anahtarlarını koruyun; formül kullanmayın.',
        'Kurul görüşünün kapsadığı yıllık toplam tavanı yalnız belgeden doğrulanıyorsa girin; boş veya bilinmeyen bilgi tamamlanmış sayılmaz.',
        'Bütçe satırında yes/no/unknown; tamlık ve sıra alanlarında TRUE/FALSE kullanın. Durumlar açık olmalıdır.',
        'Alım türü: goods/services/works. Yöntem: negotiated_21f/direct_22d/other/unknown. Amaç: ordinary/representation/unknown.',
        'Temsil gideri türü: accommodation (konaklama), travel (seyahat), subsistence (iaşe), other (diğer), unknown (bilinmiyor).',
        'Yalnız temsil/ağırlama kapsamındaki belgeli konaklama, seyahat ve iaşe gideri 22/d yıllık hesabından çıkarılır. Genel temsil etiketi yeterli değildir.',
        'Temsil istisnası dayanağına tür ve kapsamı destekleyen belge referansını yazın. Diğer temsil giderleri parasal hesaba dahildir; eksik tür/dayanakta çekimser kalınır. 21/f için bu istisna uygulanmaz.',
        'Harcama durumu: completed/pending/cancelled/reversal/unknown. Görüş durumu: granted/denied/pending/unknown.',
        'Bütçe türü: public_budget/separate_revolving_fund/other/unknown. Makam: public_procurement_board/other/unknown.',
        'Konum: metropolitan/other/unknown. KDV esası: excluding_vat/including_vat/unknown. Tarihler YYYY-MM-DD.',
        '1 MiB dosya / 256 KiB dönüştürülmüş inceleme sınırı. Tam yıllık grubu bölerek tamlık beyanı vermeyin.',
    ]
    for text in notes: instructions.append([text])
    instructions.column_dimensions['A'].width = 120
    context = workbook.create_sheet('Baglam'); context.append(['Alan', 'Değer'])
    defaults = {'audit_date': '', 'country': 'unknown', 'institution_type': 'unknown', 'procurement_scope': 'unknown',
                'budget_scope': 'unknown', 'scope_reference': '', 'data_origin': 'user_supplied'}
    for field,label in CONTEXT_LABELS.items(): context.append([label, data['context'].get(field, '') if filled else defaults[field]])
    for sheet, (table, _) in TABLES.items():
        page = workbook.create_sheet(sheet); names = fields(sheet); page.append([LABELS.get(n,n) for n in names])
        if filled:
            for scope in data['scopes']:
                rows = [scope] if table == 'scopes' else [{**r, 'budget_id': scope['id']} for r in scope[table]]
                for row in rows: page.append([row.get(name) for name in names])
        page.freeze_panes = 'A2'; page.auto_filter.ref = page.dimensions
    for page in workbook:
        for cell in page[1]: cell.fill = PatternFill('solid', fgColor='174E4A'); cell.font = Font(color='FFFFFF', bold=True)
        for row in page:
            for cell in row: cell.alignment = Alignment(vertical='top', wrap_text=True)
        if page.title != 'Aciklama':
            for column in range(1, page.max_column+1):
                from openpyxl.utils import get_column_letter
                page.column_dimensions[get_column_letter(column)].width = 27 if column > 1 else 32
        page.sheet_view.showGridLines = True
    output = BytesIO(); workbook.save(output); workbook.close()
    return output.getvalue()
