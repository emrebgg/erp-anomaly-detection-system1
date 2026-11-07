"""Local model setup inspection; metadata only, never a generation request."""
from datetime import datetime, timezone
import re

from payables_system2.client import ProviderError, Settings
from procurement_legal.explanation import MODEL


def inspect(client_factory):
    value={'version':'procurement_local_model_status_v1','provider':'ollama','model':MODEL,
        'state':'not_verified','model_digest':None,'calls_llm':False,
        'verification_scope':'installed_model_metadata','checked_at':datetime.now(timezone.utc).isoformat()}
    client=None
    try:
        client=client_factory(Settings('ollama',MODEL,max_output_tokens=100,timeout=3))
        identity=client.verify_free()
        if (type(identity) is dict and identity.get('provider')=='ollama' and identity.get('model')==MODEL
                and type(identity.get('model_digest')) is str and re.fullmatch('[a-f0-9]{64}',identity['model_digest'])):
            value.update(state='available',model_digest=identity['model_digest'])
    except ProviderError as exc:
        code=str(exc)
        value['state']=('model_missing' if code=='Requested local model is not installed' else
                        'service_unavailable' if code in ('ConnectError','ConnectTimeout','ReadTimeout','NetworkError') else 'not_verified')
    except (ValueError,KeyError,TypeError,OSError):
        pass
    finally:
        if client:client.close()
    return value
