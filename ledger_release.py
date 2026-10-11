"""Activate a ready ledger artifact using H1 validation alone."""
import argparse
import hashlib
import json
from pathlib import Path

from ledger_benchmark.artifacts import ALLOWED


def release(root, prefer=None):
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
    tie_break = None
    if prefer and prefer != folder:
        counts = lambda metrics: [metrics[key] for key in ('true_positive', 'false_positive', 'false_negative')]
        tied = [item for item in candidates if item[0] == prefer and counts(item[2]) == counts(validation)]
        if tied:
            # H1 cannot separate identical confusion counts; the stated preference is recorded, never silent.
            tie_break = {'rule_choice': folder, 'preferred': prefer,
                         'reason': 'identical H1 TP/FP/FN at the frozen thresholds; preference stated by the operator'}
            folder, plan, validation = tied[0]
        else:
            print(f'Preference {prefer} ignored: it is not tied with {folder} on H1')
    output = root / 'outputs' / folder
    manifest = {
        'output_folder': folder, 'selected_model': plan['selected_model'],
        'selection_data': 'TRAIN2023/H1 validation only',
        'selection_rule': 'P/R both >=90%, then H1 F1, then H1 AP',
        'selected_using_test_results': False, 'validation': validation,
        'development_sha256': hashlib.sha256((output / 'development.json').read_bytes()).hexdigest(),
        'model_sha256': hashlib.sha256((output / 'models.joblib').read_bytes()).hexdigest(),
        'policies_sha256': hashlib.sha256((output / 'operating_points.json').read_bytes()).hexdigest(),
        'ready_candidates': {name: metrics for name, _, metrics in candidates},
    }
    for key, filename in [('predictions_sha256', 'predictions.parquet'), ('benchmark_sha256', 'benchmark.json')]:
        if (output / filename).is_file():
            manifest[key] = hashlib.sha256((output / filename).read_bytes()).hexdigest()
    if tie_break:
        manifest['tie_break'] = tie_break
    for name in ['ledger_release_plan.json', 'ledger_release.json']:
        target = root / 'outputs' / name
        temporary = target.with_suffix('.partial')
        temporary.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
        temporary.replace(target)
    print(f'Active artifact: {folder} / {plan["selected_model"]}')
    return manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prefer', help='Artifact folder to activate only if it exactly ties the H1 rule choice on TP/FP/FN')
    release(Path(__file__).resolve().parent, parser.parse_args().prefer)
