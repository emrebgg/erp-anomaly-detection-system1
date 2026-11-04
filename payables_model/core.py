"""Fixed experiment scope, compute budget and unused producer seeds."""
VERSION = 'payables_model_v1'
CLASSES = ['normal', 'invoice_repeat', 'payment_validity', 'payment_balance', 'account_matching', 'outside']
TARGETS = CLASSES[1:5]
SEEDS = [11, 22, 33]
SOURCE_CAL = [2026102911, 2026102912]
FIN_CAL = [2026102921, 2026102922]
SOURCE_TEST = [2026102831, 2026102832]
FIN_TEST = [2026102841, 2026102842]
PROFILES = [('local_catboost', 'local', 'catboost'), ('context_catboost', 'full', 'catboost'), ('context_hgb', 'full', 'hgb')]
CANDIDATE = 'context_catboost'
PARAMETERS = {
    'catboost': {'iterations': 180, 'depth': 6, 'learning_rate': .06, 'loss_function': 'MultiClass',
                 'thread_count': 4, 'task_type': 'CPU', 'verbose': False, 'allow_writing_files': False},
    'hgb': {'max_iter': 90, 'max_leaf_nodes': 31, 'learning_rate': .08, 'l2_regularization': 1., 'early_stopping': False},
}


def cohorts(role):
    if role not in ('calibration', 'test'):
        raise ValueError('Unknown data role')
    return [('synb2b', s) for s in (SOURCE_CAL if role == 'calibration' else SOURCE_TEST)] + [
        ('finrca', s) for s in (FIN_CAL if role == 'calibration' else FIN_TEST)]


def fits():
    return [(f'{name}_{seed}', view, learner, seed) for name, view, learner in PROFILES for seed in SEEDS]
