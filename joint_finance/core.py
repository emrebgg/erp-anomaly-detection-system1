"""Prospective protocol: two development sources, one classifier per method."""
VERSION = 'joint_finance_v1'
SOURCE_TRAIN = [2026101611, 2026101612, 2026101613]
SOURCE_CAL = [2026101614, 2026101615]
FIN_TRAIN = [2026102051, 2026102052, 2026102053]
FIN_CAL = [2026102071, 2026102072]
SOURCE_TEST = [2026102091, 2026102092, 2026102093]
FIN_TEST = [2026102081, 2026102082, 2026102083]
METHODS = ['joint_catboost', 'joint_hgb']
CANDIDATE = 'joint_catboost'
PARAMETERS = {
    'joint_catboost': {'iterations': 1000, 'depth': 6, 'learning_rate': .04, 'loss_function': 'Logloss',
                       'random_seed': 42, 'thread_count': 4, 'task_type': 'CPU', 'verbose': False,
                       'allow_writing_files': False},
    'joint_hgb': {'max_iter': 300, 'max_leaf_nodes': 31, 'learning_rate': .08,
                  'l2_regularization': 1., 'early_stopping': False, 'random_state': 42},
}
SUPPORTED = {'invoice', 'payment', 'bank_transaction', 'gl_journal'}
EXCLUDED = {'fx_event_count', 'vendor_name_length', 'vendor_name_token_count'}
CODE = [*['joint_finance/' + f + '.py' for f in ['__init__', 'core', 'features', 'metrics', 'worlds', 'pipeline']],
        *['portable_invoices/' + f + '.py' for f in ['schema', 'adapters', 'features', 'core', 'pipeline']],
        'invoice_benchmark/features.py', 'invoice_benchmark/metrics.py',
        'invoice_benchmark/augmentation_metrics_v3.py',
        'finrca_benchmark/core.py', 'finrca_benchmark/source.py']
