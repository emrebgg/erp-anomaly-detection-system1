"""Add explicit method choices to sealed 1.14.0 workbooks without changing rows."""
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
from procurement_legal.imports import ENUM_LABELS, HEADERS

ROOT = Path(__file__).resolve().parents[1]


def extended(raw):
    book = load_workbook(BytesIO(raw))
    sheet = book['Siparisler']
    headers = [c.value for c in sheet[1]]
    index = headers.index(HEADERS['method']) + 1
    header = sheet.cell(1, index)
    options = '"' + ','.join(ENUM_LABELS['method'].values()) + '"'
    if len(options) > 255:
        raise ValueError('committee_method_list_too_long')
    # The original has no method validation. Refuse an unexpected overlapping rule.
    if any(f'{header.column_letter}2' in v for v in sheet.data_validations.dataValidation):
        raise ValueError('committee_method_validation_already_present')
    validation = DataValidation(type='list', formula1=options, allow_blank=True)
    validation.showErrorMessage = True
    validation.errorStyle = 'stop'
    validation.error = 'Dosyadaki yöntemi listeden seçin; bilinmiyorsa boş bırakın.'
    sheet.add_data_validation(validation)
    validation.add(f'{header.column_letter}2:{header.column_letter}201')
    header.comment = Comment('Yöntemi asıl dosyadan bildirin. Seçim usulün hukuki uygunluğunu doğrulamaz. '
        'Diğer/bilinmeyen yöntem tahmin edilmez. Pazarlık seçimi tek başına 21/f anlamına gelmez.', 'Satın alma incelemesi')
    stream = BytesIO()
    book.save(stream)
    book.close()
    result = BytesIO()
    with ZipFile(BytesIO(stream.getvalue())) as original, ZipFile(result, 'w', ZIP_DEFLATED, compresslevel=6) as out:
        for name in original.namelist():
            data = original.read(name)
            if name == 'docProps/core.xml':
                node = ET.fromstring(data)
                for key in ('created', 'modified'):
                    node.find('{http://purl.org/dc/terms/}' + key).text = '2026-11-06T00:00:00Z'
                data = ET.tostring(node, encoding='utf8', xml_declaration=True)
            info = ZipInfo(name, (2026, 11, 6, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            # The sealed templates were written on Windows; pin the host field so
            # Linux/macOS rebuilds stay byte-identical.
            info.create_system = 0
            out.writestr(info, data)
    return result.getvalue()


def apply():
    raw = history.verified_archive((history.COMMITTEE_V1_LEGACY_ENGINE, history.V7_CORPUS))
    folder = ROOT / 'procurement_legal/templates'
    registry = {}
    with ZipFile(BytesIO(raw)) as archive:
        for kind, entry in json.loads(archive.read('procurement_legal/templates/registry.json')).items():
            name = entry['file']
            original = archive.read('procurement_legal/templates/' + name)
            if sha256(original).hexdigest() != entry['sha256']:
                raise ValueError('committee_method_original_changed')
            updated = extended(original)
            target = folder / name
            if target.read_bytes() not in (original, updated):
                raise ValueError('committee_method_changed_outside_migration')
            target.write_bytes(updated)
            registry[kind] = {'file': name, 'sha256': sha256(updated).hexdigest(), 'bytes': len(updated)}
    (folder / 'registry.json').write_bytes((json.dumps(registry, ensure_ascii=False, indent=2) + '\n').encode())
    return registry


if __name__ == '__main__':
    print(json.dumps(apply()))
