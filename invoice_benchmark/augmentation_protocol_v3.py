"""Predeclared, disjoint-network augmentation and fresh-seed evaluation contract."""
from .pair_protocol_v2 import CODE as PARENT_CODE, GENERATOR_PATH, GENERATOR_SHA256, REPLICA_ARGS

TRAIN_SEEDS = (2026101611, 2026101612, 2026101613)
CALIBRATION_SEEDS = (2026101614, 2026101615)
TEST_SEEDS = (2026101621, 2026101622, 2026101623, 2026101624, 2026101625)
ROLES = {'train': TRAIN_SEEDS, 'calibration': CALIBRATION_SEEDS, 'test': TEST_SEEDS}
CODE = [*PARENT_CODE, *[f'invoice_benchmark/{name}.py' for name in (
    'augmentation_protocol_v3', 'augmentation_models_v3', 'augmentation_metrics_v3',
    'augmentation_integrity_v3', 'augmentation_pipeline_v3')]]
FLAGS = {'classifier_fit_train_only': True, 'selection_calibration_only': True,
         'test_used_for_selection': False, 'strict_past_history': True,
         'test_networks_generated_after_freeze': True, 'same_generator_only': True}
POLICY = ('Thresholds maximize pooled calibration recall subject to precision >=.90 and >=10 TP in EACH '
          'calibration network; fallback pooled maxF1. Select by the per-network precision gate, pooled '
          'recall, F1 and AP; frozen V2 keeps its original threshold. No test selection/refit.')
ADOPTION = ('Selected non-baseline candidate must meet the per-network calibration precision gate; '
            'pooled calibration recall must exceed frozen V2. Pooled fresh-test P and R must both be >=.90 '
            'and recall exceed V2. This gate accepts/rejects the frozen candidate; it never selects a runner-up.')


def validate_roles():
    values = [set(items) for items in ROLES.values()]
    if any(values[i] & values[j] for i in range(3) for j in range(i)):
        raise ValueError('Network roles overlap')
    if set.union(*values) & {2026101601, 2026101602, 2026101603, 2026101604, 2026101605}:
        raise ValueError('Previously evaluated replica seed reused')


def require_seed(seed, role, frozen=None):
    validate_roles()
    if role not in ROLES or seed not in ROLES[role]:
        raise ValueError('Network seed/role not in the declared contract')
    if role == 'test' and (not frozen or frozen.get('sealed_before_test_generation') is not True):
        raise ValueError('Test generation requires the completed model/threshold freeze')
