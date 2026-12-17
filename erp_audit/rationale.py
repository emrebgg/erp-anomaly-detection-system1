"""Prompt versions for erp_audit rationales, on top of the unchanged V3 pipeline.

``v3`` delegates to ``procurement_rag.rationales_v3.generate`` as is. Other
versions reuse V3's packet, request body, JSON schema and prose validator
unchanged and only append a short paragraph to the system instruction. The
request actually sent is hashed into the attempt, together with the version, so
a stored draft always names the prompt that produced it.
"""
from datetime import datetime, timezone
from hashlib import sha256
import re

from payables_system2.client import ProviderError, Settings
from payables_system2.protocol import digest
from procurement_legal.explanation import MODEL
from procurement_rag import rationales_v3 as v3

# The engine's split-purchase observation says "aynı alıcı ve ihtiyaç"; in the
# first two batches the model sometimes attached "alıcı" to the supplier id.
ROLE_NOTE = (
    'Kayıtlarda buyer_id alım yapan idareyi (alıcı), supplier_id satış yapan tedarikçiyi gösterir. '
    'Gözlemde, olgularda veya sorularda geçen "alıcı", "idare" ve "kurum" sözcükleri buyer_id değerindeki idaredir. '
    'Bir kimliği anarken kayıttaki alanına uygun rolü kullan: supplier_id değerine alıcı, idare veya kurum deme; '
    'buyer_id değerine tedarikçi, satıcı veya firma deme.'
)
# With both parties named, summaries ran into the schema's 500-character limit and
# were cut mid-sentence (prose_text) in comparison 2.
SHORT_NOTE = (
    'case_summary en fazla üç kısa cümle olsun ve 350 karakteri geçmesin; her cümle nokta ile bitsin. '
    'Tutar ve tarihleri yalnız gerekli olduğunda ve verilen biçimde yaz.'
)
PROMPTS = {'v3': None, 'erp_roles_1': ROLE_NOTE, 'erp_roles_2': ROLE_NOTE + '\n' + SHORT_NOTE}
# Set by the decision rule of the pre-registered comparison on unused ledgers 945-948
# (docs/benchmarks/erp_audit_v1/llm_prompt_protocol_2.md): all criteria met. The first
# comparison (941-944, llm_prompt_protocol.md) did not meet its rule and left 'v3'.
DEFAULT_PROMPT = 'erp_roles_1'


def request_body(context, prompt):
    body = v3.request_body(context, 'standard')
    note = PROMPTS[prompt]
    if note:
        system = body['messages'][0]
        system['content'] = system['content'] + '\n' + note
    return body


def generate(result, finding_id, client_factory, *, corpus, prompt=DEFAULT_PROMPT):
    if prompt not in PROMPTS:
        raise ValueError('rag_prompt')
    if PROMPTS[prompt] is None:
        attempt = v3.generate(result, finding_id, client_factory, profile='standard', corpus=corpus)
        attempt['prompt'] = prompt
        return attempt
    profile = 'standard'
    context = v3.packet(result, finding_id, corpus)
    reason = context['abstention_reason']
    body = request_body(context, prompt) if reason is None else None
    attempt = {'finding_id': finding_id, 'packet': context, 'packet_sha256': digest(context), 'profile': profile,
               'prompt': prompt, 'request': body, 'request_sha256': digest(body) if body else None,
               'generated_at': datetime.now(timezone.utc).isoformat(), 'status': 'abstained' if reason else 'provider_unavailable',
               'failure_code': reason or 'provider_unavailable', 'attempts': 0, 'model_identity': None,
               'response': None, 'raw_reply': None, 'reply_sha256': None, 'output': None}
    if reason:
        return attempt
    client = None
    timeout = v3.PROFILES[profile]
    try:
        client = client_factory(Settings('ollama', MODEL, max_output_tokens=1600, timeout=timeout))
        identity = client.verify_free()
        if (type(identity) is not dict or identity.get('provider') != 'ollama' or identity.get('model') != MODEL
                or type(identity.get('model_digest')) is not str or not re.fullmatch('[a-f0-9]{64}', identity['model_digest'])):
            raise ValueError('model_mismatch')
        attempt['model_identity'] = {k: identity[k] for k in ('provider', 'model', 'model_digest')}
        attempt['attempts'] = 1
        response = client.request('POST', '/api/chat', json=body, timeout=timeout)
        if type(response) is not dict:
            raise ValueError('response_shape')
        attempt['response'] = {k: response.get(k) for k in ('model', 'done', 'done_reason', 'prompt_eval_count', 'eval_count')}
        reply = (response.get('message') or {}).get('content') if type(response.get('message')) is dict else None
        if type(reply) is not str:
            raise ValueError('response_shape')
        attempt['raw_reply'] = reply[:v3.MAX_REPLY_CHARS]
        attempt['reply_sha256'] = sha256(reply.encode()).hexdigest()
        if len(reply) > v3.MAX_REPLY_CHARS:
            raise ValueError('response_size')
        if response.get('model') != MODEL:
            raise ValueError('model_mismatch')
        if response.get('done') is not True or response.get('done_reason') != 'stop':
            raise ValueError('incomplete_generation')
        attempt['output'] = v3.validate_prose(reply, context)  # the unchanged V3 validator decides
        attempt.update(status='llm_draft', failure_code=None)
    except (ProviderError, ValueError, TypeError, KeyError, OSError) as exc:
        code = str(exc)
        attempt['failure_code'] = code if code in v3.FAILURES else 'provider_error' if attempt['attempts'] else 'provider_unavailable'
        attempt['status'] = 'rejected' if attempt['attempts'] else 'provider_unavailable'
    finally:
        if client:
            client.close()
    return attempt
