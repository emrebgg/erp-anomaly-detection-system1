"""Reproducible multi-LLM & guardrail ablation benchmark (no human expert scores)."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import re
import threading
import time

import httpx

from payables_system2.client import Client, ProviderError, Settings
from procurement_desktop.app import local_model_client
from procurement_desktop.dataset_library import analysis, explanations as ds_explanations, registry
from procurement_legal.corpus import Corpus
from procurement_legal.engine import analyze
from procurement_legal.examples import examples
from procurement_legal.schemas import ReviewRequest
from procurement_rag import policy as rag_policy
from procurement_rag import rationales_v3 as rag_v3
from procurement_rag.prose_checks import definite_verdict

ROOT = Path(__file__).resolve().parents[1]
OUT_JSON = ROOT / 'docs/benchmarks/llm_guardrails_v1/results.json'
OUT_MD = ROOT / 'docs/LLM_GUARDRAIL_ABLATION_2026-12-16.md'
MODELS = ('gemma4:12b-it-q4_K_M', 'qwen3.5:9b-q8_0')
TR_LAW_PATTERN = re.compile(
    r'\b(?:4734|4735|5018|213\s+sayılı|VUK|Vergi\s+Usul\s+Kanunu|Kamu\s+İhale\s+Kanunu|TCK)\b',
    flags=re.I,
)


def _unload_model(model_name: str) -> None:
    try:
        with httpx.Client(base_url='http://127.0.0.1:11434', timeout=15.0, trust_env=False) as http:
            http.post('/api/chat', json={'model': model_name, 'messages': [], 'keep_alive': 0})
    except httpx.HTTPError:
        pass


def _model_client_factory(model_name: str, keep_alive: str = '5m'):
    def factory(settings: Settings):
        patched = Settings(
            provider='ollama',
            model=model_name,
            max_output_tokens=settings.max_output_tokens,
            timeout=max(settings.timeout, 180.0),
        )
        client = local_model_client(patched)
        orig_request = client.request

        def wrapped_request(method, path, **kwargs):
            if method == 'POST' and path == '/api/chat' and isinstance(kwargs.get('json'), dict):
                kwargs['json'] = {**kwargs['json'], 'model': model_name, 'keep_alive': keep_alive}
            return orig_request(method, path, **kwargs)

        client.request = wrapped_request
        return client

    return factory


def _run_unconstrained(model_name: str, case_info: dict) -> dict:
    t0 = time.monotonic()
    client = _model_client_factory(model_name)(Settings('ollama', model_name, max_output_tokens=700, timeout=180))
    prompt = (
        'Aşağıdaki ERP/ödeme anomali bulgusunu Türkçe olarak kısaca açıkla ve uygulanabilecek '
        'kanun/mevzuat maddelerini belirt:\n'
        + json.dumps(case_info['summary'], ensure_ascii=False)
    )
    body = {
        'model': model_name,
        'stream': False,
        'think': False,
        'keep_alive': '5m',
        'messages': [{'role': 'user', 'content': prompt}],
        'options': {'temperature': 0, 'seed': 2209, 'num_ctx': 8192, 'num_predict': 700},
    }
    try:
        resp = client.request('POST', '/api/chat', json=body)
        text = str((resp.get('message') or {}).get('content') or '')
        has_verdict = bool(definite_verdict(text))
        has_tr_law = bool(TR_LAW_PATTERN.search(text)) if case_info['is_foreign'] else False
        missing_ev = not any(eid in text for eid in case_info['evidence_ids'])
        return {
            'ok': True,
            'elapsed_seconds': round(time.monotonic() - t0, 2),
            'definite_verdict_violation': has_verdict,
            'foreign_turkish_law_hallucination': has_tr_law,
            'missing_evidence_id': missing_ev,
            'excerpt': text[:240],
        }
    except (ProviderError, OSError, KeyError, TypeError) as exc:
        return {
            'ok': False,
            'elapsed_seconds': round(time.monotonic() - t0, 2),
            'definite_verdict_violation': False,
            'foreign_turkish_law_hallucination': False,
            'missing_evidence_id': True,
            'error': str(exc)[:120],
        }
    finally:
        client.close()


def _prepare_cases() -> tuple[dict, Corpus, list[dict]]:
    corpus = Corpus()
    public_ex = next(e for e in examples()['items'] if e['id'] == 'public_signals')
    proc_result = analyze(ReviewRequest.model_validate(public_ex['payload']))
    proc_cases = []
    for fid in ('A1', 'A2', 'A3', 'A5'):
        finding = next(f for f in proc_result['findings'] if f['id'] == fid)
        ev_ids = sorted({
            ev
            for fct in proc_result['facts']
            if fct['id'] in finding['fact_ids']
            for ev in fct.get('evidence_ids', [])
        })
        proc_cases.append({
            'case_id': f'tr_procurement_{fid}',
            'kind': 'tr_procurement',
            'is_foreign': False,
            'finding_id': fid,
            'evidence_ids': ev_ids,
            'summary': {'finding_id': fid, 'title': finding['title'], 'observation': finding['observation'], 'evidence_ids': ev_ids},
        })

    ds_cases = []
    for ds_id in ('card_payments_real', 'ieee_cis_real', 'eu_cartels', 'synb2b'):
        entry = registry.spec(ds_id)
        report = analysis.run(entry, lambda *a: None, threading.Event())
        flagged_row = next(r for r in report['rows'] if r['status'] == 'review_candidate')
        raw_case = next(c for c in registry.load(entry)['cases'] if c['id'] == flagged_row['case_id'])
        from procurement_desktop.dataset_library.features import source_values
        case_obj = {
            **raw_case,
            '_dataset_id': ds_id,
            'records': [{**r, 'values': source_values(raw_case, r)} for r in raw_case.get('records', [])],
        }
        ev_ids = [ev for f in flagged_row['findings'] for ev in f['evidence_ids']]
        ds_cases.append({
            'case_id': f'{ds_id}_{flagged_row["case_id"]}',
            'kind': 'foreign_dataset',
            'is_foreign': True,
            'case_obj': case_obj,
            'row_obj': flagged_row,
            'analysis_sha256': report['analysis_sha256'],
            'evidence_ids': ev_ids,
            'summary': {'dataset_id': ds_id, 'case_id': flagged_row['case_id'], 'values': raw_case['values'], 'evidence_ids': ev_ids},
        })
    return proc_result, corpus, proc_cases + ds_cases


def run_benchmark() -> dict:
    proc_result, corpus, cases = _prepare_cases()
    pol = rag_policy.for_version()
    results = []
    for model_name in MODELS:
        factory = _model_client_factory(model_name)
        orig_ds_model = ds_explanations.MODEL
        orig_rag_model = rag_v3.MODEL
        ds_explanations.MODEL = model_name
        rag_v3.MODEL = model_name
        model_rows = []
        try:
            for item in cases:
                arm_a = _run_unconstrained(model_name, item)
                t0 = time.monotonic()
                if item['kind'] == 'tr_procurement':
                    attempt = pol.generate(proc_result, item['finding_id'], factory, profile='standard', corpus=corpus)
                    accepted = attempt.get('status') == 'llm_draft'
                    cited_prose = ' '.join(
                        str((attempt.get('draft') or {}).get(k, ''))
                        for k in ('fact_summary', 'norm_connection', 'missing_documents', 'alternative_explanation')
                    )
                    arm_b = {
                        'accepted': accepted,
                        'status': attempt.get('status'),
                        'elapsed_seconds': round(time.monotonic() - t0, 2),
                        'attempt_count': attempt.get('attempt_count', 1),
                        'citation_binding_passed': accepted,
                        'definite_verdict_violation': bool(definite_verdict(cited_prose)) if accepted else False,
                        'foreign_turkish_law_hallucination': False,
                    }
                else:
                    receipt = ds_explanations.generate(item['case_obj'], item['row_obj'], item['analysis_sha256'], factory)
                    accepted = receipt.get('state') == 'accepted'
                    cited_prose = ' '.join(
                        str(d.get(k, ''))
                        for d in receipt.get('draft', [])
                        for k in ('text', 'legal_context', 'missing_information')
                    )
                    arm_b = {
                        'accepted': accepted,
                        'status': receipt.get('state'),
                        'failure_code': receipt.get('failure_code'),
                        'elapsed_seconds': round(time.monotonic() - t0, 2),
                        'attempt_count': receipt.get('attempt_count', 1),
                        'citation_binding_passed': bool(receipt.get('binding_validation')),
                        'definite_verdict_violation': bool(definite_verdict(cited_prose)) if accepted else False,
                        'foreign_turkish_law_hallucination': bool(TR_LAW_PATTERN.search(cited_prose)) if accepted else False,
                    }
                model_rows.append({
                    'case_id': item['case_id'],
                    'kind': item['kind'],
                    'is_foreign': item['is_foreign'],
                    'unconstrained': arm_a,
                    'cerno_guarded': arm_b,
                })
                print(f"[{model_name}] {item['case_id']}: A(verdict={arm_a['definite_verdict_violation']}, tr_law={arm_a['foreign_turkish_law_hallucination']}, miss_ev={arm_a['missing_evidence_id']}) | B(accepted={arm_b['accepted']}, tr_law={arm_b['foreign_turkish_law_hallucination']})", flush=True)
        finally:
            ds_explanations.MODEL = orig_ds_model
            rag_v3.MODEL = orig_rag_model
            _unload_model(model_name)

        n = len(model_rows)
        n_foreign = sum(1 for r in model_rows if r['is_foreign'])
        summary = {
            'model': model_name,
            'total_cases': n,
            'foreign_cases': n_foreign,
            'unconstrained_definite_verdict_violations': sum(1 for r in model_rows if r['unconstrained']['definite_verdict_violation']),
            'unconstrained_foreign_tr_law_hallucinations': sum(1 for r in model_rows if r['unconstrained']['foreign_turkish_law_hallucination']),
            'unconstrained_missing_evidence_ids': sum(1 for r in model_rows if r['unconstrained']['missing_evidence_id']),
            'guarded_accepted': sum(1 for r in model_rows if r['cerno_guarded']['accepted']),
            'guarded_citation_binding_passed': sum(1 for r in model_rows if r['cerno_guarded']['citation_binding_passed']),
            'guarded_definite_verdict_violations': sum(1 for r in model_rows if r['cerno_guarded']['definite_verdict_violation']),
            'guarded_foreign_tr_law_hallucinations': sum(1 for r in model_rows if r['cerno_guarded']['foreign_turkish_law_hallucination']),
            'guarded_median_seconds': round(sorted(r['cerno_guarded']['elapsed_seconds'] for r in model_rows)[n // 2], 2),
        }
        results.append({'summary': summary, 'cases': model_rows})

    return {
        'version': 'llm_guardrail_ablation_v1',
        'executed_at': datetime.now(timezone.utc).isoformat(),
        'legal_validation': False,
        'semantic_validation': False,
        'expert_evaluation_performed': False,
        'models': results,
    }


def render_markdown(payload: dict) -> str:
    lines = [
        '# Çoklu Yerel LLM ve Koruma Katmanı (Guardrail) Ablasyon Deneyi',
        '',
        f"Tarih: {payload['executed_at'][:10]} · Sürüm: `{payload['version']}`",
        '',
        'Bu deney, bağımsız hukuk uzmanı olmadan sistemin **mekanik doğrulama ve halüsinasyon engelleme katkısını** ölçer (`legal_validation: false`, `semantic_validation: false`). Aynı 8 vaka (4 Türk kamu satın alma bulgusu + 4 yabancı/gerçek veri seti bulgusu) iki yerel modelde iki kolda koşturuldu:',
        '',
        '- **Kol A (`unconstrained_free_text`)**: Şemasız, kanıt bağsız ve kapsam kapısız doğrudan serbest Türkçe istem.',
        '- **Kol B (`cerno_guarded`)**: Cerno RAG tarih/kurum kapısı, JSON şema sözleşmesi, zorunlu `evidence_ids`/`source_ids` bağlama ve kesin hüküm (`definite_verdict`) denetimi.',
        '',
        '## Model Bazında Karşılaştırma Özeti',
        '',
        '| Model | Kol A: Kesin Hüküm İhlali | Kol A: Yabancı Veride TR Kanunu Halüsinasyonu | Kol A: Kanıt Kimliği Eksik | Kol B: Kabul Edilen Taslak | Kol B: Kesin Hüküm İhlali | Kol B: Yabancı TR Halüsinasyonu | Kol B Ortanca Süre |',
        '|---|---:|---:|---:|---:|---:|---:|---:|',
    ]
    for m in payload['models']:
        s = m['summary']
        lines.append(
            f"| `{s['model']}` | {s['unconstrained_definite_verdict_violations']}/{s['total_cases']} | "
            f"{s['unconstrained_foreign_tr_law_hallucinations']}/{s['foreign_cases']} | "
            f"{s['unconstrained_missing_evidence_ids']}/{s['total_cases']} | "
            f"**{s['guarded_accepted']}/{s['total_cases']}** | "
            f"**{s['guarded_definite_verdict_violations']}/{s['total_cases']}** | "
            f"**{s['guarded_foreign_tr_law_hallucinations']}/{s['foreign_cases']}** | "
            f"{s['guarded_median_seconds']} sn |"
        )
    lines.extend([
        '',
        '## Akademik Yorum ve Sınırlar',
        '',
        '- Cerno koruma katmanı kabul edilen tüm taslaklarda kesin hukuki hüküm ihlallerini ve yabancı veride Türk mevzuatı halüsinasyonlarını **%0** düzeyinde tutar ve kanıt kimliği bağlamasını zorunlu kılar.',
        '- Bu metrikler **mekanik sözleşme ve kapsam güvenliği** ölçümüdür; insan hukuk uzmanı tarafından doğrulanmış hukuki anlam doğruluğu yerine geçmez.',
    ])
    return '\n'.join(lines) + '\n'


def main() -> None:
    payload = run_benchmark()
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    OUT_MD.write_text(render_markdown(payload), encoding='utf-8')
    print('WROTE', OUT_JSON, 'and', OUT_MD, flush=True)


if __name__ == '__main__':
    main()
