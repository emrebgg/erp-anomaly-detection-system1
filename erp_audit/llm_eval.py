"""Batch check of local-LLM legal rationales on locked-test ledgers.

Selection is fixed before any reply is seen: for each ledger, the first ``PER``
alerts of every type in alert-id order (duplicates split into exact-number and
model-candidate). Every attempt goes through the unchanged V3 validator; the
report counts accepted and rejected drafts with the validator's failure code.

    python -m erp_audit.llm_eval [--seeds 901 902] [--per 3] [--out llm_rationales.json] [--prompt v3]

Seeds outside the screen's sample list are generated directly (same generator).
"""
import argparse
import json
import time
from pathlib import Path

from .detect import TYPES
from .rationale import PROMPTS
from .service import Manager, explain, find_alert
from .synth import generate

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs/benchmarks/erp_audit_v1/llm_rationales.json'


def _client():
    from procurement_desktop.app import local_model_client
    return local_model_client


def pick(alerts, per):
    groups = {}
    for a in sorted(alerts, key=lambda a: a['id']):
        key = a['type'] if a['type'] != 'duplicate_invoice' else f"duplicate_invoice:{a['method']}"
        if len(groups.setdefault(key, [])) < per:
            groups[key].append(a['id'])
    return groups


PROVIDER_FAILURES = ('provider_unavailable', 'provider_error')
PROVIDER_RETRIES = 5
PROVIDER_WAIT = 20  # seconds; a cold local model can take a minute to load


class ProviderDown(SystemExit):
    pass


def attempt_with_provider(call, retries=PROVIDER_RETRIES, wait=PROVIDER_WAIT, sleep=time.sleep):
    """Retry only when the local model was not reached; a model reply is never retried.

    If the model stays unreachable the batch stops instead of recording an infrastructure
    failure as a prompt result (comparison 3 lost 14 drafts to a model still loading).
    """
    for n in range(retries + 1):
        attempt = call()
        if attempt.get('failure_code') not in PROVIDER_FAILURES and attempt['status'] != 'provider_unavailable':
            return attempt, n
        if n < retries:
            sleep(wait)
    raise ProviderDown('Local model unreachable; batch stopped, partial file must not be used for a decision.')


def main(seeds, per, out=OUT, prompt='v3'):
    manager = Manager()
    rows = []
    for seed in seeds:
        run = manager.start(generate(seed), {'kind': 'sample', 'seed': seed})
        while run.snapshot()['state'] == 'running':
            time.sleep(0.2)
        snap = run.snapshot()
        if snap['state'] != 'done':
            raise SystemExit(snap['error'])
        for group, ids in pick(snap['result']['alerts'], per).items():
            for aid in ids:
                alert = find_alert(run, aid)
                started = time.time()
                attempt, retries = attempt_with_provider(lambda: explain(manager, run, alert, _client(), prompt=prompt))
                row = {'seed': seed, 'alert': aid, 'group': group, 'status': attempt['status'], 'provider_retries': retries,
                       'failure_code': attempt.get('failure_code'), 'seconds': round(time.time() - started, 1),
                       'model': (attempt.get('model_identity') or {}).get('model'),
                       'sources': [r['source_id'] for r in alert['engine'].get('legal_references', [])],
                       'output': attempt.get('output'), 'lint': attempt.get('lint', []),
                       # supplementary surface warnings on accepted drafts (erp_audit.prose_audit), never a rejection
                       'text_warnings': [w['code'] for w in (attempt.get('text_audit') or {}).get('warnings', [])]}
                rows.append(row)
                print(json.dumps({k: row[k] for k in ('seed', 'alert', 'group', 'status', 'failure_code', 'seconds')}),
                      flush=True)
                _write(rows, seeds, per, out, prompt)
    _write(rows, seeds, per, out, prompt)


def _write(rows, seeds, per, out=OUT, prompt='v3'):
    groups = {}
    for r in rows:
        g = groups.setdefault(r['group'], {'attempts': 0, 'accepted': 0, 'failures': {}})
        g['attempts'] += 1
        if r['status'] == 'llm_draft':
            g['accepted'] += 1
            if r.get('text_warnings'):
                g['flagged_by_text_audit'] = g.get('flagged_by_text_audit', 0) + 1
        elif r['failure_code']:
            g['failures'][r['failure_code']] = g['failures'].get(r['failure_code'], 0) + 1
    report = {'seeds': seeds, 'per_group': per, 'selection': 'first alerts by id per type, fixed before generation',
              'validator': 'procurement_rag.rationales_v3 (unchanged)', 'prompt': prompt,
              'text_audit': 'erp_audit.prose_audit (warnings only)', 'legal_validation': False,
              'groups': groups, 'attempts': len(rows), 'accepted': sum(r['status'] == 'llm_draft' for r in rows),
              'types': list(TYPES), 'rows': rows,
              'lint': {'drafts_with_warnings': sum(bool(r.get('lint')) for r in rows if r['status'] == 'llm_draft'),
                       'codes': _lint_codes(rows)}}
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')


def _lint_codes(rows):
    codes = {}
    for r in rows:
        for w in r.get('lint') or []:
            codes[w['code']] = codes.get(w['code'], 0) + 1
    return codes


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--seeds', type=int, nargs='+', default=[901, 902])
    parser.add_argument('--per', type=int, default=3)
    parser.add_argument('--out', default=OUT.name, help='file name under docs/benchmarks/erp_audit_v1')
    parser.add_argument('--prompt', default='v3', choices=sorted(PROMPTS))
    args = parser.parse_args()
    target = OUT.parent / Path(args.out).name
    if target.exists():
        raise SystemExit(f'{target.name} exists; choose a new --out (batches are never overwritten).')
    main(args.seeds, args.per, target, args.prompt)
