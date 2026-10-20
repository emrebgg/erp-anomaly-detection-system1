"""Isolated benchmark producer. Never imported by an inference/API request."""
import argparse
import importlib.util
from pathlib import Path
import sys

import pandas as pd

from finrca_benchmark.core import read, write_once, sha
from finrca_benchmark.source import pinned
from . import core
from .adapters import synb2b


def generate(root, kind, seed):
    root = Path(root).resolve()
    out = root / 'outputs' / core.VERSION
    frozen = read(out / 'freeze.json')
    if sha(out / 'plan.json') != frozen['plan_sha256'] or sha(out / 'model.cbm') != frozen['model_sha256']:
        raise ValueError('Model must be locked before any fresh source generation')
    if seed not in (core.TARGET_SEEDS if kind == 'finrca' else core.SOURCE_TEST_SEEDS):
        raise ValueError('Unregistered generator seed')
    plan = read(out / 'plan.json')
    for name, checksum in plan['code_sha256'].items():
        if sha(root / name) != checksum:
            raise ValueError('Generation contract code differs: ' + name)
    folder = out / 'worlds' / f'{kind}_{seed}'
    folder.mkdir(parents=True, exist_ok=False)
    if kind == 'synb2b':
        source = root / 'data/synb2b/raw/generate_synb2b_fraud.py'
        if sha(source) != plan['synb2b_generator_sha256']:
            raise ValueError('Source generator differs')
        spec = importlib.util.spec_from_file_location('portable_source_generator', source)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        from datetime import datetime, timezone
        raw = module.generate(100000, .015, seed, 540, datetime(2024, 1, 1, tzinfo=timezone.utc))
        canonical = synb2b(raw)
        canonical.to_parquet(folder / 'events.parquet', index=False)
        targets = raw[['transaction_id', 'fraud_injected', 'fraud_topology']].rename(columns={'transaction_id': 'case_id', 'fraud_injected': 'y', 'fraud_topology': 'type'})
        targets.to_csv(folder / 'evaluation_labels.csv', index=False)
        routed = [{'case_id': r.record_id, 'primary_entity_type': 'invoice', 'primary_entity_id': r.record_id} for r in canonical.itertuples(index=False)]
        quality = {'passed': len(raw) == 100000 and int(raw.fraud_injected.sum()) == 1500, 'rows': len(raw)}
    else:
        source, manifest = pinned(root)
        if sha(source / 'download_manifest_routing_v2.json') != plan['finrca_download_sha256']:
            raise ValueError('Target generator source differs')
        sys.path.insert(0, str(source))
        from src.config import load_config
        from src.pipeline import generate_benchmark
        from src.io import write_dataset
        config = load_config(source / 'config.yaml', seed=seed)
        artifacts, generated = generate_benchmark(config, write_output=False)
        if generated['quality_gate_passed'] is not True:
            raise ValueError('Fresh FinRCA quality gate failed')
        write_dataset(folder / 'full', artifacts.dataset)
        routed = [{'case_id': c['case_id'], 'primary_entity_type': c['primary_entity']['type'],
                   'primary_entity_id': c['primary_entity']['id']} for c in artifacts.cases]
        pd.DataFrame([{'case_id': c['case_id'], 'y': int(c['failure_type'] != 'NO_FAILURE'), 'type': c['failure_type']}
                      for c in artifacts.cases]).to_csv(folder / 'evaluation_labels.csv', index=False)
        quality = {'passed': True, 'cases': len(routed), 'dataset_hash': generated['dataset_hash']}
    if not quality['passed']:
        raise ValueError('Fresh source validation failed')
    write_once(folder / 'routes.json', routed)
    write_once(folder / 'generation.json', {'kind': kind, 'seed': seed, 'quality': quality,
        'freeze_sha256': sha(out / 'freeze.json'), 'label_role': 'Producer-only output; detector must not read until all predictions locked.',
        'files_sha256': {p.relative_to(folder).as_posix(): sha(p) for p in folder.rglob('*') if p.is_file()}})
    print(kind, seed, quality, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('kind', choices=['synb2b', 'finrca'])
    parser.add_argument('seed', type=int)
    parser.add_argument('--root', default='.')
    args = parser.parse_args()
    generate(args.root, args.kind, args.seed)
