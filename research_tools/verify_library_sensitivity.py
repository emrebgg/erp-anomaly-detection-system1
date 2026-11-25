"""Compare actual application decisions with frozen pre-inspection reports."""
import argparse
from copy import deepcopy
import json
from pathlib import Path

import requests

from procurement_desktop.dataset_library.registry import digest


def run(base, storage, baseline, output):
    session = requests.Session(); session.trust_env = False
    def get(path):
        response = session.get(base + path, timeout=60)
        response.raise_for_status()
        return response.json()
    assert Path(get('/api/operator/health')['storage_path']).resolve() == storage.resolve()
    job = get('/api/operator/dataset-library/runs/' + get('/api/operator/dataset-library')['current_run_id'])
    assert job['status'] == 'completed'
    output.mkdir(parents=True, exist_ok=True)
    checks = []
    for path in sorted(baseline.glob('*-analysis.json')):
        old = json.loads(path.read_text(encoding='utf-8')); dataset = old['dataset_id']
        prefix = f'/api/operator/dataset-library/runs/{job["run_id"]}/datasets/{dataset}'
        report = get(prefix + '/export')['analysis']
        assert report['analysis_sha256'] == digest({k: v for k, v in report.items() if k != 'analysis_sha256'})
        assert report['evaluation'] == old['evaluation']
        assert report['counts'] == old['counts']
        for key in ('candidate_model_sha256', 'tree_sha256', 'reference_sha256', 'selected_candidate', 'threshold', 'selection'):
            assert report['model'][key] == old['model'][key], (dataset, key)
        rows = deepcopy(report['rows']); inspected = 0; no_response = 0; example = None
        for row in rows:
            for finding in row['findings']:
                value = finding.pop('local_sensitivity', None)
                if value is None:
                    continue
                inspected += 1
                assert finding['origin'] == 'machine_learning'
                assert value['causal'] is False and value['additive'] is False and value['original_records_changed'] is False
                assert value['reference_scope'] == 'selected_recipe_training_matrix_only'
                assert 0 <= len(value['fields']) <= 3
                no_response += not value['fields']
                score = float(next(f['value'] for f in finding['facts'] if f['label'] == 'Model skoru'))
                for field in value['fields']:
                    delta = float(field['score_delta']); after = float(field['score_with_reference'])
                    assert abs(score - (after + delta)) < .00000051
                    assert field['direction'] == ('raises_score' if delta > 0 else 'lowers_score')
                if example is None and value['fields']:
                    example = get(prefix + '/case?case_id=' + requests.utils.quote(row['case_id'], safe=''))
        assert rows == old['rows'], dataset
        assert inspected == report['model']['local_inspection']['inspected_cases']
        if example is not None:
            (output / (dataset + '-example.json')).write_text(json.dumps(example, ensure_ascii=False, indent=2), encoding='utf-8')
        checks.append({'dataset_id': dataset, 'analysis_sha256': report['analysis_sha256'],
                       'unchanged_decision_rows_sha256': digest(rows), 'inspected_cases': inspected,
                       'no_single_field_response': no_response, 'evaluation': report['evaluation'],
                       'selection_weights_threshold_scores_decisions_unchanged': True})
    result = {'run_id': job['run_id'], 'datasets': checks, 'transport': 'actual_local_application_http_api',
              'label_free_inspection': True, 'semantic_validation': False, 'legal_validation': False}
    (output / 'sensitivity-acceptance.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'datasets': len(checks), 'inspected_cases': sum(c['inspected_cases'] for c in checks), 'run_id': job['run_id']}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--base', required=True); parser.add_argument('--storage', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True); parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if not args.base.startswith(('http://127.0.0.1:', 'http://localhost:')):
        raise ValueError('Explicit local application required')
    run(args.base.rstrip('/'), args.storage, args.baseline, args.output)
