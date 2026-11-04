"""Read-only progress, aggregate reports and source-linked experimental cases."""
from pathlib import Path
import json
import re
import threading
from collections import OrderedDict
from uuid import uuid4
from typing import Literal
from fastapi import APIRouter,HTTPException,Query
from payables_system2.pipeline import read,sha
from . import VERSION
from .conditions import ARMS
from .pipeline import folder_for,PROVIDERS
from .pipeline import Population,Retriever,evidence_for,settings_for,code_hashes
from .conditions import payload_for
from .client import Client,BaseClient,ProviderError
from payables_system2_v3.service import ReviewInput
from payables_system2_v3.templates import fallback_verdict,observations
from payables_system2.pipeline import write
from payables_system2.protocol import digest


def identifier(value):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,159}',value):raise LookupError('Geçersiz deney kimliği.')
    return value


def entries(root):
    public=Path(root)/'docs/benchmarks'/VERSION
    if not (public/'index.json').exists():return []
    index=read(public/'index.json')
    if index.get('version')!=VERSION:raise ValueError('Result version differs')
    for entry in index['reports']:
        identifier(entry['id']);folder_for(root,entry['run_id'])
        if entry['provider'] not in PROVIDERS or entry['file']!=entry['id']+'.json':raise ValueError('Invalid index entry')
        if sha(public/entry['file'])!=entry['sha256']:raise ValueError('Published report differs')
    return index['reports']


def reports(root):
    selected=entries(root);public=Path(root)/'docs/benchmarks'/VERSION
    return {'version':VERSION,'status':'available' if selected else 'not_complete',
            'reports':[read(public/e['file']) for e in selected]}


def cases_for(root,report_id):
    identifier(report_id);found=[e for e in entries(root) if e['id']==report_id]
    if len(found)!=1:raise LookupError('Deney raporu bulunamadı.')
    entry=found[0];path=folder_for(root,entry['run_id'])/entry['provider']/'cases.json'
    if sha(path)!=entry['cases_sha256']:raise ValueError('Case evidence changed')
    return read(path)


def progress(root):
    runs=[]
    for path in sorted((Path(root)/'outputs'/VERSION).glob('*/plan.json')):
        plan=read(path);providers=[]
        for provider in plan['providers']:
            dest=path.parent/provider;completed=[]
            journal=dest/'responses.jsonl'
            if journal.exists():
                for line in journal.read_text(encoding='utf-8',errors='replace').splitlines():
                    try:completed.append(json.loads(line))
                    except ValueError:continue
            providers.append({'provider':provider,'completed':len(completed),'total':plan['jobs_per_provider'],
                'validated':sum(r['status']=='validated_llm' for r in completed),
                'locked':(dest/'inference_lock.json').exists()})
        runs.append({'run_id':plan['run_id'],'records':plan['records'],'providers':providers,
            'evaluated':(path.parent/'evaluation_lock.json').exists()})
    return {'version':VERSION,'runs':runs}


def router(root):
    root=Path(root).resolve();api=APIRouter(prefix='/api/payables-system2-controlled')
    review_lock=threading.Lock();state={'cache':OrderedDict()}
    def serve(fn,*args):
        try:return fn(*args)
        except LookupError as exc:raise HTTPException(404,str(exc)) from exc
        except (OSError,ValueError,KeyError,TypeError) as exc:raise HTTPException(503,'Deney sonucu veya kaynak bütünlüğü doğrulanamadı.') from exc
    @api.get('/reports')
    def get_reports():return serve(reports,root)
    @api.get('/progress')
    def get_progress():return serve(progress,root)
    @api.get('/cases')
    def cases(report_id:str=Query(max_length=160),arm:Literal['v2_full','v3_full','v3_primary']='v3_full',
              source:Literal['synb2b','finrca']='synb2b',outcome:Literal['all','changed','missed']='all'):
        def selected():
            rows=[{**c['sample'],'mode':c['mode']} for c in cases_for(root,report_id)
                  if c['arm']==arm and c['sample']['source']==source]
            targets={'invoice_repeat','payment_validity','payment_balance','account_matching'}
            if outcome=='changed':rows=[r for r in rows if r['changed']]
            if outcome=='missed':rows=[r for r in rows if r['actual_class'] in targets and r['hybrid_class'] not in targets]
            return {'rows':rows,'total':len(rows)}
        return serve(selected)
    @api.get('/case/{report_id}/{sample_id}/{arm}')
    def case(report_id:str,sample_id:str,arm:Literal['v2_full','v3_full','v3_primary']):
        def selected():
            identifier(sample_id);rows=[c for c in cases_for(root,report_id) if c['arm']==arm and c['sample']['sample_id']==sample_id]
            if len(rows)!=1:raise LookupError('Deney vakası bulunamadı.')
            row=rows[0];mode=row['mode']
            return {'version':VERSION,**row,'reliability':{'mode':mode,'attempts':row['attempt_count'],
                'reason':'Bu görünüm dondurulmuş deney yanıtını gösterir. Anlamsal doğruluk insan değerlendirmesi gerektirir.',
                'checks':row['audit'].get('checks',[]),'semantic_validation':False,'legal_validation':False}}
        return serve(selected)
    @api.post('/review')
    def review(body:ReviewInput):
        if not review_lock.acquire(blocking=False):raise HTTPException(429,'Bir açıklama hazırlanıyor; bitince yeniden deneyin.')
        client=probe=None
        try:
            if 'population' not in state:
                state['population']=Population(root);state['retriever']=Retriever()
            population=state['population']
            selected=population.rows.loc[population.rows.cohort.eq(body.cohort)&population.rows.identity.eq(body.identity)]
            if len(selected)!=1:raise HTTPException(404,'Kaynak kayıt bulunamadı.')
            row=selected.iloc[0].to_dict();bundle=evidence_for(population,state['retriever'],row)
            payload=payload_for(bundle,row,'v3_full')
            key=digest({'payload':payload,'provider':body.provider,'code':code_hashes()})
            if key in state['cache']:
                state['cache'].move_to_end(key)
                return {**state['cache'][key],'cached':True}
            answer={'status':'template_only','verdict':fallback_verdict(payload,'Kodla hesaplanan kaynak gözlemleri gösteriliyor.'),
                    'attempts':[],'usage':{},'audit':{'passed':None,'errors':[],'semantic_validation':False}}
            model=None
            if body.provider!='template':
                try:
                    settings=settings_for(body.provider);model=settings.model
                    probe=BaseClient(settings);identity=probe.verify_free();probe.close();probe=None
                    client=Client(settings,identity);answer=client.infer(payload,'v3_full')
                except (ProviderError,OSError) as exc:
                    answer.update(status='template_fallback',audit={'passed':False,'errors':[{'code':type(exc).__name__}],'semantic_validation':False})
            mode=answer['status']
            reason={'validated_llm':'LLM metni atıf ve kaynak kapsamındaki sayı/tarih/kimlik kontrollerini geçti; anlam doğruluğu insan incelemesi gerektirir.',
                'template_only':'Model çağrısı yapılmadı. Kaynak kayıtlarından kodla üretilmiş gözlemler gösteriliyor.',
                'template_fallback':'LLM kullanılamadı veya kontrolleri geçemedi; kaynak şablonu gösteriliyor.'}[mode]
            result={'version':VERSION,'sample':{'sample_id':digest({'cohort':body.cohort,'identity':body.identity})[:24],
                'source':row['source'],'cohort':body.cohort,'identity':body.identity,'baseline_class':row['baseline_class'],
                'llm_class':answer['verdict']['classification'],'hybrid_class':row['baseline_class']},
                'verdict':answer['verdict'],'fusion':{'classification':row['baseline_class'],'changed':False,
                    'reason':'Güncel açıklama incelemesinde temel model kararı korunur.'},
                'reliability':{'mode':mode,'reason':reason,'attempts':len(answer['attempts']),
                    'checks':answer['audit'].get('checks',[]),'semantic_validation':False,'legal_validation':False},
                'evidence':{'records':bundle['canonical_records'],'computed_facts':payload['computed_facts'],
                    'search_coverage':payload['search_coverage'],'policy_cards':payload['policy_cards']},
                'observations':observations(payload),'provider':body.provider,'model':model,
                'interactive_only':True,'included_in_benchmark':False,'classification_promoted':False,'cached':False}
            write(root/'outputs'/VERSION/'interactive'/(uuid4().hex+'.json'),
                {'result':result,'inference':answer,'payload_sha256':digest(payload),'code_sha256':code_hashes()})
            if mode!='template_fallback':
                state['cache'][key]=result
                if len(state['cache'])>128:state['cache'].popitem(last=False)
            return result
        except HTTPException:raise
        except (OSError,ValueError,KeyError,TypeError) as exc:
            raise HTTPException(503,'Kaynak bütünlüğü doğrulanamadı; açıklama hazırlanamadı.') from exc
        finally:
            if client:client.close()
            if probe:probe.close()
            review_lock.release()
    return api
