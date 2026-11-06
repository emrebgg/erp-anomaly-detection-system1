"""Deterministic receipt-column extension of sealed 1.13.0 templates."""
from copy import copy
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from openpyxl import load_workbook
from openpyxl.comments import Comment
from openpyxl.worksheet.datavalidation import DataValidation

from procurement_desktop import history
from procurement_legal.imports import HEADERS, ENUM_LABELS
from procurement_legal.schemas import Receipt

FIELDS = [key for key in Receipt.model_fields if key.startswith('committee_')]
ROOT = Path(__file__).resolve().parents[1]


def extended(raw):
    book = load_workbook(BytesIO(raw)); sheet = book['Kabuller']; start = sheet.max_column
    if start != 4:
        raise ValueError('committee_template_original_shape')
    for index, name in enumerate(FIELDS, start + 1):
        header = sheet.cell(1, index, HEADERS[name]); header._style = copy(sheet.cell(1, start)._style)
        alignment = copy(header.alignment);alignment.wrap_text = True;header.alignment = alignment
        help = 'İsteğe bağlı kullanıcı beyanı; tek bir muayeneyi anlatır. Kişi adı ve hasta bilgisi girmeyin. Referansın yazılması belge içeriğini doğrulamaz.'
        if name == 'committee_recorded':
            help += ' Evet: komisyon kontrolünü etkinleştir. Hayır/boş: diğer komisyon alanlarını boş bırak.'
        elif name.endswith('_count'):
            help += ' Boş: bilinmiyor. 0: hiç yok beyanı. Tam sayı; yedek listesini aktif üye sayısına eklemeyin, yetkili yedeği katılımda aynı görev için bir kez sayın.'
        elif name.startswith('committee_notice'):
            help += ' İhale ilanı/yazılı duyuru dayanağı; yükleniciye muayene bildirimi değildir. 22.07.2005 öncesi duyurulan işin eski kuruluş sürümü burada değerlendirilmez.'
        elif name.startswith('committee_attendance'):
            help += ' Fiilen hazır bulunan yetkili üyelerin dayanağı. İmza ve kabul onayı tek başına katılım sayılmaz.'
        header.comment = Comment(help, 'Satın alma incelemesi')
        for row in range(2, sheet.max_row + 1):
            sheet.cell(row, index)._style = copy(sheet.cell(row, start)._style)
            if name.endswith('_date'):
                sheet.cell(row, index).number_format = 'yyyy-mm-dd'
        sheet.column_dimensions[header.column_letter].width = 33
        options = ['Evet', 'Hayır'] if name == 'committee_recorded' else list(ENUM_LABELS.get(name, {}).values())
        if options:
            validation = DataValidation(type='list', formula1='"' + ','.join(options) + '"', allow_blank=True)
            validation.showErrorMessage = True; validation.errorStyle = 'stop'
            validation.error = 'Listeden seçin veya bilinmiyorsa boş bırakın.'
            sheet.add_data_validation(validation); validation.add(f'{header.column_letter}2:{header.column_letter}201')
    sheet.row_dimensions[1].height = 48
    book['Kullanim']['C5'] = 'Kimlikleri metin olarak saklayın. Kabuller ek sütunları tek muayenenin komisyonunu bildirir. İmza, fiilî katılım yerine geçmez.'
    stream = BytesIO(); book.save(stream); book.close(); result = BytesIO()
    with ZipFile(BytesIO(stream.getvalue())) as original, ZipFile(result, 'w', ZIP_DEFLATED, compresslevel=6) as out:
        for name in original.namelist():
            data = original.read(name)
            if name == 'docProps/core.xml':
                node = ET.fromstring(data)
                for key in ('created', 'modified'):
                    node.find('{http://purl.org/dc/terms/}' + key).text = '2026-11-06T00:00:00Z'
                data = ET.tostring(node, encoding='utf8', xml_declaration=True)
            info = ZipInfo(name, (2026, 11, 6, 0, 0, 0));info.compress_type = ZIP_DEFLATED
            out.writestr(info, data)
    return result.getvalue()


def apply():
    raw = history.verified_archive((history.COMMITTEE_LEGACY_ENGINE, history.V6_CORPUS))
    folder = ROOT / 'procurement_legal/templates'; registry = {}
    with ZipFile(BytesIO(raw)) as archive:
        for kind, entry in json.loads(archive.read('procurement_legal/templates/registry.json')).items():
            name = entry['file']; original = archive.read('procurement_legal/templates/' + name)
            if sha256(original).hexdigest() != entry['sha256']:
                raise ValueError('committee_template_original_changed')
            updated = extended(original); target = folder / name
            if target.read_bytes() not in (original, updated):
                raise ValueError('committee_template_changed_outside_migration')
            target.write_bytes(updated)
            registry[kind] = {'file': name, 'sha256': sha256(updated).hexdigest(), 'bytes': len(updated)}
    (folder / 'registry.json').write_bytes((json.dumps(registry, ensure_ascii=False, indent=2) + '\n').encode())
    return registry


if __name__ == '__main__':
    print(json.dumps(apply()))
