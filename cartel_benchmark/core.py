"""Protocol constants and immutable-artifact helpers for cartel_grouped_v1.

The JSON/hash helpers intentionally match ``finrca_benchmark.core`` so that both
benchmarks use the same refuse-to-overwrite convention.  The comparison itself
is independent.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from finrca_benchmark.core import read, sha, write_once

VERSION = 'cartel_grouped_v1'
SOURCE = 'https://zenodo.org/records/17595875'
DATA_REL = 'data/research_2026_10_19/cartels_labeled.parquet'
DATA_MANIFEST_REL = 'docs/research/2026-10-20/cartel_cache_manifest.json'
PUBLISHER_CODE_REL = 'data/research_2026_10_19/cartels_main_code.txt'
OUTPUT_REL = 'outputs/cartel_grouped_v1'
DOCS_REL = 'docs/benchmarks/cartel_grouped_v1'

# Publisher filter family (GTI_cartel_models_6.4.R, Section II).
LOSING_COUNTRIES = ('HU', 'SE', 'PT')
EXCLUDED_YEAR = 2022

# R Date offsets are not validated calendar dates.  They are excluded from both
# predictors and the prepared frame; tender_year is retained as an explicit,
# retrospective period descriptor.
DATE_COLUMNS = ('tender_publications_firstcallfortenderdate',
                'tender_publications_firstdcontractawarddate')
ID_COLUMNS = ('row_id', 'buyer_id', 'bidder_id', 'cartel_id')
FORBIDDEN_FEATURE_COLUMNS = frozenset(ID_COLUMNS + ('is_cartel',) + DATE_COLUMNS)

SPLIT_SEED = 2026102041
N_SPLITS = 5
TEST_FOLD = 0
CALIBRATION_FOLD = 1
TRAIN_FOLDS = (2, 3, 4)
PARTITIONS = ('test', 'calibration', 'train')
SEEDS = (11, 22, 33)
VARIANTS = ('base', 'context')
LEARNERS = ('catboost', 'hgb')
CANDIDATES = tuple(variant + '_' + learner for variant in VARIANTS for learner in LEARNERS)
PRIMARY_CANDIDATE = 'context_catboost'
PRIMARY_BASELINE = 'context_hgb'
ABLATION_CANDIDATE = 'base_catboost'

CATBOOST_PARAMETERS = {
    'iterations': 300,
    'depth': 6,
    'learning_rate': 0.05,
    'l2_leaf_reg': 3.0,
    'loss_function': 'Logloss',
    'task_type': 'CPU',
    'thread_count': 4,
    'verbose': False,
    'allow_writing_files': False,
}
HGB_PARAMETERS = {
    'max_iter': 150,
    'max_leaf_nodes': 31,
    'learning_rate': 0.1,
    'early_stopping': False,
}
THRESHOLD_PRECISION = 0.9

CODE = (
    'cartel_benchmark/__init__.py',
    'cartel_benchmark/core.py',
    'cartel_benchmark/data.py',
    'cartel_benchmark/splits.py',
    'cartel_benchmark/features.py',
    'cartel_benchmark/models.py',
    'cartel_benchmark/pipeline.py',
    'finrca_benchmark/core.py',
    'research_metrics.py',
)


def jsonable(value):
    """Convert numpy scalars/arrays to plain JSON values and map NaN to null."""
    if isinstance(value, dict):
        return {str(key): jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(item) for item in value]
    if isinstance(value, np.ndarray):
        return [jsonable(item) for item in value.tolist()]
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def write_json_once(path, value):
    write_once(path, jsonable(value))


def write_text_once(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError('Preserve frozen artifact: ' + str(path))
    path.write_text(text, encoding='utf8', newline='\n')


def checksums(base, names):
    base = Path(base).resolve()
    result = {}
    for name in names:
        path = (base / name).resolve()
        if not path.is_relative_to(base):
            raise ValueError('Artifact escapes its root: ' + name)
        result[name] = sha(path)
    return result


def verify_checksums(base, expected, label):
    base = Path(base).resolve()
    for name, checksum in expected.items():
        path = (base / name).resolve()
        if not path.is_relative_to(base) or not path.is_file():
            raise ValueError(f'{label} is missing or escapes its root: {name}')
        if sha(path) != checksum:
            raise ValueError(f'{label} differs: {name}')
