"""Read-only completion gates for the actual desktop application scope."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from urllib.parse import urlparse
from urllib.request import build_opener, ProxyHandler
import xml.etree.ElementTree as ET


def digest(value):
    return sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def audit(root, base, storage, output):
    evidence = root / 'docs/benchmarks/scope_verification_v4'
    def read(name):
        return json.loads((evidence / name).read_text(encoding='utf-8'))
    checks = []
    def require(name, condition, **detail):
        if not condition:
            raise ValueError(name)
        checks.append({'check': name, 'passed': True, **detail})

    # A collected-test count or a live process is never a completed test run.
    xml = evidence / 'broad-python.xml'
    if not xml.is_file():
        raise ValueError('broad_python_result_not_complete')
    suites = list(ET.parse(xml).getroot().iter('testsuite'))
    cases = list(ET.parse(xml).getroot().iter('testcase'))
    nodeids = read('collected-nodeids.json')
    expected = set()
    for node in nodeids:
        parts = node.split('::')
        classname = parts[0].removesuffix('.py').replace('/', '.').replace('\\', '.')
        expected.add(('.'.join([classname, *parts[1:-1]]), parts[-1]))
    observed = {(c.attrib['classname'], c.attrib['name']) for c in cases}
    modules = {line.strip().replace('\\', '/') for line in (evidence / 'test-files.txt').read_text().splitlines() if line.strip()}
    require('complete_current_python_suite', len(modules) == 107 and len(cases) == len(nodeids) == 1685
            and observed == expected and all(int(s.attrib.get(k, '0')) == 0 for s in suites for k in ('failures', 'errors', 'skipped')),
            modules=len(modules), tests=len(cases))
    verification = read('verification.json')
    require('frontend_tests_and_build', verification['vitest_tests'] == 65 and verification['lint'] == verification['build'] == 'passed')

    contracts = read('contracts.json')
    require('preparation_and_module_contracts', len(contracts) == 19 and all(r['passed'] and r['statuses'] == [200, 200] for r in contracts))
    for name in ('source-race.json', 'portable-source-race.json'):
        value = read(name)
        require(name, all(value[k] for k in ('newest_source_preserved', 'failed_example_no_review', 'edits_during_import_preserved', 'subsequent_import_works')) and not value['reviews'] and not value['errors'])
    for name in ('saved-source.json', 'portable-saved-source.json'):
        value = read(name)
        require(name, {c['module'] for c in value['checks']} == {'procurement', 'tender', 'contract', 'payment', 'budget'}
                and all(c['original_input_restored'] for c in value['checks']) and value['delayed_saved_source_rejected']
                and not value['fullFetches'] and not value['errors'])

    for name in ('meeting.json', 'portable-meeting.json'):
        value = read(name)
        require(name, value['passed'] and value['real_model_calls'] and not value['resumed_model_case']
                and not value['page_errors'] and not value['external_requests'])
        learning = next(c for c in value['checks'] if c['check'] == 'actual_process_learning_and_held_out_calibration')
        require(name + ':separate_history_and_current_scores', any(m['state'] == 'fitted' and m['train'] == 30 and m['calibration'] == 20 for m in learning['models'])
                and sorted(s['flag'] for s in learning['scores']) == [False, True]
                and all(s['flag'] == (s['score'] > s['threshold']) for s in learning['scores']))
    for name in ('main-model-case.json', 'portable-main-model-case.json'):
        saved = read(name); result = saved['snapshot']['result']
        require(name + ':snapshot', digest(saved['snapshot']) == saved['snapshot_sha256'])
        require(name + ':actual_selection_and_draft', result['legal_reasoning']['mode'] == 'llm_selection'
                and any(a['mode'] == 'llm_draft' and a['raw_reply'] for a in result['model_rationales']['attempts']))
        rag = [a for a in result['rag_rationales']['attempts'] if a['status'] == 'llm_draft']
        require(name + ':actual_scoped_RAG', bool(rag) and all(a['attempts'] == 1 and a['packet']['sources']
                and a['packet']['legal_verdict_allowed'] is False and a['model_identity']['provider'] == 'ollama'
                and sha256(a['raw_reply'].encode()).hexdigest() == a['reply_sha256'] for a in rag))
    process = read('process-model-case.json')
    require('process_saved_snapshot', digest(process['snapshot']) == process['snapshot_sha256'])
    rows = process['snapshot']['result']['process_rag_rationales']['attempts']
    require('process_rule_wait_and_ML_actual_drafts', len(rows) == 3 and all(a['status'] == 'llm_draft' and a['attempts'] == 1
            and a['packet']['legal_verdict_allowed'] is False and sha256(a['raw_reply'].encode()).hexdigest() == a['reply_sha256'] for a in rows))
    require('source_abstention_is_preserved', sum(a['packet']['reasoning_mode'] == 'source_grounded' for a in rows) == 1
            and sum(a['packet']['reasoning_mode'] == 'evidence_only' for a in rows) == 2
            and all(a['packet']['sources'] == [] and a['output']['connections'] == [] for a in rows if a['packet']['reasoning_mode'] == 'evidence_only'))
    records = read('records-only.json')
    require('six_source_only_exports', {f['format'] for f in records['files']} == {'json', 'pdf', 'docx', 'xlsx', 'csv', 'md'}
            and records['only_source_input_in_json'] and records['quick_exports_hidden'] and not records['errors'])
    require('human_evaluation', read('evaluation.json')['passed'])
    restart = read('restart-acceptance.json')
    require('source_and_portable_restart', restart['cases'] == 17 and restart['new_model_calls'] == 0 and all(c['whole_saved_case_unchanged'] for c in restart['checks']))

    package = read('package-build.json'); verified = read('package-verification.json')
    archive = Path(package['archive'])
    require('verified_exact_archive', verified['passed'] and verified['user_database_shipped'] is False
            and verified['verified_members'] == package['files'] == 8224
            and sha256(archive.read_bytes()).hexdigest() == package['sha256'] == verified['archive_sha256'])
    manifest = json.loads((Path(verified['fresh_copy']) / 'manifest.json').read_text(encoding='utf-8'))['files']
    count = 0
    for name, checksum in manifest.items():
        if name.startswith('web/dist/') or name.endswith('.py') and name.startswith(('procurement_', 'payables_system2/', 'erp_process/')):
            require('current_bytes:' + name, (root / name).is_file() and sha256((root / name).read_bytes()).hexdigest() == checksum)
            count += 1
    require('current_source_equals_tested_package', count == 193, files=count)

    address = urlparse(base)
    require('explicit_local_application', address.scheme == 'http' and address.hostname in ('127.0.0.1', 'localhost'))
    opener = build_opener(ProxyHandler({}))
    def get(path):
        with opener.open(base + path, timeout=60) as response:
            return json.load(response)
    state = read('main-preserved.json'); health = get('/api/operator/health')
    require('explicit_user_storage', Path(health['storage_path']).resolve() == storage.resolve())
    require('live_application_and_local_model', health['sources']['ready'] and get('/api/operator/model-status')['state'] == 'available')
    catalog = get('/api/operator/dataset-library')
    job = get('/api/operator/dataset-library/runs/' + catalog['current_run_id'])
    require('retained_complete_library_analysis', job['status'] == 'completed' and job['run_id'] == state['main_run_id']
            and len(job['dataset_ids']) == 16 and job['processed'] == 306884)
    db = sqlite3.connect('file:' + (Path(health['storage_path']) / 'incelemeler.sqlite3').as_posix() + '?mode=ro', uri=True)
    try:
        db.row_factory = sqlite3.Row
        data = {t: [dict(r) for r in db.execute('SELECT * FROM ' + t + ' ORDER BY rowid')] for t in ('cases', 'events')}
    finally:
        db.close()
    require('all_user_rows_preserved', len(data['cases']) == state['user_cases'] == 3 and len(data['events']) == state['user_events'] == 7
            and digest(data) == state['all_user_rows_sha256'])
    requirements = {
        'record_preparation': ['preparation_and_module_contracts', 'source-race.json', 'portable-source-race.json'],
        'rules_and_ML': ['meeting.json', 'meeting.json:separate_history_and_current_scores'],
        'sequence_repeat_wait': ['process_rule_wait_and_ML_actual_drafts', 'portable-meeting.json:separate_history_and_current_scores'],
        'saved_evidence': ['saved-source.json', 'portable-saved-source.json', 'source_and_portable_restart', 'six_source_only_exports'],
        'scoped_RAG': ['main-model-case.json:actual_scoped_RAG', 'source_abstention_is_preserved'],
        'actual_LLM': ['main-model-case.json:actual_selection_and_draft', 'portable-main-model-case.json:actual_scoped_RAG', 'process_rule_wait_and_ML_actual_drafts'],
        'result_limits': ['source_abstention_is_preserved', 'six_source_only_exports', 'human_evaluation'],
    }
    passed = {c['check'] for c in checks}
    require('all_seven_project_scope_requirements', len(requirements) == 7 and all(set(gates) <= passed for gates in requirements.values()))
    report = {'functional_acceptance': 'passed', 'requirements': requirements, 'checks': checks,
              'independent_semantic_or_legal_validation': False, 'perfection_guaranteed': False,
              'external_validation_deferral': 'Explicit existing project-scope decision preserved'}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return {'functional_acceptance': 'passed', 'checks': len(checks), 'python_tests': len(cases)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=Path.cwd())
    parser.add_argument('--base', default='http://127.0.0.1:8786')
    parser.add_argument('--storage', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(audit(args.root.resolve(), args.base.rstrip('/'), args.storage, args.output)))
