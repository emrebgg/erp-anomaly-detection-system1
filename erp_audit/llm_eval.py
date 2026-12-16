"""Batch check of local-LLM legal rationales on locked-test ledgers.

Selection is fixed before any reply is seen: for each ledger, the first ``PER``
alerts of every type in alert-id order (duplicates split into exact-number and
model-candidate). Every attempt goes through the unchanged V3 validator; the
report counts accepted and rejected drafts with the validator's failure code.

    python -m erp_audit.llm_eval [--seeds 901 902] [--per 3]
"""
import argparse
import json
import time
from pathlib import Path

from .detect import TYPES
from .service import Manager, explain, find_alert, sample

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


def main(seeds, per):
    manager = Manager()
    rows = []
    for seed in seeds:
        run = manager.start(sample(seed), {'kind': 'sample', 'seed': seed})
        while run.snapshot()['state'] == 'running':
            time.sleep(0.2)
        snap = run.snapshot()
        if snap['state'] != 'done':
            raise SystemExit(snap['error'])
        for group, ids in pick(snap['result']['alerts'], per).items():
            for aid in ids:
                alert = find_alert(run, aid)
                started = time.time()
                attempt = explain(manager, run, alert, _client())
                row = {'seed': seed, 'alert': aid, 'group': group, 'status': attempt['status'],
                       'failure_code': attempt.get('failure_code'), 'seconds': round(time.time() - started, 1),
                       'model': (attempt.get('model_identity') or {}).get('model'),
                       'sources': [r['source_id'] for r in alert['engine'].get('legal_references', [])],
                       'output': attempt.get('output'),
                       # supplementary surface warnings on accepted drafts (erp_audit.prose_audit), never a rejection
                       'text_warnings': [w['code'] for w in (attempt.get('text_audit') or {}).get('warnings', [])]}
                rows.append(row)
                print(json.dumps({k: row[k] for k in ('seed', 'alert', 'group', 'status', 'failure_code', 'seconds')}),
                      flush=True)
                _write(rows, seeds, per)
    _write(rows, seeds, per)


def _write(rows, seeds, per):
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
              'validator': 'procurement_rag.rationales_v3 (unchanged)', 'text_audit': 'erp_audit.prose_audit (warnings only)', 'legal_validation': False,
              'groups': groups, 'attempts': len(rows), 'accepted': sum(r['status'] == 'llm_draft' for r in rows),
              'types': list(TYPES), 'rows': rows}
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--seeds', type=int, nargs='+', default=[901, 902])
    parser.add_argument('--per', type=int, default=3)
    args = parser.parse_args()
    main(args.seeds, args.per)
