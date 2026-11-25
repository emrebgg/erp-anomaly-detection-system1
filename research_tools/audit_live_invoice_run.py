"""Independently recount a real browser export and reproduce all model scores."""
import argparse
from hashlib import sha256
import gzip
import json
from pathlib import Path

import numpy as np
import pandas as pd

from invoice_benchmark.features import build_features
from invoice_benchmark.pair_features_v2 import build_pair_features
from procurement_desktop import live_invoice_model as engine
from procurement_desktop.live_invoices import Batch, demo


def audit(path):
    result = json.loads(path.read_text(encoding='utf-8'))
    records, rows = result['records'], result['rows']; summary = result['state']['summary']
    model, _ = engine.load(); _, blob = demo(); original = json.loads(gzip.decompress(blob))
    expected = [r.model_dump() for r in Batch.model_validate({'records': original['records']}).records]
    assert records == expected and len(records) == len(rows) == 100000
    canonical = json.dumps(records, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()
    assert sha256(canonical).hexdigest() == summary['input_sha256']
    assert summary['model_sha256'] == model['model_sha256'] and summary['original_model_sha256'] == model['original_model_sha256']
    assert summary['threshold'] == model['threshold']
    frame = pd.DataFrame(records)
    features = build_features(frame).join(build_pair_features(frame)[0])
    values = engine.scores(features); cut = model['threshold']
    diff = float(np.max(np.abs(values-np.array([r['score'] for r in rows]))))
    assert diff < 1e-12
    counts = dict.fromkeys(('tp', 'fp', 'fn', 'tn'), 0)
    for r, raw, value in zip(rows, records, values, strict=True):
        identity = raw['transaction_id']; target = original['labels'][identity]; predicted = bool(value >= cut)
        outcome = ('tp' if target else 'fp') if predicted else ('fn' if target else 'tn')
        assert r['id'] == identity and r['source_label'] == target and r['predicted'] == predicted and r['outcome'] == outcome
        counts[outcome] += 1
    assert counts == {k: summary['metrics'][k] for k in counts} == {'tp': 1400, 'fp': 151, 'fn': 100, 'tn': 98349}
    return {'passed': True, 'records': len(rows), 'all_input_rows_match_pinned_demo': True,
            'input_sha256_verified': True, 'model_hashes_verified': True, 'threshold_unchanged': True,
            'all_labels_compared_with_separate_source': True, 'max_recomputed_score_difference': diff,
            'confusion_counts': counts, 'source_export_sha256': sha256(path.read_bytes()).hexdigest(),
            'fit_or_threshold_tuning_performed': False}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('export', type=Path); parser.add_argument('--output', type=Path)
    args = parser.parse_args(); value = audit(args.export)
    if args.output: args.output.write_text(json.dumps(value, indent=2), encoding='utf-8')
    print(json.dumps(value))
