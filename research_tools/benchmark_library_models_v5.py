"""Generate frozen V5 7-dataset development benchmark evidence (never alters live runs)."""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import threading
import time

from procurement_desktop.dataset_library import analysis, performance, registry

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'procurement_desktop/datasets/library/model-trial-v5.json'
DATASETS = (
    'synb2b',
    'sap_accounting',
    'sap_changes',
    'erpsim',
    'eu_cartels',
    'card_payments_real',
    'ieee_cis_real',
)


def build() -> dict:
    items = []
    for ds_id in DATASETS:
        t0 = time.monotonic()
        entry = registry.spec(ds_id)
        if entry is None:
            raise ValueError('Missing dataset spec: ' + ds_id)
        report = analysis.run(entry, lambda *a: None, threading.Event())
        model = report['model']
        baseline = (model.get('baseline') or {}).get('evaluation')
        if not baseline:
            raise ValueError('Missing baseline evaluation for: ' + ds_id)
        items.append({
            'dataset_id': ds_id,
            'source_name': entry['name'],
            'source_kind': entry['kind'],
            'input_sha256': entry['input_sha256'],
            'labels_sha256': entry['labels_sha256'],
            'selected_model': model['method'],
            'selected_candidate': model['selected_candidate'],
            'reference_training': model['reference_training'],
            'baseline': performance.rates(baseline),
            'evaluation': performance.rates(report['evaluation']),
            'elapsed_seconds': round(time.monotonic() - t0, 2),
        })
    return {
        'version': 'development_model_trial_v5',
        'independent_blind_test': False,
        'live_models_changed': False,
        'selection_uses_evaluation_labels': False,
        'legal_validation': False,
        'semantic_validation': False,
        'datasets': items,
    }


def main() -> None:
    payload = build()
    raw = (json.dumps(payload, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    OUT.write_bytes(raw)
    print('ARTIFACT_V5_SHA256=' + sha256(raw).hexdigest(), flush=True)


if __name__ == '__main__':
    main()
