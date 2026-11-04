"""Publish a new scope projection without modifying any original experiment."""
import argparse
import json
from pathlib import Path

import pandas as pd

from finrca_benchmark.core import read, sha, write_once
from . import analysis, core

CODE = ['payables_pilot/' + name + '.py' for name in ['__init__', 'core', 'analysis', 'pipeline']]


def safe_file(folder, name):
    path = (folder / name).resolve()
    if not path.is_relative_to(folder.resolve()):
        raise ValueError('Artifact path escapes its folder')
    return path


def project(root, report):
    origin = root / 'outputs' / core.ORIGIN
    lock = read(origin / 'prediction_lock.json')
    if report['prediction_lock_sha256'] != sha(origin / 'prediction_lock.json'):
        raise ValueError('Original prediction lock differs')
    records, inputs = [], {}
    for source in core.SOURCES:
        for cohort in core.COHORTS[source]:
            folder = origin / 'worlds' / cohort
            generation = read(folder / 'generation.json')
            if generation['role'] != 'test' or generation['freeze_sha256'] != report['freeze_sha256']:
                raise ValueError('Source world is not the original frozen test')
            prediction_path = folder / 'predictions.json'
            lock_key = prediction_path.relative_to(origin).as_posix()
            if sha(prediction_path) != lock['artifacts'][lock_key]:
                raise ValueError('Source predictions differ from their lock')
            labels_path = folder / 'evaluation_labels.csv'
            if sha(labels_path) != generation['files_sha256']['evaluation_labels.csv']:
                raise ValueError('Source evaluation labels differ')
            labels = pd.read_csv(labels_path, keep_default_na=False).set_index('case_id')
            predictions = read(prediction_path)
            identities = [r['case_id'] for r in predictions['rows']]
            if labels.index.has_duplicates or len(identities) != len(set(identities)) or set(identities) != set(labels.index):
                raise ValueError('Evaluation and prediction identities do not match exactly')
            for item in predictions['rows']:
                target = labels.loc[item['case_id']]
                y = int(target.y)
                if y != target.y:
                    raise ValueError('Nonbinary source label cannot be coerced')
                scope, family = core.classify(source, target.type, y)
                row = {'source': source, 'cohort': cohort, 'case_id': item['case_id'],
                    'primary_entity_id': item['primary_entity_id'], 'primary_entity_type': item['primary_entity_type'],
                    'y': y, 'type': target.type, 'scope': scope, 'family': family}
                for method in core.METHODS:
                    info = report['models'][method]
                    if predictions['models'][method] != {key: info[key] for key in ['model_sha256', 'threshold']}:
                        raise ValueError('Source classifier or threshold identity differs')
                    prediction = item['predictions'][method]
                    score = float(prediction['score'])
                    alarm = prediction['alarm']
                    if type(alarm) is not bool or alarm != (score >= info['threshold']):
                        raise ValueError('Source alarm disagrees with its frozen threshold')
                    row[method + '_score'], row[method + '_alarm'] = score, alarm
                records.append(row)
            for path in [prediction_path, labels_path, folder / 'generation.json']:
                inputs[path.relative_to(root).as_posix()] = sha(path)
    rows = pd.DataFrame(records)
    analysis.validate_scores(rows)
    return rows, inputs


def build(root):
    root = Path(root).resolve()
    destination = root / 'docs/benchmarks' / core.VERSION
    if (destination / 'publication.json').exists():
        return verify(root)
    # The original pipeline verifies model, registered code, source files and all
    # six frozen worlds. No training or inference occurs in this projection.
    from joint_finance_v2.pipeline import verify as verify_original
    original = verify_original(root)
    rows, inputs = project(root, original)
    origin = root / 'outputs' / core.ORIGIN
    protocol = {'version': core.VERSION, 'contract': core.catalog(),
        'origin': core.ORIGIN, 'classification_model': 'binary_any_original_failure',
        'evaluation': 'post_hoc_descriptive_projection_of_previously_seen_test_predictions',
        'new_blind_test': False, 'new_model_fit': False, 'thresholds_changed': False,
        'target_denominator': 'selected_target_positives_plus_ALL_source_normal_cases',
        'outside_handling': 'excluded_from_binary_metrics_and_reported_separately_never_relabelled_normal',
        'family_metrics': 'recall_only_publisher_label_groups_not_model_predicted_types',
        'capacity': 'ceil(share*ALL_records)_per_cohort_sorted_score_desc_then_case_id_no_label_filter',
        'legal_validation': False,
        'next_experiment': 'Register models, scope and thresholds before generating fresh tests; use this seen view only for development.',
        'code_sha256': {name: sha(root / name) for name in CODE},
        'source_metadata_sha256': {name: sha(origin / name) for name in ['report.json', 'plan.json', 'freeze.json', 'prediction_lock.json', 'manifest.json']},
        'source_input_sha256': inputs}
    report = {'version': core.VERSION, 'contract_sha256': core.catalog()['contract_sha256'],
        'protocol': protocol, 'sources': analysis.summarize(rows),
        'models': {m: original['models'][m] for m in core.METHODS},
        'source_records': len(rows), 'target_positives': int(rows.scope.eq('target').sum()),
        'normal_cases': int(rows.scope.eq('normal').sum()), 'outside_cases': int(rows.scope.eq('outside').sum()),
        'synthetic': True, 'promoted': False, 'new_blind_test': False,
        'scope': 'supplier_invoice_and_payment_reconciliation_only',
        'limitations': ['Previously seen synthetic tests; diagnostic scope projection, no independent improvement claim.',
            'Family names come from publisher evaluation labels; the model predicts a binary alarm, not a family.',
            'Scoped precision excludes known out-of-scope positives and is not whole-stream operational precision.',
            'SynB2B has no payment allocation tables; payment validity/balance are unmeasured there.',
            'FinRCA supplies primary case routes; this report is not whole-ledger detection.',
            'No Turkish tax, MASAK obligation or real-company compliance validation.']}
    report['analysis_id'] = core.digest(report)
    local = root / 'outputs' / core.VERSION
    local.mkdir(parents=True, exist_ok=True)
    rows.to_parquet(local / 'cases.parquet', index=False)
    write_once(destination / 'report.json', report)
    write_once(destination / 'publication.json', {'version': core.VERSION,
        'contract_sha256': report['contract_sha256'], 'analysis_id': report['analysis_id'],
        'report_sha256': sha(destination / 'report.json'), 'code_sha256': protocol['code_sha256'],
        'local_cases_sha256': sha(local / 'cases.parquet'), 'raw_data_redistributed': False,
        'new_blind_test': False, 'promoted': False})
    return verify(root)


def verify(root):
    root = Path(root).resolve()
    folder = root / 'docs/benchmarks' / core.VERSION
    publication = read(folder / 'publication.json')
    if publication['version'] != core.VERSION or publication['contract_sha256'] != core.catalog()['contract_sha256']:
        raise ValueError('Pilot version or scope contract differs')
    for name, checksum in publication['code_sha256'].items():
        if name not in CODE or sha(safe_file(root, name)) != checksum:
            raise ValueError('Pilot analysis code differs')
    if set(publication['code_sha256']) != set(CODE) or sha(folder / 'report.json') != publication['report_sha256']:
        raise ValueError('Pilot publication integrity differs')
    report = read(folder / 'report.json')
    if report['version'] != core.VERSION or report['contract_sha256'] != publication['contract_sha256']:
        raise ValueError('Pilot report contract differs')
    content = {k: v for k, v in report.items() if k != 'analysis_id'}
    if core.digest(content) != report['analysis_id'] or publication['analysis_id'] != report['analysis_id']:
        raise ValueError('Pilot analysis identity differs')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=['build', 'verify'])
    parser.add_argument('--root', default='.')
    args = parser.parse_args()
    result = globals()[args.phase](args.root)
    print(json.dumps({k: result[k] for k in ['version', 'source_records', 'target_positives', 'normal_cases', 'outside_cases', 'new_blind_test']}, ensure_ascii=False))
