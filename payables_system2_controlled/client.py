"""Only the system instruction varies; decoding, schema, literal audit and repair are common."""
import time
from payables_system2.client import Client as BaseClient,Settings,ProviderError
from payables_system2_v3.protocol import validate,audit_verdict,schema_for
from payables_system2_v3.templates import fallback_verdict
from .conditions import messages_for

REPAIR='Repair the complete answer using the SAME evidence. Use one supplied fact per claim when facts exist and include its complete source list. Omit numbers, dates and F/R/P codes from prose if unsure. Validation error: '


class Client(BaseClient):
    def __init__(self,settings,identity,transport=None):
        super().__init__(settings,transport=transport);self.identity=identity

    def infer(self,payload,arm):
        chat=messages_for(payload,arm);attempts=[];tokens={'input_tokens':0,'output_tokens':0}
        started=time.monotonic();last_error=None
        for number in range(1,3):
            entry={'attempt':number,'text':None,'usage':None,'error':None}
            attempts.append(entry)
            try:
                if self.verify_free()!=self.identity:raise ProviderError('Provider identity changed')
                body={'model':self.settings.model,'messages':chat,'stream':False}
                if self.settings.provider=='ollama':
                    path='/api/chat';body.update(format=schema_for(payload),think=False,
                        options={'temperature':0,'seed':2209,'num_ctx':16384,'num_predict':self.settings.max_output_tokens})
                else:
                    path='/v1/chat/completions';body.update(temperature=0,seed=2209,thinking=False,
                        max_tokens=self.settings.max_output_tokens,response_format={'type':'json_object'})
                data=self.request('POST',path,json=body)
                if self.settings.provider=='ollama':
                    text=data.get('message',{}).get('content');complete=data.get('done') is True and data.get('done_reason')!='length'
                    usage={'input_tokens':data.get('prompt_eval_count',0),'output_tokens':data.get('eval_count',0)}
                else:
                    choice=data['choices'][0];text=choice['message']['content'];complete=choice.get('finish_reason')=='stop'
                    usage=data.get('usage') or {}
                entry.update(text=text,usage=usage,returned_model=data.get('model'),system_fingerprint=data.get('system_fingerprint'))
                tokens['input_tokens']+=usage.get('input_tokens',usage.get('prompt_tokens',0)) or 0
                tokens['output_tokens']+=usage.get('output_tokens',usage.get('completion_tokens',0)) or 0
                if not isinstance(text,str) or not complete:raise ValueError('Incomplete generation')
                verdict=validate(text,payload)
                return {'status':'validated_llm','verdict':verdict,'audit':audit_verdict(verdict,payload),
                        'attempts':attempts,'usage':tokens,'elapsed_seconds':round(time.monotonic()-started,3)}
            except ProviderError as exc:
                last_error=str(exc);entry['error']=last_error;break
            except (ValueError,KeyError,TypeError,IndexError) as exc:
                last_error=str(exc).split('\n')[0][:300] if isinstance(exc,ValueError) else type(exc).__name__
                entry['error']=last_error
                if number==1 and entry['text']:
                    chat += [{'role':'assistant','content':entry['text']},{'role':'user','content':REPAIR+last_error}]
                else:break
        return {'status':'template_fallback','verdict':fallback_verdict(payload),'audit':{'passed':False,
            'errors':[{'code':'unavailable_or_rejected','detail':last_error}],'semantic_validation':False},
            'attempts':attempts,'usage':tokens,'elapsed_seconds':round(time.monotonic()-started,3)}
