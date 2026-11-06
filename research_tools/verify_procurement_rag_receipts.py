"""Offline verification of pinned development receipts; never calls a model."""
import argparse
from hashlib import sha256
import importlib
import importlib.util
import json
from pathlib import Path
import sys

from payables_system2.protocol import digest

POLICIES = {
    'first-pilot': 'c3e86ed38176b75005469021d2e8aa8d8ced51c4fa4cbc2ca9e31b9f671fd93b',
    'question-selection': '557a15b74ab102573ca89bcd2c573ba5ad586350feae90f2dd56b10bbb02baa0',
    'conditional': 'e55f5b8b7cfcc30552c2f6760d0e67e8bf64d095c07c2b634e0ddf9f09198ad6',
    'current-policy': '1e7ff1260f9fa86f418f73d88c4a019a2612c9cc831582d64212d5f815dd1774',
}


def load_policy(folder, expected):
    hashes = {name: sha256((folder/name).read_bytes()).hexdigest() for name in ('rationales.py', 'retrieval.py', '__init__.py')}
    if digest(hashes) != expected:
        raise ValueError('unrecognized_frozen_policy')
    # Only execute code whose complete policy file set matches a source pin.
    alias = '_pinned_rag_' + expected
    spec = importlib.util.spec_from_file_location(alias, folder/'__init__.py', submodule_search_locations=[str(folder)])
    module = importlib.util.module_from_spec(spec); sys.modules[alias] = module; spec.loader.exec_module(module)
    return importlib.import_module(alias+'.rationales')


def verify(folder):
    folder = Path(folder).resolve()
    manifest = json.loads((folder/'manifest.json').read_text(encoding='utf8'))['files']
    for name, checksum in manifest.items():
        path = (folder/name).resolve()
        if not path.is_relative_to(folder) or sha256(path.read_bytes()).hexdigest() != checksum:
            raise ValueError('evidence_file_changed')
    phases = []
    current = load_policy(folder/'current-policy', POLICIES['current-policy'])
    replays = []
    for name in ('first-pilot', 'question-selection', 'conditional'):
        root = folder/name
        module = load_policy(root/'policy', POLICIES[name])
        plan = json.loads((root/'plan.json').read_text(encoding='utf8'))
        if plan['policy_sha256'] != POLICIES[name] or plan['plan_sha256'] != digest({k: v for k, v in plan.items() if k != 'plan_sha256'}):
            raise ValueError('plan_changed')
        calls, statuses = 0, []
        receipts = sorted(root.glob('*-receipt.json'))
        if len(receipts) != len(plan['cases']):
            raise ValueError('missing_receipt')
        for path in receipts:
            record = json.loads(path.read_text(encoding='utf8')); result = record['response']
            module.validate_bundle(result['rag_rationales'], result)
            row = result['rag_rationales']['attempts'][0]
            calls += row['attempts']; statuses.append(row['status'])
            if name == 'conditional' and row['attempts']:
                if current.request_body(row['packet'], row['profile']) != row['request']:
                    raise ValueError('replay_request_changed')
                current.validate_prose(row['raw_reply'], row['packet'])
                replays.append(path.name)
        phases.append({'phase': name, 'receipts': len(receipts), 'recorded_calls': calls, 'statuses': statuses})
    browser = json.loads((folder/'final-browser-receipt.json').read_text(encoding='utf8'))
    for row in browser['attempts']:
        if browser['policy_sha256'] != POLICIES['current-policy'] or row['request'] != current.request_body(row['packet'], row['profile']):
            raise ValueError('browser_policy_changed')
        if row['reply_sha256'] != sha256(row['raw_reply'].encode()).hexdigest() or current.validate_prose(row['raw_reply'], row['packet']) != row['output']:
            raise ValueError('browser_reply_changed')
    return {'files_verified': len(manifest), 'phases': phases, 'existing_replies_replayed': len(replays),
            'new_model_calls': 0, 'final_browser_receipt_verified': True, 'legal_validation': False, 'semantic_validation': False}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('folder', type=Path)
    print(json.dumps(verify(parser.parse_args().folder), ensure_ascii=False))
