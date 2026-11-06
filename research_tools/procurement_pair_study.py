"""Freeze, run and replay a paired local-model textual-relation experiment."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import random
import statistics
import time

from payables_system2.client import Settings
from payables_system2.protocol import canonical, digest
from payables_system2 import client as client_module, protocol
from . import procurement_pair_relations as relation
from . import procurement_pair_cases as case_module
from . import procurement_condition_graph as old_graph
from . import procurement_condition_cases as old_cases
from . import procurement_statute_cases as statute_cases
from . import procurement_statute_reasoning as validator
from . import procurement_source_review as transport


def write(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf8')


def modules():
    return {name: Path(module.__file__) for name, module in {
        'relation': relation, 'cases': case_module, 'old_graph': old_graph, 'old_cases': old_cases,
        'statute_cases': statute_cases, 'validator': validator, 'transport': transport,
        'client': client_module, 'protocol': protocol}.items()} | {'study': Path(__file__)}


def prepare(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    if any(folder.iterdir()):
        raise ValueError('pair_plan_exists')
    cases, items = case_module.cases(), case_module.items()
    unique_pairs = {}
    for item in items:
        unique_pairs.setdefault(item['pair_sha256'], {'id': item['pair_sha256'], 'payload': item['payload'],
                                                     'reference_relation': item['reference_relation']})
    pairs = sorted(unique_pairs.values(), key=lambda x: x['id'])
    random.Random(2026110603).shuffle(pairs)
    source_receipt = statute_cases.source_receipt()
    sources = statute_cases.provisions()
    plan = {'version': relation.VERSION, 'created_at': datetime.now(timezone.utc).isoformat(),
            'cases': cases, 'items': items, 'pairs': pairs, 'models': relation.MODELS,
            'source_receipt': source_receipt, 'provisions': sources,
            'case_count': len(cases), 'pair_uses': len(items), 'unique_pairs': len(pairs),
            'attempts_per_unique_pair_per_model': 1, 'retries': 0, 'repair': False,
            'frozen_modules': {name: sha256(path.read_bytes()).hexdigest() for name, path in modules().items()},
            'scope': 'Seen development cases; 3 external narrative projections, 15 previously seen synthetic '
                     'cases and 2 new synthetic provenance twins. Family/context gates GIVEN by developer; '
                     'not retrieval/routing. Hypotheses simplified and A3 polarity reversed; not a one-factor '
                     'causal comparison. Pair labels and case references are developer interpretations, not '
                     'independent legal gold or institutional ERP detection accuracy. Exact identical text '
                     'pairs share one model request across cases and provenance; counts report both uses '
                     'and unique requests. Model gets no case names, provenance, reference labels or IDs.',
            'screen': 'All planned replies complete and bound, >=95% unique pair relation agreement, '
                      'all 20 derived case values AND states match declared references; provenance twin '
                      'and conflict must match. Passing only permits broader evaluation, no automatic '
                      'production change, legal validity, expert acceptance or thesis completion.',
            'automatic_promotion': False, 'legal_validation': False, 'semantic_validation': False}
    plan['plan_sha256'] = digest(plan)
    for name, path in modules().items():
        (folder / (name + '-frozen.py')).write_bytes(path.read_bytes())
    write(folder / 'plan.json', plan)
    return plan


def load(folder):
    folder = Path(folder)
    plan = json.loads((folder / 'plan.json').read_text(encoding='utf8'))
    checksum = plan.pop('plan_sha256')
    if digest(plan) != checksum:
        raise ValueError('pair_plan_changed')
    for name, path in modules().items():
        expected = plan['frozen_modules'][name]
        if sha256(path.read_bytes()).hexdigest() != expected or sha256((folder / (name + '-frozen.py')).read_bytes()).hexdigest() != expected:
            raise ValueError('pair_policy_changed')
    if plan['source_receipt'] != statute_cases.source_receipt() or plan['provisions'] != statute_cases.provisions():
        raise ValueError('pair_source_changed')
    if plan['items'] != case_module.items() or plan['cases'] != case_module.cases():
        raise ValueError('pair_inputs_changed')
    return {**plan, 'plan_sha256': checksum}


def run(folder, model):
    folder = Path(folder)
    plan = load(folder)
    if model not in plan['models']:
        raise ValueError('pair_model_unplanned')
    target = folder / model.replace(':', '-').replace('/', '-')
    target.mkdir(exist_ok=False)
    client = transport.client_for(Settings('ollama', model, None, 100, 90.))
    try:
        identity = client.verify_free()
        if identity.get('provider') != 'ollama' or identity.get('model') != model or identity.get('model_digest') != plan['models'][model]:
            raise ValueError('pair_model_identity')
        for index, item in enumerate(plan['pairs'], 1):
            body = relation.request(item['payload'], model)
            out = {'pair_id': item['id'], 'plan_sha256': plan['plan_sha256'], 'request': body,
                   'request_sha256': digest(body), 'attempts': 1, 'model_identity': identity,
                   'mode': 'unavailable', 'relation': None, 'failure_code': None}
            started = time.monotonic()
            try:
                data = client.request('POST', '/api/chat', json=body)
                out['response'] = {k: data.get(k) for k in ('model', 'done', 'done_reason', 'load_duration', 'eval_count', 'prompt_eval_count')}
                raw = (data.get('message') or {}).get('content')
                out['raw_reply'] = raw
                out['raw_reply_sha256'] = sha256(raw.encode()).hexdigest() if type(raw) is str else None
                if data.get('model') != model or data.get('done') is not True or data.get('done_reason') != 'stop':
                    raise ValueError('pair_incomplete_or_model')
                out['relation'] = relation.validate(raw)
                out['mode'] = 'bound_relation'
            except Exception as exc:
                out['failure_code'] = transport.safe_error(exc)
            out['elapsed_seconds'] = round(time.monotonic() - started, 4)
            write(target / (item['id'] + '.json'), out)
            print(json.dumps({'index': index, 'model': model, 'mode': out['mode'],
                              'failure_code': out['failure_code'], 'seconds': out['elapsed_seconds']}), flush=True)
    finally:
        client.close()


def report(folder):
    folder = Path(folder)
    plan = load(folder)
    models = []
    for model in plan['models']:
        target = folder / model.replace(':', '-').replace('/', '-')
        if target.exists() and {p.name for p in target.iterdir()} - {p['id'] + '.json' for p in plan['pairs']}:
            raise ValueError('pair_unplanned_record')
        rows, records = [], {}
        for pair in plan['pairs']:
            path = target / (pair['id'] + '.json')
            if not path.is_file():
                continue
            row = json.loads(path.read_text(encoding='utf8'))
            if (row['pair_id'] != pair['id'] or row['plan_sha256'] != plan['plan_sha256']
                    or row['request'] != relation.request(pair['payload'], model) or row['request_sha256'] != digest(row['request'])
                    or row['attempts'] != 1):
                raise ValueError('pair_record_binding')
            if row['mode'] == 'bound_relation':
                identity, response = row['model_identity'], row['response']
                if (row['failure_code'] is not None or identity.get('provider') != 'ollama'
                        or identity.get('model') != model or identity.get('model_digest') != plan['models'][model]
                        or response['model'] != model or response['done'] is not True or response['done_reason'] != 'stop'
                        or sha256(row['raw_reply'].encode()).hexdigest() != row['raw_reply_sha256']
                        or relation.validate(row['raw_reply']) != row['relation']):
                    raise ValueError('pair_answer_binding')
            elif row['mode'] != 'unavailable' or row['relation'] is not None or not row['failure_code']:
                raise ValueError('pair_failed_record')
            records[pair['id']] = row
            rows.append({'pair_id': pair['id'], 'mode': row['mode'], 'failure_code': row['failure_code'],
                         'relation': row['relation'], 'reference': pair['reference_relation'],
                         'exact': row['relation'] == pair['reference_relation'], 'seconds': row['elapsed_seconds'],
                         'record_sha256': sha256(path.read_bytes()).hexdigest()})
        evaluated = []
        for case in plan['cases']:
            items = [x for x in plan['items'] if x['case_id'] == case['id']]
            complete = all(x['pair_sha256'] in records and records[x['pair_sha256']]['mode'] == 'bound_relation' for x in items)
            if not complete:
                evaluated.append({'case_id': case['id'], 'name': case['name'], 'origin': case['origin'], 'complete': False})
                continue
            merged = {}
            for atom in case['reference_values']:
                merged[atom] = relation.merge([{'premise_id': x['premise_id'], 'kind': x['kind'],
                    'relation': records[x['pair_sha256']]['relation']} for x in items if x['atom'] == atom])
            values = {k: v['value'] for k, v in merged.items()}
            state = relation.state(case['given_family'], values)
            evaluated.append({'case_id': case['id'], 'name': case['name'], 'origin': case['origin'], 'complete': True,
                              'values': values, 'reference_values': case['reference_values'], 'merged': merged,
                              'value_exact': values == case['reference_values'], 'state': state,
                              'reference_state': case['reference_state'], 'state_exact': state == case['reference_state']})
        correct = sum(x['exact'] for x in rows)
        agreement = correct / len(plan['pairs'])
        full = sum(x.get('value_exact', False) and x.get('state_exact', False) for x in evaluated)
        models.append({'model': model, 'planned_requests': len(plan['pairs']), 'recorded_requests': len(rows),
                       'bound_relations': sum(x['mode'] == 'bound_relation' for x in rows),
                       'unique_pair_reference_exact': correct, 'unique_pair_agreement': agreement,
                       'cases_value_and_state_exact': full, 'cases_state_exact': sum(x.get('state_exact', False) for x in evaluated),
                       'median_seconds': statistics.median(x['seconds'] for x in rows) if rows else None,
                       'screen_met': len(rows) == len(plan['pairs']) and all(x['mode'] == 'bound_relation' for x in rows)
                                     and agreement >= .95 and full == len(plan['cases']),
                       'pairs': rows, 'cases': evaluated})
    return {'version': plan['version'], 'plan_sha256': plan['plan_sha256'], 'planned_cases': plan['case_count'],
            'pair_uses': plan['pair_uses'], 'unique_pairs_per_model': plan['unique_pairs'], 'models': models,
            'legal_validation': False, 'semantic_validation': False, 'automatic_promotion': False,
            'production_changed': False, 'reference_status': 'developer task labels, not independent legal gold'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'run', 'report'))
    parser.add_argument('folder', type=Path)
    parser.add_argument('--model', choices=tuple(relation.MODELS))
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.command == 'prepare':
        p = prepare(args.folder)
        print(json.dumps({k: p[k] for k in ('plan_sha256', 'case_count', 'pair_uses', 'unique_pairs')}))
    elif args.command == 'run':
        if not args.model:
            parser.error('--model required')
        run(args.folder, args.model)
    else:
        if not args.output:
            parser.error('--output required')
        r = report(args.folder)
        write(args.output, r)
        print(json.dumps({**{k: v for k, v in r.items() if k != 'models'},
                          'models': [{k: v for k, v in m.items() if k not in ('pairs', 'cases')} for m in r['models']]}))
