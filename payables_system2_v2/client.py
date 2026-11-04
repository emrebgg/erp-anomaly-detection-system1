"""Free-only providers with V2 grounded explanations and per-record citation schemas."""
import time

from payables_system2.client import Client as BaseClient, Settings, ProviderError
from .protocol import messages, schema_for, validate


class Client(BaseClient):
    def infer(self, payload):
        attempts=[];started=time.monotonic();input_tokens=output_tokens=0
        for _ in range(2):
            answer=self._infer_once(payload,attempts)
            input_tokens+=answer['usage'].get('input_tokens',answer['usage'].get('prompt_tokens',0)) or 0
            output_tokens+=answer['usage'].get('output_tokens',answer['usage'].get('completion_tokens',0)) or 0
            try:
                validate(answer['text'],payload)
                error=None
            except ValueError as exc:
                error=str(exc)[:1200]
            attempts.append({'text':answer['text'],'validation_error':error,'usage':answer['usage']})
            if error is None:break
        answer['attempts']=attempts
        answer['usage']={'input_tokens':input_tokens,'output_tokens':output_tokens}
        answer['elapsed_seconds']=round(time.monotonic()-started,3)
        return answer

    def _infer_once(self, payload, attempts):
        settings=self.settings
        if settings.provider=='evren':self.verify_free()
        body={'model':settings.model,'messages':messages(payload),'stream':False}
        if attempts:
            body['messages'].extend([{'role':'assistant','content':attempts[-1]['text']},
                {'role':'user','content':'Repair only the JSON contract and citations using the SAME supplied evidence. No new evidence or evaluator answers are available. Validation error: '+attempts[-1]['validation_error']+
                 '\nKeep one or two short claims, each with one supplied fact_id and that fact\'s COMPLETE evidence_aliases. Return the full corrected object.'}])
        if settings.provider=='ollama':
            path='/api/chat'
            body.update(format=schema_for(payload),think=False,options={'temperature':0,'seed':2209,
                        'num_ctx':16384,'num_predict':settings.max_output_tokens})
        else:
            path='/v1/chat/completions'
            body.update(temperature=0,max_tokens=settings.max_output_tokens,thinking=False,seed=2209,
                        response_format={'type':'json_object'})
        started=time.monotonic();data=self.request('POST',path,json=body)
        if settings.provider=='ollama':
            if data.get('done') is not True or data.get('done_reason')=='length':raise ProviderError('Incomplete local generation')
            text=data['message']['content']
            usage={'input_tokens':data.get('prompt_eval_count'),'output_tokens':data.get('eval_count')}
        else:
            choice=data['choices'][0]
            if choice.get('finish_reason')!='stop':raise ProviderError('Incomplete EVREN generation')
            text=choice['message']['content'];usage=data.get('usage') or {}
        if not isinstance(text,str):raise ProviderError('No textual answer')
        return {'text':text,'usage':usage,'elapsed_seconds':round(time.monotonic()-started,3),
                'returned_model':data.get('model'),'system_fingerprint':data.get('system_fingerprint')}
