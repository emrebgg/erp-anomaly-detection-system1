"""Isolated producer process: fresh calibration, then tests after final freeze."""
import argparse
import importlib.util
from datetime import datetime, timezone
from pathlib import Path
import sys
from uuid import uuid4

import pandas as pd

from finrca_benchmark.core import read, sha, write_once
from finrca_benchmark.source import pinned
from invoice_benchmark.features import RAW_FIELDS
from . import core


def generate(root, kind, seed, role):
    root = Path(root).resolve()
    out = root / 'outputs' / core.VERSION
    plan = read(out / 'plan.json')
    for name, checksum in plan['code_sha256'].items():
        if sha(root / name) != checksum:
            raise ValueError('Registered code differs: ' + name)
    if (kind, seed) not in core.cohorts(role):
        raise ValueError('Unregistered producer role or seed')
    if role == 'calibration':
        if (out / 'freeze.json').exists() or not (out / 'selection.json').exists():
            raise ValueError('Calibration only after development selection and before freeze')
        freeze_hash = None
    else:
        frozen = read(out / 'freeze.json')
        if frozen['plan_sha256'] != sha(out / 'plan.json'):
            raise ValueError('Unchanged frozen plan required before test generation')
        for name, checksum in frozen['artifacts'].items():
            if sha(root / name) != checksum:
                raise ValueError('Frozen model or threshold differs')
        freeze_hash = sha(out / 'freeze.json')
    final = out / 'worlds' / f'{kind}_{seed}'
    if final.exists():
        raise FileExistsError('Preserve existing world')
    folder = final.with_name(final.name + '.pending-' + uuid4().hex)
    folder.mkdir(parents=True, exist_ok=False)
    if kind == 'synb2b':
        generator = root / 'data/synb2b/raw/generate_synb2b_fraud.py'
        if sha(generator) != plan['synb2b_generator_sha256']:
            raise ValueError('Generator changed')
        spec = importlib.util.spec_from_file_location('scoped_syn_producer', generator)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        raw = module.generate(100000, .015, seed, 540, datetime(2024, 1, 1, tzinfo=timezone.utc))
        raw[['transaction_id', *RAW_FIELDS]].to_parquet(folder / 'operational.parquet', index=False)
        raw[['transaction_id', 'fraud_injected', 'fraud_topology']].rename(columns={
            'transaction_id': 'case_id', 'fraud_injected': 'y', 'fraud_topology': 'type'}).to_csv(folder / 'evaluation_labels.csv', index=False)
        quality = {'passed': len(raw) == 100000 and int(raw.fraud_injected.sum()) == 1500, 'records': len(raw)}
    else:
        origin, _ = pinned(root)
        if sha(origin / 'download_manifest_routing_v2.json') != plan['finrca_download_sha256']:
            raise ValueError('Publisher producer differs')
        sys.path.insert(0, str(origin))
        from src.config import load_config
        from src.pipeline import generate_benchmark
        from src.io import write_dataset
        artifacts, result = generate_benchmark(load_config(origin / 'config.yaml', seed=seed), write_output=False)
        if result['quality_gate_passed'] is not True:
            raise ValueError('Financial quality gate failed')
        write_dataset(folder / 'full', artifacts.dataset)
        write_once(folder / 'routes.json', [{'case_id': c['case_id'], 'primary_entity_type': c['primary_entity']['type'],
            'primary_entity_id': c['primary_entity']['id']} for c in artifacts.cases])
        pd.DataFrame([{'case_id': c['case_id'], 'y': int(c['failure_type'] != 'NO_FAILURE'), 'type': c['failure_type']}
                      for c in artifacts.cases]).to_csv(folder / 'evaluation_labels.csv', index=False)
        quality = {'passed': len(artifacts.cases) == 2250, 'records': len(artifacts.cases), 'dataset_hash': result['dataset_hash']}
    if quality['passed'] is not True:
        raise ValueError('Producer record budget or quality differs')
    write_once(folder / 'generation.json', {'kind': kind, 'seed': seed, 'role': role, 'quality': quality,
        'plan_sha256': sha(out / 'plan.json'), 'freeze_sha256': freeze_hash,
        'files_sha256': {p.relative_to(folder).as_posix(): sha(p) for p in folder.rglob('*') if p.is_file()}})
    folder.rename(final)
    print('Generated', role, kind, seed, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('kind', choices=['synb2b', 'finrca'])
    parser.add_argument('seed', type=int)
    parser.add_argument('role', choices=['calibration', 'test'])
    parser.add_argument('--root', default='.')
    args = parser.parse_args()
    generate(args.root, args.kind, args.seed, args.role)
