"""Publish immutable evaluation metadata and paired error changes, never raw data."""
from pathlib import Path
import argparse
import json
import subprocess

import numpy as np
import pandas as pd

from finrca_benchmark.core import read, sha, write_once
from . import core, pipeline


def publish(root):
    root = Path(root).resolve()
    out = root / 'outputs' / core.VERSION
    report = pipeline.verify(root)
    destination = root / 'docs' / 'benchmarks' / core.VERSION
    if (destination / 'publication.json').exists():
        raise FileExistsError('Preserve published V2 metadata')
    # Verify the ablation actually preserves all V1 features, not just source names.
    checked = []
    for path in sorted((out / 'development').glob('*.parquet')):
        parent = root / 'outputs' / 'joint_finance_v1' / 'development' / path.name
        original = pd.read_parquet(parent)
        enriched = pd.read_parquet(path)
        pd.testing.assert_frame_equal(original, enriched[original.columns])
        checked.append({'file': path.name, 'rows': len(original), 'unchanged_v1_features': len(original.columns)})
    changes = []
    for cohort in report['cohorts']:
        name = f"{cohort['kind']}_{cohort['seed']}"
        folder = out / 'worlds' / name
        predictions = read(folder / 'predictions.json')['rows']
        truth = pipeline.targets(folder, [r['case_id'] for r in predictions])
        old = np.asarray([r['predictions']['v1_joint_catboost']['alarm'] for r in predictions], bool)
        new = np.asarray([r['predictions'][core.CANDIDATE]['alarm'] for r in predictions], bool)
        y = truth.y.to_numpy(int) == 1
        changes.append({'cohort': name, 'cases': len(y),
            'new_tp': int((y & new & ~old).sum()), 'lost_tp': int((y & ~new & old).sum()),
            'new_fp': int((~y & new & ~old).sum()), 'removed_fp': int((~y & ~new & old).sum())})
    paired = {'version': core.VERSION, 'report_sha256': sha(out / 'report.json'), 'cohorts': changes,
        'same_v1_feature_values_checked': checked,
        'interpretation': 'Paired changes on identical fresh cases at each frozen global threshold. Descriptive, no independence/significance claim. No test tuning.'}
    write_once(out / 'paired_changes.json', paired)
    paths = [out / n for n in ['plan.json', 'freeze.json', 'prediction_lock.json', 'report.json', 'manifest.json', 'paired_changes.json']]
    paths += list((out / 'worlds').glob('*/generation.json')) + list((out / 'worlds').glob('*/access_audit.json'))
    paths += list((out / 'development').glob('*.audit.json'))
    for path in paths:
        target = destination / path.relative_to(out)
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            if target.read_bytes() != path.read_bytes():
                raise ValueError('Published metadata differs: ' + str(target))
        else:
            target.write_bytes(path.read_bytes())
    checkpoint = subprocess.check_output(['git', 'rev-parse', '2e5347c'], cwd=root, text=True).strip()
    write_once(destination / 'publication.json', {'version': core.VERSION, 'protocol_commit': checkpoint,
        'source_verified': True, 'all_v1_development_features_identical': True,
        'metadata_sha256': {p.relative_to(destination).as_posix(): sha(p) for p in sorted(destination.rglob('*.json'))},
        'preregistration_note': 'Local Git checkpoint before fit. Initial registration retained; only package __init__ newline bytes corrected before fitting. Not independent external preregistration.',
        'source': 'https://github.com/PratikGhawate/FinRCA-AI-Bench/tree/76c93ec32536e29826e2ab9e68b58e0351410bc7',
        'scope': report['scope'], 'raw_data_redistributed': False, 'weights_redistributed': False,
        'promoted': False, 'candidate_gate': report['success'], 'hgb_target': report['comparison_target_met']})
    print(json.dumps({'published': str(destination), 'paired_changes': changes, 'unchanged_development_matrices': len(checked)}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', default='.')
    publish(parser.parse_args().root)
