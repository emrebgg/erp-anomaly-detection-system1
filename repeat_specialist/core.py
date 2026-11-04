"""Budgets, comparisons and fresh data roles declared before training."""
from copy import deepcopy
from payables_model_v2.core import PARAMETERS as OLD_PARAMETERS

VERSION = 'repeat_specialist_v1'
SEEDS = [11,22,33]
CALIBRATION = [2026110211,2026110212,2026110213]
TEST = [2026110231,2026110232,2026110233,2026110234,2026110235]
WORLD_ROWS = 50000
FRAUD_RATE = .015
PRECISION = .90
MIN_TP = 10
PROFILES = ['binary_catboost','multiclass_catboost','binary_hgb','multiclass_hgb','reference_v1_hgb']
PARAMETERS = deepcopy(OLD_PARAMETERS)
PARAMETERS['catboost']['loss_function'] = 'Logloss'


def fits():
    for seed in SEEDS:
        for learner in ('catboost','hgb'): yield f'binary_{learner}_{seed}',learner,seed
