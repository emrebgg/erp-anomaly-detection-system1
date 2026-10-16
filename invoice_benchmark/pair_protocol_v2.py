"""Fixed experiment contract, written before training or replica generation."""
from .pipeline import CODE as BASE_CODE

SEEDS = (2026101601, 2026101602, 2026101603, 2026101604, 2026101605)
GENERATOR_PATH = 'data/synb2b/raw/generate_synb2b_fraud.py'
GENERATOR_SHA256 = 'f2dccd5b603062ef36955ee5459e8c0a40cb353b4652371e18d80d5653a94e1a'
GENERATOR_BYTES = 12445
REPLICA_ARGS = {'n': 100000, 'fraud_rate': .015, 'span_days': 540, 'start': '2024-01-01'}
CODE = [*BASE_CODE, *[f'invoice_benchmark/{name}.py' for name in (
    'pair_features_v2', 'pair_models_v2', 'pair_protocol_v2', 'pair_replication_v2',
    'pair_integrity_v2', 'pair_pipeline_v2')]]
