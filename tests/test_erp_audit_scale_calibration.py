"""Scale measurement and matcher calibration (training ledgers only)."""
import json

from erp_audit import calibration, scale, service
from erp_audit.detect import Matcher


def test_calibration_reproduces_frozen_threshold_from_training_only():
    report = calibration.analyse()
    assert report['test_seeds_used'] is False and report['train_seeds'] == list(range(101, 109))
    assert report['threshold']['argmax_f1']['threshold'] == Matcher().state['threshold'] == calibration.FROZEN_THRESHOLD
    lo, hi = report['threshold']['plateau']
    assert lo <= report['threshold']['frozen'] <= hi
    stored = json.loads(calibration.OUT.read_text(encoding='utf-8'))
    assert stored['threshold'] == report['threshold'] and stored['raw'] == report['raw']
    assert calibration.FIGURE.is_file()


def test_sixty_thousand_invoice_ledger_fits_the_upload_limits():
    ledger = scale.merged(60000)
    seeds = ledger.pop('seeds')
    assert seeds[0] == scale.FIRST_SEED > 916  # never a training, development or test seed
    assert len(ledger['invoices']) <= 60000
    assert all(len(ledger[t]) <= service.MAX_ROWS[t] for t in scale.TABLES)
    assert len(json.dumps(ledger).encode()) <= service.MAX_BYTES
    rows = json.loads(scale.OUT.read_text(encoding='utf-8'))['rows']
    assert all(r['within_upload_limits'] for r in rows)
    assert max(r['invoices'] for r in rows) == len(ledger['invoices'])


def test_threshold_stability_rules_and_stored_report():
    import numpy as np
    # Two toy ledgers: a positive pair scored 0.8, a negative pair 0.5, an exact-number positive.
    def block(seed, scores, labels, exact):
        matrix = np.zeros((len(scores), 2))
        matrix[:, 0] = exact
        return (seed, matrix, np.array(labels), int(sum(labels)))
    blocks = [block(1, [0.8, 0.5, 0.99], [1, 0, 1], [0, 0, 1]), block(2, [0.8, 0.5, 0.99], [1, 0, 1], [0, 0, 1])]
    per = [np.array([0.8, 0.5, 0.99]), np.array([0.8, 0.5, 0.99])]
    out = calibration.stability(blocks, per, draws=5)
    assert out['full_sample']['argmax_f1'] == 0.51 and out['full_sample']['precision_floor'] == 0.51
    assert out['pairs_between_030_and_072_per_ledger'] == [1, 1] and out['test_seeds_used'] is False
    stored = json.loads(calibration.STABILITY.read_text(encoding='utf-8'))
    assert stored['test_seeds_used'] is False and stored['train_seeds'] == list(range(101, 109))
    assert stored['full_sample'] == {'argmax_f1': 0.3, 'plateau_middle': 0.56, 'precision_floor': 0.72}
