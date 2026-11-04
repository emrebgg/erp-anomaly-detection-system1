"""Interactive guarded explanations, with deterministic fallback and no benchmark promotion."""
from pathlib import Path
import os
import threading
from uuid import uuid4

from fastapi import APIRouter,HTTPException
from pydantic import BaseModel,Field
from typing import Literal
from payables_system2.adapter import Population
from payables_system2.pipeline import write
from payables_system2.protocol import digest
from payables_system2_v2.experiment import evidence_for,inference_payload
from payables_system2_v2.retrieval import Retriever
from . import VERSION
from .client import Client,Settings,ProviderError
from .protocol import fingerprint
from .templates import fallback_verdict,observations


class ReviewInput(BaseModel):
    cohort:str=Field(min_length=1,max_length=50,pattern=r'^(synb2b|finrca)_[0-9]+$')
    identity:str=Field(min_length=1,max_length=160)
    provider:Literal['ollama','evren','template']='ollama'


def router(root):
    root=Path(root).resolve();api=APIRouter(prefix='/api/payables-system2-v3')
    lock=threading.Lock();state={'cache':{}}
    @api.post('/review')
    def review(body:ReviewInput):
        if not lock.acquire(blocking=False):raise HTTPException(429,'Bir açıklama hazırlanıyor; tamamlandığında yeniden deneyin.')
        client=None
        try:
            if 'population' not in state:
                state['population']=Population(root);state['retriever']=Retriever()
            population=state['population']
            match=population.rows.loc[population.rows.cohort.eq(body.cohort)&population.rows.identity.eq(body.identity)]
            if len(match)!=1:raise HTTPException(404,'Kaynak kayıt bulunamadı.')
            row=match.iloc[0].to_dict();bundle=evidence_for(population,state['retriever'],row)
            payload=inference_payload(bundle,row,'assisted')
            model={'ollama':'qwen3.5:9b-q8_0','evren':'deepseek-v4.1-flash','template':None}[body.provider]
            cache_id=digest({'payload':payload,'provider':body.provider,'model':model,'protocol':fingerprint()})
            if cache_id in state['cache']:return {**state['cache'][cache_id],'cached':True}
            if body.provider=='template':
                answer={'status':'template_only','verdict':fallback_verdict(payload,'Kaynaklardan hesaplanan gözlemler gösteriliyor.'),
                        'attempts':[],'usage':{},'audit':{'passed':None,'errors':[],'semantic_validation':False,'legal_validation':False}}
            else:
                key_file=os.environ.get('SYSTEM2_KEY_FILE') or str(Path.home()/'Desktop/evrenkey.txt')
                settings=Settings(body.provider,model,key_file if body.provider=='evren' else None,1800)
                try:
                    client=Client(settings);answer=client.infer(payload)
                except (ProviderError,OSError) as exc:
                    answer={'status':'template_fallback','verdict':fallback_verdict(payload),
                        'attempts':[],'usage':{},'audit':{'passed':False,'errors':[{'code':type(exc).__name__}],
                            'semantic_validation':False,'legal_validation':False}}
            mode=answer['status']
            reason={'validated_llm':'LLM yanıtı atıf, sayı, tarih ve kimlik destek kontrollerini geçti; anlam doğruluğu insan incelemesi gerektirir.',
                'template_fallback':'LLM yanıtı kullanılamadı veya kontrolleri geçemedi. Kaynaklardan üretilen şablon gözlemler gösteriliyor.',
                'template_only':'Model çağrısı yapılmadı. Yalnız kaynak kayıtlarından hesaplanan gözlemler gösteriliyor.'}[mode]
            result={'version':VERSION,'sample':{'sample_id':digest({'cohort':body.cohort,'identity':body.identity})[:24],
                'source':row['source'],'cohort':body.cohort,'identity':body.identity,'baseline_class':row['baseline_class'],
                'llm_class':answer['verdict']['classification'],'hybrid_class':row['baseline_class']},
                'verdict':answer['verdict'],'fusion':{'classification':row['baseline_class'],'changed':False,
                    'reason':'Bu incelemede temel model kararı korunur; açıklamanın kaynakları ayrıca değerlendirilebilir.'},
                'evidence':{'records':bundle['canonical_records'],'computed_facts':payload['computed_facts'],
                    'search_coverage':payload['search_coverage'],'policy_cards':payload['policy_cards']},
                'observations':observations(payload),'reliability':{'mode':mode,'reason':reason,
                    'attempts':len(answer['attempts']),'semantic_validation':False,'legal_validation':False,
                    'checks':answer['audit'].get('checks',[])},
                'interactive_only':True,'included_in_benchmark':False,'classification_promoted':False,
                'provider':body.provider,'model':model,'cached':False}
            # Raw attempts are retained server-side, including a failed correction request.
            write(root/'outputs'/VERSION/'interactive'/(uuid4().hex+'.json'),
                {'result':result,'inference':answer,'payload_sha256':digest(payload),'protocol':fingerprint()})
            if mode!='template_fallback':state['cache'][cache_id]=result
            return result
        except HTTPException:raise
        except (OSError,ValueError,KeyError,TypeError) as exc:
            raise HTTPException(503,'Kaynak kanıtı doğrulanamadı; açıklama hazırlanamadı.') from exc
        finally:
            if client:client.close()
            lock.release()
    return api
