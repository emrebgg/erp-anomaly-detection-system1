"""Fresh synthetic worlds with plan/freeze provenance; labels are separate."""
from pathlib import Path
import importlib.util
import sys
from uuid import uuid4
from datetime import datetime, timezone
import pandas as pd
from finrca_benchmark.core import read, sha, write_once
from finrca_benchmark.source import pinned
from invoice_benchmark.features import RAW_FIELDS
from .common import verify_plan, checked


def generate(root, folder, kind, seed, role):
    root, folder = Path(root).resolve(), Path(folder)
    plan = verify_plan(root, folder)
    if role not in {'calibration','test'} or seed not in plan[role + '_seeds']:
        raise ValueError('Unregistered world')
    freeze = folder / 'freeze.json'
    if role == 'test':
        lock = read(freeze)
        if lock['plan_sha256'] != sha(folder/'plan.json'):
            raise ValueError('Test requires frozen plan')
        checked(folder, lock['artifacts'])
    elif freeze.exists():
        raise ValueError('No new calibration after freeze')
    target = folder / 'worlds' / f'{kind}_{seed}'
    if (target/'generation.json').exists():
        record = read(target/'generation.json')
        if record['plan_sha256'] != sha(folder/'plan.json') or record['role'] != role:
            raise ValueError('Cached world protocol differs')
        if role == 'test' and record['freeze_sha256'] != sha(freeze):
            raise ValueError('Cached test freeze differs')
        checked(target, record['files_sha256'])
        return target
    final = target
    target = final.with_name(final.name+'.pending-'+uuid4().hex)
    target.mkdir(parents=True, exist_ok=False)
    if kind == 'synb2b':
        spec = importlib.util.spec_from_file_location('phase2_syn_generator', root/'data/synb2b/raw/generate_synb2b_fraud.py')
        producer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(producer)
        raw = producer.generate(plan['world_rows'], .015, seed, 540, datetime(2024,1,1,tzinfo=timezone.utc))
        raw[['transaction_id',*RAW_FIELDS]].to_parquet(target/'operational.parquet', index=False)
        raw[['transaction_id','fraud_injected','fraud_topology']].rename(columns={
            'transaction_id':'case_id','fraud_injected':'y','fraud_topology':'type'}).to_csv(target/'labels.csv',index=False)
    else:
        origin,_ = pinned(root)
        sys.path.insert(0,str(origin))
        try:
            from src.config import load_config
            from src.pipeline import generate_benchmark
            from src.io import write_dataset
            artifacts, result = generate_benchmark(load_config(origin/'config.yaml',seed=seed),write_output=False)
            if result['quality_gate_passed'] is not True:
                raise ValueError('Financial quality gate failed')
            write_dataset(target/'full',artifacts.dataset)
            routes = [{'case_id':c['case_id'],'primary_entity_type':c['primary_entity']['type'],
                       'primary_entity_id':c['primary_entity']['id']} for c in artifacts.cases]
            write_once(target/'routes.json',routes)
            pd.DataFrame([{'case_id':c['case_id'],'y':int(c['failure_type']!='NO_FAILURE'),
                           'type':c['failure_type']} for c in artifacts.cases]).to_csv(target/'labels.csv',index=False)
        finally:
            sys.path.pop(0)
    write_once(target/'generation.json',{'kind':kind,'seed':seed,'role':role,
        'plan_sha256':sha(folder/'plan.json'),'freeze_sha256':sha(freeze) if role=='test' else None,
        'files_sha256':{p.relative_to(target).as_posix():sha(p) for p in target.rglob('*') if p.is_file()}})
    target.rename(final)
    print('Generated',role,kind,seed,flush=True)
    return final
