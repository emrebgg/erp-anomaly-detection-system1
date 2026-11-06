"""Verify frozen smoke artifacts and publish only credential-free aggregate evidence."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import statistics

from payables_system2.protocol import digest
from procurement_reasoning import drafts
from .procurement_model_selection import check_reply, safe_error


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def summarize_phase(folder):
    folder = Path(folder)
    plan = read(folder / 'plan.json')
    expected = plan.pop('plan_sha256')
    if digest(plan) != expected or digest(plan['cases']) != plan['cases_sha256']:
        raise ValueError('plan_integrity')
    for file, field in [('runner-frozen.py', 'runner_sha256'), ('drafts-frozen.py', 'draft_policy_sha256')]:
        if sha256((folder / file).read_bytes()).hexdigest() != plan[field]:
            raise ValueError('frozen_source_integrity')
    historical_policy = drafts.policy_hash() != plan['draft_policy_sha256']
    summary = {'name': folder.name, 'plan_sha256': expected, 'case_count': len(plan['cases']), 'arms': []}
    all_rows = []
    for arm in plan['arms']:
        location = folder / (arm['provider'] + '-' + arm['model'].replace(':', '-'))
        rows = []
        archived_checks = []
        for case in plan['cases']:
            if digest(case['context']) != case['context_sha256']:
                raise ValueError('context_integrity')
            file = location / (case['id'] + '.json')
            if not file.exists():
                continue
            raw = file.read_bytes()
            result = json.loads(raw)
            if (result['plan_sha256'] != expected or result['context_sha256'] != case['context_sha256']
                    or result['case_id'] != case['id'] or result['provider'] != arm['provider']
                    or result['model'] != arm['model']
                    or digest(result['request']) != result['request_sha256']):
                raise ValueError('call_integrity')
            row = {k: result.get(k) for k in ('case_id', 'provider', 'model', 'attempts',
                                             'mechanical_pass', 'failure_code', 'elapsed_seconds')}
            row.update(raw_sha256=sha256(raw).hexdigest(), phase=folder.name, secondary_mechanical_pass=False)
            data = result.get('response', {})
            row['returned_model'] = data.get('model')
            row['local_model_digest'] = result.get('verified_identity', {}).get('model_digest')
            row['runtime_version'] = result.get('runner_version', {}).get('version')
            if arm['provider'] == 'evren':
                row['credits_held_cr'] = (data.get('usage') or {}).get('evren', {}).get('credits_held_cr')
            else:
                row['output_tokens'] = data.get('eval_count')
                duration = data.get('eval_duration', 0)
                row['output_tokens_per_second'] = round(data.get('eval_count', 0) * 1e9 / duration, 2) if duration else None
            try:
                if not data:
                    raise ValueError(result.get('failure_code', 'no_response'))
                prose = check_reply(data, result['provider'], result['model'], case['context'],
                                    validator=(lambda raw, context: raw) if historical_policy else None)
                if historical_policy:
                    archived_checks.append((row, {'raw': prose, 'context': case['context']}))
                else:
                    row['secondary_mechanical_pass'] = True
            except Exception as exc:
                row['secondary_failure_code'] = safe_error(exc)
            rows.append(row)
        if archived_checks:
            from .frozen_draft_policy import validate_many
            decisions = validate_many([c for _, c in archived_checks], plan['draft_policy_sha256'])
            for (row, _), decision in zip(archived_checks, decisions):
                row['secondary_mechanical_pass'] = decision['valid']
                if not decision['valid']:
                    row['secondary_failure_code'] = decision['failure_code']
        stats = {**arm, 'planned': len(plan['cases']), 'recorded': len(rows),
                 'original_mechanical_pass': sum(bool(r['mechanical_pass']) for r in rows),
                 'secondary_mechanical_pass': sum(r['secondary_mechanical_pass'] for r in rows)}
        elapsed = [r['elapsed_seconds'] for r in rows if isinstance(r.get('elapsed_seconds'), (int, float))]
        if elapsed:
            stats['median_seconds_all_attempts'] = round(statistics.median(elapsed), 3)
        if arm['provider'] == 'ollama' and len(rows) > 1:
            stats['first_seconds'] = rows[0]['elapsed_seconds']
            stats['median_seconds_after_first'] = round(statistics.median(r['elapsed_seconds'] for r in rows[1:]), 3)
            rates = [r['output_tokens_per_second'] for r in rows[1:] if r['output_tokens_per_second'] is not None]
            if rates:
                stats['median_output_tokens_per_second_after_first'] = round(statistics.median(rates), 2)
        summary['arms'].append(stats)
        all_rows.extend(rows)
    return summary, all_rows


def report(root):
    out = {
        'scope': 'Staged, single-trial synthetic grounded rewriting smoke. '
                 'Unexecuted planned combinations are not counted as observations. '
                 'No independent accuracy, statistical superiority, or automatic production promotion.',
        'secondary_analysis': 'Explicit gateway route normalization is a later offline recheck. '
                              'It does not replace original failures, repair prose, or generate new answers.',
        'semantic_validation': False, 'legal_validation': False, 'phases': [], 'calls': [],
    }
    for file in sorted(Path(root).glob('study*/plan.json')):
        summary, rows = summarize_phase(file.parent)
        out['phases'].append(summary)
        out['calls'].extend(rows)
    if not out['phases']:
        raise ValueError('no_phases')
    out['recorded_generation_attempts'] = sum(r['attempts'] for r in out['calls'])
    out['response_records'] = sum(r.get('returned_model') is not None for r in out['calls'])
    out['reporter_sha256'] = sha256(Path(__file__).read_bytes()).hexdigest()
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    value = report(args.root)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'attempts': value['recorded_generation_attempts'], 'responses': value['response_records']}))


if __name__ == '__main__':
    main()
