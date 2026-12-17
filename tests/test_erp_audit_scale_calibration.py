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
