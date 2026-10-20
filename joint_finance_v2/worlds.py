"""Isolated generation. Test worlds require BOTH learners and thresholds frozen."""
import argparse
import importlib.util
from pathlib import Path
import sys

import pandas as pd
from finrca_benchmark.core import read, sha, write_once
from finrca_benchmark.source import pinned
from portable_invoices.adapters import synb2b
from invoice_benchmark.features import RAW_FIELDS
from . import core


def generate(root, kind, seed, role):
    root = Path(root).resolve()
    out = root / 'outputs' / core.VERSION
    plan = read(out / 'plan.json')
    for name, checksum in plan['code_sha256'].items():
        if sha(root / name) != checksum:
            raise ValueError('Joint generator code differs: ' + name)
    allowed = core.FIN_CAL if role == 'calibration' and kind == 'finrca' else core.FIN_TEST if role == 'test' and kind == 'finrca' else core.SOURCE_TEST if role == 'test' and kind == 'synb2b' else []
    if seed not in allowed:
        raise ValueError('Unregistered joint generation role/seed')
    if role == 'calibration':
        if (out / 'freeze.json').exists():
            raise ValueError('No new calibration after model freeze')
        freeze_hash = None
    else:
        frozen = read(out / 'freeze.json')
        if frozen['plan_sha256'] != sha(out / 'plan.json'):
            raise ValueError('Test producer requires unchanged plan')
        for name, checksum in frozen['artifacts'].items():
            if sha(out / name) != checksum:
                raise ValueError('Model/threshold must be frozen before test generation')
        freeze_hash = sha(out / 'freeze.json')
    folder = out / 'worlds' / f'{kind}_{seed}'
    folder.mkdir(parents=True, exist_ok=False)
    if kind == 'synb2b':
        generator = root / 'data/synb2b/raw/generate_synb2b_fraud.py'
        if sha(generator) != plan['synb2b_generator_sha256']:
            raise ValueError('Source generator differs')
        spec = importlib.util.spec_from_file_location('joint_source_producer', generator)
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        from datetime import datetime, timezone
        raw = module.generate(100000, .015, seed, 540, datetime(2024, 1, 1, tzinfo=timezone.utc))
        raw[['transaction_id', *RAW_FIELDS]].to_parquet(folder / 'operational.parquet', index=False)
        events = synb2b(raw)
        events.to_parquet(folder / 'events.parquet', index=False)
        raw[['transaction_id', 'fraud_injected', 'fraud_topology']].rename(columns={'transaction_id': 'case_id', 'fraud_injected': 'y', 'fraud_topology': 'type'}).to_csv(folder / 'evaluation_labels.csv', index=False)
        routes = [{'case_id': r.record_id, 'primary_entity_type': 'invoice', 'primary_entity_id': r.record_id} for r in events.itertuples(index=False)]
        quality = {'passed': len(raw) == 100000 and int(raw.fraud_injected.sum()) == 1500, 'rows': len(raw)}
    else:
        source, _ = pinned(root)
        if sha(source / 'download_manifest_routing_v2.json') != plan['finrca_download_sha256']:
            raise ValueError('Target generator differs')
        sys.path.insert(0, str(source))
        from src.config import load_config
        from src.pipeline import generate_benchmark
        from src.io import write_dataset
        artifacts, result = generate_benchmark(load_config(source / 'config.yaml', seed=seed), write_output=False)
        if result['quality_gate_passed'] is not True:
            raise ValueError('Joint financial world failed quality gate')
        write_dataset(folder / 'full', artifacts.dataset)
        routes = [{'case_id': c['case_id'], 'primary_entity_type': c['primary_entity']['type'], 'primary_entity_id': c['primary_entity']['id']} for c in artifacts.cases]
        pd.DataFrame([{'case_id': c['case_id'], 'y': int(c['failure_type'] != 'NO_FAILURE'), 'type': c['failure_type']} for c in artifacts.cases]).to_csv(folder / 'evaluation_labels.csv', index=False)
        quality = {'passed': True, 'cases': len(routes), 'dataset_hash': result['dataset_hash']}
    if quality['passed'] is not True:
        raise ValueError('Joint generator quality gate failed')
    write_once(folder / 'routes.json', routes)
    write_once(folder / 'generation.json', {'role': role, 'kind': kind, 'seed': seed,
        'plan_sha256': sha(out / 'plan.json'), 'freeze_sha256': freeze_hash, 'quality': quality,
        'files_sha256': {p.relative_to(folder).as_posix(): sha(p) for p in folder.rglob('*') if p.is_file()}})
    print('Generated', role, kind, seed, quality, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('kind', choices=['synb2b', 'finrca']); parser.add_argument('seed', type=int)
    parser.add_argument('role', choices=['calibration', 'test']); parser.add_argument('--root', default='.')
    args = parser.parse_args(); generate(args.root, args.kind, args.seed, args.role)
