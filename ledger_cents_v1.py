"""Train/evaluate the opt-in deterministic-cents ledger model version.

Development uses TRAIN/H1 only. H2 is opened only by the separate ``evaluate``
phase, after the complete model and operating policies have been persisted.
"""
import argparse
import hashlib
import json
from pathlib import Path

import joblib
from ledger_benchmark.advanced import add_operating_modes, finalize
from ledger_benchmark.advanced import freeze_operating_modes
from ledger_benchmark.controls import develop as develop_controls
from ledger_benchmark.ensemble import develop as develop_ensemble
from ledger_benchmark.robust import develop as develop_candidates


PREFIX = 'ledger2026_cents_v1'
PARENT = PREFIX + '_counterparts'
ENSEMBLE = PREFIX + '_ensemble'
FINAL = PREFIX + '_ensemble_controls'


def _sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _check_freeze_inputs(output: Path, frozen: dict, freeze_hash: str | None = None) -> dict:
    """Verify frozen H1 inputs and current bundle against the exact freeze."""
    paths = {
        'development_sha256': output / 'development.json',
        'operating_points_sha256': output / 'operating_points.json',
        'validation_scores_sha256': output / 'validation_scores.parquet',
    }
    if any(not path.is_file() or _sha256(path) != frozen[key] for key, path in paths.items()):
        raise ValueError('H1 development plan, operating points, or validation scores changed after freeze')
    bundle_path = output / 'models.joblib'
    bundle_hash = _sha256(bundle_path)
    bundle = joblib.load(bundle_path)
    same_model_policy = (
        bundle.get('preprocessing_version') == frozen['preprocessing_version']
        and bundle.get('model_name') == frozen['selected_model']
        and bundle.get('threshold') == frozen['threshold']
        and bundle.get('operating_thresholds') == frozen['operating_thresholds']
        and bundle.get('h1_history_sha256') == frozen['h1_history_sha256']
    )
    if not same_model_policy:
        raise ValueError('Serving bundle model, preprocessing, threshold, or H1 history differs from the freeze')
    if bundle_hash == frozen['model_bundle_sha256']:
        return {'bundle_hash': bundle_hash, 'incident': False}
    incident_path = output / 'evaluation_integrity.json'
    if not incident_path.is_file():
        raise ValueError('Serving bundle differs from freeze and no recorded serialization incident exists')
    incident = json.loads(incident_path.read_text(encoding='utf-8'))
    required = {
        'incident': 'post_freeze_noop_reserialization_during_operating_mode_export',
        'freeze_sha256': freeze_hash,
        'frozen_bundle_sha256': frozen['model_bundle_sha256'],
        'post_evaluation_bundle_sha256': bundle_hash,
        'bundle_bytes_identical': False,
        'development_sha256': frozen['development_sha256'],
        'operating_points_sha256': frozen['operating_points_sha256'],
        'validation_scores_sha256': frozen['validation_scores_sha256'],
        'selected_model_and_thresholds_match_freeze': True,
        'h1_history_sha256_matches_freeze': True,
    }
    if any(incident.get(key) != value for key, value in required.items()):
        raise ValueError('Recorded post-freeze serialization incident does not match current frozen inputs')
    if 'counterpart_model_state_sha1' in incident:
        parent_path = output.parent / ENSEMBLE / 'models.joblib'
        if not parent_path.is_file() or _sha256(parent_path) != incident.get('pre_control_bundle_sha256'):
            raise ValueError('Pre-control H1 model artifact differs from the recorded estimator digest source')
        parent_bundle = joblib.load(parent_path)
        try:
            current_state = joblib.hash(bundle['model'].models['counterpart_ensemble'], hash_name='sha1')
            parent_state = joblib.hash(parent_bundle['model'].models['counterpart_ensemble'], hash_name='sha1')
        except (KeyError, AttributeError) as exc:
            raise ValueError('Frozen counterpart estimator state cannot be verified') from exc
        if (current_state != incident['counterpart_model_state_sha1']
                or parent_state != incident['counterpart_model_state_sha1']):
            raise ValueError('Selected estimator state differs from the pre-control H1 artifact')
    return {'bundle_hash': bundle_hash, 'incident': True, 'record': incident}


def _verify_existing_report(output: Path, frozen: dict, freeze_hash: str, report: dict) -> None:
    state = _check_freeze_inputs(output, frozen, freeze_hash)
    if report.get('cents_v1_freeze_sha256') != freeze_hash:
        raise ValueError('Existing evaluation is not bound to the current H1 freeze')
    if report.get('selected_model') != frozen['selected_model']:
        raise ValueError('Existing evaluation selected model differs from the H1 freeze')
    if report.get('thresholds', {}).get(frozen['selected_model']) != frozen['threshold']:
        raise ValueError('Existing evaluation threshold differs from the H1 freeze')
    integrity_path = output / 'evaluation_integrity.json'
    if not integrity_path.is_file():
        raise ValueError('Existing evaluation is missing its integrity record')
    integrity = json.loads(integrity_path.read_text(encoding='utf-8'))
    expected_integrity = {
        'freeze_sha256': freeze_hash,
        'frozen_bundle_sha256': frozen['model_bundle_sha256'],
        'post_evaluation_bundle_sha256': state['bundle_hash'],
        'bundle_bytes_identical': not state['incident'],
        'development_sha256': frozen['development_sha256'],
        'operating_points_sha256': frozen['operating_points_sha256'],
        'validation_scores_sha256': frozen['validation_scores_sha256'],
        'predictions_sha256': _sha256(output / 'predictions.parquet'),
        'benchmark_sha256': _sha256(output / 'benchmark.json'),
    }
    if any(integrity.get(key) != value for key, value in expected_integrity.items()):
        raise ValueError('Existing evaluation or integrity sidecar differs from frozen artifacts')
    if state['incident']:
        if integrity.get('incident') != 'post_freeze_noop_reserialization_during_operating_mode_export':
            raise ValueError('Post-freeze bundle mismatch lacks the recorded serialization incident')
    elif integrity.get('incident') != 'none':
        raise ValueError('Byte-identical bundle has an inconsistent integrity incident record')


def freeze(root: Path) -> dict:
    """Bind the H1-selected model, development record, and operating policies."""
    output = root / 'outputs' / FINAL
    bundle_path = output / 'models.joblib'
    plan_path = output / 'development.json'
    policy_path = output / 'operating_points.json'
    scores_path = output / 'validation_scores.parquet'
    if not all(path.is_file() for path in (bundle_path, plan_path, policy_path, scores_path)):
        raise ValueError('Complete H1 development artifacts are required before freeze')
    bundle = joblib.load(bundle_path)
    plan = json.loads(plan_path.read_text(encoding='utf-8'))
    policies = json.loads(policy_path.read_text(encoding='utf-8'))
    path = output / 'cents_v1_freeze.json'
    if path.is_file():
        existing = json.loads(path.read_text(encoding='utf-8'))
        freeze_hash = _sha256(path)
        _check_freeze_inputs(output, existing, freeze_hash)
        report_path = output / 'benchmark.json'
        if report_path.exists():
            report = json.loads(report_path.read_text(encoding='utf-8'))
            _verify_existing_report(output, existing, freeze_hash, report)
        return existing
    if ((output / 'benchmark.json').exists() or (output / 'predictions.parquet').exists()
            or (output / 'predictions.csv').exists()):
        raise ValueError('Cannot create a new pre-evaluation freeze after evaluation outputs exist')
    if (bundle.get('preprocessing_version') != 'cents_v1'
            or not bundle.get('h1_history_sha256')
            or bundle.get('model_name') != plan.get('selected_model')
            or bundle.get('threshold') != plan.get('threshold')
            or policies.get('selected_model') != plan.get('selected_model')
            or policies.get('test_scores_used_for_threshold_selection') is not False):
        raise ValueError('Model, version, H1 plan, and frozen policies do not reconcile')
    record = {
        'status': 'frozen_before_h2_evaluation',
        'selection_data': 'TRAIN2023 and H1 validation only',
        'test_labels_used_for_selection': False,
        'preprocessing_version': 'cents_v1',
        'h1_history_sha256': bundle['h1_history_sha256'],
        'selected_model': bundle['model_name'],
        'threshold': bundle['threshold'],
        'operating_thresholds': bundle['operating_thresholds'],
        'model_bundle_sha256': _sha256(bundle_path),
        'development_sha256': _sha256(plan_path),
        'operating_points_sha256': _sha256(policy_path),
        'validation_scores_sha256': _sha256(scores_path),
        'scope': 'H2 is a previously inspected development evaluation; no blind-test claim',
    }
    temporary = path.with_suffix('.partial')
    temporary.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
    temporary.replace(path)
    return record


def develop(root: Path) -> dict:
    """Fit the prespecified five-member counterpart family and freeze H1 policy."""
    parent = root / 'outputs' / PARENT
    ensemble = root / 'outputs' / ENSEMBLE
    final = root / 'outputs' / FINAL
    if (final / 'benchmark.json').exists():
        raise ValueError('This version already has an evaluation report; use a new version directory to refit')
    develop_candidates(root, parent, relations=True, counterparts=True, numeric_policy='cents_v1')
    develop_ensemble(root, ensemble, parent=PARENT)
    freeze_operating_modes(ensemble)
    develop_controls(root, final, parent=ENSEMBLE, hours=True)
    plan = json.loads((final / 'development.json').read_text(encoding='utf-8'))
    plan['release_candidate_scope'] = (
        'Versioned cents_v1 preprocessing; new same-generator company profile not claimed; '
        'H1-selected, H2 previously inspected and evaluation-only')
    (final / 'development.json').write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding='utf-8')
    freeze(root)
    return plan


def evaluate(root: Path) -> dict:
    """Evaluate the already-frozen candidate on the previously inspected H2 period."""
    output = root / 'outputs' / FINAL
    freeze_path = output / 'cents_v1_freeze.json'
    if not freeze_path.is_file():
        raise ValueError('Run the H1 freeze phase before any H2 evaluation')
    frozen = json.loads(freeze_path.read_text(encoding='utf-8'))
    freeze_hash = _sha256(freeze_path)
    report_path = output / 'benchmark.json'
    if report_path.is_file():
        report = json.loads(report_path.read_text(encoding='utf-8'))
        if report.get('cents_v1_freeze_sha256') != freeze_hash:
            raise ValueError('Existing evaluation is not bound to the current H1 freeze; automatic recovery is disabled')
        _verify_existing_report(output, frozen, freeze_hash, report)
        return report
    plan = json.loads((output / 'development.json').read_text(encoding='utf-8'))
    bundle_path = output / 'models.joblib'
    policy_path = output / 'operating_points.json'
    scores_path = output / 'validation_scores.parquet'
    if not bundle_path.is_file() or plan.get('test_labels_used_for_selection') is not False:
        raise ValueError('The H1-frozen cents_v1 model and plan must exist before evaluation')
    checks = {'model_bundle_sha256': bundle_path, 'development_sha256': output / 'development.json',
              'operating_points_sha256': policy_path, 'validation_scores_sha256': scores_path}
    if any(_sha256(path) != frozen[key] for key, path in checks.items()):
        raise ValueError('H1 model, plan, policy, or validation scores changed after freeze')
    frozen_bundle_hash = frozen['model_bundle_sha256']
    finalize(root, output)
    add_operating_modes(output)
    from ledger_benchmark.advanced import export_example
    export_example(root, output)
    if _sha256(bundle_path) != frozen_bundle_hash:
        raise ValueError('Serving bundle changed during post-freeze evaluation')
    report = json.loads(report_path.read_text(encoding='utf-8'))
    report['cents_v1_freeze_sha256'] = freeze_hash
    report['frozen_model_bundle_sha256'] = frozen_bundle_hash
    report['serving_bundle_byte_identical_after_evaluation'] = True
    report['model_and_thresholds_match_h1_freeze'] = True
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    integrity = {
        'incident': 'none', 'freeze_sha256': freeze_hash,
        'frozen_bundle_sha256': frozen_bundle_hash,
        'post_evaluation_bundle_sha256': frozen_bundle_hash,
        'bundle_bytes_identical': True,
        'development_sha256': frozen['development_sha256'],
        'operating_points_sha256': frozen['operating_points_sha256'],
        'validation_scores_sha256': frozen['validation_scores_sha256'],
        'predictions_sha256': _sha256(output / 'predictions.parquet'),
        'benchmark_sha256': _sha256(report_path),
    }
    (output / 'evaluation_integrity.json').write_text(
        json.dumps(integrity, ensure_ascii=False, indent=2), encoding='utf-8')
    _check_freeze_inputs(output, frozen, freeze_hash)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase', choices=['develop', 'freeze', 'evaluate'], required=True)
    args = parser.parse_args()
    repository = Path(__file__).resolve().parent
    result = (develop(repository) if args.phase == 'develop'
              else freeze(repository) if args.phase == 'freeze'
              else evaluate(repository))
    selected = result.get('selected_model')
    threshold = result.get('threshold')
    if threshold is None and selected is not None:
        threshold = result.get('thresholds', {}).get(selected)
    print(json.dumps({'selected_model': selected, 'threshold': threshold,
                      'preprocessing_version': result.get('preprocessing_version', 'cents_v1')},
                     ensure_ascii=False, indent=2))
