"""Serve small, integrity-checked immutable research snapshots without fitting."""
from pathlib import Path
from finrca_benchmark.core import read, sha


def snapshot(root, version):
    root = Path(root).resolve()
    folder = root / 'docs/benchmarks' / version
    publication = read(folder / 'publication.json')
    if publication.get('version') != version:
        raise ValueError('Research publication identity differs')
    entries = publication['metadata_sha256']
    if 'report.json' not in entries or 'plan.json' not in entries:
        raise ValueError('Incomplete published metadata')
    for name, expected in entries.items():
        path = (folder / name).resolve()
        if not path.is_relative_to(folder) or sha(path) != expected:
            raise ValueError('Research metadata differs: ' + name)
    plan, report = read(folder / 'plan.json'), read(folder / 'report.json')
    code_hashes = plan.get('code_sha256', {})
    if not code_hashes:
        raise ValueError('Research code is not bound to publication')
    for name, expected in code_hashes.items():
        path = (root / name).resolve()
        if not path.is_relative_to(root) or sha(path) != expected:
            raise ValueError('Published research code differs: ' + name)
    if report.get('version') != version or report.get('promoted') is not False:
        raise ValueError('Unexpected report identity/promotion')
    return report


def joint_summary(root):
    report = snapshot(root, 'joint_finance_v3')
    result = {k: report[k] for k in ['version', 'unique_test_records', 'train_rows', 'calibration_rows',
              'fits', 'feature_counts', 'training_seeds', 'summary', 'acceptance_met', 'promoted', 'scope',
              'equal_world_seed_ap_delta_vs_hgb', 'equal_world_seed_ap_delta_full_vs_base_catboost', 'limitations']}
    import numpy as np
    for row in result['summary']:
        metrics = [c['methods'][f"{row['view']}_{row['learner']}_{seed}"]
                   for c in report['cohorts'] if c['kind'] == row['kind'] for seed in report['training_seeds']]
        row['budget_1pct_recall'] = float(np.mean([m['budgets']['0.01']['recall'] for m in metrics]))
        row['budget_5pct_recall'] = float(np.mean([m['budgets']['0.05']['recall'] for m in metrics]))
        row['per_training_seed'] = [{
            'seed': seed,
            'mean_ap': float(np.mean([c['methods'][f"{row['view']}_{row['learner']}_{seed}"]['average_precision']
                                     for c in report['cohorts'] if c['kind'] == row['kind']]))
        } for seed in report['training_seeds']]
        row['training_seed_ap_sd'] = float(np.std([s['mean_ap'] for s in row['per_training_seed']], ddof=1))
    result['stress'] = []
    for kind in ['synb2b', 'finrca']:
        ordinary, removed = [], []
        for cohort in report['cohorts']:
            if cohort['kind'] != kind:
                continue
            for seed in report['training_seeds']:
                ordinary.append(cohort['methods'][f'full_catboost_{seed}']['recall'])
                removed.append(cohort['methods'][f'no_context__full_catboost_{seed}']['recall'])
        result['stress'].append({'kind': kind, 'full_recall': float(np.mean(ordinary)),
                                 'context_removed_recall': float(np.mean(removed))})
    return result


def phase2_summary(root):
    report = snapshot(root, 'research_phase2_v1')
    experiments = {}
    for name, values in report['experiments'].items():
        experiments[name] = {k:v for k,v in values.items() if k not in {'results','access_audit'}}
    return {**report, 'experiments': experiments}


def phase2_template(root):
    root = Path(root).resolve()
    snapshot(root, 'research_phase2_v1')
    plan = read(root / 'docs/benchmarks/research_phase2_v1/plan.json')
    folder = root / 'outputs/research_phase2_v1/operations'
    lock_path = folder / 'prediction_lock.json'
    if sha(lock_path) != plan['experiment_artifacts']['operations/prediction_lock.json']:
        raise ValueError('Published annotation sample lock differs')
    lock = read(lock_path)
    path = folder / 'review_template.csv'
    if sha(path) != lock['artifacts']['review_template.csv']:
        raise ValueError('Annotation template differs')
    return path


def router(root):
    from fastapi import APIRouter, HTTPException
    api = APIRouter()

    def serve(reader):
        try:
            return reader(root)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise HTTPException(503, 'Yeni deney henüz tamamlanmadı veya doğrulanamadı: ' + str(exc)) from exc

    @api.get('/joint-finance-v3')
    def joint():
        return serve(joint_summary)

    @api.get('/joint-finance-v3/report')
    def joint_complete():
        return serve(lambda r: snapshot(r, 'joint_finance_v3'))

    @api.get('/cartel-grouped-v1')
    def cartels():
        return serve(lambda r: snapshot(r, 'cartel_grouped_v1'))

    @api.get('/finrca-discovery-v1')
    def discovery():
        return serve(lambda r: snapshot(r, 'finrca_discovery_v1'))

    @api.get('/phase2')
    def phase2():
        return serve(phase2_summary)

    @api.get('/phase2/report')
    def phase2_report():
        return serve(lambda r: snapshot(r, 'research_phase2_v1'))

    @api.get('/phase2/review-template')
    def annotation_template():
        from fastapi.responses import FileResponse
        path = serve(phase2_template)
        return FileResponse(path, media_type='text/csv', filename='uzman-inceleme-sablonu.csv')

    return api
