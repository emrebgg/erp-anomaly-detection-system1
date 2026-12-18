"""Design of the pre-registered threshold blind test (0.30 vs 0.72). Never generates the blind ledgers."""
from erp_audit import benchmark, benchmark_threshold as bt
from erp_audit.scale import FIRST_SEED

USED = (set(benchmark.TRAIN) | set(benchmark.TEST) | set(benchmark.DEV) | set(range(911, 959))
        | set(range(FIRST_SEED, FIRST_SEED + 26)))


def test_blind_set_is_unused_and_not_run():
    assert len(bt.FRESH) == 40 and not set(bt.FRESH) & USED
    assert not bt.OUT.exists()
    assert (benchmark.REPORT / 'threshold_blind_protocol.md').is_file()


def test_decision_rule_needs_strictly_more_fp_saved_than_tp_lost():
    current = {'tp': 190, 'fp': 8, 'fn': 10}
    assert bt.decide(current, {'tp': 189, 'fp': 6, 'fn': 11})['adopt_alternative'] is True     # 2 saved > 1 lost
    assert bt.decide(current, {'tp': 189, 'fp': 7, 'fn': 11})['adopt_alternative'] is False    # tie keeps 0.30
    assert bt.decide(current, current)['threshold_after_decision'] == bt.CURRENT
    low_recall = bt.decide({'tp': 180, 'fp': 30, 'fn': 20}, {'tp': 178, 'fp': 0, 'fn': 22})
    assert low_recall['adopt_alternative'] is False and low_recall['alternative_recall'] < bt.RECALL_FLOOR


def test_delta_f1_interval_is_paired_by_ledger():
    rows = [{'tp': 5, 'fp': 0, 'fn': 0}] * 10
    assert bt.delta_f1_ci(rows, rows, draws=50) == [0.0, 0.0]
    worse = [{'tp': 4, 'fp': 0, 'fn': 1}] * 10
    lo, hi = bt.delta_f1_ci(rows, worse, draws=50)
    assert lo <= hi < 0
