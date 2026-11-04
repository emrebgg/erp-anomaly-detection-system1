"""Prepare -> collect once -> lock all raw outputs -> assess -> verify.

No new model training, expert simulation, LLM judge, or production changes.
"""
import argparse
from collections import Counter
import csv
import json
import math
from pathlib import Path
import random
import statistics
import time

from payables_system2.client import Client, ProviderError, Settings
from procurement_legal.analysis_identity import engine_fingerprint
from procurement_legal.corpus import Corpus
from procurement_legal.engine import analyze
from procurement_legal.explanation import INSTRUCTION, MODEL, generation_schema, payload_for, template
from procurement_legal.schemas import ReviewRequest

from .checks import PROBE_NAMES, assess, lexical_probes
from .core import ARMS, MODEL_DIGEST, ROOT, VERSION, canonical, code_files, digest, file_sha, generate, now, read, schedule, write

DEFAULT = ROOT / 'output' / VERSION


def prepare(folder=DEFAULT):
    folder = Path(folder)
    if folder.exists() and any(folder.iterdir()):
        raise ValueError('prepare_requires_empty_directory')
    corpus = Corpus()
    items, answers = generate()
    payloads, policy_checks = [], []
    for item, label in zip(items, answers, strict=True):
        result = analyze(ReviewRequest.model_validate(item['input']), corpus=corpus)
        payload = payload_for(result)
        if len(payload['findings']) > 16:
            raise ValueError('preflight_finding_limit')
        control = next(c for c in result['controls'] if c['id'] == label['control'])
        sources = sorted({ref['source_id'] for f in result['findings'] if f['control'] == label['control']
                          for ref in f['legal_references'] if ref['applicability']['eligibility'] == 'candidate'
                          and ref['applicability']['temporal_status'] == 'verified'})
        policy_checks.append({'id': item['id'], 'control_matches': control['status'] == label['expected'],
                              'source_policy_matches': sources == label['permitted_sources']})
        payloads.append({'id': item['id'], 'payload': payload, 'payload_sha256': digest(payload),
                         'template': template(result), 'schema': generation_schema(payload)})
    client = Client(Settings('ollama', MODEL))
    try:
        verification = client.verify_free()
        provider_version = client.request('GET', '/api/version').get('version')
    finally:
        client.close()
    if verification['model_digest'] != MODEL_DIGEST:
        raise ValueError('model_digest_mismatch')
    documents = {'inputs.json': items, 'answers.json': answers, 'payloads.json': payloads}
    for name, value in documents.items():
        write(folder / name, value)
    callable_cases = sum(bool(p['payload']['findings']) for p in payloads)
    plan = {
        'version': VERSION, 'prepared_at': now(), 'synthetic': True,
        'independent_holdout': False, 'expert_validated': False,
        'real_hospital_validation': False, 'legal_accuracy': None,
        'semantic_accuracy': None, 'human_readability': None,
        'label_origin': 'developer_declared_by_construction',
        'sample_origin': 'fixed subset of previously developer-visible stress archetypes',
        'cases': len(items), 'groups': len({i['group_id'] for i in items}),
        'distinct_inputs': len({i['input_sha256'] for i in items}),
        'distinct_payloads': len({p['payload_sha256'] for p in payloads}),
        'callable_cases_per_llm_arm': callable_cases,
        'no_call_cases_per_llm_arm': len(items) - callable_cases,
        'arms': list(ARMS), 'generation_order': [list(x) for x in schedule(items)],
        'primary': 'schema minus json raw contract pass proportion on all callable cases; failures stay in denominator',
        'secondary': ['parse', 'coverage', 'citations', 'failure codes', 'elapsed time', 'token counts'],
        'lexical_probes': list(PROBE_NAMES),
        'probe_interpretation': 'fixed text pattern flags only; not semantic accuracy, not validated error labels',
        'bootstrap': {'unit': 'declared family-replica group', 'resamples': 2000, 'seed': 20261102,
                      'interpretation': 'descriptive interval conditional on this developer-selected sample; variants remain related'},
        'no_calls': 'zero findings -> empty claims, no POST; reported separately, not model successes',
        'failures': 'no automatic retries, alternate model, prompt repair, or replacement cases',
        'fallback': 'rejected raw output -> template; fallback is never counted as LLM success',
        'template_rule': 'same exact IDs; LLM-only digit/verdict prose contract not scored on deterministic reference',
        'model': MODEL, 'model_digest': MODEL_DIGEST, 'provider_version': provider_version,
        'instruction': INSTRUCTION, 'instruction_sha256': digest(INSTRUCTION),
        'options': {'temperature': 0, 'seed': 2209, 'num_ctx': 8192, 'num_predict': 1800},
        'timeout_seconds': 120, 'think': False,
        'arm_difference': 'json: format=json; schema: per-finding exact-ID schema; all messages and options identical',
        'engine_sha256': engine_fingerprint(), 'corpus_registry_sha256': corpus.registry_sha256,
        'code_files': code_files(), 'prepared_files': {name: file_sha(folder / name) for name in documents},
        'preflight_policy': policy_checks,
    }
    write(folder / 'plan.json', plan)
    print(canonical({k: plan[k] for k in ('version', 'cases', 'groups', 'distinct_inputs', 'distinct_payloads',
                                         'callable_cases_per_llm_arm', 'no_call_cases_per_llm_arm')}), flush=True)
    return plan


def verify_plan(folder):
    plan = read(folder / 'plan.json')
    if plan['version'] != VERSION or plan['code_files'] != code_files():
        raise ValueError('study_code_changed')
    if plan['engine_sha256'] != engine_fingerprint():
        raise ValueError('engine_changed')
    if plan['corpus_registry_sha256'] != Corpus().registry_sha256:
        raise ValueError('corpus_changed')
    for name, expected in plan['prepared_files'].items():
        if file_sha(folder / name) != expected:
            raise ValueError('prepared_file_changed')
    return plan


def request_body(plan, packet, arm):
    if arm not in ('json', 'schema'):
        raise ValueError('not_llm_arm')
    return {'model': plan['model'], 'stream': False, 'think': plan['think'],
            'messages': [{'role': 'system', 'content': plan['instruction']},
                         {'role': 'user', 'content': canonical(packet['payload'])}],
            'options': plan['options'], 'format': 'json' if arm == 'json' else packet['schema']}


def record_path(folder, identity, arm):
    return folder / 'responses' / f'{identity}-{arm}.json'


def collect(folder=DEFAULT, client_factory=Client):
    folder = Path(folder)
    plan = verify_plan(folder)
    if (folder / 'raw_lock.json').exists():
        raise ValueError('raw_outputs_already_locked')
    items = read(folder / 'inputs.json')
    packets = {p['id']: p for p in read(folder / 'payloads.json')}
    client = client_factory(Settings('ollama', MODEL, max_output_tokens=1800, timeout=120.))
    try:
        if client.verify_free()['model_digest'] != plan['model_digest']:
            raise ValueError('model_digest_changed')
        for n, (identity, arm) in enumerate(schedule(items), start=1):
            path = record_path(folder, identity, arm)
            packet = packets[identity]
            metadata = {'id': identity, 'arm': arm, 'plan_sha256': file_sha(folder / 'plan.json'),
                        'payload_sha256': packet['payload_sha256']}
            if path.exists():
                existing = read(path)
                if any(existing.get(k) != v for k, v in metadata.items()):
                    raise ValueError('checkpoint_identity_mismatch')
                continue
            record = {**metadata, 'started_at': now(), 'attempts': 0,
                      'elapsed_seconds': 0., 'response': None, 'error': None,
                      'no_call': not packet['payload']['findings']}
            if arm == 'template' or record['no_call']:
                record['reference'] = packet['template']
            else:
                intent_path = folder / 'intents' / path.name
                if intent_path.exists():
                    # Process interruption cannot prove whether the POST finished.
                    # Never silently generate a replacement completion on resume.
                    record.update(attempts=1, error='interrupted_unknown_completion')
                else:
                    body = request_body(plan, packet, arm)
                    record['request_sha256'] = digest(body)
                    write(intent_path, {**metadata, 'request_sha256': digest(body), 'started_at': now()})
                    started = time.perf_counter()
                    record['attempts'] = 1
                    try:
                        record['response'] = client.request('POST', '/api/chat', json=body)
                    except (ProviderError, OSError, ValueError) as exc:
                        record['error'] = type(exc).__name__
                    record['elapsed_seconds'] = round(time.perf_counter() - started, 4)
            write(path, record)
            print(f'{n}/{len(items)*3} {identity} {arm} calls={record["attempts"]} error={record["error"]}', flush=True)
    finally:
        client.close()
    expected = {record_path(folder, identity, arm).name for identity, arm in schedule(items)}
    paths = sorted((folder / 'responses').glob('*.json'))
    if {p.name for p in paths} != expected:
        raise ValueError('response_coverage_mismatch')
    # Nothing has been scored yet. All raw records are locked before assessment.
    write(folder / 'raw_lock.json', {'version': VERSION, 'sealed_at': now(),
                                    'plan_sha256': file_sha(folder / 'plan.json'),
                                    'responses': {p.name: file_sha(p) for p in paths}})


def verified_records(folder):
    plan = verify_plan(folder)
    lock = read(folder / 'raw_lock.json')
    if lock['plan_sha256'] != file_sha(folder / 'plan.json'):
        raise ValueError('plan_lock_mismatch')
    items = read(folder / 'inputs.json')
    expected = {record_path(folder, identity, arm).name for identity, arm in schedule(items)}
    if set(lock['responses']) != expected or {p.name for p in (folder / 'responses').glob('*.json')} != expected:
        raise ValueError('response_coverage_mismatch')
    records = []
    for name, expected_sha in lock['responses'].items():
        path = folder / 'responses' / name
        if file_sha(path) != expected_sha:
            raise ValueError('raw_response_changed')
        record = read(path)
        if record['plan_sha256'] != lock['plan_sha256']:
            raise ValueError('response_plan_mismatch')
        records.append(record)
    return plan, records


def score_record(record, packet, context):
    payload = packet['payload']
    is_template = record['arm'] == 'template' or record['no_call']
    response = record['response'] or {}
    raw = canonical(record['reference']) if is_template else (response.get('message') or {}).get('content', '')
    complete = is_template or (record['error'] is None and response.get('done') is True
                               and response.get('done_reason') != 'length' and isinstance(raw, str))
    check = assess(raw, payload, complete=complete, template=is_template)
    findings = {f['id']: f for f in payload['findings']}
    probes = []
    for claim in check['claims']:
        if claim['finding_id'] in findings:
            probes.append({'finding_id': claim['finding_id'], 'statement': claim['statement'],
                           'checks': lexical_probes(claim, findings[claim['finding_id']], context)})
    return {'id': record['id'], 'arm': record['arm'], 'no_call': record['no_call'],
            'attempts': record['attempts'], 'elapsed_seconds': record['elapsed_seconds'],
            'input_tokens': response.get('prompt_eval_count'), 'output_tokens': response.get('eval_count'),
            'provider_error': record['error'], **check, 'probes': probes,
            'delivered_mode': 'template_reference' if record['arm'] == 'template'
                else 'no_findings_no_call' if record['no_call']
                else 'llm_draft' if check['contract_ok'] else 'template_fallback'}


def paired_difference(rows, items, *, resamples=2000):
    selected = {i['id']: i for i in items}
    pairs = {}
    for row in rows:
        if row['arm'] in ('json', 'schema') and not row['no_call']:
            pairs.setdefault(row['id'], {})[row['arm']] = int(row['contract_ok'])
    groups = {}
    for identity, pair in pairs.items():
        if set(pair) != {'json', 'schema'}:
            raise ValueError('unpaired_results')
        groups.setdefault(selected[identity]['group_id'], []).append(pair['schema'] - pair['json'])
    values = [v for group in groups.values() for v in group]
    if not values:
        return {'cases': 0, 'groups': 0, 'difference': None, 'cluster_interval_95': None}
    rng = random.Random(20261102)
    group_values = list(groups.values())
    samples = []
    for _ in range(resamples):
        draw = [v for group in rng.choices(group_values, k=len(group_values)) for v in group]
        samples.append(statistics.mean(draw))
    samples.sort()
    return {'cases': len(values), 'groups': len(groups), 'difference': statistics.mean(values),
            'schema_only_pass': sum(p['schema'] == 1 and p['json'] == 0 for p in pairs.values()),
            'json_only_pass': sum(p['json'] == 1 and p['schema'] == 0 for p in pairs.values()),
            'both_pass': sum(p['json'] == p['schema'] == 1 for p in pairs.values()),
            'both_fail': sum(p['json'] == p['schema'] == 0 for p in pairs.values()),
            'cluster_interval_95': [samples[math.floor((resamples-1)*.025)], samples[math.ceil((resamples-1)*.975)]]}


def summarise(folder, plan, records):
    packets = {p['id']: p for p in read(folder / 'payloads.json')}
    labels = {p['id']: p for p in read(folder / 'answers.json')}
    items = read(folder / 'inputs.json')
    rows = [score_record(r, packets[r['id']], labels[r['id']]['probe_context']) for r in records]
    arms = {}
    for arm in ARMS:
        all_rows = [r for r in rows if r['arm'] == arm]
        active = [r for r in all_rows if not r['no_call']]
        probes = {}
        for name in PROBE_NAMES:
            candidates = [(r, p['checks'][name]) for r in active for p in r['probes']]
            probes[name] = {'eligible_parsed_claims': sum(p['eligible'] for _, p in candidates),
                            'flagged_parsed_claims': sum(p['flag'] for _, p in candidates),
                            'flagged_contract_passing_claims': sum(p['flag'] and r['contract_ok'] for r, p in candidates)}
        durations = [r['elapsed_seconds'] for r in active if r['attempts']]
        arms[arm] = {'cases': len(all_rows), 'active_cases': len(active),
                     'no_call_cases': len(all_rows)-len(active), 'actual_attempts': sum(r['attempts'] for r in all_rows),
                     **{name: sum(r[name] for r in active) for name in ('parse_ok', 'coverage_ok', 'citations_ok', 'contract_ok')},
                     'contract_pass_proportion': sum(r['contract_ok'] for r in active)/len(active) if active else None,
                     'fallback_cases': sum(r['delivered_mode'] == 'template_fallback' for r in active),
                     'errors': dict(Counter(r['provider_error'] or r['error'] for r in active if r['provider_error'] or r['error'])),
                     'elapsed_median_seconds': statistics.median(durations) if durations else None,
                     'elapsed_max_seconds': max(durations) if durations else None,
                     'input_tokens': sum(r['input_tokens'] for r in active if type(r['input_tokens']) is int),
                     'output_tokens': sum(r['output_tokens'] for r in active if type(r['output_tokens']) is int),
                     'lexical_probes': probes}
    return {'version': VERSION, 'plan_sha256': file_sha(folder / 'plan.json'),
            'raw_lock_sha256': file_sha(folder / 'raw_lock.json'),
            'synthetic': True, 'independent_holdout': False, 'expert_validated': False,
            'legal_accuracy': None, 'semantic_accuracy': None, 'human_readability': None,
            'counts': {k: plan[k] for k in ('cases', 'groups', 'distinct_inputs', 'distinct_payloads')},
            'preflight_policy': {'questions': len(plan['preflight_policy']),
                                 'controls_match': sum(c['control_matches'] for c in plan['preflight_policy']),
                                 'source_policy_match': sum(c['source_policy_matches'] for c in plan['preflight_policy'])},
            'arms': arms, 'primary_paired': paired_difference(rows, items), 'rows': rows,
            'limitations': ['developer-visible synthetic cases; single local model and decoding seed',
                            'citations are checked against frozen engine payload, not expert legal truth',
                            'lexical matches are flags only, with unmeasured recall and precision',
                            'template is a deterministic reference, not a generated LLM arm',
                            'group interval is conditional on these sampled groups; not population-level evidence',
                            'latency includes loading/cache/order effects on one machine; no speed superiority claim']}


def evaluate(folder=DEFAULT):
    folder = Path(folder)
    if (folder / 'report.json').exists():
        raise ValueError('report_already_exists')
    plan, records = verified_records(folder)
    report = summarise(folder, plan, records)
    write(folder / 'report.json', report)
    # Flat audit table preserves every case and does not hide rejected generations.
    with (folder / 'cases.csv').open('w', encoding='utf-8-sig', newline='') as handle:
        fields = ['id', 'arm', 'no_call', 'attempts', 'parse_ok', 'coverage_ok', 'citations_ok',
                  'contract_ok', 'error', 'provider_error', 'elapsed_seconds', 'delivered_mode']
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(report['rows'])
    write(folder / 'publication.json', {'version': VERSION, 'created_at': now(),
          'files': {p.relative_to(folder).as_posix(): file_sha(p) for p in sorted(folder.rglob('*'))
                    if p.is_file() and p.name != 'publication.json'}})
    print(canonical({'arms': report['arms'], 'primary_paired': report['primary_paired']}), flush=True)
    return report


def verify(folder=DEFAULT):
    folder = Path(folder)
    publication = read(folder / 'publication.json')
    actual = {p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file() and p.name != 'publication.json'}
    if actual != set(publication['files']):
        raise ValueError('publication_file_set_changed')
    for name, expected in publication['files'].items():
        if file_sha(folder / name) != expected:
            raise ValueError('publication_file_changed')
    plan, records = verified_records(folder)
    report = read(folder / 'report.json')
    if report != summarise(folder, plan, records):
        raise ValueError('report_recalculation_mismatch')
    return {'verified': True, 'version': VERSION, 'records': len(records),
            'actual_attempts': sum(r['attempts'] for r in records), 'report_sha256': file_sha(folder / 'report.json')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'collect', 'evaluate', 'verify'])
    parser.add_argument('--folder', type=Path, default=DEFAULT)
    args = parser.parse_args()
    result = globals()[args.action](args.folder)
    if args.action == 'verify':
        print(canonical(result))


if __name__ == '__main__':
    main()
