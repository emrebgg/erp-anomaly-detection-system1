"""Small local application: no research datasets or learned model files needed."""
from datetime import date
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import threading
from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID, uuid4
import httpx

from fastapi import BackgroundTasks, FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.concurrency import run_in_threadpool

from procurement_legal import VERSION as ENGINE_VERSION
from procurement_legal.analysis_identity import engine_fingerprint
from procurement_legal.corpus import Corpus, CorpusError
from procurement_legal.engine import analyze
from procurement_legal.examples import examples
from procurement_legal.imports import ImportErrorDetail, MAX_FILE_BYTES, preview
from procurement_legal.schemas import ReviewRequest
from procurement_legal.sources import catalog
from procurement_grounding.runtime import explain
from procurement_grounding.core import EvidenceError
from .reasoning import reason, review_tender, review_contract, review_payment
from procurement_reasoning.coverage import coverage
from payables_system2.client import Client
from . import VERSION, build_id, installation_id
from .report import printable
from .store import CaseUpdate, Conflict, CorruptRecord, Expired, MAX_BACKUP_BYTES, MemoryVault, NotFound, Store

ROOT=Path(__file__).resolve().parents[1]
APP_ID='satinalma-local'


def local_model_client(settings):
    if settings.provider!='ollama': raise ValueError('Only local Ollama is available')
    client=Client(settings)
    client.http.close()
    # Never forward procurement evidence through an environment-configured proxy.
    client.http=httpx.Client(base_url='http://127.0.0.1:11434',timeout=settings.timeout,
                             follow_redirects=False,trust_env=False)
    return client


def data_folder():
    if os.environ.get('PROCUREMENT_LOCAL_DATA_DIR'): return Path(os.environ['PROCUREMENT_LOCAL_DATA_DIR']).resolve()
    # Desktop hosts may replace LOCALAPPDATA. Explorer and the host must find
    # the same store when the portable application is launched either way.
    # AppData itself can also be redirected by Windows packaged-app hosting.
    base=Path.home() if os.name=='nt' else Path.home()/'.local/share'
    return base/'SatinalmaInceleme'


class LocalBoundary(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        if request.client and request.client.host not in ('127.0.0.1','::1','testclient'):
            return JSONResponse({'detail':'Bu sürüm yalnız aynı bilgisayarda kullanılabilir.'},status_code=403)
        origin=request.headers.get('origin')
        if request.method not in ('GET','HEAD','OPTIONS') and origin:
            parsed=urlsplit(origin)
            if parsed.scheme not in ('http','https') or parsed.netloc!=request.headers.get('host'):
                return JSONResponse({'detail':'Bu işlem uygulamanın kendi penceresinden yapılmalıdır.'},status_code=403)
        response=await call_next(request)
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['Referrer-Policy']='no-referrer'
        response.headers['Cross-Origin-Resource-Policy']='same-origin'
        if request.url.path.startswith('/api/'): response.headers['Cache-Control']='no-store'
        return response


class BodyLimit:
    def __init__(self,app): self.app=app
    async def __call__(self,scope,receive,send):
        if scope['type']!='http' or scope.get('method') not in ('POST','PATCH','PUT'):
            return await self.app(scope,receive,send)
        path=scope.get('path','')
        limit=(MAX_BACKUP_BYTES+1024*1024 if path=='/api/operator/backup/preview'
               else 2*1024*1024 if path.endswith('/import-preview') else 512*1024)
        headers=dict(scope.get('headers',[]))
        try: declared=int(headers.get(b'content-length',b'0'))
        except ValueError: declared=-1
        if declared<0 or declared>limit:
            return await JSONResponse({'detail':'İstek dosya boyutu sınırını aşıyor.'},status_code=413)(scope,receive,send)
        size=0
        async def bounded_receive():
            nonlocal size
            message=await receive(); size+=len(message.get('body',b''))
            if size>limit: raise HTTPException(413,'İstek dosya boyutu sınırını aşıyor.')
            return message
        return await self.app(scope,bounded_receive,send)


class SaveCase(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True,str_strip_whitespace=True)
    session_id: str = Field(pattern=r'^[a-f0-9-]{36}$')
    expected_analysis_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    title: str = Field(min_length=1,max_length=180)
    actor: str = Field(default='Yerel kullanıcı',max_length=120)
    expected_tender_sha256: str | None = Field(default=None,pattern=r'^[a-f0-9]{64}$')
    expected_contract_sha256: str | None = Field(default=None,pattern=r'^[a-f0-9]{64}$')
    expected_payment_sha256: str | None = Field(default=None,pattern=r'^[a-f0-9]{64}$')
    expected_budget_sha256: str | None = Field(default=None,pattern=r'^[a-f0-9]{64}$')
    expected_model_rationales_sha256: str | None = Field(default=None,pattern=r'^[a-f0-9]{64}$')
    expected_rag_rationales_sha256: str | None = Field(default=None,pattern=r'^[a-f0-9]{64}$')
    expected_process_sha256: str | None = Field(default=None,pattern=r'^[a-f0-9]{64}$')
    expected_process_rag_sha256: str | None = Field(default=None,pattern=r'^[a-f0-9]{64}$')


class RestoreConfirm(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    preview_id: str = Field(pattern=r'^[a-f0-9-]{36}$')


def create_app(root=None, folder=None, stop_callback=None):
    root=Path(root or ROOT).resolve()
    store=Store(folder or data_folder()); sessions=MemoryVault(); restores=MemoryVault(ttl=900,capacity=2,max_bytes=256*1024*1024)
    lock=threading.Lock()
    instance_id=str(uuid4()); build=build_id(root)
    app=FastAPI(title='Satın alma incelemesi',docs_url=None,redoc_url=None,openapi_url=None)
    app.state.store=store; app.state.sessions=sessions
    from procurement_tender.api import register
    register(app,sessions,lock,local_model_client,review_factory=review_tender)
    from procurement_contract.api import register as register_contracts
    register_contracts(app,sessions,lock,local_model_client,review_factory=review_contract)
    from procurement_payment.api import register as register_payments
    register_payments(app,sessions,lock,local_model_client,review_factory=review_payment)
    from procurement_budget.api import register as register_budgets
    register_budgets(app,sessions,lock,local_model_client)
    from .draft_api import register as register_drafts
    from procurement_rag.local_api import register as register_rag
    register_rag(app,sessions,lock,local_model_client)
    from procurement_rag.process_api import register as register_process_rag
    register_process_rag(app,sessions,lock,local_model_client)
    from procurement_process.local_api import register as register_process
    register_process(app,sessions)
    register_drafts(app,sessions,lock,local_model_client)
    app.add_middleware(LocalBoundary)
    app.add_middleware(BodyLimit)
    app.add_middleware(TrustedHostMiddleware,allowed_hosts=['127.0.0.1','localhost','testserver'])

    @app.exception_handler(RequestValidationError)
    async def invalid_data(request, exc):
        return JSONResponse({'detail':'Veri alanları geçersiz. Gerekli alanları ve kayıt sınırlarını kontrol edin.',
            'issues':[{'field':'.'.join(str(x) for x in e['loc'] if x!='body'),'message':'Alan biçimi veya değeri geçersiz.'} for e in exc.errors()]},status_code=422)

    @app.exception_handler(NotFound)
    async def missing(request,exc): return JSONResponse({'detail':'İnceleme bulunamadı.'},status_code=404)
    @app.exception_handler(Expired)
    async def expired(request,exc): return JSONResponse({'detail':'İnceleme oturumu sona erdi. İncelemeyi yeniden hazırlayın.'},status_code=410)
    @app.exception_handler(Conflict)
    async def conflict(request,exc): return JSONResponse({'detail':'Bu dosya başka bir pencerede güncellendi. Güncel kaydı yükleyin.'},status_code=409)
    @app.exception_handler(sqlite3.Error)
    async def storage_error(request,exc): return JSONResponse({'detail':'Yerel kayıt işlemi tamamlanamadı. Depolama alanını ve uygulama klasörünün erişimini kontrol edin.'},status_code=503)

    @app.exception_handler(CorruptRecord)
    async def corrupt_record(request,exc): return JSONResponse({'detail':'Kayıtlı incelemenin bütünlüğü doğrulanamadı. Bu dosyayı açmayın; güvendiğiniz yedeği kontrol edin.'},status_code=503)

    @app.get('/api/client-profile')
    def profile(): return {'mode':'local','version':1,'app_id':APP_ID,'app_version':VERSION,
                          'build_id':build,'installation_id':installation_id(root),'instance_id':instance_id,
                          'storage_id':installation_id(store.folder)}

    @app.post('/api/operator/stop')
    def stop(body:RestoreConfirm, background:BackgroundTasks):
        if body.preview_id!=instance_id or stop_callback is None: raise HTTPException(403,'Uygulama bu başlatıcı tarafından yönetilmiyor.')
        background.add_task(stop_callback)
        return {'stopping':True}

    @app.get('/api/operator/model-status')
    def model_status():
        from .model_status import inspect
        return inspect(local_model_client)

    @app.get('/api/operator/health')
    def health():
        try:
            corpus=Corpus()
            source={'ready':all(d['verified'] for d in corpus.documents.values())
                             and all(e['verified'] for e in corpus.excerpts.values()),
                    'verified_documents':sum(d['verified'] for d in corpus.documents.values()),
                    'total_documents':len(corpus.documents)}
            from procurement_tender.sources import verify as verify_tender_source
            verify_tender_source(corpus)
            from procurement_contract.sources import verify as verify_contract_source
            contract_source=verify_contract_source()
            source['verified_documents']+=len(contract_source['documents'])
            source['total_documents']+=len(contract_source['documents'])
            from procurement_budget.sources import verify as verify_budget_source
            budget_source=verify_budget_source()
            source['verified_documents']+=len(budget_source['documents'])
            source['total_documents']+=len(budget_source['documents'])
        except (CorpusError, OSError, ValueError, KeyError):
            source={'ready':False,'verified_documents':0,'total_documents':0}
        return {'app_id':APP_ID,'version':VERSION,'local_only':True,'sources':source,'storage_path':str(store.folder),
                'saved_cases':store.list(limit=1)['total'],'model_required':False,'legal_validation':False,
                'max_import_bytes':MAX_FILE_BYTES,'max_normalized_bytes':256*1024,'schema_version':1}

    @app.get('/api/operator/coverage')
    def topic_coverage():
        current=coverage()
        current['version']='procurement_topic_scope_v7'
        current['learned_models']='optional_local_process_reference_model'
        current['supported_stages'].append({'stage':'Bağlı ERP kayıtlarında süreç ve ML', 'controls':[
            'Aynı gün sıra belirsizliğiyle günlük olay izleri, tekrarlar ve adımlar arası bekleme',
            'Bildirilen iş akışı kuralları; önceki kayıtlarda ayrı öğrenme/kalibrasyonla yerel Isolation Forest',
            'Eksik, ters veya avanslı izde ML kapsam dışılığı; belge/tarih ayrımı ve aynı alıcı/yöntem/para birimi']})
        current['supported_stages'].append({'stage':'İhale sonucu ve sözleşme öncesi bildirim',
            'controls':['Onay–bildirim tarih sırası','4734 m.41/3 için 5/10 günlük takvim alt sınırı; sınır günler ve diğer imza şartları ayrıca değerlendirilir']})
        current['supported_stages'].append({'stage':'Banka/ERP ödeme mutabakatı', 'controls':[
            'Farklı faturalardaki ortak banka referansının hesap ve gerçek işlem bazında ayrılması',
            'Belgeli fatura dağıtımı, banka tutarı ve taraf mutabakatı; eksik bağlantılar',
            'Bu mutabakat modülünde LLM belge isteme önceliğini seçer; 5018 m.33/1 koşullu gerekçesi ana satın alma incelemesindedir']})
        current['not_automatically_audited']=[
            'Desteklenen m.16/m.24 kontrolleri dışındaki sözleşme değişiklikleri, fiyat farkı, cezalar ve yasaklama'
            if text.startswith('Sözleşme değişiklikleri') else text for text in current['not_automatically_audited']]
        current['supported_stages'].append({'stage':'Sözleşme uygulaması', 'controls':[
            '4735 m.24: birim fiyatlı mal/hizmet alımlarında birikimli iş artışı ve dayanak koşulları',
            '4735 m.16: yazılı izin, zorunlu hal ve devralanın ilk ihale koşulları; üç yıllık geçmiş değerlendirilmez']})
        current['supported_stages'].append({'stage':'Yıllık alım sınırı ve Kurul görüşü', 'controls':[
            '4734 m.62/ı: bütçe sahibi, yıl ve alım türüne göre tarih kesitli 21/f–22/d harcama toplamı',
            'Tebliğ m.4/5–6 düşük ödenek koşulları, tarihli standart limitler ve belgeli Kurul görüşü kapsamı',
            'Eksik yıllık geçmiş, aynı gün işlem sırası ve özel rejimde çekimserlik; sonraki karar önceki adayı silmez']})
        return current

    @app.get('/api/procurement-legal/examples')
    def sample_cases():
        data=examples()
        empty={'context':{'country':'unknown','institution_type':'unknown','procurement_scope':'unknown','budget_scope':'unknown',
                         'scope_reference':'','audit_date':str(date.today()),'data_origin':'user_supplied'},'provider':'template'}
        data['items'].insert(0,{'id':'local-empty','title':'Kendi dosyamı yükleyeceğim','payload':empty})
        for item in data['items']: item['payload']=ReviewRequest.model_validate(item['payload']).model_dump(mode='json',exclude_none=True)
        from procurement_process.examples import demo as process_demo
        data['items'].append({'id':'process_history_demo','title':'Sentetik süreç ve geçmiş örneği',
                             'payload':ReviewRequest.model_validate(process_demo()['target']).model_dump(mode='json',exclude_none=True)})
        return data

    @app.get('/api/procurement-legal/catalog')
    def sources():
        try:
            corpus=Corpus(); return {'version':ENGINE_VERSION,'sources':catalog(corpus),'verification':corpus.summary(),'legal_validation':False}
        except CorpusError: raise HTTPException(503,'Mevzuat dosyaları doğrulanamadı. Kurulum dosyalarını kontrol edin.') from None

    from procurement_rag.service import router as rag_router
    app.include_router(rag_router)

    @app.post('/api/procurement-legal/import-preview')
    async def import_preview(file:UploadFile=File(...)):
        try: return preview(await file.read(MAX_FILE_BYTES+1),file.filename)
        except ImportErrorDetail as exc: raise HTTPException(422,{'message':str(exc),'issues':exc.issues}) from None
        finally: await file.close()

    @app.get('/api/procurement-legal/templates/{kind}')
    def template(kind:Literal['blank','example']):
        directory=root/'procurement_legal/templates'
        try:
            item=json.loads((directory/'registry.json').read_text(encoding='utf-8'))[kind]
            path=(directory/item['file']).resolve()
            if path.parent!=directory.resolve() or sha256(path.read_bytes()).hexdigest()!=item['sha256']: raise ValueError('template_integrity')
            return FileResponse(path,media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',filename=item['file'])
        except (OSError,ValueError,KeyError): raise HTTPException(503,'Aktarım şablonu doğrulanamadı.') from None

    @app.post('/api/procurement-legal/review')
    def review(body:ReviewRequest):
        from .intake import procurement_states
        procurement_states(body)
        if body.model_case: raise HTTPException(422,'Yerel inceleme için sipariş, fatura, ödeme ve kabul kayıtlarını yükleyin.')
        if not any(getattr(body,t) for t in ('orders','invoices','payments','receipts','order_lines','invoice_lines','receipt_lines')):
            raise HTTPException(422,'İncelenecek kayıt yok. Önce dosyanızı yükleyin veya bir örnek seçin.')
        try:
            result=analyze(body)
            generated=explain(result,'template')
        except CorpusError: raise HTTPException(503,'Mevzuat dosyaları doğrulanamadı. İnceleme hazırlanmadı.') from None
        except EvidenceError: raise HTTPException(422,'Ölçü veya belge bağlantısı açıklama için doğrulanamadı.') from None
        mode={'evidence_template':'template_only','evidence_llm_style':'llm_draft','evidence_fallback':'template_fallback'}[generated['mode']]
        result['explanation']={'mode':mode,'claims':generated['claims'],'attempts':generated['attempts'],
            'reason':'Olgu açıklaması hesaplanan kanıttan hazırlanır. Yerel model seçildiğinde mevzuat bağlantısı ve belge isteme önceliğini yapılandırır.',
            'legal_validation':False,'semantic_validation':False,'generation_method':'bounded_evidence',
            'checks':['finite_evidence_selection'],'telemetry':generated.get('telemetry')}
        locked=body.provider=='ollama'
        if locked and not lock.acquire(blocking=False): raise HTTPException(429,'Yerel mevzuat gerekçelendirmesi devam ediyor. Tamamlandıktan sonra yeniden deneyin.')
        try: result['legal_reasoning']=reason(result,body.provider,client_factory=local_model_client)
        finally:
            if locked: lock.release()
        snapshot={'input':body.model_dump(mode='json',exclude_none=True),'result':result,'created_at':date.today().isoformat(),
                  'app_version':VERSION,'explainer_version':generated['version']}
        token=sessions.put(snapshot)
        return {**result,'review_session_id':token}

    @app.get('/api/operator/cases')
    def cases(q:str=Query('',max_length=200),status:Literal['open','in_review','awaiting_documents','closed']|None=None,
              limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0)):
        return store.list(q,status,limit,offset)

    @app.post('/api/operator/cases')
    def save_case(body:SaveCase):
        snapshot=sessions.get(body.session_id)
        if snapshot['result']['analysis_sha256']!=body.expected_analysis_sha256: raise HTTPException(409,'İnceleme bu oturumla eşleşmedi.')
        drafts = snapshot['result'].get('model_rationales')
        if (drafts['bundle_sha256'] if drafts else None) != body.expected_model_rationales_sha256:
            raise HTTPException(409,'Model gerekçesinin kimliği bu oturumla eşleşmedi.')
        rag = snapshot['result'].get('rag_rationales')
        if (rag['bundle_sha256'] if rag else None) != body.expected_rag_rationales_sha256:
            raise HTTPException(409,'RAG açıklamasının kimliği bu oturumla eşleşmedi.')
        process=snapshot['result'].get('process_review')
        if (process['review_sha256'] if process else None)!=body.expected_process_sha256:
            raise HTTPException(409,'Süreç incelemesinin kimliği bu oturumla eşleşmedi.')
        process_rag=snapshot['result'].get('process_rag_rationales')
        if (process_rag['bundle_sha256'] if process_rag else None)!=body.expected_process_rag_sha256:
            raise HTTPException(409,'Süreç açıklamasının kimliği bu oturumla eşleşmedi.')
        if 'tender_review' in snapshot['result'] and snapshot['result']['tender_review']['review_sha256']!=body.expected_tender_sha256:
            raise HTTPException(409,'İhale incelemesinin kimliği bu oturumla eşleşmedi.')
        if 'contract_review' in snapshot['result'] and snapshot['result']['contract_review']['review_sha256']!=body.expected_contract_sha256:
            raise HTTPException(409,'Sözleşme incelemesinin kimliği bu oturumla eşleşmedi.')
        if 'payment_review' in snapshot['result'] and snapshot['result']['payment_review']['review_sha256']!=body.expected_payment_sha256:
            raise HTTPException(409,'Ödeme mutabakatının kimliği bu oturumla eşleşmedi.')
        if 'budget_review' in snapshot['result'] and snapshot['result']['budget_review']['review_sha256']!=body.expected_budget_sha256:
            raise HTTPException(409,'Yıllık ödenek incelemesinin kimliği bu oturumla eşleşmedi.')
        case,created=store.save(body.session_id,snapshot,body.title,body.actor or 'Yerel kullanıcı')
        return {'case':case,'created':created}

    @app.get('/api/operator/cases/{identity}')
    def get_case(identity:UUID):
        case=store.get(str(identity)); result=case['snapshot']['result']
        try: compatible=result['engine_sha256']==engine_fingerprint() and result['source_verification']['registry_sha256']==Corpus().registry_sha256
        except CorpusError: compatible=False
        return {**case,'current_compatible':compatible}

    @app.patch('/api/operator/cases/{identity}')
    def update_case(identity:UUID,change:CaseUpdate): return store.update(str(identity),change)

    @app.delete('/api/operator/cases/{identity}',status_code=204)
    def delete_case(identity:UUID,expected_revision:int=Query(...,ge=1)):
        store.delete(str(identity),expected_revision); return Response(status_code=204)

    @app.get('/api/operator/cases/{identity}/report')
    def report(identity:UUID):
        html,csp=printable(store.get(str(identity)))
        return HTMLResponse(html,headers={'Content-Security-Policy':csp,'Cache-Control':'no-store'})

    @app.get('/api/operator/cases/{identity}/input')
    def saved_input(identity:UUID):
        case=store.get(str(identity))
        return {'version':ENGINE_VERSION,'input':case['snapshot']['input'],'title':case['title'],
                **({'process_input':case['snapshot']['result']['process_review']['input']} if 'process_review' in case['snapshot']['result'] else {}),
                **({'tender_input':case['snapshot']['result']['tender_review']['input']} if 'tender_review' in case['snapshot']['result'] else {}),
                **({'contract_input':case['snapshot']['result']['contract_review']['input']} if 'contract_review' in case['snapshot']['result'] else {}),
                **({'payment_input':case['snapshot']['result']['payment_review']['input']} if 'payment_review' in case['snapshot']['result'] else {})}

    @app.get('/api/operator/backup')
    def backup():
        try: raw=store.backup()
        except ValueError: raise HTTPException(413,'Yedek boyutu sınırı aşıldı. İncelemeleri ayrı ayrı raporlayın.') from None
        return Response(raw,media_type='application/gzip',headers={'Content-Disposition':f'attachment; filename="satinalma-yedek-{date.today()}.json.gz"'})

    @app.post('/api/operator/backup/preview')
    async def restore_preview(file:UploadFile=File(...)):
        try: parsed=await run_in_threadpool(store.preview_restore, await file.read(MAX_BACKUP_BYTES+1))
        except ValueError: raise HTTPException(422,'Yedek dosyası okunamadı veya bütünlük denetimini geçmedi.') from None
        finally: await file.close()
        return {'preview_id':restores.put(parsed['data']),**parsed['summary'],'overwrites_existing':False}

    @app.post('/api/operator/backup/restore')
    def restore(body:RestoreConfirm): return store.restore(restores.get(body.preview_id))

    dist=root/'web/dist'
    if (dist/'index.html').is_file():
        app.mount('/assets',StaticFiles(directory=dist/'assets'),name='assets')
        @app.get('/{path:path}',include_in_schema=False)
        def interface(path:str):
            if path.startswith('api/'): raise HTTPException(404,'Bu işlem yerel uygulamada bulunmuyor.')
            return FileResponse(dist/'index.html')
    return app
