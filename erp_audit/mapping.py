"""Flat ERP exports (CSV, own column names, own date and decimal formats) to a validated ``erp_audit`` ledger.

The mapping is an explicit JSON spec the auditor writes and keeps with the result; nothing is guessed from column
names. Reading is strict: a row that does not map is an error that names table, row and field, never a skipped
row. Ambiguous formats (``01/02/2025``) need an explicit ``date_format``; ``decimal`` is ``dot`` or ``comma``.

    {"context": {"audit_date": "2025-12-31", "country": "TR"},
     "decimal": "comma", "date_format": "auto" | "%d.%m.%Y" | "%Y%m%d" | ...,
     "receipts_complete": false, "payments_complete": false,
     "orders": {"columns": {"id": "EBELN", "amount": "NETWR", ...},
                "defaults": {"method": "unknown"},
                "values": {"status": {"column": "LOEKZ", "map": {"L": "cancelled"}, "default": "active"}}}}

``columns`` maps ledger field -> source column; ``defaults`` are constants; ``values`` translate codes through
``map`` (a code missing from ``map`` is an error unless a ``default`` is given). The result still goes through
``service.parse_ledger``, so CSV, Excel and JSON intake share one validator.

    python -m erp_audit.mapping spec.json --orders orders.csv --invoices invoices.csv [--receipts r.csv] [--payments p.csv] --out ledger.json
"""
import argparse
import csv
from datetime import datetime
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
from typing import get_args

from pydantic import ValidationError

from procurement_legal.schemas import Invoice, Order, Payment, Receipt

MODELS = {'orders': Order, 'invoices': Invoice, 'receipts': Receipt, 'payments': Payment}
AUTO_DATES = ('%Y-%m-%d', '%d.%m.%Y', '%Y%m%d')
ZERO_DATES = {'00000000', '0000-00-00', '00.00.0000'}
TRUE, FALSE = {'1', 'true', 'x', 'e', 'evet'}, {'0', 'false', 'h', 'hayir', 'hayır'}


class MappingError(ValueError):
    pass


def _is_bool(field):
    return field.annotation is bool or bool in get_args(field.annotation)


def _check_spec(spec):
    if type(spec) is not dict or type(spec.get('context')) is not dict:
        raise MappingError('Eşleme tanımı bir nesne olmalı ve "context" (en az audit_date) içermeli.')
    if spec.get('decimal', 'dot') not in ('dot', 'comma'):
        raise MappingError('"decimal" dot veya comma olmalı.')
    for table, model in MODELS.items():
        part = spec.get(table)
        if part is None:
            continue
        fields = model.model_fields
        columns, defaults, values = part.get('columns', {}), part.get('defaults', {}), part.get('values', {})
        for name in {*columns, *defaults, *values} - set(fields):
            raise MappingError(f'{table}: "{name}" bir defter alanı değil.')
        for name, field in fields.items():
            if field.is_required() and name not in {*columns, *defaults, *values}:
                raise MappingError(f'{table}: zorunlu alan "{name}" için sütun, sabit veya değer eşlemesi yok.')


def _date(raw, fmt):
    if raw in ZERO_DATES:
        return None
    for f in AUTO_DATES if fmt == 'auto' else (fmt,):
        try:
            return datetime.strptime(raw[:10] if f == '%Y-%m-%d' else raw, f).date().isoformat()
        except ValueError:
            continue
    raise ValueError(f'"{raw}" tarih olarak okunamadı (biçim: {fmt}).')


def _amount(raw, decimal):
    text = raw.replace(' ', '').replace(' ', '')
    text = text.replace('.', '').replace(',', '.') if decimal == 'comma' else text.replace(',', '')
    try:
        value = Decimal(text)
    except InvalidOperation:
        raise ValueError(f'"{raw}" tutar olarak okunamadı.') from None
    if not value.is_finite() or value <= 0 or value != value.quantize(Decimal('0.01')):
        raise ValueError(f'"{raw}" sıfırdan büyük ve en çok iki ondalıklı olmalı.')
    return f'{value:.2f}'


def _field(table, name, field, raw, spec):
    if name == 'amount':
        return _amount(raw, spec.get('decimal', 'dot')) if raw else None
    if name == 'date' or name.endswith('_date'):
        return _date(raw, spec.get('date_format', 'auto')) if raw else None
    if name == 'currency':
        return raw.upper() or None
    if _is_bool(field):
        if raw.lower() in TRUE | FALSE:
            return raw.lower() in TRUE
        if raw == '':
            return None
        raise ValueError(f'"{raw}" mantıksal değer olarak okunamadı.')
    return raw or None


def _row(table, n, row, spec, part):
    model, out = MODELS[table], {}
    for name, field in model.model_fields.items():
        try:
            if name in part.get('values', {}):
                rule = part['values'][name]
                code = str(row[rule['column']]).strip()
                if code in rule.get('map', {}):
                    value = rule['map'][code]
                elif 'default' in rule:
                    value = rule['default']
                else:
                    raise ValueError(f'"{code}" kodu için eşleme yok.')
            elif name in part.get('columns', {}):
                value = _field(table, name, field, str(row[part['columns'][name]]).strip(), spec)
            elif name in part.get('defaults', {}):
                value = part['defaults'][name]
            else:
                continue
        except ValueError as exc:
            raise MappingError(f"{table} {n}. satır, '{name}': {exc}") from None
        if value is None and field.is_required():
            raise MappingError(f"{table} {n}. satır, '{name}': zorunlu değer boş.")
        if value is not None:
            out[name] = value
    try:
        return model.model_validate(out).model_dump(mode='json', exclude_none=True)
    except ValidationError as exc:
        err = exc.errors()[0]
        raise MappingError(f"{table} {n}. satır, '{'.'.join(map(str, err['loc']))}': {err['msg'][:160]}") from None


def build_ledger(tables, spec):
    """``tables``: table name -> list of dict rows (strings). Returns a ledger that ``parse_ledger`` accepts."""
    _check_spec(spec)
    ledger = {'context': spec['context'], 'receipts_complete': spec.get('receipts_complete', False),
              'payments_complete': spec.get('payments_complete', False)}
    for table in MODELS:
        part = spec.get(table)
        if part is None:
            ledger[table] = []
            continue
        rows = tables.get(table)
        if rows is None:
            raise MappingError(f'{table}: eşleme var ama veri verilmedi.')
        needed = {*part.get('columns', {}).values(), *(r['column'] for r in part.get('values', {}).values())}
        if rows and needed - set(rows[0]):
            raise MappingError(f'{table}: kaynakta sütun yok: ' + ', '.join(sorted(needed - set(rows[0])))[:200])
        ledger[table] = [_row(table, n, row, spec, part) for n, row in enumerate(rows, 1)]
    from . import service
    try:
        service.parse_ledger(json.dumps(ledger).encode())
    except service.LedgerError as exc:
        raise MappingError(str(exc)) from None
    return ledger


def read_csv(path):
    raw = Path(path).read_bytes()
    try:
        text = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        text = raw.decode('cp1254')  # Turkish Windows export
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=',;\t|')
    except csv.Error:
        dialect = csv.excel
    return [{k.strip(): (v or '') for k, v in row.items()} for row in csv.DictReader(text.splitlines(), dialect=dialect)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('spec')
    for table in MODELS:
        ap.add_argument('--' + table)
    ap.add_argument('--out', required=True)
    args = ap.parse_args(argv)
    spec = json.loads(Path(args.spec).read_text(encoding='utf-8'))
    tables = {t: read_csv(getattr(args, t)) for t in MODELS if getattr(args, t)}
    ledger = build_ledger(tables, spec)
    Path(args.out).write_text(json.dumps(ledger, ensure_ascii=False), encoding='utf-8')
    print({t: len(ledger[t]) for t in MODELS}, '->', args.out)


if __name__ == '__main__':
    main()
