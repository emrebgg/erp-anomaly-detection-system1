"""Record actual local model selection and scope/date counterexamples for V6."""
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from procurement_desktop.app import local_model_client
from procurement_desktop.reasoning import reason
from procurement_legal.corpus import Corpus
from procurement_legal.engine import analyze
from procurement_legal.schemas import ReviewRequest
from procurement_reasoning.core import packet, floor, validate_dossier

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'output/goal-continuation/v6-live'


def main():
    OUT.mkdir(exist_ok=False)
    corpus = Corpus()
    cases = []
    for name in ('payment_excess', 'acceptance_missing'):
        data = json.loads((ROOT/f'output/goal-continuation/budget-live-{name}.json').read_text(encoding='utf-8'))['input']
        data['context']['data_origin'] = 'synthetic_demo'
        cases.append({'id': name, 'input': data, 'expect_public_loss_offered': True, 'expect_posts': 1})
    base = cases[0]['input']
    for name, context in [('unknown_budget', {'budget_scope': 'unknown'}),
                          ('private_hospital', {'institution_type': 'private_hospital', 'budget_scope': 'exempt'})]:
        data = deepcopy(base); data['context'].update(context)
        cases.append({'id': name, 'input': data, 'expect_public_loss_offered': False, 'expect_posts': 0})
    data = deepcopy(base)
    data['invoices'][0]['date'] = '2026-11-04'
    for i, p in enumerate(data['payments']): p['date'] = f'2026-11-{5+i:02d}'
    data['context']['audit_date'] = '2026-11-06'
    cases.append({'id': 'beyond_verified_date', 'input': data, 'expect_public_loss_offered': False, 'expect_posts': 0})
    data = deepcopy(base); data['invoices'][0]['date'] = '2007-05-01'
    for i, p in enumerate(data['payments']): p['date'] = f'2007-05-{2+i:02d}'
    cases.append({'id': 'before_m71_definition', 'input': data, 'expect_public_loss_offered': False, 'expect_posts': 1})
    raw = json.dumps({'created_at': datetime.now(timezone.utc).isoformat(), 'cases': cases,
                      'legal_accuracy_measurement': False}, ensure_ascii=False, indent=2).encode()
    (OUT/'plan.json').write_bytes(raw)
    rows = []
    for case in cases:
        requests = []
        class Recorded:
            def __init__(self, settings): self.client = local_model_client(settings)
            def verify_free(self): return self.client.verify_free()
            def close(self): self.client.close()
            def request(self, method, path, **kwargs):
                record = {'method': method, 'path': path, 'body': kwargs.get('json')}; requests.append(record)
                record['response'] = self.client.request(method, path, **kwargs)
                return record['response']
        result = analyze(ReviewRequest.model_validate(case['input']), corpus=corpus)
        payload = packet(floor(result))
        offered = any(a['source_id'] == 'TR-5018-71' for e in payload['entries'] for a in e['arguments'])
        assert offered == case['expect_public_loss_offered'], case['id']
        dossier = reason(result, 'ollama', Recorded); validate_dossier(dossier, result)
        record = {**case, 'result': result, 'dossier': dossier, 'model_requests': requests}
        (OUT/(case['id']+'.json')).write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
        assert len(requests) == case['expect_posts'], case['id']
        assert dossier['mode'] == ('llm_selection' if requests else 'no_eligible_basis'), case['id']
        row = {'id': case['id'], 'mode': dossier['mode'], 'posts': len(requests),
               'm71_offered': offered, 'selected_arguments': [id for e in dossier['entries'] for id in (e.get('selection') or {}).get('argument_ids', [])],
               'model_digest': (dossier.get('telemetry') or {}).get('model_digest'), 'engine_sha256': result['engine_sha256']}
        rows.append(row); print(json.dumps(row), flush=True)
    report = {'passed': True, 'plan_sha256': sha256(raw).hexdigest(), 'cases': rows,
              'actual_posts': sum(r['posts'] for r in rows), 'independent_legal_accuracy': False}
    (OUT/'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')


if __name__ == '__main__': main()
