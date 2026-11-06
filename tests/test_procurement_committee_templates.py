from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

from openpyxl import load_workbook

from procurement_desktop import history
from procurement_legal.imports import HEADERS, preview
from research_tools.committee_templates import FIELDS, extended


def test_template_extension_is_repeatable_and_preserves_previous_records():
    with ZipFile(BytesIO(history.verified_archive((history.COMMITTEE_LEGACY_ENGINE, history.V6_CORPUS)))) as archive:
        raw = archive.read('procurement_legal/templates/satin-alma-sentetik-ornek.xlsx')
    result = extended(raw)
    assert result == extended(raw)
    before = load_workbook(BytesIO(raw));after = load_workbook(BytesIO(result))
    for name in before.sheetnames:
        if name == 'Kullanim':
            continue
        for row in before[name]:
            for cell in row:
                assert cell.value == after[name].cell(cell.row, cell.column).value
    assert [after['Kabuller'].cell(1, i).value for i in range(5, 18)] == [HEADERS[k] for k in FIELDS]
    assert all(c.value is None for row in after['Kabuller'].iter_rows(min_row=2, min_col=5) for c in row)
    assert preview(raw, 'old.xlsx')['counts'] == preview(result, 'new.xlsx')['counts']
    before.close();after.close()


def test_template_registry_matches_extended_files():
    folder = Path('procurement_legal/templates')
    for entry in json.loads((folder / 'registry.json').read_text('utf8')).values():
        raw = (folder / entry['file']).read_bytes()
        assert sha256(raw).hexdigest() == entry['sha256']
        book = load_workbook(BytesIO(raw))
        assert book['Kabuller'].max_column == 17
        assert book['Siparisler'].max_column == 17
        book.close()
