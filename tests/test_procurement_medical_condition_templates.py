"""Trusted template extension remains deterministic and does not invent rows."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
import json

from openpyxl import load_workbook

from procurement_desktop import history
from procurement_legal.imports import HEADERS,preview
from research_tools.medical_condition_templates import FIELDS,extended


def test_template_migration_has_stable_bytes_and_preserves_original_record_columns():
    raw=history.verified_archive((history.CONDITION_INTAKE_LEGACY_ENGINE,history.V6_CORPUS))
    with ZipFile(BytesIO(raw)) as archive:
        original=archive.read('procurement_legal/templates/satin-alma-sentetik-ornek.xlsx')
    first=extended(original);assert first==extended(original)
    before=load_workbook(BytesIO(original));after=load_workbook(BytesIO(first))
    for row in range(1,before['Siparisler'].max_row+1):
        for column in range(1,10):assert before['Siparisler'].cell(row,column).value==after['Siparisler'].cell(row,column).value
    assert [after['Siparisler'].cell(1,i).value for i in range(10,18)]==[HEADERS[k] for k in FIELDS]
    assert preview(first,'new.xlsx')['counts']==preview(original,'old.xlsx')['counts']
    before.close();after.close()


def test_served_template_registry_matches_new_files_and_explicit_condition_headers():
    folder=Path('procurement_legal/templates');registry=json.loads((folder/'registry.json').read_text(encoding='utf8'))
    for entry in registry.values():
        raw=(folder/entry['file']).read_bytes();assert sha256(raw).hexdigest()==entry['sha256']
        workbook=load_workbook(BytesIO(raw));sheet=workbook['Siparisler']
        assert sheet.max_column==17
        assert all(HEADERS[k] in [c.value for c in sheet[1]] for k in FIELDS)
        assert all(c.value is None for row in sheet.iter_rows(min_row=2,min_col=10) for c in row)
        workbook.close()
