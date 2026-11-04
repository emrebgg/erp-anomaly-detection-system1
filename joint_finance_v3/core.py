"""Fixed research budget and fresh generator roles, registered before fitting."""
VERSION = 'joint_finance_v3'
TRAIN_SEEDS = [11, 22, 33]
VIEWS = ['base', 'pairs', 'history', 'full']
LEARNERS = ['catboost', 'hgb']
SOURCE_CAL = [2026102211, 2026102212]
FIN_CAL = [2026102221, 2026102222]
SOURCE_TEST = [2026102231, 2026102232, 2026102233]
FIN_TEST = [2026102241, 2026102242, 2026102243]
PARAMETERS = {
    'catboost': {'iterations': 300, 'depth': 6, 'learning_rate': .04,
                 'loss_function': 'Logloss', 'thread_count': 4,
                 'task_type': 'CPU', 'verbose': False, 'allow_writing_files': False},
    'hgb': {'max_iter': 150, 'max_leaf_nodes': 31, 'learning_rate': .08,
            'l2_regularization': 1., 'early_stopping': False},
}


def methods():
    return [(f'{view}_{learner}_{seed}', view, learner, seed)
            for view in VIEWS for learner in LEARNERS for seed in TRAIN_SEEDS]


def cohorts(role):
    if role not in {'calibration', 'test'}:
        raise ValueError('Unknown world role')
    return [('synb2b', seed) for seed in (SOURCE_CAL if role == 'calibration' else SOURCE_TEST)] + [
        ('finrca', seed) for seed in (FIN_CAL if role == 'calibration' else FIN_TEST)]
