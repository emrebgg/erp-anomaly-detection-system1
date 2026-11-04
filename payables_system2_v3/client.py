"""Free-only inference with bounded repair, retained failures and explicit template fallback."""
import time
from payables_system2.client import Client as BaseClient,Settings,ProviderError
from .protocol import messages,schema_for,validate,audit_verdict
from .templates import fallback_verdict


class Client(BaseClient):
    def infer(self,payload):
        started=time.monotonic();attempts=[];input_tokens=output_tokens=0
        chat=messages(payload);last_error=None
        for attempt in range(2):
            try:
                self.verify_free()
                body={'model':self.settings.model,'messages':chat,'stream':False}
                if self.settings.provider=='ollama':
                    path='/api/chat';body.update(format=schema_for(payload),think=False,
                        options={'temperature':0,'seed':2209,'num_ctx':16384,'num_predict':self.settings.max_output_tokens})
                else:
                    path='/v1/chat/completions';body.update(temperature=0,seed=2209,thinking=False,
                        max_tokens=self.settings.max_output_tokens,response_format={'type':'json_object'})
                data=self.request('POST',path,json=body)
                if self.settings.provider=='ollama':
                    text=data.get('message',{}).get('content')
                    usage={'input_tokens':data.get('prompt_eval_count',0),'output_tokens':data.get('eval_count',0)}
                    complete=data.get('done') is True and data.get('done_reason')!='length'
                else:
                    choice=data['choices'][0];text=choice['message']['content'];usage=data.get('usage') or {}
                    complete=choice.get('finish_reason')=='stop'
                input_tokens+=usage.get('input_tokens',usage.get('prompt_tokens',0)) or 0
                output_tokens+=usage.get('output_tokens',usage.get('completion_tokens',0)) or 0
                record={'attempt':attempt+1,'text':text,'usage':usage,'returned_model':data.get('model'),
                        'validation_error':None,'provider_error':None}
                attempts.append(record)
                if not complete or not isinstance(text,str):raise ValueError('Incomplete generation')
                verdict=validate(text,payload)
                return {'status':'validated_llm','verdict':verdict,'audit':audit_verdict(verdict,payload),
                        'attempts':attempts,'usage':{'input_tokens':input_tokens,'output_tokens':output_tokens},
                        'elapsed_seconds':round(time.monotonic()-started,3)}
            except ProviderError as exc:
                last_error=str(exc)
                attempts.append({'attempt':attempt+1,'text':None,'provider_error':last_error,'validation_error':None,'usage':None})
                # Availability/free-access failures do not trigger repeated provider requests.
                break
            except (ValueError,KeyError,TypeError,IndexError) as exc:
                last_error=str(exc).split('\n')[0][:300] if isinstance(exc,ValueError) else type(exc).__name__
                if attempts and attempts[-1]['attempt']==attempt+1:attempts[-1]['validation_error']=last_error
                else:attempts.append({'attempt':attempt+1,'text':None,'validation_error':last_error,'provider_error':None,'usage':None})
                if attempt==0 and attempts[-1].get('text'):
                    chat += [{'role':'assistant','content':attempts[-1]['text']},
                        {'role':'user','content':'Repair the same evidence-based answer. Error: '+last_error+
                         '. Use one fact per claim and its complete source list. Omit all numeric literals, dates and F/R/P codes from prose; the application displays exact facts separately. Return the complete JSON object.'}]
                else:break
        verdict=fallback_verdict(payload)
        return {'status':'template_fallback','verdict':verdict,'audit':{'passed':False,'errors':[{'code':'llm_unavailable_or_rejected','detail':last_error}],
                'semantic_validation':False,'legal_validation':False},'attempts':attempts,
                'usage':{'input_tokens':input_tokens,'output_tokens':output_tokens},
                'elapsed_seconds':round(time.monotonic()-started,3)}
