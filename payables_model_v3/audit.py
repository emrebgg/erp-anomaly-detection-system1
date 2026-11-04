"""Final local integrity and executed-validation record; never fits or tunes."""
from pathlib import Path
import xml.etree.ElementTree as ET

from finrca_benchmark.core import read, sha, write_once
from payables_model_v2 import pipeline as v2
from . import core, pipeline


def generate(root):
    root = Path(root).resolve()
    report = pipeline.verify(root)
    root, out, plan, frozen = pipeline.locked(root)
    pub = read(root / 'docs/benchmarks/payables_model_v3/publication.json')
    pipeline.v1.check_files(root, pub['model_artifacts_root'])
    pipeline.v1.check_files(out, pub['local_artifacts'])
    supp = read(root / 'docs/benchmarks/payables_model_v3/supplementary.json')
    pipeline.v1.check_files(root, supp['files_sha256'])
    assert supp['analysis_code_sha256'] == sha(root / 'payables_model_v3/reporting.py')
    pipeline.v1.verify(root)
    v2.verify(root)
    assert len(list((out / 'fits').glob('*.json'))) == 6
    assert len({v['path'] for v in frozen['fits'].values()}) == 18
    for name, learner, seed in core.fits():
        info = read(out / 'fits' / (name + '.json'))
        baseline = pipeline.control(root, 'base_' + learner, seed)
        assert info['parameters'] == baseline['parameters']
        assert info['training_rows'] == baseline['training_rows'] == 360000
        assert info['plan_sha256'] == sha(out / 'plan.json')
    for seed in core.SEEDS:
        prior = pipeline.control(root, 'retained_v2', seed, 'finrca')
        current = frozen['fits'][f'retained_v2_{seed}']
        assert prior['model_sha256'] == current['model_sha256'] and prior['threshold'] == current['threshold']
    assert not list((out / 'worlds').glob('*.pending-*'))
    world_files, world_count = 0, 0
    for role in ['calibration', 'test']:
        for kind, seed in core.cohorts(role):
            folder = out / 'worlds' / f'{kind}_{seed}'
            pipeline.verify_world(root, folder, role)
            g = read(folder / 'generation.json')
            world_files += len(g['files_sha256'])
            world_count += 1
            matrix = out / 'matrices' / f'{kind}_{seed}'
            meta = read(matrix / 'matrix.json')
            assert sha(matrix / 'features.parquet') == meta['sha256']
            assert sha(folder / 'generation.json') == meta['generation_sha256']
            if role == 'test':
                assert (folder / 'generation.json').stat().st_mtime >= (out / 'freeze.json').stat().st_mtime
                assert (folder / 'predictions.parquet').stat().st_mtime <= (out / 'prediction_lock.json').stat().st_mtime
    training = read(out / 'paired_training_audit.json')
    assert training['passed'] and training['plan_sha256'] == sha(out / 'plan.json')
    junit = root / 'output/tests/payables-v3-final-results.xml'
    suites = list(ET.parse(junit).getroot().iter('testsuite'))
    tests = sum(int(s.attrib.get('tests', 0)) for s in suites)
    assert tests == 44 and all(int(s.attrib.get('failures', 0)) == 0 and int(s.attrib.get('errors', 0)) == 0 and int(s.attrib.get('skipped', 0)) == 0 for s in suites)
    browser_path = root / 'output/playwright/payables-model-v3/validation.json'
    browser = read(browser_path)
    assert browser['passed'] and browser['api_writes'] == 0 and not browser['page_errors'] and not browser['mobile_work']
    recovery = out / 'world_recovery_synb2b_2026103732.json'
    record = read(recovery)
    assert not record['labels_parsed'] and not record['models_or_thresholds_changed']
    assert sha(root / record['to'] / 'generation.json') == record['generation_sha256']
    assert sha(out / 'generation_synb2b_2026103732.log') == record['failure_log_sha256']
    runtime = ['payables_model_v3/service.py', 'payables_model_v3/materialize.py', 'payables_model_v3/reporting.py',
               'payables_model_v3/audit.py', 'ledger_api/main.py', 'web/src/components/payables-model-v3-results.tsx',
               'web/src/pages/payables-pilot.tsx', 'web/e2e/smoke-payables-model-v3.cjs',
               'tests/test_payables_model_v3.py', 'tests/test_payables_model_v3_service.py']
    documents = ['README.md', 'KAPSAM.md', 'HOCA_TOPLANTI_REHBERI.md', 'docs/ANA_CALISMA.md',
                 'docs/HOCA_FATURA_DEMO.md', 'docs/TEZ_KAPSAMI_2026-10-21.md',
                 'docs/TEZ_DENEY_OMURGASI.md', 'docs/SYSTEM1_SYSTEM2_CONTRACT.md',
                 'docs/PAYABLES_MODEL_V3.md', 'docs/PAYABLES_MODEL_V3_PLAN.md']
    for name in documents:
        assert '\ufffd' not in (root / name).read_text(encoding='utf8')
    result = {'version': core.VERSION, 'project_date': '2026-10-24', 'passed': True,
        'primary_code_unchanged': True, 'prior_v1_v2_publications_verify': True,
        'verified_worlds': world_count, 'verified_world_source_files': world_files,
        'new_full_experiment_fits': 6, 'unique_reused_models': 12,
        'paired_training': training, 'identical_parameters_within_feature_pairs': True,
        'financial_models_and_thresholds_unchanged': True,
        'test_generation_follows_freeze': True, 'prediction_lock_follows_all_predictions': True,
        'python_tests': {'passed': tests, 'junit_sha256': sha(junit)},
        'browser': browser, 'browser_validation_sha256': sha(browser_path),
        'frontend_build_passed': True, 'frontend_lint_passed': True,
        'frontend_lint_existing_warnings': ['ui/badge.tsx Fast Refresh', 'ui/button.tsx Fast Refresh', 'ui/tabs.tsx Fast Refresh'],
        'build_lint_evidence': 'Successful build and lint observed by parent tool execution; no frontend implementation changes afterward.',
        'plan_sha256': sha(out / 'plan.json'), 'publication_sha256': sha(root / 'docs/benchmarks/payables_model_v3/publication.json'),
        'runtime_code_sha256': {n: sha(root / n) for n in runtime},
        'documentation_sha256': {n: sha(root / n) for n in documents},
        'recovery_record_sha256': sha(recovery),
        'free_public_method_review': {'job_id': 'e7f4c3716b534830995e841382df8086', 'model': 'opencode/deepseek-v4.1-flash-free', 'completed': True, 'reported_cost_usd': 0, 'private_project_contents_shared': False},
        'mobile_work': False, 'system2_used': False, 'promoted': False,
        'limits': 'Local integrity and process discipline, not external blinding or real-company/expert/legal validation.'}
    write_once(root / 'docs/benchmarks/payables_model_v3_20261024_validation.json', result)
    print('Final V3 audit passed:', world_count, 'worlds,', world_files, 'source files,', tests, 'tests', flush=True)


if __name__ == '__main__':
    generate(Path.cwd())
