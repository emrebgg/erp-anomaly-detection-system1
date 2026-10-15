"""Read the UCI publisher archive without executing or rewriting its workbook.

This deliberately narrow OOXML reader supports the eight columns in UCI 502.
The source has no anomaly/fraud targets or tax, payment or ledger-posting fields.
"""
from __future__ import annotations

import hashlib
import io
import json
import posixpath
from pathlib import Path
import urllib.request
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pandas as pd

SOURCE_URL = 'https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip'
SOURCE_PAGE = 'https://archive.ics.uci.edu/dataset/502/online+retail+ii'
SOURCE_SHA256 = '572e36277c2390fbfde10664750731e0a86f55e33470d91919085f0408e67bfb'
SOURCE_BYTES = 45_622_418
EXPECTED_ROWS = 1_067_371
NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
REL = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
ALIASES = {'Invoice': 'invoice_id', 'InvoiceNo': 'invoice_id',
           'StockCode': 'stock_code', 'Description': 'description',
           'Quantity': 'quantity', 'InvoiceDate': 'invoice_date',
           'Price': 'unit_price', 'UnitPrice': 'unit_price',
           'Customer ID': 'customer_id', 'CustomerID': 'customer_id', 'Country': 'country'}
BUSINESS_FIELDS = ['invoice_id', 'stock_code', 'description', 'quantity', 'invoice_date',
                   'unit_price', 'customer_id', 'country']


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def source_path(root: Path) -> Path:
    return root / 'data/sales_invoices/raw/online_retail_ii.zip'


def download(root: Path) -> Path:
    path = source_path(root)
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix('.partial')
        request = urllib.request.Request(SOURCE_URL, headers={'User-Agent': 'SalesInvoiceResearch/1.0'})
        with urllib.request.urlopen(request, timeout=120) as response, temporary.open('wb') as target:
            size = 0
            while chunk := response.read(1024 * 1024):
                size += len(chunk)
                if size > SOURCE_BYTES:
                    raise ValueError('Publisher download exceeds the pinned source size')
                target.write(chunk)
        if size != SOURCE_BYTES or sha256(temporary) != SOURCE_SHA256:
            raise ValueError('Publisher source SHA-256 or size differs from the pinned snapshot')
        temporary.replace(path)
    if path.stat().st_size != SOURCE_BYTES or sha256(path) != SOURCE_SHA256:
        raise ValueError('UCI source SHA-256 or size mismatch')
    return path


def _strings(book: ZipFile) -> list[str]:
    values: list[str] = []
    if 'xl/sharedStrings.xml' not in book.namelist():
        return values
    with book.open('xl/sharedStrings.xml') as stream:
        for _, item in ET.iterparse(stream, events=('end',)):
            if item.tag == NS + 'si':
                values.append(''.join(node.text or '' for node in item.iter(NS + 't')))
                item.clear()
    return values


def _cell(cell: ET.Element, strings: list[str]) -> str | float | None:
    value = cell.findtext(NS + 'v')
    kind = cell.get('t', '')
    if kind == 'inlineStr':
        return ''.join(node.text or '' for node in cell.iter(NS + 't'))
    if value is None:
        return None
    if kind == 's':
        return strings[int(value)]
    if kind in ('str', 'e'):
        return value
    return float(value)


def _identifier(value) -> str:
    if value is None or pd.isna(value):
        return ''
    if isinstance(value, (int, float)) and float(value).is_integer():
        return str(int(value))
    return str(value).strip()


def read_workbook(path: Path) -> tuple[pd.DataFrame, dict]:
    """Keep every publisher row, including legitimate repeated item rows."""
    with ZipFile(path) as archive:
        names = [entry for entry in archive.infolist() if entry.filename.endswith('.xlsx')]
        if len(names) != 1 or names[0].file_size > 100_000_000:
            raise ValueError('Expected one bounded UCI workbook')
        workbook_bytes = archive.read(names[0])
    sheets_meta = []
    tables = []
    with ZipFile(io.BytesIO(workbook_bytes)) as book:
        if sum(item.file_size for item in book.infolist()) > 2_000_000_000:
            raise ValueError('Unexpected workbook expansion')
        strings = _strings(book)
        relationships = {r.get('Id'): r.get('Target') for r in
                         ET.fromstring(book.read('xl/_rels/workbook.xml.rels'))}
        workbook = ET.fromstring(book.read('xl/workbook.xml'))
        for sheet_index, sheet in enumerate(workbook.find(NS + 'sheets')):
            target = relationships[sheet.get(REL + 'id')]
            member = target.lstrip('/') if target.startswith('/') else posixpath.normpath('xl/' + target)
            records, headers = [], None
            with book.open(member) as stream:
                for _, row in ET.iterparse(stream, events=('end',)):
                    if row.tag != NS + 'row':
                        continue
                    values = {''.join(c for c in cell.get('r', '') if c.isalpha()): _cell(cell, strings)
                              for cell in row.findall(NS + 'c')}
                    source_row = int(row.get('r'))
                    if source_row == 1:
                        headers = {column: ALIASES.get(str(value).strip()) for column, value in values.items()}
                        if set(headers.values()) != set(BUSINESS_FIELDS):
                            raise ValueError(f'Unexpected UCI sheet schema: {values}')
                    elif any(value is not None for value in values.values()):
                        if headers is None:
                            raise ValueError('Workbook header is missing')
                        record = {field: values.get(column) for column, field in headers.items()}
                        record.update(row_id=f'{sheet_index}:{source_row}',
                                      source_sheet=sheet.get('name'), source_row=source_row)
                        records.append(record)
                    row.clear()
            frame = pd.DataFrame.from_records(records)
            del records
            for name in ('invoice_id', 'stock_code', 'customer_id'):
                frame[name] = frame[name].map(_identifier)
            for name in ('description', 'country'):
                frame[name] = frame[name].fillna('').astype(str)
            for name in ('quantity', 'unit_price'):
                frame[name] = pd.to_numeric(frame[name], errors='raise').astype(float)
            # Excel stores fractions of days. Source timestamps have second precision.
            serial = pd.to_numeric(frame.invoice_date, errors='raise')
            frame['invoice_date'] = pd.Timestamp('1899-12-30') + pd.to_timedelta((serial * 86400).round(), unit='s')
            if frame[['invoice_id', 'stock_code']].eq('').any().any() or frame.invoice_date.isna().any():
                raise ValueError('Required source identities or dates are missing')
            if frame[['quantity', 'unit_price']].isna().any().any():
                raise ValueError('Source numeric values are missing')
            tables.append(frame)
            sheets_meta.append({'name': sheet.get('name'), 'rows': len(frame),
                                'start': frame.invoice_date.min().isoformat(),
                                'end': frame.invoice_date.max().isoformat()})
    result = pd.concat(tables, ignore_index=True)
    if len(result) != EXPECTED_ROWS:
        raise ValueError(f'Publisher row count mismatch: {len(result)} != {EXPECTED_ROWS}')
    return result, {'publisher_rows': len(result), 'sheets': sheets_meta,
                    'workbook_sha256': hashlib.sha256(workbook_bytes).hexdigest()}


def canonicalize(lines: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Collapse only identical *complete invoices* repeated across workbook sheets.

    No within-sheet row deduplication: a repeated SKU/price/quantity can be valid.
    Conflicting cross-sheet invoices are rejected rather than silently combined.
    """
    sheet_count = lines.groupby('invoice_id', sort=False).source_sheet.nunique()
    repeated = sheet_count[sheet_count > 1].index
    remove = []
    for invoice_id, group in lines[lines.invoice_id.isin(repeated)].groupby('invoice_id', sort=False):
        snapshots = list(group.groupby('source_sheet', sort=False))
        first = snapshots[0][1][BUSINESS_FIELDS].sort_values(BUSINESS_FIELDS).reset_index(drop=True)
        for _, other in snapshots[1:]:
            candidate = other[BUSINESS_FIELDS].sort_values(BUSINESS_FIELDS).reset_index(drop=True)
            if not first.equals(candidate):
                raise ValueError(f'Conflicting complete invoice across sheets: {invoice_id}')
            remove.extend(other.index.tolist())
    canonical = lines.drop(index=remove).reset_index(drop=True)
    if not canonical.row_id.is_unique:
        raise ValueError('Source row identity must be unique')
    return canonical, {'cross_sheet_identical_invoices_collapsed': len(repeated),
                       'cross_sheet_rows_removed': len(remove), 'canonical_rows': len(canonical),
                       'within_sheet_repeated_rows_preserved': True}


def load(root: Path) -> tuple[pd.DataFrame, dict]:
    path = download(root)
    cache = path.parent.parent / 'canonical.parquet'
    metadata = cache.with_suffix('.json')
    # Always derive from the hash-pinned workbook. A locally replaceable cache
    # and its locally replaceable checksum cannot authenticate that derivation.
    raw, details = read_workbook(path)
    canonical, dedup = canonicalize(raw)
    details.update(dedup, source_sha256=SOURCE_SHA256, source_bytes=SOURCE_BYTES,
                   source_url=SOURCE_URL, source_page=SOURCE_PAGE, license='CC BY 4.0',
                   attribution='Chen, D. (2012). Online Retail II. UCI. DOI: 10.24432/C5CG6D.')
    canonical.to_parquet(cache, index=False)
    details['parquet_sha256'] = sha256(cache)
    metadata.write_text(json.dumps(details, ensure_ascii=False, indent=2), encoding='utf-8')
    return canonical, details


if __name__ == '__main__':
    frame, source = load(Path(__file__).resolve().parents[1])
    print(json.dumps(source, ensure_ascii=False, indent=2))
    print({'invoices': frame.invoice_id.nunique(), 'rows': len(frame)})
