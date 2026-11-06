"""Paired local thinking screen; developer controls, no automatic promotion."""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import random
import statistics

from payables_system2.client import Settings
from payables_system2.protocol import digest
from . import procurement_field_review as reviewer
from . import procurement_source_review as transport

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT/'docs/benchmarks/source_consistency_review_v1/plan.json'
CONTROLS = Path(__file__).with_name('field_review_language_controls.json')


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def build_items():
    base = read(BASE)
    expected = base.pop('plan_sha256')
    if digest(base) != expected:
        raise ValueError('field_study_base_changed')
    items = []
    for item in base['items']:
        if item['variant'] not in ('authored_supported','authored_error'):
            continue
        items.append({'scenario': item['scenario'], 'partition': 'previous_development_controls',
            'variant': item['variant'], 'target_field': item['target_field'],
            'payload': reviewer.from_packet(item['payload'])})
    controls = read(CONTROLS)['controls']
    if len(controls) != 6 or {c['scenario'] for c in controls} != {i['scenario'] for i in items}:
        raise ValueError('field_study_language_coverage')
    for control in controls:
        source = next(i for i in base['items'] if i['scenario'] == control['scenario'])['payload']
        ids = {e['id'] for e in source['evidence']}
        differences = [f for f in reviewer.FIELDS if control['positive'][f] != control['negative'][f]]
        if differences != [control['target_field']] or not set(control['evidence_ids']) <= ids:
            raise ValueError('field_study_language_binding')
        for label, variant in [('positive','authored_supported'),('negative','authored_error')]:
            value = deepcopy(source)
            value['draft'] = deepcopy(control[label])
            items.append({'scenario': control['scenario'], 'partition': 'new_language_development_controls',
                'variant': variant, 'target_field': control['target_field'] if label == 'negative' else None,
                'payload': reviewer.from_packet(value)})
    random.Random(22091106).shuffle(items)
    for index, item in enumerate(items, 1):
        item['id'] = 'F'+str(index).zfill(3)
        item['payload_sha256'] = digest(item['payload'])
    return items


def prepare(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    if (folder/'plan.json').exists():
        raise ValueError('field_study_plan_exists')
    items = build_items()
    schedule = []
    rng = random.Random(22091107)
    for item in items:
        arms = [False, True]
        rng.shuffle(arms)
        schedule.extend({'item_id': item['id'], 'thinking': thinking} for thinking in arms)
    client = reviewer.client_for(Settings('ollama', reviewer.MODEL, None, 4000, 180.))
    try:
        identity = client.verify_free()
        show = client.request('POST','/api/show',json={'model':reviewer.MODEL})
        version = client.request('GET','/api/version')
        if identity.get('model_digest') != reviewer.MODEL_DIGEST or 'thinking' not in show.get('capabilities',[]):
            raise ValueError('field_study_model_capability')
    finally:
        client.close()
    plan = {'version': 'procurement_field_review_study_v2',
        'created_at': datetime.now(timezone.utc).isoformat(),
        'scope': 'Paired local configuration screen, developer-assisted source-consistency controls. '
            'Same six previously seen synthetic contexts. Six old positive/error pairs plus six new '
            'language pairs authored by a free worker and edited/adjudicated by the parent before '
            'generation. Not independent legal gold, institution data, or an unseen-facts test.',
        'pilot': 'One earlier known medical error probe with thinking true and the old quote protocol; '
            'stored separately, not one of the 48 scheduled calls or a hidden retry.',
        'epistemic_limits': 'Source IDs are chosen by the model and source text resolved by the application. '
            'Valid references do not prove inference or legal correctness. Final answers preserved; '
            'private thinking trace stored only as hash and length.',
        'source_plan_sha256': read(BASE)['plan_sha256'], 'model': reviewer.MODEL,
        'model_digest': reviewer.MODEL_DIGEST, 'verified_identity': identity,
        'ollama_version': version, 'thinking_controls': show.get('thinking'),
        'capabilities': show.get('capabilities'), 'items': items, 'items_sha256': digest(items),
        'schedule': schedule, 'schedule_sha256': digest(schedule),
        'arms': [False, True], 'same_budget': {'num_predict':4000,'num_ctx':16384,'timeout_seconds':180},
        'trials_per_item_arm': 1, 'retries': 0, 'repair': False, 'automatic_promotion': False,
        'preliminary_gate': 'In each arm require all 12 error target fields flagged, all 12 positive '
            'cases without objection, no technical failure; even passing only motivates separate '
            'broader evaluation, never automatic product integration or legal approval.',
        'reviewer_sha256': sha256(Path(reviewer.__file__).read_bytes()).hexdigest(),
        'runner_sha256': sha256(Path(__file__).read_bytes()).hexdigest(),
        'transport_sha256': sha256(Path(transport.__file__).read_bytes()).hexdigest(),
        'language_controls_sha256': sha256(CONTROLS.read_bytes()).hexdigest()}
    plan['plan_sha256'] = digest(plan)
    for source, name in [(Path(reviewer.__file__),'reviewer-frozen.py'),(Path(__file__),'runner-frozen.py'),
                         (Path(transport.__file__),'transport-frozen.py'),(CONTROLS,'language-controls-frozen.json')]:
        (folder/name).write_bytes(source.read_bytes())
    write(folder/'plan.json',plan)
    return plan


def load(folder):
    folder = Path(folder)
    plan = read(folder/'plan.json')
    expected = plan.pop('plan_sha256')
    if digest(plan) != expected or digest(plan['items']) != plan['items_sha256'] or digest(plan['schedule']) != plan['schedule_sha256']:
        raise ValueError('field_study_plan_integrity')
    for path, key, frozen in [(Path(reviewer.__file__),'reviewer_sha256','reviewer-frozen.py'),
            (Path(__file__),'runner_sha256','runner-frozen.py'),
            (Path(transport.__file__),'transport_sha256','transport-frozen.py'),
            (CONTROLS,'language_controls_sha256','language-controls-frozen.json')]:
        if sha256(path.read_bytes()).hexdigest() != plan[key] or sha256((folder/frozen).read_bytes()).hexdigest() != plan[key]:
            raise ValueError('field_study_policy_changed')
    if any(digest(i['payload']) != i['payload_sha256'] for i in plan['items']):
        raise ValueError('field_study_payload_changed')
    return {**plan,'plan_sha256':expected}


def run(folder):
    folder = Path(folder)
    plan = load(folder)
    records = folder/'records'
    records.mkdir(exist_ok=False)
    items = {i['id']:i for i in plan['items']}
    for number, scheduled in enumerate(plan['schedule'],1):
        item = items[scheduled['item_id']]
        row = reviewer.review(item['payload'],scheduled['thinking'])
        row.update(item_id=item['id'],plan_sha256=plan['plan_sha256'],schedule_index=number)
        write(records/(item['id']+('-thinking' if scheduled['thinking'] else '-direct')+'.json'),row)
        print(json.dumps({k:row.get(k) for k in ('schedule_index','item_id','thinking','mode','failure_code','elapsed_seconds')},ensure_ascii=True),flush=True)


def report(folder):
    folder = Path(folder)
    plan = load(folder)
    arms = []
    for thinking in plan['arms']:
        rows = []
        for item in plan['items']:
            path = folder/'records'/(item['id']+('-thinking' if thinking else '-direct')+'.json')
            if not path.exists():
                continue
            row = read(path)
            schedule_index = next(n for n,s in enumerate(plan['schedule'],1) if s == {'item_id':item['id'],'thinking':thinking})
            if (row['plan_sha256'] != plan['plan_sha256'] or row['item_id'] != item['id']
                    or row['schedule_index'] != schedule_index or row['thinking'] is not thinking
                    or row['model'] != plan['model'] or row['payload_sha256'] != item['payload_sha256']
                    or row['request'] != reviewer.request(item['payload'],thinking)
                    or row['request_sha256'] != digest(row['request'])
                    or row['semantic_validation'] is not False or row['legal_validation'] is not False):
                raise ValueError('field_study_result_binding')
            if 'response' in row and (row['response']['message']['content'] != row['raw_reply']
                    or (type(row['raw_reply']) is str and sha256(row['raw_reply'].encode('utf-8')).hexdigest() != row['raw_reply_sha256'])):
                raise ValueError('field_study_raw_response_changed')
            if row['mode'] != 'unavailable':
                if (row['attempts'] != 1 or row['failure_code'] is not None
                        or row['verified_identity']['model_digest'] != plan['model_digest']
                        or row['response']['model'] != plan['model'] or row['response']['done'] is not True
                        or row['response']['done_reason'] != 'stop'):
                    raise ValueError('field_study_response_identity')
                checked = reviewer.validate(row['raw_reply'],item['payload'])
                if checked != row['checks'] or reviewer.resolve(checked,item['payload']) != row['resolved']:
                    raise ValueError('field_study_result_changed')
                mode = 'objection_reported' if any(c['verdict'] != 'supported' for c in checked.values()) else 'no_objection_reported'
                if row['mode'] != mode:
                    raise ValueError('field_study_verdict_changed')
            elif row['checks'] is not None or row['resolved'] is not None or not row['failure_code']:
                raise ValueError('field_study_failed_judgment')
            rows.append({**{k:row.get(k) for k in ('item_id','attempts','mode','failure_code','elapsed_seconds','checks','thinking_characters')},
                **{k:item[k] for k in ('scenario','partition','variant','target_field')},
                'record_sha256':sha256(path.read_bytes()).hexdigest()})
        positives = [r for r in rows if r['variant']=='authored_supported']
        negatives = [r for r in rows if r['variant']=='authored_error']
        kept = sum(r['mode']=='no_objection_reported' for r in positives)
        flagged = sum(r['mode']=='objection_reported' and r['checks'][r['target_field']]['verdict']!='supported' for r in negatives)
        failures = sum(r['mode']=='unavailable' for r in rows)
        durations = [r['elapsed_seconds'] for r in rows if r['elapsed_seconds'] is not None]
        arms.append({'thinking':thinking,'planned_items':24,'recorded_items':len(rows),
            'generation_attempts':sum(r['attempts'] for r in rows),'positive_controls_no_objection':kept,
            'error_targets_flagged':flagged,'technical_failures':failures,
            'preliminary_gate_met':len(rows)==24 and kept==12 and flagged==12 and failures==0,
            'median_seconds':statistics.median(durations) if durations else None,
            'rows':rows})
    return {'version':plan['version'],'plan_sha256':plan['plan_sha256'],'scope':plan['scope'],
        'production_changed':False,'legal_validation':False,'semantic_validation':False,'arms':arms}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('prepare','run','report'))
    parser.add_argument('folder',type=Path)
    parser.add_argument('--output',type=Path)
    args = parser.parse_args()
    if args.command=='prepare':
        plan=prepare(args.folder)
        print(json.dumps({'items':len(plan['items']),'calls':len(plan['schedule']),'plan_sha256':plan['plan_sha256']}))
    elif args.command=='run':
        run(args.folder)
    else:
        if not args.output:
            parser.error('report requires --output')
        value=report(args.folder)
        write(args.output,value)
        print(json.dumps([{k:v for k,v in a.items() if k!='rows'} for a in value['arms']]))


if __name__=='__main__':
    main()
