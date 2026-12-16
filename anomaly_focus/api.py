"""HTTP endpoints of the focus benchmark (``/api/focus``)."""
import json
import os
import re
import tempfile

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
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


class ReplayRequest(BaseModel):
    speed: int = 600


def _write_receipt(folder, case_id, receipt):
    folder.mkdir(parents=True, exist_ok=True)
    # Write atomically so a reader never sees a half-written receipt.
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=folder, suffix='.tmp', delete=False) as handle:
        json.dump(receipt, handle, ensure_ascii=False, indent=1)
    os.replace(handle.name, folder / f'{case_id}.json')


def _run_llm(pack, model_lock):
    from .justify import DEFAULT_MODEL, Ollama, explain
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
    return receipt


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
            try:
                pack = f.pack(tx)
            except KeyError:
                raise HTTPException(404, 'Bu işlem kilitli test döneminde değil.') from None
            receipt = _run_llm(pack, model_lock)
            _write_receipt(STATE_DIR / 'explanations', case_id, receipt)
            return receipt

        return await run_in_threadpool(work)

    # ------------------------------------------------------------ live stream
    def _manager():
        _focus()
        from .stream import manager
        return manager()

    def _status(sid, after=0):
        try:
            return _manager().status(sid, after)
        except KeyError:
            raise HTTPException(404, 'Akış bulunamadı; sunucu yeniden başlatılmış olabilir.') from None

    @router.get('/stream/sample.csv')
    async def stream_sample(limit: int | None = Query(None, ge=100, le=60000)):
        from .stream import sample_csv
        body = await run_in_threadpool(sample_csv, limit)
        name = 'ulb_kilitli_test_donemi.csv' if not limit else f'ulb_test_ilk_{limit}.csv'
        return Response(body, media_type='text/csv; charset=utf-8',
                        headers={'Content-Disposition': f'attachment; filename="{name}"'})

    @router.post('/stream/replay')
    async def stream_replay(body: ReplayRequest):
        from .stream import replay_source
        manager = _manager()
        try:
            session = await run_in_threadpool(lambda: manager.start({**replay_source()}, body.speed))
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None
        return _status(session.id)

    @router.post('/stream/upload')
    async def stream_upload(file: UploadFile = File(...), speed: int = Query(0)):
        from .stream import MAX_UPLOAD_BYTES, parse_upload
        try:
            raw = await file.read(MAX_UPLOAD_BYTES + 1)
        finally:
            await file.close()
        manager = _manager()
        try:
            source = await run_in_threadpool(parse_upload, raw, file.filename or 'yükleme.csv')
            source['kind'] = 'upload'
            session = await run_in_threadpool(manager.start, source, speed)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None
        return _status(session.id)

    @router.get('/stream/latest')
    def stream_latest():
        from .stream import RUNS_DIR
        manager = _manager()
        live = None
        sid = manager.latest_id()
        if sid:
            try:
                live = manager.status(sid, after=10**9)
                live.pop('alerts', None)
            except KeyError:
                live = None
        runs = []
        for path in sorted((STATE_DIR / RUNS_DIR).glob('*.json'), reverse=True)[:5]:
            try:
                run = json.loads(path.read_text(encoding='utf-8'))
            except ValueError:
                continue
            runs.append({k: run.get(k) for k in ('session', 'source', 'kind', 'labelled', 'speed', 'started_at',
                                                  'finished_at', 'summary', 'excluded_training_rows')})
        return {'live': live, 'runs': runs}

    @router.get('/stream/{sid}')
    def stream_status(sid: str, after: int = Query(0, ge=0)):
        return _status(sid, after)

    @router.post('/stream/{sid}/stop')
    def stream_stop(sid: str):
        try:
            _manager().get(sid).stop.set()
        except KeyError:
            raise HTTPException(404, 'Akış bulunamadı.') from None
        return _status(sid, after=10**9)

    def _stream_pack(sid, case_id):
        f = _focus(); _tx(case_id)
        manager = _manager()
        try:
            session, (xrow, margin, amount, seconds, tx_id) = manager.vector(sid, case_id)
        except KeyError:
            raise HTTPException(404, 'Bu işlem akışta kanıtı açılabilen bir uyarı değil '
                                     '(modelin eğitim satırları için kanıt paketi üretilmez).') from None
        try:
            pack = f.pack_of(case_id, tx_id, xrow, margin, amount, seconds)
        except KeyError as exc:
            raise HTTPException(404, str(exc.args[0])) from None
        return pack, manager, session

    @router.get('/stream/{sid}/cases/{case_id}')
    def stream_case(sid: str, case_id: str):
        pack, manager, session = _stream_pack(sid, case_id)
        with session.lock:
            explanation = session.explanations.get(case_id)
        if explanation is None and session.source.get('kind') == 'replay':
            explanation = _cached(case_id)
        return {'pack': pack, 'label': manager.label(sid, case_id, session), 'explanation': explanation}

    @router.post('/stream/{sid}/cases/{case_id}/explain')
    async def stream_explain(sid: str, case_id: str):
        def work():
            pack, _, session = _stream_pack(sid, case_id)
            receipt = _run_llm(pack, model_lock)
            receipt['stream_session'] = sid
            with session.lock:
                session.explanations[case_id] = receipt
            return receipt

        return await run_in_threadpool(work)

    app.include_router(router)
