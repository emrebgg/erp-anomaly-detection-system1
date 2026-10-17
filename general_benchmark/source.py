"""Small pinned subset of the official ADBench repository; never executes source code."""
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import requests

COMMIT = '3dac8221081e190f157d78e93bfa8867f90d0965'
BASE = f'https://raw.githubusercontent.com/Minqi824/ADBench/{COMMIT}/adbench/datasets/Classical/'
# name, rows, columns, positives, bytes, SHA-256 (audited before any scoring)
DATASETS = {
    'annthyroid': ('2_annthyroid.npz', 7200, 6, 534, 66547, 'e738f7c58a8740d2c4aac4c71ff49ce5e1d1aa16f44178135fc9c09df05fad1b'),
    'cardio': ('6_cardio.npz', 1831, 21, 176, 68471, 'bc5009bde6930b4d298b594f31b34485a9a17210cff0e8fb00a8c3068b885a2d'),
    'mammography': ('23_mammography.npz', 11183, 6, 260, 166764, 'a0308ac9712d78321073b1c2dc98dc37665c0f35c1cc33019416fe8f8d7de7ea'),
    'satimage-2': ('31_satimage-2.npz', 5803, 36, 71, 181405, '1b056e357f801b8b20c3f380a30224a3c4088d7ed764ec5a24828dc9b1918d6f'),
    'shuttle': ('32_shuttle.npz', 49097, 9, 3511, 332929, '26900b0f6be45d9ddb7a402c9b2f956ceda42d23a8ca4cf4406b8bc1352823d1'),
}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def obtain(root, name):
    filename, rows, columns, positives, size, checksum = DATASETS[name]
    path = Path(root) / 'data/general_adbench/raw' / filename
    if not path.exists():
        response = requests.get(BASE + filename, timeout=60)
        response.raise_for_status()
        if len(response.content) != size or hashlib.sha256(response.content).hexdigest() != checksum:
            raise ValueError('ADBench download integrity failed: ' + name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(response.content)
    if path.stat().st_size != size or digest(path) != checksum:
        raise ValueError('Preserve changed ADBench source: ' + name)
    with np.load(path, allow_pickle=False) as data:
        x, y = np.asarray(data['X'], dtype=np.float64), np.asarray(data['y'], dtype=np.int64).ravel()
    if x.shape != (rows, columns) or len(y) != rows or set(np.unique(y)) != {0, 1} or int(y.sum()) != positives:
        raise ValueError('Unexpected ADBench schema/counts: ' + name)
    if not np.isfinite(x).all():
        raise ValueError('Nonfinite ADBench inputs: ' + name)
    return path, x, y
