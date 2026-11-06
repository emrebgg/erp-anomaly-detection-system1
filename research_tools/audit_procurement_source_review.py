"""Offline audit of the frozen synthetic review experiment. Makes no model calls.

The v1 runner is intentionally unchanged so its preregistration remains replayable.
This audit targets the historical study in which all 36 calls received a reply,
including four replies rejected by the validation contract. A study containing
transport failures needs a different audit profile; missing replies are rejected.
"""
import argparse
import json
from pathlib import Path

from . import procurement_source_review as reviewer
from . import procurement_source_review_study as study


def planned_request(payload, provider, model):
    messages = [{'role': 'system', 'content': reviewer.INSTRUCTION},
                {'role': 'user', 'content': reviewer.canonical(payload)}]
    if provider == 'ollama':
        return {'model': model, 'messages': messages, 'stream': False, 'think': False,
                'format': reviewer.schema(payload),
                'options': {'temperature': 0, 'seed': 22091105, 'num_ctx': 16384, 'num_predict': 2000}}
    return {'model': model, 'messages': messages, 'stream': False, 'temperature': 0,
            'seed': 22091105, 'max_tokens': 2000, 'thinking': False,
            'response_format': {'type': 'json_object'}}


def audit(folder):
    folder = Path(folder)
    plan = study.load(folder)
    for filename, field in [('reviewer-frozen.py', 'reviewer_sha256'), ('runner-frozen.py', 'runner_sha256')]:
        if study.sha256((folder/filename).read_bytes()).hexdigest() != plan[field]:
            raise ValueError('review_frozen_file_changed')
    result = study.report(folder)
    breakdown = []
    audited = 0
    for spec, reported in zip(plan['arms'], result['arms'], strict=True):
        arm = folder/(spec['provider']+'-'+spec['model'].replace(':', '-'))
        if {p.stem for p in arm.glob('D*.json')} != {i['id'] for i in plan['items']}:
            raise ValueError('review_incomplete_or_extra_records')
        for item in plan['items']:
            row = study.read(arm/(item['id']+'.json'))
            if row['request'] != planned_request(item['payload'], spec['provider'], spec['model']):
                raise ValueError('review_request_differs_from_plan')
            if (row['attempts'] != 1 or row['legal_validation'] is not False
                    or row['semantic_validation'] is not False):
                raise ValueError('review_attempt_or_validation_claim')
            identity = row['verified_identity']
            if identity['provider'] != spec['provider'] or identity['model'] != spec['model']:
                raise ValueError('review_verified_identity')
            if spec['provider'] == 'ollama':
                if (identity['local'] is not True or identity['price'] != 0
                        or identity['model_digest'] != '6114515d63c17436a7c0417d82820ac65ad643e2806c5a3c89cb62846436ed0b'):
                    raise ValueError('review_local_identity')
            else:
                price = identity['pricing']
                if (identity['local'] is not False or price['prompt_token_price'] != 0
                        or price['completion_token_price'] != 0 or price['currency'] != 'CR'
                        or price['free_until'] != '2026-12-01'
                        or row['usage']['credits_held_cr'] != '0.0000'
                        or row['usage']['routed_model'] != reviewer.EVREN_MODEL):
                    raise ValueError('review_free_route')
            # Fail closed rather than treating missing/timeout output as this
            # historical study's received-but-invalid response category.
            if 'response' not in row or 'raw_reply' not in row:
                raise ValueError('review_received_response_required')
            # An unsuccessful response remains evidence, never a passed judgment.
            if reviewer.reply_from(row['response'], spec['provider'], spec['model']) != row['raw_reply']:
                raise ValueError('review_raw_response_changed')
            if row['mode'] == 'unavailable':
                if row['checks'] is not None or not row['failure_code']:
                    raise ValueError('review_failure_counted_as_judgment')
                try:
                    reviewer.validate(row['raw_reply'], item['payload'])
                except ValueError as exc:
                    if str(exc) != row['failure_code']:
                        raise ValueError('review_failure_code_changed') from exc
                else:
                    raise ValueError('review_unexplained_failure')
            elif row['failure_code'] is not None:
                raise ValueError('review_success_with_failure')
            audited += 1
        positives = [r for r in reported['rows'] if r['variant'] == 'authored_supported']
        negatives = [r for r in reported['rows'] if r['variant'] == 'authored_error']
        observed = [r for r in reported['rows'] if r['variant'] == 'observed_model_draft']
        counts = {variant: {mode: sum(r['mode'] == mode for r in rows)
                           for mode in ('no_objection_reported', 'objection_reported', 'unavailable')}
                  for variant, rows in [('positive_controls', positives), ('error_controls', negatives),
                                        ('observed_drafts_no_gold', observed)]}
        breakdown.append({**spec, 'outcome_counts': counts,
            'mutated_field_verdicts': {verdict: sum(r['checks'] is not None and
                r['checks'][r['target_field']]['verdict'] == verdict for r in negatives)
                for verdict in reviewer.VERDICTS}})
    return {'audit_version': 'procurement_source_review_audit_v1',
            'plan_sha256': plan['plan_sha256'], 'records_audited': audited,
            'received_model_responses': audited,
            'all_requests_bound': True, 'all_raw_responses_bound': True,
            'generation_attempts': sum(a['generation_attempts'] for a in result['arms']),
            'retries': 0, 'repairs': 0, 'api_calls_by_audit': 0,
            'production_changed': False, 'semantic_validation': False, 'legal_validation': False,
            'arms': breakdown}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    value = audit(args.folder)
    study.write(args.output, value)
    print(json.dumps({k: v for k, v in value.items() if k != 'arms'}))


if __name__ == '__main__':
    main()
