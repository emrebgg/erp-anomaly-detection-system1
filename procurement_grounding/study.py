"""Frozen, request-deduplicated ablation; every generation is collected once."""
import argparse
from collections import Counter
from decimal import Decimal
from pathlib import Path
import re
import statistics
import time

from payables_system2.client import Client, ProviderError, Settings
from procurement_legal.analysis_identity import engine_fingerprint
from procurement_legal.corpus import Corpus
from procurement_legal.engine import analyze
from procurement_legal.explanation import INSTRUCTION, MODEL, generation_schema, payload_for
from procurement_legal.schemas import ReviewRequest
from procurement_llm_study.checks import assess
from procurement_llm_study.core import ROOT, MODEL_DIGEST, canonical, digest, file_sha, now, read, write
from .core import VERSION, build_packet, enriched_payload, reference_selection, render, selection_schema, selector_payload, validate_selection
from .runtime import INSTRUCTION as SELECT_INSTRUCTION
from .study_data import generate

ARMS = ('schema_base', 'schema_typed', 'bounded')
DEFAULT = ROOT / 'output' / VERSION
OPTIONS = {'temperature': 0, 'seed': 2209, 'num_ctx': 8192, 'num_predict': 1800}


def code_files():
    names = ['procurement_grounding/__init__.py', 'procurement_grounding/core.py', 'procurement_grounding/runtime.py',
             'procurement_grounding/study_data.py', 'procurement_grounding/study.py', 'docs/PROCUREMENT_GROUNDING_PLAN.md',
             'procurement_llm_study/core.py', 'procurement_llm_study/checks.py',
             'payables_system2/client.py', 'payables_system2/protocol.py']
    return {name: file_sha(ROOT / name) for name in names}


def request_body(packet, arm):
    content = packet['base'] if arm == 'schema_base' else packet['enriched'] if arm == 'schema_typed' else selector_payload(packet['typed'])
    return {'model': MODEL, 'stream': False, 'think': False, 'options': dict(OPTIONS),
            'messages': [{'role': 'system', 'content': SELECT_INSTRUCTION if arm == 'bounded' else INSTRUCTION},
                         {'role': 'user', 'content': canonical(content)}],
            'format': selection_schema(packet['typed']) if arm == 'bounded' else generation_schema(packet['base'])}


def preflight(result, packet, label):
    checks = []
    for expected in label['comparisons']:
        entries = [e for e in packet['entries'] if e['control'] == expected['control']]
        ok = len(entries) == 1 and entries[0]['comparison'] is not None
        if ok:
            e, c = entries[0], entries[0]['comparison']
            ok = (e['dimension'] == expected['dimension'] and c['unit'] == expected['unit']
                  and Decimal(c['left_value']) == Decimal(expected['left']) and Decimal(c['right_value']) == Decimal(expected['right']))
        checks.append({'kind': 'comparison', 'matches': ok})
    states = [s for e in packet['entries'] for s in e['document_states']]
    if label['document_states'] and states:
        checks.append({'kind': 'document_reference', 'matches': all(
            all(s[k] == v for k, v in label['document_states'].items()) for s in states)})
    return {'control_matches': next(c['status'] for c in result['controls'] if c['id'] == label['control']) == label['expected'],
            'predicate_checks': checks}


def prepare(folder=DEFAULT):
    folder = Path(folder)
    if folder.exists() and any(folder.iterdir()):
        raise ValueError('prepare_requires_empty_directory')
    items, labels = generate()
    corpus = Corpus()
    packets, checks = [], []
    for item, label in zip(items, labels, strict=True):
        result = analyze(ReviewRequest.model_validate(item['input']), corpus=corpus)
        typed = build_packet(result)
        checks.append({'id': item['id'], **preflight(result, typed, label)})
        packets.append({'id': item['id'], 'base': payload_for(result), 'typed': typed,
                        'enriched': enriched_payload(result, typed)})
    requests, assignments, seen = [], {}, {}
    for n, p in enumerate(packets):
        assignments[p['id']] = {}
        if not p['base']['findings']:
            continue
        ordered = ARMS[n % 3:] + ARMS[:n % 3]
        for arm in ordered:
            body = request_body(p, arm)
            key = (arm, digest(body))
            if key not in seen:
                rid = f'R{len(requests):03}'
                seen[key] = rid
                requests.append({'id': rid, 'arm': arm, 'body': body, 'body_sha256': key[1], 'members': []})
            rid = seen[key]
            assignments[p['id']][arm] = rid
            requests[int(rid[1:])]['members'].append(p['id'])
    client = Client(Settings('ollama', MODEL))
    try:
        identity = client.verify_free()
        provider_version = client.request('GET', '/api/version').get('version')
    finally:
        client.close()
    if identity['model_digest'] != MODEL_DIGEST:
        raise ValueError('model_changed')
    documents = {'inputs.json': items, 'answers.json': labels, 'packets.json': packets,
                 'requests.json': requests, 'assignments.json': assignments}
    for name, value in documents.items():
        write(folder / name, value)
    active = sum(bool(p['base']['findings']) for p in packets)
    plan = {'version': VERSION, 'prepared_at': now(), 'synthetic': True, 'independent_holdout': False,
            'expert_validated': False, 'semantic_accuracy': None, 'legal_accuracy': None, 'human_readability': None,
            'cases': len(items), 'distinct_inputs': len({digest(i['input']) for i in items}),
            'groups': len({i['group_id'] for i in items}), 'active_cases': active, 'no_call_cases': len(items)-active,
            'case_generation_opportunities': active*3, 'unique_requests': len(requests),
            'requests_per_arm': dict(Counter(r['arm'] for r in requests)),
            'deduplicated_reuses': active*3-len(requests), 'model': MODEL, 'model_digest': MODEL_DIGEST,
            'provider_version': provider_version, 'options': OPTIONS, 'timeout': 120,
            'primary': 'unique paired raw contract difference schema_typed minus schema_base; all failures included',
            'bounded_scope': 'different presentation-selection task; rendered constraints hold by construction, not learned semantic/legal accuracy',
            'lexical_scope': 'audit flags only; unmeasured precision/recall; absence not correctness',
            'no_retries': True, 'no_alternate_models': True, 'preflight': checks,
            'engine_sha256': engine_fingerprint(), 'corpus_registry_sha256': corpus.registry_sha256,
            'code_files': code_files(), 'prepared_files': {name: file_sha(folder / name) for name in documents}}
    write(folder / 'plan.json', plan)
    print(canonical({k: plan[k] for k in ('cases', 'groups', 'active_cases', 'no_call_cases', 'unique_requests', 'requests_per_arm', 'deduplicated_reuses')}), flush=True)
    return plan


def verify_plan(folder):
    folder = Path(folder)
    plan = read(folder / 'plan.json')
    if plan['version'] != VERSION or plan['code_files'] != code_files() or plan['engine_sha256'] != engine_fingerprint():
        raise ValueError('registered_code_changed')
    if plan['corpus_registry_sha256'] != Corpus().registry_sha256:
        raise ValueError('corpus_changed')
    for name, sha in plan['prepared_files'].items():
        if file_sha(folder / name) != sha:
            raise ValueError('prepared_file_changed')
    return plan


def collect(folder=DEFAULT, client_factory=Client):
    folder = Path(folder)
    plan = verify_plan(folder)
    if (folder / 'raw_lock.json').exists():
        raise ValueError('outputs_already_locked')
    requests = read(folder / 'requests.json')
    client = client_factory(Settings('ollama', MODEL, max_output_tokens=1800, timeout=120.))
    try:
        if client.verify_free()['model_digest'] != plan['model_digest']:
            raise ValueError('model_digest_changed')
        for n, req in enumerate(requests, 1):
            path = folder / 'responses' / f"{req['id']}.json"
            meta = {'id': req['id'], 'arm': req['arm'], 'body_sha256': req['body_sha256'], 'plan_sha256': file_sha(folder / 'plan.json')}
            if path.exists():
                if any(read(path).get(k) != v for k, v in meta.items()):
                    raise ValueError('checkpoint_changed')
                continue
            intent = folder / 'intents' / path.name
            record = {**meta, 'response': None, 'error': None, 'elapsed_seconds': 0., 'attempts': 1}
            if intent.exists():
                record['error'] = 'interrupted_unknown_completion'
            else:
                write(intent, {**meta, 'started_at': now()})
                started = time.perf_counter()
                try:
                    record['response'] = client.request('POST', '/api/chat', json=req['body'])
                except (ProviderError, ValueError, OSError) as exc:
                    record['error'] = type(exc).__name__
                record['elapsed_seconds'] = round(time.perf_counter()-started, 4)
            write(path, record)
            print(f"{n}/{len(requests)} {req['id']} {req['arm']} transport_error={record['error']}", flush=True)
    finally:
        client.close()
    paths = sorted((folder / 'responses').glob('*.json'))
    if {p.stem for p in paths} != {r['id'] for r in requests}:
        raise ValueError('response_coverage')
    write(folder / 'raw_lock.json', {'version': VERSION, 'sealed_at': now(), 'plan_sha256': file_sha(folder / 'plan.json'),
                                     'files': {p.name: file_sha(p) for p in paths}})


def records(folder):
    verify_plan(folder)
    lock = read(folder / 'raw_lock.json')
    if lock['plan_sha256'] != file_sha(folder / 'plan.json'):
        raise ValueError('raw_plan_mismatch')
    requests = read(folder / 'requests.json')
    if set(lock['files']) != {r['id']+'.json' for r in requests}:
        raise ValueError('raw_coverage_mismatch')
    result = {}
    for req in requests:
        path = folder / 'responses' / (req['id']+'.json')
        if file_sha(path) != lock['files'][path.name]:
            raise ValueError('raw_response_changed')
        r = read(path)
        if r['body_sha256'] != req['body_sha256'] or r['arm'] != req['arm'] or r['plan_sha256'] != lock['plan_sha256']:
            raise ValueError('raw_request_mismatch')
        result[req['id']] = r
    return result


def flags(claims, packet):
    entries = {e['finding_id']: e for e in packet['typed']['entries']}
    result = {'quantity_eligible': 0, 'quantity_flags': 0, 'present_reference_eligible': 0, 'present_reference_flags': 0}
    for claim in claims:
        e = entries.get(claim.get('finding_id'))
        if not e:
            continue
        first = re.split(r'[.!?;]', claim['statement'].casefold().replace('i\u0307', 'i'), maxsplit=1)[0]
        if e['dimension'] == 'quantity':
            result['quantity_eligible'] += 1
            result['quantity_flags'] += bool(re.search(r'\b(?:tutar\w*|fiyat\w*|bedel\w*)\b', first))
        if e['control'] == 'direct_documents':
            for state in e['document_states']:
                for field, pattern in [('approval_reference', r'onay\w*'), ('research_reference', r'araştırma\w*')]:
                    if state[field] == 'present':
                        result['present_reference_eligible'] += 1
                        result['present_reference_flags'] += bool(re.search(pattern + r'[^.!?;]{0,100}(?:eksik|bulunm|yok)', first))
    return result


def score(record, packet, arm):
    response = record['response'] or {}
    raw = (response.get('message') or {}).get('content', '')
    complete = (record['error'] is None and response.get('done') is True
                and response.get('done_reason') != 'length' and isinstance(raw, str))
    if arm != 'bounded':
        check = assess(raw, packet['base'], complete=complete)
    else:
        check = {'parse_ok': False, 'coverage_ok': False, 'citations_ok': False, 'contract_ok': False, 'claims': [], 'error': None}
        try:
            if not complete:
                raise ValueError('incomplete_or_failed_generation')
            selection = validate_selection(raw, packet['typed'])
            check.update(parse_ok=True, coverage_ok=True, citations_ok=True, contract_ok=True,
                         claims=render(selection, packet['typed']))
        except (ValueError, TypeError, KeyError) as exc:
            code = str(exc)
            check['error'] = code if re.fullmatch('[A-Za-z0-9_]+', code) else type(exc).__name__
    return {**check, 'flags': flags(check['claims'], packet), 'provider_error': record['error']}


def summarise(folder):
    plan, raw = read(folder / 'plan.json'), records(folder)
    packets = {p['id']: p for p in read(folder / 'packets.json')}
    assignments = read(folder / 'assignments.json')
    requests = read(folder / 'requests.json')
    unique = {req['id']: score(raw[req['id']], packets[req['members'][0]], req['arm']) for req in requests}
    rows = [{'id': identity, 'arm': arm, 'request_id': rid, **score(raw[rid], packets[identity], arm)}
            for identity, per_arm in assignments.items() for arm, rid in per_arm.items()]
    arms = {}
    for arm in ARMS:
        reqs = [r for r in requests if r['arm'] == arm]
        checks = [unique[r['id']] for r in reqs]
        cases = [r for r in rows if r['arm'] == arm]
        elapsed = [raw[r['id']]['elapsed_seconds'] for r in reqs]
        arm_raw = [raw[r['id']] for r in reqs]
        arms[arm] = {'unique_requests': len(reqs), 'case_opportunities': len(cases),
                     'deduplicated_reuses': len(cases)-len(reqs), 'no_call_cases': plan['no_call_cases'],
                     'contract_pass_unique': sum(c['contract_ok'] for c in checks),
                     'contract_pass_cases': sum(c['contract_ok'] for c in cases),
                     'contract_rate_unique': sum(c['contract_ok'] for c in checks)/len(checks),
                     'coverage_pass_unique': sum(c['coverage_ok'] for c in checks),
                     'citation_pass_unique': sum(c['citations_ok'] for c in checks),
                     'errors': dict(Counter(c['provider_error'] or c['error'] for c in checks if c['provider_error'] or c['error'])),
                     'raw_lexical_flags_unique': {key: sum(c['flags'][key] for c in checks) for key in checks[0]['flags']},
                     'passing_lexical_flags_unique': {key: sum(c['flags'][key] for c in checks if c['contract_ok']) for key in checks[0]['flags']},
                     'elapsed_median_seconds': statistics.median(elapsed), 'elapsed_max_seconds': max(elapsed),
                     'input_tokens': sum((r['response'] or {}).get('prompt_eval_count', 0) for r in arm_raw),
                     'output_tokens': sum((r['response'] or {}).get('eval_count', 0) for r in arm_raw)}
    pairs = {(a['schema_base'], a['schema_typed']) for a in assignments.values() if a}
    differences = [int(unique[typed]['contract_ok'])-int(unique[base]['contract_ok']) for base, typed in sorted(pairs)]
    reference_claims = [c for p in packets.values() for c in render(reference_selection(p['typed']), p['typed'])]
    reference_flags = [flags(render(reference_selection(p['typed']), p['typed']), p) for p in packets.values()]
    predicates = [c for r in plan['preflight'] for c in r['predicate_checks']]
    return {'version': VERSION, 'synthetic': True, 'expert_validated': False, 'independent_holdout': False,
            'legal_accuracy': None, 'semantic_accuracy': None, 'human_readability': None,
            'plan_sha256': file_sha(folder / 'plan.json'), 'raw_lock_sha256': file_sha(folder / 'raw_lock.json'),
            'cases': plan['cases'], 'groups': plan['groups'], 'active_cases': plan['active_cases'], 'no_call_cases': plan['no_call_cases'],
            'actual_attempts': sum(r['attempts'] for r in raw.values()), 'unique_requests': len(raw),
            'deduplicated_reuses': plan['deduplicated_reuses'], 'arms': arms,
            'primary': {'unique_pairs': len(pairs), 'mean_difference': statistics.mean(differences),
                        'typed_only_pass': sum(d==1 for d in differences), 'base_only_pass': sum(d==-1 for d in differences),
                        'both_pass': sum(unique[a]['contract_ok'] and unique[b]['contract_ok'] for a,b in pairs),
                        'both_fail': sum(not unique[a]['contract_ok'] and not unique[b]['contract_ok'] for a,b in pairs),
                        'interval': None, 'p_value': None},
            'preflight': {'control_questions': len(plan['preflight']), 'controls_match': sum(c['control_matches'] for c in plan['preflight']),
                          'predicate_questions': len(predicates), 'predicates_match': sum(c['matches'] for c in predicates)},
            'typed_template': {'calls': 0, 'claims': len(reference_claims),
                               'typed_supported_claims': sum(c['typed_supported'] for c in reference_claims),
                               'unclassified_claims': sum(not c['typed_supported'] for c in reference_claims),
                               'lexical_flags': {key: sum(r[key] for r in reference_flags) for key in reference_flags[0]}},
            'unique_checks': unique, 'rows': rows,
            'limits': ['bounded is a different task; its finite constraints hold by construction',
                       'finite lexical flags are not complete semantic evaluation', 'developer synthetic cases; no expert/legal/human scores',
                       'raw generations reused for identical requests; cases are not independent observations']}


def evaluate(folder=DEFAULT):
    folder = Path(folder)
    if (folder / 'report.json').exists():
        raise ValueError('report_already_exists')
    result = summarise(folder)
    write(folder / 'report.json', result)
    write(folder / 'publication.json', {'version': VERSION, 'files': {
        p.relative_to(folder).as_posix(): file_sha(p) for p in sorted(folder.rglob('*')) if p.is_file() and p.name!='publication.json'}})
    print(canonical({k: result[k] for k in ('actual_attempts', 'unique_requests', 'arms', 'primary', 'preflight', 'typed_template')}), flush=True)
    return result


def verify(folder=DEFAULT):
    folder = Path(folder)
    publication = read(folder / 'publication.json')
    actual = {p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file() and p.name != 'publication.json'}
    if actual != set(publication['files']):
        raise ValueError('publication_files_changed')
    for name, expected in publication['files'].items():
        if file_sha(folder / name) != expected:
            raise ValueError('publication_file_changed')
    if read(folder / 'report.json') != summarise(folder):
        raise ValueError('report_recalculation_mismatch')
    return {'verified': True, 'version': VERSION, 'records': len(read(folder / 'requests.json')),
            'report_sha256': file_sha(folder / 'report.json')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'collect', 'evaluate', 'verify'])
    parser.add_argument('--folder', type=Path, default=DEFAULT)
    args = parser.parse_args()
    result = globals()[args.action](args.folder)
    if args.action=='verify': print(canonical(result))


if __name__ == '__main__':
    main()
