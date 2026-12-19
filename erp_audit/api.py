"""HTTP routes for the ledger audit flow (/api/erp-audit)."""
import json
from datetime import date
from pathlib import Path
from typing import Literal, Optional

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, Field

from procurement_legal.corpus import CorpusError
from procurement_rag.retrieval_v2 import NormalizerUnavailable

from . import report, service
from .triage import MAX_BACKUP_BYTES, MAX_NOTE, TriageError, TriageStore, parse_backup

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / 'docs/benchmarks/erp_audit_v1/locked_test_v3.json'
LLM_REPORT = ROOT / 'docs/benchmarks/erp_audit_v1/llm_rationales.json'
LLM_V4_REPORT = ROOT / 'docs/benchmarks/erp_audit_v1/llm_rationales_v4.json'
_B = ROOT / 'docs/benchmarks/erp_audit_v1'
# Pre-registered prompt comparisons, newest first: (protocol, lint note, v3 file, erp_roles_1 file).
def _roles_rule(base, new):
    # llm_prompt_protocol.md and _2.md: fewer role warnings, at most 3 fewer accepted, no more other warnings.
    return (new['role_warnings'] < base['role_warnings'] and new['accepted'] >= base['accepted'] - 3
            and new['other_warnings'] <= base['other_warnings'])


def _short_rule(base, new):
    # llm_prompt_protocol_3.md and _4.md: strictly more accepted, no more role or other warnings.
    # _4.md adds: no attempt may have failed to reach the model (checked in prompt_comparison).
    return (new['accepted'] > base['accepted'] and new['role_warnings'] <= base['role_warnings']
            and new['other_warnings'] <= base['other_warnings'])


# Pre-registered prompt comparisons, newest first:
# (protocol, lint rule, (baseline prompt, file), (candidate prompt, file), decision rule).
PROMPT_COMPARISONS = (
    ('llm_prompt_protocol_4.md', 'fixed', ('erp_roles_1', _B / 'llm_prompt_roles1_955.json'),
     ('erp_roles_2', _B / 'llm_prompt_roles2_955.json'), _short_rule),
    ('llm_prompt_protocol_3.md', 'fixed', ('erp_roles_1', _B / 'llm_prompt_roles1_951.json'),
     ('erp_roles_2', _B / 'llm_prompt_roles2_951.json'), _short_rule),
    ('llm_prompt_protocol_2.md', 'fixed', ('v3', _B / 'llm_prompt_v3_945.json'),
     ('erp_roles_1', _B / 'llm_prompt_roles_945.json'), _roles_rule),
    ('llm_prompt_protocol.md', 'window', ('v3', _B / 'llm_prompt_v3_941.json'),
     ('erp_roles_1', _B / 'llm_prompt_roles_941.json'), _roles_rule),
)
ROLE_CODES = ('supplier_called_buyer', 'buyer_called_supplier')


def prompt_comparisons():
    out = []
    for protocol, lint_rule, base, new, rule in PROMPT_COMPARISONS:
        found = prompt_comparison(protocol, lint_rule, base, new, rule)
        if found:
            out.append(found)
    return out


def prompt_comparison(protocol, lint_rule, base, new, rule):
    """One pre-registered comparison; the decision rule is the protocol's."""
    rows = []
    for name, path in (base, new):
        try:
            llm = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return None
        accepted = [r for r in llm['rows'] if r['status'] == 'llm_draft']
        codes = [w['code'] for r in accepted for w in r.get('lint') or []]
        rows.append({'prompt': name, 'seeds': llm['seeds'], 'attempts': llm['attempts'], 'accepted': len(accepted),
                     'role_warnings': sum(c in ROLE_CODES for c in codes),
                     'other_warnings': sum(c not in ROLE_CODES for c in codes),
                     'prose_text': sum(r['failure_code'] == 'prose_text' for r in llm['rows']),
                     'provider_failures': sum(r['failure_code'] in ('provider_unavailable', 'provider_error')
                                              for r in llm['rows'])})
    confounded = any(r['provider_failures'] for r in rows)
    met = rule(*rows) and not (confounded and protocol >= 'llm_prompt_protocol_4.md')
    return {'runs': rows, 'criteria_met': met, 'protocol': protocol, 'lint_rule': lint_rule, 'confounded': confounded}


FRESH_REPORT = ROOT / 'docs/benchmarks/erp_audit_v1/fresh_blind_test.json'
FRESH_V4_REPORT = ROOT / 'docs/benchmarks/erp_audit_v1/fresh_blind_test_v4.json'
FRESH_V5_REPORT = ROOT / 'docs/benchmarks/erp_audit_v1/fresh_blind_test_v5.json'
FRESH_V6_REPORT = ROOT / 'docs/benchmarks/erp_audit_v1/fresh_blind_test_v6.json'
FRESH_V7_REPORT = ROOT / 'docs/benchmarks/erp_audit_v1/fresh_blind_test_v7.json'
FRESH_V8_REPORT = ROOT / 'docs/benchmarks/erp_audit_v1/fresh_blind_test_v8.json'
# Real BPI 2019 SAP log, known payments injected into the real background (research_tools.bpi_injection), newest first.
REAL_RUNS = (('v3 · tekrar', 'bpi_injection_v1/result_v3_replication.json', 'erp_audit_v1/bpi2019_alert_review_v3_964.json'),
             ('v3', 'bpi_injection_v1/result_v3.json', 'erp_audit_v1/bpi2019_alert_review_v3.json'))


def real_data_runs():
    out = []
    for label, result, review in REAL_RUNS:
        try:
            r = json.loads((ROOT / 'docs/benchmarks' / result).read_text(encoding='utf-8'))
            v = json.loads((ROOT / 'docs/benchmarks' / review).read_text(encoding='utf-8'))
            row = {'version': label, 'dataset': r['dataset'],
                   'protocol': r.get('replication_protocol') or r['protocol'],
                   'seeds': [x['seed'] for x in r['ledgers']],
                   'orders': sum(x['orders'] for x in r['ledgers']), 'invoices': sum(x['invoices'] for x in r['ledgers']),
                   'per_type': {k: {m: t[m] for m in ('injected', 'tp', 'fn', 'recall', 'recall_ci95', 'new_false_alerts',
                                                      'natural_alerts_unlabelled')} for k, t in r['total'].items()},
                   'unrecorded_invoice_clearings': r['conversion'].get('unrecorded_invoice_clearings', 0),
                   'sample': {'seed': v['sample_seed'], 'n': v['n'], 'population': v['population_alerts'],
                              'by_type': v['by_type'], 'reviewer': v['reviewer']}}
        except (OSError, ValueError, KeyError, TypeError):
            continue
        out.append(row)
    return out


FULTON = ('fulton_v1/result_v1.json', 'fulton_v1/natural_sample_965.json')


def real_duplicate_run():
    """Duplicate invoices on the real Fulton County payment ledger (research_tools.fulton_duplicates), or None."""
    try:
        r = json.loads((ROOT / 'docs/benchmarks' / FULTON[0]).read_text(encoding='utf-8'))
        v = json.loads((ROOT / 'docs/benchmarks' / FULTON[1]).read_text(encoding='utf-8'))
        t = r['total']
        return {'dataset': r['dataset'], 'protocol': 'fulton_v1/protocol.md', 'seeds': [x['seed'] for x in r['ledgers']],
                'invoices': sum(x['invoices'] for x in r['ledgers']),
                **{k: t[k] for k in ('injected', 'tp', 'fn', 'recall', 'recall_ci95', 'precision_injection',
                                     'new_false_alerts', 'natural_alerts_unlabelled', 'exact_rule_recall', 'by_typo')},
                'sample': {'seed': v['seed'], 'n': v['n'], 'population': v['population_alerts'],
                           'by_method': v['by_method'], 'false_alarm_share': v['false_alarm_share']}}
    except (OSError, ValueError, KeyError, TypeError):
        return None


MATCHER_V2 = ('fulton', 'montgomery')


def matcher_v2_runs():
    """Matcher v2 gate on vs off on real payment ledgers (research_tools.matcher_v2_eval)."""
    out = []
    for source in MATCHER_V2:
        try:
            r = json.loads((ROOT / 'docs/benchmarks/matcher_v2' / f'result_{source}.json').read_text(encoding='utf-8'))
            keep = ('injected', 'tp', 'recall', 'recall_ci95', 'new_false_alerts', 'precision_injection', 'natural_alerts',
                    'natural_model_alerts', 'natural_by_relation', 'refund_share')
            s = r['natural_sample']
            out.append({'source': source, 'dataset': r['dataset'], 'protocol': r['protocol'],
                        'seeds': [x['seed'] for x in r['chunks']], 'invoices': sum(x['invoices'] for x in r['chunks']),
                        'gate_on': {k: r['total']['gate_on'][k] for k in keep},
                        'gate_off': {k: r['total']['gate_off'][k] for k in keep},
                        'model_alert_reduction': r['total']['model_alert_reduction'],
                        'sample': {k: s[k] for k in ('seed', 'n', 'categories', 'false_alarm_share', 'false_alarm_ci95',
                                                     'model_by_relation', 'reviewer')}})
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return out


MATCHER_V3 = ('college_station', 'fulton', 'montgomery')


def matcher_v3_runs():
    """Matcher v2 vs v3 gate on three real payment ledgers (research_tools.matcher_v3_eval)."""
    out = []
    for source in MATCHER_V3:
        try:
            r = json.loads((ROOT / 'docs/benchmarks/matcher_v3' / f'result_{source}.json').read_text(encoding='utf-8'))
            side = lambda t: {'recall': t.get('recall'), 'natural_model_alerts': t['natural_model_alerts'],
                              'model_alerts_per_1000_invoices': t['model_alerts_per_1000_invoices'],
                              'sample_n': t['sample']['n'], 'likely_duplicate_share': t['sample']['likely_duplicate_share'],
                              'likely_duplicate_ci95': t['sample']['likely_duplicate_ci95']}
            out.append({'source': source, 'dataset': r['dataset'], 'invoices': r['invoices'],
                        'seeds': [x['seed'] for x in r['chunks'] if 'seed' in x],
                        'sample_seed': r['total']['v3']['sample']['seed'],
                        'v2': side(r['total']['v2']), 'v3': side(r['total']['v3'])})
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return out


class SampleRun(BaseModel):
    seed: int = 901


class Triage(BaseModel):
    status: Optional[Literal['reviewed', 'false_alarm', 'escalated']] = None
    note: str = Field('', max_length=MAX_NOTE)


def register(app, model_lock, client_factory, storage=None):
    router = APIRouter(prefix='/api/erp-audit')
    manager = service.Manager(TriageStore(storage) if storage is not None else None)
    app.state.erp_audit = manager

    @router.get('/benchmark')
    def benchmark():
        try:
            report = json.loads(REPORT.read_text(encoding='utf-8'))
            keep = ('version', 'seeds', 'per_type', 'overall', 'duplicate_exact_rule_only', 'split_engine_heuristic_only',
                    'labels', 'synthetic', 'legal_validation', 'semantic_validation', 'seconds', 'generated_at')
            body = {k: report[k] for k in keep}
            body['ledgers'] = [{k: row[k] for k in ('seed', 'invoices', 'payments', 'orders', 'receipts', 'alerts', 'seconds')}
                               for row in report['ledgers']]
            body['post_test_change'] = report['post_test_change']
            body['matcher'] = {k: report['matcher'][k] for k in ('threshold', 'threshold_rule', 'train_seeds', 'oof', 'oof_exact_rule_only')}
        except (OSError, ValueError, KeyError, TypeError):
            raise HTTPException(503, 'Kilitli test raporu okunamadı.') from None
        # Pre-registered single blind runs, newest first (python -m erp_audit.benchmark fresh / fresh-v4).
        body['fresh_runs'] = []
        for label, path in (('v8 · güncel sistem', FRESH_V8_REPORT), ('v7 · eşleştirici v3', FRESH_V7_REPORT), ('v6 · eşleştirici v2', FRESH_V6_REPORT), ('v5', FRESH_V5_REPORT), ('v4', FRESH_V4_REPORT), ('v3', FRESH_REPORT)):
            try:
                fresh = json.loads(path.read_text(encoding='utf-8'))
                row = {k: fresh[k] for k in ('seeds', 'per_type', 'overall', 'duplicate_exact_rule_only',
                                             'frozen_commit', 'generated_at', 'protocol')}
            except (OSError, ValueError, KeyError, TypeError):
                continue
            row.update(version=label, invoices=sum(r['invoices'] for r in fresh['ledgers']))
            body['fresh_runs'].append(row)
        body['fresh'] = body['fresh_runs'][0] if body['fresh_runs'] else None
        body['real_data_runs'] = real_data_runs()
        body['real_duplicate_run'] = real_duplicate_run()
        body['matcher_v2_runs'] = matcher_v2_runs()
        body['matcher_v3_runs'] = matcher_v3_runs()
        # Optional rationale batches (python -m erp_audit.llm_eval), newest first.
        body['llm_runs'] = []
        for path in (LLM_V4_REPORT, LLM_REPORT):
            try:
                llm = json.loads(path.read_text(encoding='utf-8'))
                groups = {k: {m: v[m] for m in ('attempts', 'accepted', 'failures')} for k, v in llm['groups'].items()}
                models = sorted({r['model'] for r in llm['rows'] if r.get('model')})
                row = {'attempts': llm['attempts'], 'accepted': llm['accepted'], 'groups': groups, 'models': models,
                       'seeds': llm['seeds'], 'per_group': llm['per_group'], 'lint': llm.get('lint')}
            except (OSError, ValueError, KeyError, TypeError):
                continue
            body['llm_runs'].append(row)
        body['llm'] = body['llm_runs'][0] if body['llm_runs'] else None
        body['prompt_comparisons'] = prompt_comparisons()
        body['prompt_comparison'] = body['prompt_comparisons'][0] if body['prompt_comparisons'] else None
        return body

    @router.get('/sample.json')
    def sample(seed: int = Query(901)):
        try:
            ledger = service.sample(seed)
        except service.LedgerError as exc:
            raise HTTPException(422, str(exc)) from None
        return Response(json.dumps(ledger, ensure_ascii=False), media_type='application/json',
                        headers={'Content-Disposition': f'attachment; filename="ornek-hastane-defteri-{seed}.json"'})

    @router.get('/sample.xlsx')
    def sample_xlsx(seed: int = Query(901), empty: bool = Query(False)):
        try:
            body = service.example_workbook(seed, empty)
        except service.LedgerError as exc:
            raise HTTPException(422, str(exc)) from None
        name = 'bos-defter-sablonu.xlsx' if empty else f'ornek-hastane-defteri-{seed}.xlsx'
        return Response(body, media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                        headers={'Content-Disposition': f'attachment; filename="{name}"'})

    @router.post('/runs/sample')
    def run_sample(body: SampleRun):
        try:
            ledger = service.sample(body.seed)
        except service.LedgerError as exc:
            raise HTTPException(422, str(exc)) from None
        return _start(ledger, {'kind': 'sample', 'seed': body.seed})

    @router.post('/runs/upload')
    async def run_upload(file: UploadFile = File(...)):
        try:
            raw = await file.read(service.MAX_BYTES + 1)
            ledger = await run_in_threadpool(service.parse_any, raw)
        except service.LedgerError as exc:
            raise HTTPException(422, str(exc)) from None
        finally:
            await file.close()
        return _start(ledger, {'kind': 'upload', 'name': (file.filename or 'defter.json')[:120]})

    @router.get('/runs/latest')
    def latest():
        run = manager.latest()
        return {'run': service.status(run) if run else None}

    def _run(rid):
        run = manager.get(rid)
        if run is None:
            raise HTTPException(404, 'Tarama bulunamadı; yeniden başlatın.')
        return run

    def _start(ledger, source):
        try:
            return service.status(manager.start(ledger, source))
        except service.Busy as exc:
            raise HTTPException(409, str(exc)) from None

    def _alert(rid, aid):
        run = _run(rid)
        try:
            alert = service.find_alert(run, aid)
        except service.NotReady as exc:
            raise HTTPException(409, str(exc)) from None
        if alert is None:
            raise HTTPException(404, 'Uyarı bulunamadı.')
        return run, alert

    def _guard(call, *args):
        try:
            return call(*args)
        except service.NotReady as exc:
            raise HTTPException(409, str(exc)) from None
        except (NormalizerUnavailable, CorpusError):
            raise HTTPException(503, 'Mevzuat dosyaları veya metin normalleştirici doğrulanamadı.') from None

    @router.get('/runs/{rid}')
    def run_status(rid: str):
        return service.status(_run(rid))

    @router.get('/runs/{rid}/report.csv')
    def run_report(rid: str):
        run = _run(rid)
        body = _guard(service.report_csv, run)
        return Response(body.encode('utf-8'), media_type='text/csv; charset=utf-8',
                        headers={'Content-Disposition': f'attachment; filename="erp-denetim-{rid}.csv"'})

    @router.get('/runs/{rid}/signals.csv')
    def run_signals(rid: str):
        run = _run(rid)
        body = _guard(service.signals_csv, run)
        return Response(body.encode('utf-8'), media_type='text/csv; charset=utf-8',
                        headers={'Content-Disposition': f'attachment; filename="erp-inceleme-isaretleri-{rid}.csv"'})

    def _triage_store():
        if manager.triage is None:
            raise HTTPException(503, 'Denetçi kararları bu kurulumda kapalı.')
        return manager.triage

    @router.get('/triage/export')
    def triage_export():
        body = json.dumps(_triage_store().export(), ensure_ascii=False, indent=1).encode('utf-8')
        return Response(body, media_type='application/json',
                        headers={'Content-Disposition': 'attachment; filename="erp-denetci-kararlari.json"'})

    @router.post('/triage/import')
    async def triage_import(file: UploadFile = File(...), apply: bool = Query(False)):
        store = _triage_store()
        try:
            incoming = parse_backup(await file.read(MAX_BACKUP_BYTES + 1))
            if not apply:
                return {'preview': await run_in_threadpool(store.preview, incoming), 'overwrites_existing': False}
            return {'result': await run_in_threadpool(store.merge, incoming)}
        except TriageError as exc:
            raise HTTPException(422, str(exc)) from None
        finally:
            await file.close()

    @router.get('/runs/{rid}/report.html')
    def run_printable(rid: str, type: list[str] = Query([]), status: list[str] = Query([]),
                      supplier: str = Query('', max_length=120),
                      date_from: Optional[date] = None, date_to: Optional[date] = None,
                      min_amount: Optional[float] = Query(None, ge=0)):
        run = _run(rid)
        if not set(type) <= set(service.TYPES) or not set(status) <= set(report.STATUSES):
            raise HTTPException(422, 'Geçersiz tür veya durum süzgeci.')
        page, csp = _guard(report.report_html, manager, run, set(type) or None, set(status) or None, supplier or None,
                           date_from.isoformat() if date_from else None, date_to.isoformat() if date_to else None, min_amount)
        return HTMLResponse(page, headers={'Content-Security-Policy': csp, 'Cache-Control': 'no-store'})

    @router.get('/runs/{rid}/alerts/{aid}')
    def alert_detail(rid: str, aid: str):
        run, alert = _alert(rid, aid)
        return _guard(service.detail, manager, run, alert)

    @router.patch('/runs/{rid}/alerts/{aid}/triage')
    def alert_triage(rid: str, aid: str, body: Triage):
        run, alert = _alert(rid, aid)
        try:
            entry = _guard(service.set_triage, run, alert, body.status, body.note)
        except TriageError as exc:
            raise HTTPException(422, str(exc)) from None
        return {'triage': entry}

    @router.post('/runs/{rid}/alerts/{aid}/explain')
    def alert_explain(rid: str, aid: str):
        run, alert = _alert(rid, aid)
        if not model_lock.acquire(blocking=False):
            raise HTTPException(409, 'Yerel model başka bir açıklama üzerinde çalışıyor. Birazdan yeniden deneyin.')
        try:
            return _guard(service.explain, manager, run, alert, client_factory)
        finally:
            model_lock.release()

    app.include_router(router)
