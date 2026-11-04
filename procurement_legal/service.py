"""Stateless review API; no model training, input persistence or external LLM calls."""
import threading
import hashlib
import json
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, UploadFile, File, Query
from fastapi.responses import FileResponse

from .engine import analyze
from .examples import examples
from .explanation import explain
from .schemas import ReviewRequest, ModelCase
from .model_bridge import load_packet, transfer, attach
from .sources import catalog
from .corpus import Corpus, CorpusError
from . import VERSION

router = APIRouter(prefix='/api/procurement-legal', tags=['Procurement legal evidence'])
_llm_lock = threading.Lock()


@router.get('/catalog')
def source_catalog():
    try:
        corpus = Corpus()
        return {'version': VERSION, 'sources': catalog(corpus), 'verification': corpus.summary(), 'legal_validation': False}
    except CorpusError as exc:
        raise HTTPException(503, 'Resmî kaynak deposu doğrulanamadı; mevzuat değerlendirmesi hazırlanamadı.') from exc


@router.get('/examples')
def sample_cases():
    sample = examples()
    for item in sample['items']:
        item['payload'] = ReviewRequest.model_validate(item['payload']).model_dump(mode='json', exclude_none=True)
    return sample


@router.post('/review')
def review(body: ReviewRequest, request: Request):
    try:
        packet = None
        if body.model_case:
            packet = load_packet(request.app.state.workspace.root, body.model_case)
            body = body.model_copy(update={'context': body.context.model_copy(update={'data_origin': 'synthetic_model_evidence'})})
        result = analyze(body)
        if packet:
            attach(result, packet, body.context.audit_date)
    except CorpusError as exc:
        raise HTTPException(503, 'Resmî kaynak deposu doğrulanamadı; inceleme hazırlanamadı.') from exc
    except (OSError, LookupError, ValueError) as exc:
        raise HTTPException(422, 'Kilitli model kanıtı veya denetim tarihi doğrulanamadı.') from exc
    if body.provider == 'ollama':
        if not _llm_lock.acquire(blocking=False):
            raise HTTPException(429, 'Bir yerel açıklama hazırlanıyor. Tamamlandığında yeniden deneyin.')
        try:
            result['explanation'] = explain(result, body.provider)
        finally:
            _llm_lock.release()
    else:
        result['explanation'] = explain(result, body.provider)
    return result


@router.get('/model-transfer/{cohort}/{identity}')
def model_transfer(cohort: str, identity: str, request: Request):
    try:
        ref = ModelCase(cohort=cohort, identity=identity)
        packet = load_packet(request.app.state.workspace.root, ref)
        return {'version': VERSION, 'input': transfer(packet, ref), 'packet_id': packet['packet_id']}
    except (OSError, LookupError, ValueError) as exc:
        raise HTTPException(422, 'Model kayıtları doğrulanamadı; aktarım hazırlanamadı.') from exc


@router.get('/evaluation')
def evaluation_report():
    from .evaluation import verified_report
    try:
        return verified_report()
    except (OSError, ValueError, KeyError) as exc:
        raise HTTPException(503, 'Bu sürüm için doğrulanmış senaryo raporu bulunmuyor; rapor yeniden hazırlanmalı.') from exc


@router.get('/demonstrations')
def controlled_demonstrations():
    from .demonstrations import catalog as demonstration_catalog
    return demonstration_catalog()


@router.get('/study')
def extended_study():
    from .study import summary
    try:
        return summary()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(503, 'Genişletilmiş deney raporu bu kod ve kaynak sürümüyle doğrulanamadı.') from exc


@router.get('/study/files/{kind}')
def study_download(kind: Literal['inputs', 'answers', 'controls', 'llm']):
    from .study import verified_bundle, DIRECTORY, FILES
    try:
        verified_bundle()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(503, 'Deney dosyalarının bütünlüğü veya sürümü doğrulanamadı.') from exc
    return FileResponse(DIRECTORY/FILES[kind], media_type='application/json', filename='satinalma-deney-'+FILES[kind])


@router.post('/import-preview')
async def import_preview(file: UploadFile = File(...)):
    from .imports import preview, ImportErrorDetail, MAX_FILE_BYTES
    try:
        data = await file.read(MAX_FILE_BYTES+1)
        return preview(data, file.filename)
    except ImportErrorDetail as exc:
        raise HTTPException(422, {'message': str(exc), 'issues': exc.issues}) from exc
    finally:
        await file.close()


@router.get('/templates/{kind}')
def import_template(kind: Literal['blank', 'example']):
    root = Path(__file__).parent/'templates'
    try:
        entry = json.loads((root/'registry.json').read_text(encoding='utf-8'))[kind]
        path = root/entry['file']
        if path.resolve().parent != root.resolve() or hashlib.sha256(path.read_bytes()).hexdigest() != entry['sha256']:
            raise ValueError('template_integrity_failed')
        return FileResponse(path, media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', filename=entry['file'])
    except (OSError, ValueError, KeyError) as exc:
        raise HTTPException(503, 'Aktarım şablonu doğrulanamadı.') from exc


@router.get('/datasets')
def data_catalog(request: Request):
    from .datasets import catalog as dataset_catalog
    return dataset_catalog(request.app.state.workspace.root)


@router.get('/model-cases')
def model_cases(request: Request, source: Literal['synb2b', 'finrca'] = 'synb2b',
                page: int = Query(1, ge=1, le=1_000_000), limit: int = Query(20, ge=1, le=50),
                view: Literal['all', 'alarms', 'without_alarm'] = 'alarms',
                family: Literal['all', 'normal', 'invoice_repeat', 'payment_validity', 'payment_balance', 'account_matching', 'outside', 'insufficient_evidence'] = 'all',
                query: str = Query('', max_length=120), cohort: str = Query('', max_length=40)):
    from .model_browser import browse, PageOutOfRange, InvalidModelFilter
    try:
        result = browse(request.app.state.workspace.root, source, family, view, query, cohort, page, limit)
        return {**result, 'version': VERSION,
                'rows': [{k: row[k] for k in ('cohort', 'case_id', 'score', 'predicted_class', 'alarm')} for row in result['rows']]}
    except PageOutOfRange as exc:
        raise HTTPException(422, str(exc)) from exc
    except InvalidModelFilter as exc:
        raise HTTPException(422, 'Kaynak, test grubu veya sayfa seçenekleri geçersiz.') from exc
    except (OSError, ValueError, LookupError, TypeError, IndexError) as exc:
        raise HTTPException(503, 'Model kuyruğu doğrulanamadı.') from exc


@router.get('/workspace')
def workspace_overview(request: Request):
    from .model_inventory import experiments
    from .datasets import catalog as dataset_catalog
    reports = experiments(request.app.state.workspace.root)
    legal = {'availability': 'unavailable', 'documents': None, 'excerpts': None,
             'developer_scenarios': None, 'expert_legal_validation': False}
    try:
        corpus = Corpus(); summary = corpus.summary()
        if summary['verified_documents'] == summary['total_documents'] and all(e['verified'] for e in corpus.excerpts.values()):
            legal.update(availability='verified', documents=summary['verified_documents'], excerpts=summary['verified_excerpts'])
        from .evaluation import verified_report
        legal['developer_scenarios'] = verified_report()['cases']
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return {'version': VERSION, 'model_results': reports,
            'datasets': dataset_catalog(request.app.state.workspace.root, reports), 'legal': legal,
            'automatic_violation_decision': False}
