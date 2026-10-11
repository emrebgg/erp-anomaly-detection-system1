"""Fixed-model profile-shift stresses on a same-generator synthetic replica.

These interventions are robustness probes, not evidence of company transfer or
independent real-world fraud performance.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from .advanced import _availability, _targets, score_batch
from .core import _key, _metrics
from .replication import FORBIDDEN, validate_namespace, validate_policies


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rename_profile_ids(features: pd.DataFrame, namespace: str) -> pd.DataFrame:
    """Bijectively rename account/user IDs while preserving missing values."""
    if not namespace or any(c in namespace for c in '\\/:'):
        raise ValueError('namespace must be a simple non-empty token')
    result = features.copy()
    for column in ('gl_account', 'user'):
        if column not in result:
            raise ValueError(f'Missing profile identity field: {column}')
        raw = result[column].astype('string')
        present = raw.notna() & raw.str.strip().ne('')
        result[column] = raw
        result.loc[present, column] = namespace + ':' + column + ':' + raw.loc[present]
    return result


def shift_working_time(features: pd.DataFrame, hours: int = 8) -> pd.DataFrame:
    """Shift entered time only; resulting labels are intentionally not evaluated."""
    if 'entered_date' not in features:
        raise ValueError('Missing entered_date')
    result = features.copy()
    result['entered_date'] = pd.to_datetime(result['entered_date'], errors='raise') + pd.Timedelta(hours=hours)
    return result


def _threshold_metrics(scores: pd.DataFrame, labels: pd.DataFrame, modes: dict) -> dict:
    y, markings = _targets(labels, scores.set_index('entry_id').index)
    by_id = scores.set_index('entry_id')
    result = {}
    for name, policy in modes.items():
        threshold = float(policy['threshold'])
        result[name] = _metrics(y, by_id.score.to_numpy(), threshold)
    return result


def evaluate_profile_stress(root: Path, artifact: str, replica_dir: Path, tag: str) -> dict:
    """Score a frozen model under ID and timestamp interventions.

    The identity-renaming scenario preserves label semantics. The work-time
    shift is a covariate/label-semantic stress and therefore reports score and
    flag changes only, without reopening the label sidecar.
    """
    output = root / 'outputs' / artifact
    data = replica_dir
    manifest_path = data / 'replica_manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    feature_path = root / manifest['outputs']['features']['path']
    label_path = root / manifest['outputs']['labels']['path']
    for kind, path in (('features', feature_path), ('labels', label_path)):
        if _sha256(path) != manifest['outputs'][kind]['sha256']:
            raise ValueError(f'Replica {kind} differ from the frozen manifest')
    bundle_path = output / 'models.joblib'
    bundle = joblib.load(bundle_path)
    policies = json.loads((output / 'operating_points.json').read_text(encoding='utf-8'))
    validate_policies(bundle, policies)
    feature_digest, model_digest = _sha256(feature_path), _sha256(bundle_path)
    protocol = {
        'purpose': 'Fixed-model robustness intervention; not independent company-transfer evidence',
        'seed': manifest['seed'],
        'generator_manifest_sha256': _sha256(manifest_path),
        'features_sha256': feature_digest,
        'model_bundle_sha256': model_digest,
        'operating_points_sha256': _sha256(output / 'operating_points.json'),
        'selection_using_stress_outcomes': False,
        'scenarios': {
            'renamed_roster': 'bijective renaming of every nonempty account and user ID; labels remain semantically invariant',
            'shifted_work_time': 'same renamed profile plus entered_date shifted +8h; score/flag deltas only because inherited labels no longer certify changed time semantics',
        },
        'scope': 'same synthetic generator and company data distribution; synthetic covariate interventions only',
    }
    result_dir = output / 'profile_stress'
    result_dir.mkdir(parents=True, exist_ok=True)
    protocol_path = result_dir / f'{tag}_protocol.json'
    frozen_path = result_dir / f'{tag}_protocol_frozen.json'
    if frozen_path.exists():
        if json.loads(frozen_path.read_text(encoding='utf-8')) != protocol:
            raise ValueError('Stress protocol or inputs changed after its freeze')
    else:
        protocol_path.write_text(json.dumps(protocol, ensure_ascii=False, indent=2), encoding='utf-8')
        protocol_path.replace(frozen_path)

    features = pd.read_csv(feature_path, sep=';', dtype={'posting_id': str, 'ref_id': str})
    if FORBIDDEN & set(features):
        raise ValueError('Outcome columns are present in profile stress input')
    validate_namespace(features, manifest['seed'])
    renamed = rename_profile_ids(features, f'profile{tag}')
    reference = bundle['train_reference']
    norm_shift = {}
    for column, counts in (('gl_account', reference.account_counts), ('user', reference.user_counts)):
        original_unknown = features[column].map(_key).map(counts).fillna(0).eq(0)
        renamed_unknown = renamed[column].map(_key).map(counts).fillna(0).eq(0)
        norm_shift[column] = {
            'original_unseen_line_share': float(original_unknown.mean()),
            'renamed_unseen_line_share': float(renamed_unknown.mean()),
            'original_distinct_ids': int(features[column].map(_key).nunique()),
            'renamed_distinct_ids': int(renamed[column].map(_key).nunique()),
        }
    cutoff = _availability(renamed).max()
    print(f'Scoring label-free renamed profile at {cutoff}', flush=True)
    scores = score_batch(renamed, bundle, as_of=cutoff)
    renamed_score_path = result_dir / f'{tag}_renamed_scores.parquet'
    scores[['entry_id', 'score', 'flag']].to_parquet(renamed_score_path, index=False)

    shifted = shift_working_time(renamed, hours=8)
    shifted_cutoff = _availability(shifted).max()
    print(f'Scoring label-free shifted-work-time stress at {shifted_cutoff}', flush=True)
    shifted_scores = score_batch(shifted, bundle, as_of=shifted_cutoff)
    shifted_path = result_dir / f'{tag}_shifted_time_scores.parquet'
    shifted_scores[['entry_id', 'score', 'flag']].to_parquet(shifted_path, index=False)

    # Open outcomes only after both transformed predictions are durable.
    labels = pd.read_csv(label_path, sep=';', dtype={'posting_id': str})
    if not renamed.posting_id.equals(labels.posting_id):
        raise ValueError('Replica feature/outcome rows are not aligned')
    modes = policies['modes']
    renamed_metrics = _threshold_metrics(scores, labels, modes)
    base_path = output / f'replication_{manifest["seed"]}_scores.parquet'
    base_metrics = None
    if base_path.is_file():
        base = pd.read_parquet(base_path)
        baseline = pd.DataFrame({'entry_id': base.entry_id, 'score': base.score})
        base_metrics = _threshold_metrics(baseline, labels, modes)
    original_by_id = scores.set_index('entry_id').sort_index()
    shifted_by_id = shifted_scores.set_index('entry_id').sort_index()
    if not original_by_id.index.equals(shifted_by_id.index):
        raise ValueError('Profile stress score rows do not align by entry_id')
    label_free_delta = {
        'rows': len(scores),
        'score_mean': float(scores.score.mean()),
        'score_mean_after_shift': float(shifted_scores.score.mean()),
        'score_mean_delta': float(shifted_scores.score.mean() - scores.score.mean()),
        'flag_count': int(scores.flag.sum()),
        'flag_count_after_shift': int(shifted_scores.flag.sum()),
        'changed_flags': int((original_by_id.flag.to_numpy() != shifted_by_id.flag.to_numpy()).sum()),
        'threshold': float(bundle['operating_thresholds']['balanced']),
    }
    report = {**protocol,
              'renamed_profile_metrics': renamed_metrics,
              'base_replica_metrics': base_metrics,
              'train_norm_feature_drift': norm_shift,
              'work_time_shift': label_free_delta,
              'renamed_prediction_sha256': _sha256(renamed_score_path),
              'shifted_prediction_sha256': _sha256(shifted_path),
              'labels_opened_after_both_score_files_saved': True,
              'no_model_or_threshold_refit': True}
    (result_dir / f'{tag}_report.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return report
