"""Published explanation explorer and explicitly requested, free-only interactive review."""
from pathlib import Path
import os
import re
import threading

from fastapi import APIRouter,HTTPException,Query
from pydantic import BaseModel,Field
from typing import Literal

from payables_system2.adapter import Population
from payables_system2.pipeline import read,sha,write
from payables_system2.protocol import digest
from . import VERSION
from .experiment import folder_for,evidence_for,inference_payload
from .retrieval import Retriever
from .client import Client,Settings,ProviderError
from .protocol import validate,INSTRUCTION
from .fusion import combine


def identifier(value):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,160}',value):raise LookupError('Geçersiz deney kimliği.')
    return value


def entries(root):
    folder=Path(root)/'docs/benchmarks'/VERSION
    if not (folder/'index.json').exists():return []
    index=read(folder/'index.json')
    if index.get('version')!=VERSION:raise ValueError('Result version differs')
    for entry in index['reports']:
        identifier(entry['id']);identifier(entry['run_id']);identifier(entry['variant'])
        if entry['file']!=entry['id']+'.json' or sha(folder/entry['file'])!=entry['sha256']:raise ValueError('Published result differs')
    return index['reports']


def reports(root):
    items=entries(root);folder=Path(root)/'docs/benchmarks'/VERSION
    return {'version':VERSION,'status':'available' if items else 'not_run','reports':[read(folder/e['file']) for e in items]}


def case_data(root,report_id):
    identifier(report_id)
    matches=[e for e in entries(root) if e['id']==report_id]
    if len(matches)!=1:raise LookupError('Deney sonucu bulunamadı.')
    entry=matches[0];path=folder_for(root,entry['run_id'])/entry['variant']/'evaluated_cases.json'
    if sha(path)!=entry['cases_sha256']:raise ValueError('Explanation evidence changed')
    return read(path)


class ReviewInput(BaseModel):
    cohort:str=Field(min_length=1,max_length=50,pattern=r'^(synb2b|finrca)_[0-9]+$')
    identity:str=Field(min_length=1,max_length=160)
    provider:Literal['ollama','evren']='ollama'


def router(root):
    root=Path(root).resolve();api=APIRouter(prefix='/api/payables-system2-v2')
    review_lock=threading.Lock();state={}
    def serve(fn,*args):
        try:return fn(*args)
        except LookupError as exc:raise HTTPException(404,str(exc)) from exc
        except (OSError,ValueError,KeyError,TypeError) as exc:raise HTTPException(503,'System 2 V2 sonucu veya kaynak kanıtı doğrulanamadı.') from exc
    @api.get('/reports')
    def published():return serve(reports,root)
    @api.get('/cases')
    def cases(report_id:str=Query(max_length=160),source:Literal['synb2b','finrca']='synb2b',outcome:Literal['all','changed','missed']='all'):
        def get():
            selected=[c['sample'] for c in case_data(root,report_id) if c['sample']['source']==source]
            if outcome=='changed':selected=[r for r in selected if r['changed']]
            if outcome=='missed':selected=[r for r in selected if r['actual_class'] in ['invoice_repeat','payment_validity','payment_balance','account_matching'] and r['hybrid_class'] not in ['invoice_repeat','payment_validity','payment_balance','account_matching']]
            return {'rows':selected,'total':len(selected)}
        return serve(get)
    @api.get('/case/{report_id}/{sample_id}')
    def detail(report_id:str,sample_id:str):
        def get():
            identifier(sample_id);selected=[c for c in case_data(root,report_id) if c['sample']['sample_id']==sample_id]
            if len(selected)!=1:raise LookupError('İnceleme kaydı bulunamadı.')
            return {'version':VERSION,**selected[0]}
        return serve(get)
    @api.post('/review')
    def review(body:ReviewInput):
        if not review_lock.acquire(blocking=False):raise HTTPException(429,'Bir LLM incelemesi sürüyor. Tamamlandığında yeniden deneyin.')
        client=None
        try:
            if 'population' not in state:state['population']=Population(root);state['retriever']=Retriever()
            population=state['population']
            match=population.rows.loc[population.rows.cohort.eq(body.cohort)&population.rows.identity.eq(body.identity)]
            if len(match)!=1:raise HTTPException(404,'Kaynak kayıt bulunamadı.')
            row=match.iloc[0].to_dict();bundle=evidence_for(population,state['retriever'],row)
            payload=inference_payload(bundle,row,'assisted')
            model='qwen3.5:9b-q8_0' if body.provider=='ollama' else 'deepseek-v4.1-flash'
            key_file=os.environ.get('SYSTEM2_KEY_FILE') or str(Path.home()/'Desktop'/'evrenkey.txt')
            settings=Settings(body.provider,model,key_file if body.provider=='evren' else None,1800)
            cache_id=digest({'payload':payload,'settings':settings.public(),'instruction':INSTRUCTION})
            path=root/'outputs'/VERSION/'interactive'/(cache_id+'.json')
            if path.exists():return read(path)
            client=Client(settings);client.verify_free()
            answer=client.infer(payload);verdict=validate(answer['text'],payload)
            response={'status':'ok','verdict':verdict}
            fusion=combine(row,response,bundle)
            result={'version':VERSION,'sample':{'sample_id':digest({'cohort':body.cohort,'identity':body.identity})[:24],
                'cohort':body.cohort,'identity':body.identity,'source':row['source'],
                'baseline_class':row['baseline_class'],'llm_class':verdict['classification'],'hybrid_class':fusion['classification']},
                'verdict':verdict,'fusion':fusion,
                'evidence':{'records':bundle['canonical_records'],'computed_facts':bundle['payload']['computed_facts'],
                    'search_coverage':bundle['payload']['search_coverage'],'policy_cards':bundle['payload']['policy_cards']},
                'interactive_only':True,'included_in_benchmark':False,'provider':body.provider,'model':model}
            write(path,result)
            return result
        except HTTPException:raise
        except ProviderError as exc:raise HTTPException(503,'LLM servisi kullanılamadı: '+str(exc)) from exc
        except (OSError,ValueError,KeyError,TypeError) as exc:raise HTTPException(503,'LLM açıklaması veya kaynak atıfları doğrulanamadı; ana ML kararı korunuyor.') from exc
        finally:
            if client:client.close()
            review_lock.release()
    return api
