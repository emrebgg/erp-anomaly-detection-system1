"""Verify pinned bytes before importing the reviewed public feature extractor."""
import importlib
import sys
from pathlib import Path

from .core import COMMIT, SPLITS, read, sha

MODULE_FILES = ['src/__init__.py', 'src/schema.py', 'src/classical_ml/__init__.py',
                *['src/classical_ml/' + name + '.py' for name in ['data', 'features', 'normalization', 'registry', 'modeling']]]


def pinned(root):
    folder = Path(root) / 'data/finrca/raw' / COMMIT
    manifest = read(folder / 'download_manifest_routing_v2.json')
    if manifest['commit'] != COMMIT or manifest['repo'] != 'PratikGhawate/FinRCA-AI-Bench':
        raise ValueError('Different publisher source')
    for name, expected in manifest['files'].items():
        path = (folder / name).resolve()
        if not path.is_relative_to(folder.resolve()) or sha(path) != expected['sha256']:
            raise ValueError('Pinned publisher bytes differ: ' + name)
    return folder, manifest


def modules(folder):
    folder = Path(folder).resolve()
    for name in MODULE_FILES:
        # All executable imports are explicitly named and checksummed in the plan.
        if not (folder / name).is_file():
            raise ValueError('Missing reviewed module ' + name)
    existing = sys.modules.get('src')
    if existing and Path(existing.__file__).resolve() != folder / 'src/__init__.py':
        raise ValueError('Unrelated src package already loaded; run in a fresh process')
    sys.path.insert(0, str(folder))
    try:
        result = {name: importlib.import_module('src.classical_ml.' + name) for name in ['data', 'features', 'registry', 'modeling']}
        result['schema'] = importlib.import_module('src.schema')
    finally:
        sys.path.pop(0)
    for module in result.values():
        if not Path(module.__file__).resolve().is_relative_to(folder):
            raise ValueError('Unexpected publisher import location')
    return result


def audit_tables(snapshot, schema):
    result = {}
    for table, fields in schema.TABLE_SCHEMAS.items():
        rows = snapshot.tables[table]
        keys = schema.PRIMARY_KEYS[table]
        identities = [tuple(row[k] for k in keys) for row in rows]
        if any(not all(key) for key in identities) or len(identities) != len(set(identities)):
            raise ValueError('Invalid or duplicate operational primary key: ' + table)
        result[table] = {'rows': len(rows), 'columns': len(fields), 'duplicate_primary_keys': 0}
    return result


def routes(directory, loader):
    # Publisher questions contain answers. Only these three routing keys survive;
    # feature extraction sees no question, answer, difficulty or failure metadata.
    result = {split: loader(directory / split) for split in SPLITS}
    for split, rows in result.items():
        if any(set(row) != {'case_id', 'primary_entity_type', 'primary_entity_id'} for row in rows):
            raise ValueError('Unwhitelisted routing metadata: ' + split)
    ids = {s: {r['case_id'] for r in rows} for s, rows in result.items()}
    for i, left in enumerate(SPLITS):
        for right in SPLITS[:i]:
            if ids[left] & ids[right]:
                raise ValueError('Case overlap across publisher splits')
    return result


def primary_vendor(snapshot, row):
    kind, identity = row['primary_entity_type'].upper(), row['primary_entity_id']
    if kind == 'INVOICE':
        entity = snapshot.row('invoices', identity)
    elif kind == 'PAYMENT':
        entity = snapshot.row('payments', identity)
    elif kind == 'VENDOR':
        return identity
    else:
        return None
    return entity.get('vendor_id') if entity else None


def routing_audit(snapshot, routed):
    vendors = {s: {v for r in rows if (v := primary_vendor(snapshot, r))} for s, rows in routed.items()}
    # Bank and journal routes require additional linkage and are disclosed as unresolved.
    overlaps = {left + ':' + right: len(vendors[left] & vendors[right]) for i, left in enumerate(SPLITS) for right in SPLITS[:i]}
    reference = vendors['train'] | vendors['validation']
    purged = {s: [r['case_id'] for r in routed[s] if (v := primary_vendor(snapshot, r)) and v not in reference]
              for s in ['test', 'challenge_test']}
    return {'counts': {s: len(rows) for s, rows in routed.items()}, 'case_overlap': 0,
            'direct_invoice_payment_vendor_counts': {s: len(v) for s, v in vendors.items()},
            'direct_vendor_overlap': overlaps,
            'unresolved_vendor_routes': {s: sum(primary_vendor(snapshot, r) is None for r in rows) for s, rows in routed.items()},
            'direct_vendor_purged_case_ids': purged,
            'purged_scope': 'Secondary binary metrics only: known direct invoice/payment/vendor route vendor absent from train AND validation direct vendor sets. Unresolved bank/journal routes excluded. Not a full auxiliary graph separation.',
            'scope': 'Direct invoice/payment/vendor route audit only. Shared operational snapshot; bank/journal auxiliary linkage is not certified independent.'}
