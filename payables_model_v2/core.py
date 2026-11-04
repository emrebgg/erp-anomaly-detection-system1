"""Fixed development search and untouched final seeds, before any V2 fit."""
VERSION = 'payables_model_v2'
SEEDS = [11, 22, 33]
KINDS = ['synb2b', 'finrca']
PROFILES = ['shared_catboost', 'specialist_catboost', 'specialist_balanced_catboost', 'specialist_hgb']
PARAMETERS = {
    'catboost': {'iterations': 600, 'depth': 6, 'learning_rate': .06, 'loss_function': 'MultiClass',
        'thread_count': 4, 'task_type': 'CPU', 'verbose': False, 'allow_writing_files': False},
    'hgb': {'max_iter': 200, 'max_leaf_nodes': 31, 'learning_rate': .08,
        'l2_regularization': 1., 'early_stopping': False},
}
SOURCE_CAL = [2026103311, 2026103312, 2026103313]
FIN_CAL = [2026103321, 2026103322, 2026103323]
SOURCE_TEST = [2026103431, 2026103432, 2026103433, 2026103434, 2026103435]
FIN_TEST = [2026103441, 2026103442, 2026103443, 2026103444, 2026103445]
CALIBRATION_PRECISION = .92


def cohorts(role):
    if role not in ['calibration', 'test']:
        raise ValueError('Unknown role')
    a, b = (SOURCE_CAL, FIN_CAL) if role == 'calibration' else (SOURCE_TEST, FIN_TEST)
    return [('synb2b', s) for s in a] + [('finrca', s) for s in b]


def fits():
    for seed in SEEDS:
        for profile in PROFILES:
            for domain in (['shared'] if profile == 'shared_catboost' else KINDS):
                yield f'{profile}_{seed}_{domain}', profile, seed, domain


def fit_name(profile, seed, kind):
    return f'{profile}_{seed}_' + ('shared' if profile == 'shared_catboost' else kind)
