"""Pinned ADBench tasks first evaluated by this project in literature V1."""
from pathlib import Path
import hashlib

import numpy as np
import requests

from general_benchmark.core import partitions
from general_benchmark.source import COMMIT, digest

DATASETS = {
    'fault': ('12_fault.npz', 1941, 27, 673, 192040, 'ec27301f9a4cf7c5d8b22c360cf37ddb043b7fb062465723dfd8b34e2771e5dd'),
    'PageBlocks': ('27_PageBlocks.npz', 5393, 10, 510, 102998, '10a9b4d5bb5d3b9083caab4c4062f665610eada703c3d927bf7c34b1f2d0d223'),
    'Wilt': ('44_Wilt.npz', 4819, 5, 257, 134531, 'c70b72aa611ec87b20efb400943ef3ce4f8bf7aa58fcef825fbd28cc5cee3cc9'),
}
PAPER_URL = 'https://papers.neurips.cc/paper_files/paper/2022/file/cf93972b116ca5268827d575f2cc226b-Supplemental-Datasets_and_Benchmarks.pdf'
# Table D19, AUCPR, 100% labelled anomalies. Percent values converted to fractions.
PUBLISHED = {
    'fault': {'RF': .8269, 'LGB': .8341, 'XGB': .8164, 'CatB': .8370, 'SVM': .7486, 'best_16': .8370, 'best_name': 'CatB'},
    'PageBlocks': {'RF': .9301, 'LGB': .9285, 'XGB': .9175, 'CatB': .9354, 'SVM': .8480, 'best_16': .9354, 'best_name': 'CatB'},
    'Wilt': {'RF': .9059, 'LGB': .9183, 'XGB': .9086, 'CatB': .9339, 'SVM': .8815, 'best_16': .9453, 'best_name': 'FTTransformer'},
}


def obtain(root, name):
    filename, rows, columns, positives, size, checksum = DATASETS[name]
    path = Path(root) / 'data/general_adbench/raw' / filename
    if not path.exists():
        url = f'https://raw.githubusercontent.com/Minqi824/ADBench/{COMMIT}/adbench/datasets/Classical/{filename}'
        response = requests.get(url, timeout=60)
        response.raise_for_status()
        if len(response.content) != size or hashlib.sha256(response.content).hexdigest() != checksum:
            raise ValueError('Literature dataset download differs')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(response.content)
    if path.stat().st_size != size or digest(path) != checksum:
        raise ValueError('Preserve changed literature dataset')
    with np.load(path, allow_pickle=False) as data:
        x, y = np.asarray(data['X'], dtype=float), np.asarray(data['y'], dtype=int).ravel()
    if x.shape != (rows, columns) or len(y) != rows or set(np.unique(y)) != {0, 1} or int(y.sum()) != positives or not np.isfinite(x).all():
        raise ValueError('Literature source schema/count differs')
    return path, x, y


def split(x, y, seed, mode):
    result = partitions(x, y, seed, mode)
    _, groups = np.unique(x, axis=0, return_inverse=True)
    result['train_y'] = y[result['train_ids']]
    result['train_groups'] = groups[result['train_ids']]
    result['test_groups'] = groups[result['test_ids']]
    return result
