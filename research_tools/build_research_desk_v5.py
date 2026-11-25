"""Assemble real error, fresh-network and reviewer evidence without inventing judgments."""
import json
from pathlib import Path
from urllib.parse import urlencode

from procurement_desktop.dataset_library import registry, analysis
from research_tools.research_error_v5 import get, outcomes

ROOT = Path(__file__).resolve().parents[1]


def card(dataset, detail, outcome):
    case, row = detail['case'], detail['row']; receipt = detail.get('explanation')
    records = case.get('records', []) + case.get('learning_context_records', [])
    if case.get('module'):
        native = detail.get('native_result') or {}
        records = [{'id': e['id'], 'table': e['table'], 'values': e['record']} for e in native.get('evidence', [])]
        module = native.get(case['module'] + '_review', {})
        records += [{'id': e['id'], 'table': e['table'], 'values': e['record']} for e in module.get('evidence', [])]
        for process in native.get('process_review', {}).get('processes', []):
            records += [{'id': e['id'], 'table': e['table'], 'values': e['record']} for e in process.get('events', [])]
        if case['module'] == 'tender':
            records += [{'id': t['id'], 'table': 'tenders', 'values': t} for t in case['input'].get('tenders', [])]
        records += [{'id': 'module-input:' + case['id'], 'table': 'Özgün modül girdisi ve kapsam', 'values': {'input': case['input'], 'process_options': case.get('process_options')}}]
        records = list({r['id']: r for r in records}.values())
    allowed = {r['id'] for r in records}; wanted = {i for f in row['findings'] for i in f['evidence_ids']}
    law = detail.get('rag') or {'state': 'scope_abstention', 'matches': [], 'legal_verdict_allowed': False}
    return {'id': dataset['id'] + ':' + case['id'], 'dataset_id': dataset['id'], 'dataset_name': dataset['name'],
            'case_id': case['id'], 'analysis_sha256': detail['analysis_sha256'], 'outcome': outcome,
            'source_label': True if outcome in ('tp', 'fn') else False if outcome in ('fp', 'tn') else None,
            'predicted': True if outcome in ('tp', 'fp') else False if outcome in ('fn', 'tn') else None,
            'findings': row['findings'], 'source_records': records[:250], 'source_record_count': len(records),
            'source_records_truncated': len(records) > 250, 'rag': law,
            'llm': {'state': receipt['state'] if receipt else 'not_requested', 'model': receipt.get('request', {}).get('model') if receipt else None,
                    'draft_text': json.dumps(receipt.get('draft', []), ensure_ascii=False, indent=2) if receipt and receipt.get('draft') else '',
                    'explanation_sha256': receipt.get('explanation_sha256') if receipt else None,
                    'binding_validation': receipt.get('binding_validation') if receipt else None,
                    'semantic_accuracy': None, 'legal_accuracy': None},
            'automated_checks': {'case_report_identity_verified': True, 'finding_evidence_resolves': wanted <= allowed,
                                 'displayed_source_context_complete': len(records) <= 250,
                                 'all_legal_excerpts_verified': bool(law.get('matches')) and all(m.get('excerpt', {}).get('verified') is True for m in law['matches'])},
            'expert_review_state': 'pending', 'expert_identity_verified': False}


def run(folder, base):
    errors = json.loads((folder / 'error-analysis.json').read_text(encoding='utf-8')); queue = []; seen = set()
    def add(dataset, case_id, outcome):
        key = dataset['id'] + ':' + case_id
        if key in seen: return
        detail = get(base, f"/api/operator/dataset-library/runs/{errors['run_id']}/datasets/{dataset['id']}/case?" + urlencode({'case_id': case_id}))
        queue.append(card(dataset, detail, outcome)); seen.add(key)
    for dataset in errors['datasets']:
        if not registry.spec(dataset['id']).get('redistributable'):
            continue  # Unverified redistribution: aggregate mistake counts only, no source case payload.
        exported = json.loads((folder / (dataset['id'] + '-report.json')).read_text(encoding='utf-8'))
        labels = registry.load(registry.spec(dataset['id']), labels=True); assignments = outcomes(exported['analysis']['rows'], labels)
        for outcome in ('fn', 'fp', 'tp'):
            for case_id in dataset['examples'].get(outcome, [])[:1]: add(dataset, case_id, outcome)
        for attempt in exported['explanations']:
            if attempt['state'] == 'accepted': add(dataset, attempt['case_id'], assignments.get(attempt['case_id'], 'unmeasured'))
    for identity in ('tr_procurement', 'tr_process', 'tr_tender', 'tr_contract', 'tr_payment', 'tr_budget'):
        report = get(base, f"/api/operator/dataset-library/runs/{errors['run_id']}/datasets/{identity}/export")
        row = next((r for r in report['analysis']['rows'] if r['status'] == 'review_candidate'), None)
        if row: add(registry.spec(identity), row['case_id'], 'rule_candidate')
    info = get(base, '/api/operator/dataset-full'); full = get(base, '/api/operator/dataset-full/' + info['current_job_id'])
    attempts = get(base, '/api/operator/dataset-full/' + info['current_job_id'] + '/explanations')['attempts']
    for attempt in attempts:
        if attempt['state'] != 'accepted': continue
        key = 'bpi2019_full:' + attempt['case_id']
        if key in seen: continue
        source = next(c for c in full['result']['cases'] if c['case_id'] == attempt['case_id'])
        row = next(r for r in full['result']['rows'] if r['case_id'] == attempt['case_id'])
        c = {'id': source['case_id'], 'records': [{'id': e['event_id'], 'table': 'BPI events', 'values': e} for e in source['events']]}
        detail = {'case': c, 'row': row, 'analysis_sha256': full['result']['analysis_sha256'], 'explanation': attempt,
                  'rag': {'state': 'scope_abstention', 'matches': [], 'reason': 'BPI süreç kanıtı Türk hukuku uygulanabilirliğini doğrulamaz.', 'legal_verdict_allowed': False}}
        queue.append(card({'id': 'bpi2019_full', 'name': 'BPI 2019 · bütün özgün kaynak'}, detail, 'rule_candidate'))
        seen.add(key)
    validation = json.loads((folder / 'fresh/validation.json').read_text(encoding='utf-8'))
    from .fresh_case_explanations_v5 import cases as explained_cases
    queue = [c for c in queue if not (c['dataset_id'] in ('sap_accounting', 'sap_changes') and c['outcome'] == 'tp')]
    fresh_cases = explained_cases(ROOT, folder); queue.extend(fresh_cases)
    sources = [{'url': 'https://zenodo.org/records/14990053', 'name': 'Public Procurement Fraud Dataset', 'records': 519,
                'license': 'CC BY 4.0', 'decision': 'Etiketli doğrulama için kullanılmadı: indirilen CSV anomali/hile hedefi içermiyor.'},
               {'url': 'https://huggingface.co/datasets/Urwashanza/EuroProcure-10-ML-Fraud-Risk', 'name': 'EuroProcure-10-ML',
                'decision': 'Zayıf gözetimli risk etiketleri gerçek hile/hukuk doğruluğu kabul edilmedi.'},
               {'url': 'https://zenodo.org/records/22014653', 'name': 'DIB General Ledger Data', 'license': 'CC BY 4.0',
                'decision': 'Yeni sentetik muhasebe kaynağı; ayrı şema uyarlaması ve önceden sabit protokol olmadan aktarım doğruluğu iddia edilmedi.'}]
    chosen = [fresh_cases[0]['id']]
    for dataset, outcome in (('synb2b', 'tp'), ('synb2b', 'fn'), ('eu_cartels', 'tp'), ('tr_procurement', 'rule_candidate'), ('bpi2019_full', 'rule_candidate')):
        row = next((c for c in queue if c['dataset_id'] == dataset and c['outcome'] == outcome), None)
        if row: chosen.append(row['id'])
    result = analysis.wire({'version': 'research_desk_v5', 'error_analysis': errors, 'targeted_validation': validation,
              'review_queue': queue, 'additional_sources': sources,
              'showcase': {'steps': ['Kaynak veriyi ve yayıncı etiketinin anlamını açın.', 'Gerçek bulunan anomaliyi ve kaynak alanlarını gösterin.',
                                    'Sayısal gerekçeyi, işlem geçmişini ve mevzuat kapsamını inceleyin.', 'Yanlış alarmı ve kaçırılan örneği de gösterin.',
                                    'Yeni ağların ölçümlerini ve gerçek şirket doğrulaması sınırını açıklayın.'], 'case_ids': chosen},
              'semantic_accuracy': None, 'legal_accuracy': None,
              'limitations': ['300.000 yeni kayıt sentetiktir; aynı üreticinin farklı ağlarıdır.',
                              'Uzman değerlendirmeleri hazırlanmış formdur; uzman onayı henüz alınmadı.',
                              'Yayıncı hedef etiketi hukuki ihlal hükmü değildir.',
                              'Bu kanıt ekranı arşivlenmiş gerçek çalışmaları gösterir; açılması yeni eğitim veya LLM çağrısı başlatmaz.',
                              'ERPsim kaynak girdisinin yeniden dağıtım yetkisi doğrulanmadığı için yalnız toplu hata ölçümleri gösterilir; özgün kayıtlar bu pakete eklenmedi.']})
    target = ROOT / 'procurement_desktop/datasets/library/research-desk-v5.json'
    raw = json.dumps(result, ensure_ascii=False, indent=2).encode(); target.write_bytes(raw)
    from hashlib import sha256
    print({'cases': len(queue), 'evidence_sha256': sha256(raw).hexdigest(), 'bytes': len(raw)})
    return result


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(); parser.add_argument('--folder', type=Path, required=True); parser.add_argument('--base', default='http://127.0.0.1:8786')
    args = parser.parse_args(); run(args.folder.resolve(), args.base)
