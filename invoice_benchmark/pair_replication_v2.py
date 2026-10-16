"""Pinned publisher generator, executed only after model/threshold freeze."""
from datetime import datetime, timezone
import importlib.util
from pathlib import Path

import requests

from .pair_protocol_v2 import GENERATOR_BYTES, GENERATOR_PATH, GENERATOR_SHA256, REPLICA_ARGS, SEEDS
from .source import RAW_COLUMNS, TOPOLOGIES, digest


def obtain_generator(root):
    path = Path(root) / GENERATOR_PATH
    if not path.exists():
        response = requests.get('https://zenodo.org/api/records/21668281/files/generate_synb2b_fraud.py/content', timeout=60)
        response.raise_for_status()
        if len(response.content) != GENERATOR_BYTES:
            raise ValueError('Publisher generator size differs')
        import hashlib
        if hashlib.sha256(response.content).hexdigest() != GENERATOR_SHA256:
            raise ValueError('Publisher generator checksum differs')
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as handle:
            handle.write(response.content)
    if path.stat().st_size != GENERATOR_BYTES or digest(path) != GENERATOR_SHA256:
        raise ValueError('Publisher generator differs from pinned release')
    return path


def generate(root, seed):
    if seed not in SEEDS:
        raise ValueError('Replica seed not registered in the experiment contract')
    path = obtain_generator(root)
    spec = importlib.util.spec_from_file_location('pinned_synb2b_generator', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # reviewed module defines functions; main() is not invoked
    args = REPLICA_ARGS
    start = datetime.strptime(args['start'], '%Y-%m-%d').replace(tzinfo=timezone.utc)
    frame = module.generate(args['n'], args['fraud_rate'], seed, args['span_days'], start)
    if (list(frame.columns) != RAW_COLUMNS or len(frame) != args['n']
            or frame.transaction_id.duplicated().any() or frame.invoice_id.duplicated().any()
            or not frame.fraud_injected.isin([0, 1]).all()
            or frame.fraud_topology.value_counts().to_dict() != {name: 300 for name in TOPOLOGIES}):
        raise ValueError('Generated replica schema/population differs from registered contract')
    return frame
