"""Justification-correctness benchmark on every locked-test case.

For each case (all alerts plus every missed fraud) and each local model:

- ``free``      raw values + probability, one free paragraph
- ``grounded``  evidence pack + schema, first answer
- ``verified``  grounded + one verifier-guided repair turn

All arms are scored by the same verifier (``verify.py``). Results are
appended to JSONL so an interrupted run resumes where it stopped.

Run: ``python -m anomaly_focus.bench --model gemma4:12b-it-q4_K_M``
"""
import argparse
import json
from pathlib import Path

from .evidence import focus
from .justify import DEFAULT_MODEL, Ollama, explain, explain_free
from .model import REPORT_DIR, STATE_DIR
from .verify import summary_codes


def output_path(model):
    return STATE_DIR / 'bench' / (model.replace(':', '_').replace('/', '_') + '.jsonl')


def run(model=DEFAULT_MODEL, limit=None):
    f = focus()
    cases = f.queue(include_missed=True)
    if limit:
        cases = cases[:limit]
    path = output_path(model)
    path.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if path.exists():
        done = {json.loads(line)['case_id'] for line in path.read_text(encoding='utf-8').splitlines() if line.strip()}
    client = Ollama()
    digest = client.digest(model)
    cache = STATE_DIR / 'explanations'
    cache.mkdir(parents=True, exist_ok=True)
    try:
        for index, case in enumerate(cases, 1):
            if case['case_id'] in done:
                continue
            pack = f.pack(case['tx_id'])
            row = f.position[case['tx_id']]
            free = explain_free(pack, f.x[row], client, model)
            receipt = explain(pack, client, model, repair=True)
            receipt['model_digest'] = digest
            first = receipt['attempts'][0] if receipt['attempts'] else {}
            record = {
                'case_id': case['case_id'], 'tier': case['tier'], 'label': case['label'], 'model': model,
                'free': {'accepted': free['check']['accepted'], 'codes': summary_codes(free['check']['issues']),
                         'elapsed_seconds': free['elapsed_seconds'], 'text': free['text']},
                'grounded': {'accepted': bool(first.get('check', {}).get('accepted')),
                             'codes': summary_codes(first.get('check', {}).get('issues', [])),
                             'claims_total': first.get('check', {}).get('claims_total', 0),
                             'claims_supported': first.get('check', {}).get('claims_supported', 0),
                             'elapsed_seconds': first.get('elapsed_seconds'), 'error': first.get('error')},
                'verified': {'accepted': receipt['state'] == 'accepted', 'repaired': bool(receipt.get('repaired')),
                             'attempts': len(receipt['attempts']),
                             'codes': summary_codes(receipt.get('check', {}).get('issues', [])),
                             'claims_total': receipt.get('check', {}).get('claims_total', 0),
                             'claims_supported': receipt.get('check', {}).get('claims_supported', 0),
                             'elapsed_seconds': receipt['elapsed_seconds']},
            }
            with path.open('a', encoding='utf-8') as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + '\n')
            # Every model's receipts are kept for auditing; the default
            # model's also serve as the interface cache.
            folder = cache if model == DEFAULT_MODEL else STATE_DIR / 'receipts' / output_path(model).stem
            folder.mkdir(parents=True, exist_ok=True)
            receipt['free'] = {'text': free['text'], 'issues': free['check']['issues']}
            (folder / f"{case['case_id']}.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=1), encoding='utf-8')
            print(f"[{index}/{len(cases)}] {case['case_id']} free={record['free']['accepted']} "
                  f"grounded={record['grounded']['accepted']} verified={record['verified']['accepted']}", flush=True)
    finally:
        client.close()
    return summarize(model)


def summarize(model):
    rows = [json.loads(line) for line in output_path(model).read_text(encoding='utf-8').splitlines() if line.strip()]
    result = {'model': model, 'cases': len(rows)}
    for arm in ('free', 'grounded', 'verified'):
        accepted = sum(r[arm]['accepted'] for r in rows)
        codes = {}
        for r in rows:
            for code, count in r[arm]['codes'].items():
                codes[code] = codes.get(code, 0) + count
        drafts_with = {}
        for r in rows:
            for code in r[arm]['codes']:
                drafts_with[code] = drafts_with.get(code, 0) + 1
        times = sorted(r[arm]['elapsed_seconds'] for r in rows if r[arm].get('elapsed_seconds') is not None)
        entry = {'accepted': accepted, 'accepted_rate': accepted / len(rows) if rows else 0,
                 'issues': codes, 'drafts_with_issue': drafts_with,
                 'median_seconds': times[len(times) // 2] if times else None}
        if arm != 'free':
            total = sum(r[arm]['claims_total'] for r in rows); ok = sum(r[arm]['claims_supported'] for r in rows)
            entry.update(claims_total=total, claims_supported=ok, claim_support_rate=ok / total if total else 0)
        if arm == 'verified':
            entry['repaired'] = sum(r['verified']['repaired'] for r in rows)
        result[arm] = entry
    by_tier = {}
    for r in rows:
        tier = r['tier']
        slot = by_tier.setdefault(tier, {'cases': 0, 'free': 0, 'grounded': 0, 'verified': 0})
        slot['cases'] += 1
        for arm in ('free', 'grounded', 'verified'):
            slot[arm] += r[arm]['accepted']
    result['by_tier'] = by_tier
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model', default=DEFAULT_MODEL)
    parser.add_argument('--limit', type=int)
    parser.add_argument('--summary-only', action='store_true')
    args = parser.parse_args()
    result = summarize(args.model) if args.summary_only else run(args.model, args.limit)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    name = 'justification_' + args.model.replace(':', '_').replace('/', '_') + '.json'
    (REPORT_DIR / name).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
