"""V3 search budget and roles, fixed before fitting or fresh generation."""
from payables_model_v2.core import PARAMETERS

VERSION = 'payables_model_v3'
SEEDS = [11, 22, 33]
PROFILES = ['base_catboost', 'base_hgb', 'rhythm_catboost', 'rhythm_hgb']
SOURCE_CAL = [2026103611, 2026103612, 2026103613]
SOURCE_TEST = [2026103731, 2026103732, 2026103733, 2026103734, 2026103735]
FIN_TEST = [2026103741, 2026103742, 2026103743, 2026103744, 2026103745]
KINDS = ['synb2b', 'finrca']


def cohorts(role):
    if role == 'calibration':
        return [('synb2b', s) for s in SOURCE_CAL]
    if role == 'test':
        return [('synb2b', s) for s in SOURCE_TEST] + [('finrca', s) for s in FIN_TEST]
    raise ValueError('Unknown V3 role')


def fits():
    for seed in SEEDS:
        for learner in ['catboost', 'hgb']:
            yield f'rhythm_{learner}_{seed}', learner, seed
