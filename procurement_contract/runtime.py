import re
from payables_system2.client import Client, ProviderError, Settings
from payables_system2.protocol import canonical
from procurement_legal.explanation import MODEL
from procurement_reasoning.core import packet, schema, validate_selection
from procurement_reasoning.runtime import INSTRUCTION
from .core import assemble, compute


def review(request,base_hash,source,client_factory=Client):
    value=compute(request,base_hash,source); payload=packet(value['entries'])
    if request.provider=='template': return assemble(request,base_hash,source)
    if not payload['entries']: return assemble(request,base_hash,source,mode='no_eligible_basis',failure_code='no_eligible_basis')
    if len(payload['entries'])>16 or len(canonical(payload).encode())>48*1024:
        return assemble(request,base_hash,source,mode='fallback',failure_code='payload_limit')
    client=None; attempts=0
    try:
        client=client_factory(Settings('ollama',MODEL,max_output_tokens=2400,timeout=120.))
        identity=client.verify_free(); attempts=1
        response=client.request('POST','/api/chat',json={'model':MODEL,'stream':False,'think':False,'format':schema(payload),
            'messages':[{'role':'system','content':INSTRUCTION},{'role':'user','content':canonical(payload)}],
            'options':{'temperature':0,'seed':2209,'num_ctx':16384,'num_predict':2400}})
        if response.get('done') is not True or response.get('done_reason')=='length': raise ValueError('incomplete_generation')
        selected=validate_selection(response['message']['content'],payload)
        return assemble(request,base_hash,source,selection=selected,mode='llm_selection',attempts=attempts,
            telemetry={'model_digest':identity['model_digest'],'input_tokens':response.get('prompt_eval_count'),'output_tokens':response.get('eval_count')})
    except (ProviderError,ValueError,TypeError,KeyError,OSError) as exc:
        text=str(exc)
        return assemble(request,base_hash,source,mode='fallback',attempts=attempts,failure_code=text if re.fullmatch('[A-Za-z0-9_]+',text) else type(exc).__name__)
    finally:
        if client: client.close()
