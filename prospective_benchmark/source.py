"""Four sources selected for provenance and coverage before fitting or scoring."""
from pathlib import Path

import numpy as np
import requests

from general_benchmark.source import BASE, digest

DATASETS = {
    'Ionosphere': ('18_Ionosphere.npz', 351, 32, 126, 42913, 'bca46cb0cfd1bf9ddef6cde5ad2215d54fb0189508d0d4c4eb98e788cad69001'),
    'optdigits': ('26_optdigits.npz', 5216, 64, 150, 197633, '60de17a375a278ba220a7849727d998aa02b5e2f9fd17732a004bba28de4656e'),
    'pendigits': ('28_pendigits.npz', 6870, 16, 156, 653509, 'c4936b89dcdad59d303020e492f763a0f54170080d787c77497609acbb9c2d79'),
    'SpamBase': ('35_SpamBase.npz', 4207, 57, 1679, 152038, 'd0c46c7928e43f6496bcd06e09de0b70f6bc8143792dfa0a43f450263d254e9b'),
}


def obtain(root, name):
    filename, rows, columns, positives, size, checksum = DATASETS[name]
    path = Path(root) / 'data/general_adbench/raw' / filename
    if not path.exists():
        response = requests.get(BASE + filename, timeout=60)
        response.raise_for_status()
        import hashlib
        if len(response.content) != size or hashlib.sha256(response.content).hexdigest() != checksum:
            raise ValueError('Prospective download differs')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(response.content)
    if path.stat().st_size != size or digest(path) != checksum:
        raise ValueError('Prospective source differs')
    with np.load(path, allow_pickle=False) as data:
        x, y = np.asarray(data['X'], dtype=float), np.asarray(data['y'], dtype=int).ravel()
    if x.shape != (rows, columns) or len(y) != rows or int(y.sum()) != positives or set(np.unique(y)) != {0, 1} or not np.isfinite(x).all():
        raise ValueError('Prospective schema differs')
    return path, x, y
