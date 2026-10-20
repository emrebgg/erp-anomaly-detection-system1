"""One predeclared learner and operating point, learned only from source data."""
VERSION = 'portable_invoice_transfer_v1'
TRAIN_NETWORKS = [2026101611, 2026101612, 2026101613]
CALIBRATION_NETWORKS = [2026101614, 2026101615]
SOURCE_TEST_SEEDS = [2026102061, 2026102062, 2026102063]
TARGET_SEEDS = [2026102051, 2026102052, 2026102053]
PARAMETERS = {'iterations': 600, 'depth': 6, 'learning_rate': .04, 'random_seed': 42, 'thread_count': 4,
              'loss_function': 'Logloss', 'task_type': 'CPU', 'verbose': False, 'allow_writing_files': False}
CODE = [*['portable_invoices/' + f + '.py' for f in ['__init__', 'schema', 'features', 'adapters', 'core', 'pipeline', 'generate_world']],
        'invoice_benchmark/features.py', 'invoice_benchmark/metrics.py', 'invoice_benchmark/augmentation_metrics_v3.py',
        'finrca_benchmark/core.py', 'finrca_benchmark/source.py']
