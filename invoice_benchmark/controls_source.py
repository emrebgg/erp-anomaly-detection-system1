"""Pinned synthetic invoice conformance corpus; source fields and gold kept separate."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import requests

from .source import digest

UPSTREAM_COMMIT = 'a26a9e8faf88d026ee601208cda48e9062a4de25'
SOURCE_PAGE = f'https://github.com/superintelligenceco/invoice-agent/tree/{UPSTREAM_COMMIT}'
ROOT_PATH = 'data/invoice_controls/raw'
FILESET_SHA256 = 'ebcfed6e8745b087b8ebe8d2301d2c01da1f652e9948fbccd17bb499c834c18f'
INVOICE_FIELDS = {'vendor', 'invoice_number', 'invoice_date', 'due_date', 'po_number', 'currency',
                  'line_items', 'subtotal', 'discount', 'tax', 'total'}
LINE_FIELDS = {'description', 'quantity', 'unit_price', 'amount', 'sku'}


def obtain(root):
    """Download only pinned data JSON files; never install upstream code."""
    base = Path(root) / ROOT_PATH
    if base.exists() and any(base.rglob('*.json')):
        source_paths(root)
        return base
    response = requests.get(f'https://api.github.com/repos/superintelligenceco/invoice-agent/git/trees/{UPSTREAM_COMMIT}',
                            params={'recursive': '1'}, timeout=60)
    response.raise_for_status()
    paths = [item['path'] for item in response.json()['tree'] if item.get('type') == 'blob'
             and (item['path'] in ('dataset/purchase_orders.json', 'dataset/receipts.json', 'dataset/manifest.json')
                  or (item['path'].startswith('dataset/ground_truth/') and item['path'].endswith('.json')))]
    if len(paths) != 53:
        raise ValueError('Pinned invoice-control file inventory differs')
    for relative in paths:
        if relative == 'dataset/purchase_orders.json' or relative == 'dataset/receipts.json':
            local = base / 'inputs' / Path(relative).name
        elif relative == 'dataset/manifest.json':
            local = base / 'labels/manifest.json'
        else:
            local = base / 'labels/ground_truth' / Path(relative).name
        if not local.resolve().is_relative_to(base.resolve()):
            raise ValueError('Invoice dataset path leaves source directory')
        data = requests.get(f'https://raw.githubusercontent.com/superintelligenceco/invoice-agent/{UPSTREAM_COMMIT}/{relative}', timeout=60)
        data.raise_for_status()
        if len(data.content) > 1_000_000:
            raise ValueError('Unexpected invoice JSON size')
        local.parent.mkdir(parents=True, exist_ok=True)
        with local.open('xb') as handle:
            handle.write(data.content)
    source_paths(root)
    return base


def source_paths(root):
    base = Path(root) / ROOT_PATH
    files = {p.relative_to(base).as_posix(): digest(p) for p in sorted(base.rglob('*.json'))}
    if (len(files) != 53 or hashlib.sha256(json.dumps(files, sort_keys=True, separators=(',', ':')).encode()).hexdigest() != FILESET_SHA256):
        raise ValueError('Invoice conformance source differs from pinned GitHub dataset; prepare the 53 data JSON files')
    return [(Path(ROOT_PATH) / relative).as_posix() for relative in files]


def load(root):
    source_paths(root)
    base = Path(root) / ROOT_PATH
    inputs, gold = [], []
    for path in sorted((base / 'labels/ground_truth').glob('*.json')):
        document = json.loads(path.read_text(encoding='utf8'))
        # Gold extraction is an explicitly declared oracle input. Manifest,
        # case descriptions, expected decisions and reasons never reach rules.
        invoice = document['invoice']
        if set(invoice) != INVOICE_FIELDS or any(set(line) - LINE_FIELDS for line in invoice['line_items']):
            raise ValueError('Invoice oracle schema differs')
        identity = path.stem
        inputs.append({'record_id': identity, 'invoice': invoice})
        expected = document['expected']
        gold.append({'record_id': identity, 'expected_decision': expected['decision'],
                     'expected_reason_codes': expected['reason_codes']})
    if len(inputs) != 50:
        raise ValueError('Expected 50 publisher conformance examples')
    purchase_orders = json.loads((base / 'inputs/purchase_orders.json').read_text(encoding='utf8'))
    receipts = json.loads((base / 'inputs/receipts.json').read_text(encoding='utf8'))
    return inputs, purchase_orders, receipts, gold
