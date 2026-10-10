"""Activate a ready ledger artifact using H1 validation alone."""
import hashlib
import json
from pathlib import Path

from ledger_benchmark.artifacts import ALLOWED


def release(root):
    candidates = []
    for folder in sorted(ALLOWED):
        output = root / 'outputs' / folder
        required = ['development.json', 'models.joblib', 'benchmark.json', 'operating_points.json']
        if not all((output / name).is_file() for name in required):
            continue
        plan = json.loads((output / 'development.json').read_text(encoding='utf-8'))
        if plan.get('test_labels_used_for_selection') is not False:
            raise ValueError(f'{folder}: missing H1-only selection declaration')
        validation = plan['validation_metrics'][plan['selected_model']]
        candidates.append((folder, plan, validation))
    if not candidates:
        raise ValueError('No completed H1-selected ledger artifact; run the training pipeline first')
    folder, plan, validation = max(candidates, key=lambda item: (
        item[2]['precision'] >= .9 and item[2]['recall'] >= .9,
        item[2]['f1'], item[2]['average_precision'], item[0]))
    output = root / 'outputs' / folder
    manifest = {
        'output_folder': folder, 'selected_model': plan['selected_model'],
        'selection_data': 'TRAIN2023/H1 validation only',
        'selection_rule': 'P/R both >=90%, then H1 F1, then H1 AP',
        'selected_using_test_results': False, 'validation': validation,
        'development_sha256': hashlib.sha256((output / 'development.json').read_bytes()).hexdigest(),
        'model_sha256': hashlib.sha256((output / 'models.joblib').read_bytes()).hexdigest(),
        'ready_candidates': {name: metrics for name, _, metrics in candidates},
    }
    for name in ['ledger_release_plan.json', 'ledger_release.json']:
        target = root / 'outputs' / name
        temporary = target.with_suffix('.partial')
        temporary.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
        temporary.replace(target)
    print(f'Active artifact: {folder} / {plan["selected_model"]}')
    return manifest


if __name__ == '__main__':
    release(Path(__file__).resolve().parent)
