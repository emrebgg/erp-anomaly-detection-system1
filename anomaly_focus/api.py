"""HTTP endpoints of the focus benchmark (``/api/focus``)."""
import json
import os
import re
import tempfile

from fastapi import APIRouter, HTTPException
from starlette.concurrency import run_in_threadpool

from .model import REPORT_DIR, STATE_DIR

CASE = re.compile(r'TX-(\d{6})')


def _focus():
    if not (STATE_DIR / 'state.json').is_file():
        raise HTTPException(503, 'Odak modeli henüz eğitilmedi. Bir kez "python -m anomaly_focus.model" çalıştırın.')
    from .evidence import focus
    return focus()


def _tx(case_id):
    match = CASE.fullmatch(case_id)
    if not match:
        raise HTTPException(404, 'İşlem kimliği geçersiz.')
    return int(match.group(1))


def _cached(case_id):
    path = STATE_DIR / 'explanations' / f'{case_id}.json'
    if path.is_file():
        return json.loads(path.read_text(encoding='utf-8'))
    return None


def _justification_reports():
    reports = []
    for path in sorted(REPORT_DIR.glob('justification_*.json')):
        try:
            reports.append(json.loads(path.read_text(encoding='utf-8')))
        except ValueError:
            continue
    return reports


def register(app, model_lock):
    router = APIRouter(prefix='/api/focus')

    @router.get('/summary')
    def summary():
        f = _focus()
        m = f.metrics
        return {'source': m['source'], 'protocol': m['protocol'], 'thresholds': m['thresholds'],
                'test': m['test'], 'oof': m['oof'], 'baselines': m['baselines'],
                'alternatives': m.get('alternatives', {}), 'slices_review': m['slices_review'],
                'justification': _justification_reports(), 'created_at': m['created_at']}

    @router.get('/cases')
    def cases(include_missed: bool = True):
        f = _focus()
        rows = f.queue(include_missed=include_missed)
        for row in rows:
            row['explained'] = (STATE_DIR / 'explanations' / f"{row['case_id']}.json").is_file()
        return {'cases': rows, 'test_transactions': int(len(f.tx_id) - f.cut)}

    @router.get('/cases/{case_id}')
    def case(case_id: str):
        f = _focus(); tx = _tx(case_id)
        try:
            pack = f.pack(tx)
        except KeyError:
            raise HTTPException(404, 'Bu işlem kilitli test döneminde değil.') from None
        return {'pack': pack, 'label': f.truth(tx), 'explanation': _cached(case_id)}

    @router.post('/cases/{case_id}/explain')
    async def explain_case(case_id: str):
        f = _focus(); tx = _tx(case_id)

        def work():
            from .justify import DEFAULT_MODEL, Ollama, explain
            try:
                pack = f.pack(tx)
            except KeyError:
                raise HTTPException(404, 'Bu işlem kilitli test döneminde değil.') from None
            if not model_lock.acquire(timeout=1):
                raise HTTPException(409, 'Yerel model başka bir açıklama üzerinde çalışıyor. Birazdan yeniden deneyin.')
            try:
                client = Ollama(base=f"http://127.0.0.1:{int(os.environ.get('PROCUREMENT_LOCAL_OLLAMA_PORT', '11434'))}")
                try:
                    receipt = explain(pack, client, DEFAULT_MODEL, repair=True)
                    receipt['model_digest'] = client.digest(DEFAULT_MODEL)
                finally:
                    client.close()
            except HTTPException:
                raise
            except Exception as exc:  # network or model missing
                raise HTTPException(503, 'Yerel model (Ollama) yanıt vermedi: ' + str(exc)[:120]) from None
            finally:
                model_lock.release()
            if not any('draft' in attempt for attempt in receipt['attempts']):
                errors = '; '.join(a.get('error', '') for a in receipt['attempts'])[:160]
                raise HTTPException(503, 'Yerel model taslak üretemedi: ' + errors)
            folder = STATE_DIR / 'explanations'; folder.mkdir(parents=True, exist_ok=True)
            # Write atomically so a reader never sees a half-written receipt.
            with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=folder, suffix='.tmp', delete=False) as handle:
                json.dump(receipt, handle, ensure_ascii=False, indent=1)
            os.replace(handle.name, folder / f'{case_id}.json')
            return receipt

        return await run_in_threadpool(work)

    app.include_router(router)
