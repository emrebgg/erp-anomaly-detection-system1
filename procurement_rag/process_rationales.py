"""Process evidence -> scoped retrieval -> local model, with explicit legal limits.

Generic learned scores/waits have no statutory meaning. Without a mapped,
verified provision, only a factual explanation is permitted, with no legal
connections. This policy is separate from immutable record-rationale v1.
"""
from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re

from payables_system2.client import Client, ProviderError, Settings
from payables_system2.protocol import canonical, digest
from procurement_legal.corpus import Corpus
from procurement_legal.explanation import MODEL
from procurement_process.core import policy_hash as process_policy_hash
from . import rationales as record_policy
from .prose_checks import definite_verdict, hidden_formatting
from .retrieval import RetrievalRequest, retrieve

VERSION = 'procurement_process_rag_v1'
MAX_ATTEMPTS = 16
MAX_PACKET_BYTES = 32 * 1024
MAX_REPLY_CHARS = record_policy.MAX_REPLY_CHARS
PROFILES = record_policy.PROFILES
FAILURES = record_policy.FAILURES | {'prose_legal_basis', 'missing_process_evidence'}
QUESTIONS = [
    'ERP kayıt tarihleri fiilî işlem tarihleriyle ve asıl belgelerle eşleşiyor mu?',
    'Kısmi kabul, taksit, avans, aktarım gecikmesi veya farklı belge bağlantısı gözlemi açıklıyor mu?',
    'Bildirilen iş akışı ve kayıt geçmişinin tamlığı asıl belgelerle doğrulandı mı?',
    'Kurum, işlem rejimi ve ilgili hükmün bütün koşulları ayrıca doğrulandı mı?',
]
LABELS = {'score':'ML sıra dışılık puanı; olasılık değildir', 'threshold':'Ayrı kalibrasyon inceleme eşiği; hukuki sınır değildir',
    'days':'Gözlenen adımlar arası takvim günü', 'reference_quantile_days':'Geçmiş bekleme niceliği; hukuki süre değildir',
    'first_before':'Bildirilen önceki aşamanın ilk kayıt günü', 'first_after':'Bildirilen sonraki aşamanın ilk kayıt günü',
    'day_precision_only':'Yalnız takvim günü hassasiyeti', 'flag':'Model inceleme eşiği aşıldı',
    'from_activity':'Başlangıç olayı', 'to_activity':'Sonraki olay'}


def policy_hash():
    root=Path(__file__).parent
    return digest({'process_rationales.py':sha256(Path(__file__).read_bytes()).hexdigest(),
                   'prose_checks.py':sha256((root/'prose_checks.py').read_bytes()).hexdigest(),
                   'record_rationale_policy':record_policy.policy_hash(), 'process_policy':process_policy_hash()})


def evidence(result, finding_id):
    review=result.get('process_review')
    if not review: raise ValueError('missing_process_evidence')
    finding=next((f for f in review['findings'] if f['id']==finding_id),None)
    if finding is None: raise ValueError('rag_unknown_finding')
    process=next(p for p in review['processes'] if p['id']==finding['process_id'])
    # Include the whole linked process to retain partial-payment/acceptance
    # context; the finding's exact event subset is still separately identified.
    events=deepcopy(process['events'])
    dates=sorted({e['date'] for e in events})
    facts=[]
    for key,value in sorted(finding['calculation'].items()):
        if key not in LABELS or value is None: continue
        shown=f'{value:.4f}' if key in ('score','threshold') else value if type(value) is str else canonical(value)
        label=LABELS[key]+(' · dört ondalık gösterim' if key in ('score','threshold') else '')
        facts.append({'id':f'PF{len(facts)+1}','label':label,'value':shown,'event_ids':list(finding['event_ids'])})
    facts.append({'id':f'PF{len(facts)+1}','label':'Süreçte gözlenen olay adetleri; tekrar tek başına hata değildir',
                  'value':canonical(process['activity_counts']),'event_ids':[e['id'] for e in events]})
    return finding,process,events,dates,facts


def packet(result, finding_id, corpus=None):
    corpus=corpus or Corpus()
    finding,process,events,dates,facts=evidence(result,finding_id)
    # A declared first-acceptance/payment sequence can support a conditional
    # expenditure-document inquiry. Generic order, ML and wait signals cannot.
    mapped=(finding['control']=='acceptance_before_settlement' and process['rule_eligible'])
    operation='payment' if mapped else 'unknown'
    allowed=['TR-5018-33'] if mapped else []
    query=' '.join([finding['title'],'ödeme teslim kabul giderin gerçekleştirilmesi' if mapped else finding['title'],
                    *[f['label'] for f in facts]])[:2000]
    retrievals=[];sources=[];rejected=[]
    reason='missing_transaction_dates' if not dates else 'packet_limit' if len(dates)>32 else None
    legal_reason='unmapped_process_signal' if not mapped else 'no_verified_retrieval'
    if reason is None:
        retrievals=[retrieve(RetrievalRequest.model_validate({'query':query,'context':result['context'],
            'operation':operation,'transaction_date':on,'limit':5}),corpus) for on in dates]
        common=set.intersection(*[{(s['source_id'],s['version_id']) for s in row['matches'] if s['source_id'] in allowed} for row in retrievals])
        for source in retrievals[0]['matches']:
            if source['source_id'] not in allowed:
                rejected.append({'source_id':source['source_id'],'reason':'not_a_basis_for_this_process_signal'});continue
            if (source['source_id'],source['version_id']) not in common: continue
            source=deepcopy(source);source['transaction_dates']=dates
            source['applicability']['transaction_dates']=dates
            source['applicability']['date_resolutions']=[next(s for s in row['matches'] if (s['source_id'],s['version_id'])==(source['source_id'],source['version_id']))['applicability']['date_resolutions'][0] for row in retrievals]
            sources.append(source)
        if sources: legal_reason=None
        elif mapped and set.intersection(*[{s['source_id'] for s in row['matches'] if s['source_id'] in allowed} for row in retrievals]):
            legal_reason='mixed_source_versions'
    value={'version':VERSION,'analysis_sha256':result['analysis_sha256'],'process_review_sha256':result['process_review']['review_sha256'],
        'finding_id':finding_id,'process_id':process['id'],'origin':finding['origin'],'control':finding['control'],
        'finding_status':finding['status'],'finding_reason':finding['reason'],'calculation':deepcopy(finding['calculation']),
        'context':deepcopy(result['context']),'operation':operation,'transaction_dates':dates,'facts':facts,
        'events':events,'finding_event_ids':deepcopy(finding['event_ids']),'process_features':deepcopy(process['features']),
        'model_exclusions':deepcopy(process['model_exclusions']),'retrievals':retrievals,'sources':sources,
        'source_gate_rejections':rejected,'allowed_source_ids':allowed,
        'questions':[{'id':f'Q{i}','text':text} for i,text in enumerate(QUESTIONS,1)],
        'reasoning_mode':'source_grounded' if sources else 'evidence_only','legal_basis_status':legal_reason,
        'abstention_reason':reason,'legal_verdict_allowed':False,'statistical_threshold_is_legal_deadline':False,
        'limitations':['Aynı gün içi sıra bilinmez.','İş akışı beyanı veya istatistiksel eşik mevzuat yükümlülüğü değildir.',
                      'Belge bağlantıları ve kayıt tamlığı bağımsız doğrulanmadı.','Gözlem nedeni veya gerçek ihlal kanıtlanmadı.']}
    if len(canonical({k:v for k,v in value.items() if k not in ('retrievals','source_gate_rejections')}).encode())>MAX_PACKET_BYTES or len(canonical(value).encode())>512*1024:
        value={'version':VERSION,'analysis_sha256':result['analysis_sha256'],'process_review_sha256':result['process_review']['review_sha256'],
            'finding_id':finding_id,'abstention_reason':'packet_limit','full_packet_sha256':digest(value),'legal_verdict_allowed':False}
    return value


def request_body(context, profile='standard'):
    body=record_policy.request_body(context,profile)
    # Rejected statute identifiers remain in the receipt, never in the LLM's
    # candidate material (including when the rejection collection is empty).
    body['messages'][1]['content']=canonical({k:v for k,v in context.items() if k not in ('retrievals','source_gate_rejections')})
    instruction='\nBu istek süreç bulgusudur. Bildirilen ilk olay sırası bütün belge eşleştirmelerini doğrulamaz. İstatistiksel aday, doğrulanmış hata veya neden değildir. Skoru olasılık gibi yorumlama; bekleme niceliğini hukuki süre gibi sunma. Puan veya eşiği yazarsan facts içindeki dört ondalık gösterimi aynen kullan; yeniden yuvarlama veya kesme. Tam sayısal değerler calculation içinde saklıdır.'
    if context['reasoning_mode']=='evidence_only':
        body['format']['properties']['connections']={'type':'array','maxItems':0,'items':{'type':'object'}}
        instruction+='\nBu istekte uygulanabilir doğrulanmış mevzuat dayanağı bulunmadı. Yalnız kayıtları ve hesaplanan ölçüleri açıkla. connections kesinlikle boş dizi olsun. Kanun, madde, yükümlülük, hukuka uygunluk, ihlal veya kamu zararı anlatımı üretme. Kaynak yokluğu ekranda ayrıca belirtilir. Yeni neden veya hesaplama uydurma.'
    body['messages'][0]['content']+=instruction
    return body


def validate_prose(raw, context):
    try:
        value = json.loads(raw, object_pairs_hook=record_policy._unique)
    except (TypeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError('prose_json') from exc
    if (type(value) is not dict or set(value) != {'case_summary', 'connections', 'question_ids'}
            or type(value['connections']) is not list
            or not (0 if context['reasoning_mode']=='evidence_only' else 1) <= len(value['connections']) <= (0 if context['reasoning_mode']=='evidence_only' else 2)
            or type(value['question_ids']) is not list or not 1 <= len(value['question_ids']) <= 4):
        raise ValueError('prose_shape')
    if context['reasoning_mode']=='evidence_only' and (type(value['case_summary']) is not str or re.search(r'kanun|mevzuat|madde|ihlal|aykır|hukuk|kamu\s+zarar|zorunlu|ceza|yükümlü',value['case_summary'],re.I)):
        raise ValueError('prose_legal_basis')
    def numbers(text):
        result = set()
        for token in re.findall(r'\d[\d.,:/%\-]*', text):
            token = token.rstrip('.,')
            if re.fullmatch(r'\d{2}\.\d{2}\.\d{4}', token):
                try:
                    token = datetime.strptime(token, '%d.%m.%Y').date().isoformat()
                except ValueError:
                    pass
            if re.fullmatch(r'\d{1,3}(?:\.\d{3})+,\d{2}', token):
                token = token.replace('.', '').replace(',', '.')
            elif re.fullmatch(r'\d{1,3}(?:,\d{3})+\.\d{2}', token):
                token = token.replace(',', '')
            result.add(str(Decimal(token).normalize()) if re.fullmatch(r'\d+(?:\.\d+)?', token) else token)
        return result
    allowed_numbers = numbers(canonical({k: v for k, v in context.items() if k != 'retrievals'}))
    def text(text, low, high):
        if (type(text) is not str or not low <= len(text) <= high or text != text.strip()
                or hidden_formatting(text) or any(c in '<>' for c in text)
                or re.search(r'https?://|www\.', text, re.I) or not text.endswith(('.', '!', '?'))):
            raise ValueError('prose_text')
        if not numbers(text) <= allowed_numbers:
            raise ValueError('prose_number')
        if definite_verdict(text):
            raise ValueError('prose_verdict')
    text(value['case_summary'], 30, 500)
    questions = value['question_ids']
    if any(type(q) is not str or q not in {q['id'] for q in context['questions']} for q in questions) or len(set(questions)) != len(questions):
        raise ValueError('prose_citations')
    for connection in value['connections']:
        if type(connection) is not dict or set(connection) != {'explanation', 'fact_ids', 'source_ids'}:
            raise ValueError('prose_shape')
        text(connection['explanation'], 40, 700)
        prefix = record_policy.CONTEXT_PREFIX if context['operation'] == 'invoice' else record_policy.CONDITIONAL_PREFIX
        if not connection['explanation'].startswith(prefix):
            raise ValueError('prose_conditional')
        for field, allowed in [('fact_ids', {f['id'] for f in context['facts']}), ('source_ids', {s['source_id'] for s in context['sources']})]:
            ids = connection[field]
            if (type(ids) is not list or not ids or any(type(i) is not str or i not in allowed for i in ids)
                    or len(ids) != len(set(ids))):
                raise ValueError('prose_citations')
    return value

def append(result,attempt,corpus=None):
    existing=result.get('process_rag_rationales')
    if existing: validate_bundle(existing,result,corpus)
    attempts=deepcopy(existing['attempts']) if existing else []
    if len(attempts)>=MAX_ATTEMPTS: raise ValueError('rag_attempt_limit')
    attempts.append(deepcopy(attempt))
    value={'version':VERSION,'analysis_sha256':result['analysis_sha256'],'process_review_sha256':result['process_review']['review_sha256'],
        'policy_sha256':policy_hash(),'attempts':attempts,'legal_validation':False,'semantic_validation':False,'model_origin_authenticated':False}
    value['bundle_sha256']=digest(value);validate_bundle(value,result,corpus)
    return value


def generate(result, finding_id, client_factory=Client, *, profile='standard', corpus=None):
    if profile not in PROFILES:
        raise ValueError('rag_profile')
    context = packet(result, finding_id, corpus)
    reason = context['abstention_reason']
    body = request_body(context, profile) if reason is None else None
    attempt = {'finding_id': finding_id, 'packet': context, 'packet_sha256': digest(context), 'profile': profile,
               'request': body, 'request_sha256': digest(body) if body else None,
               'generated_at': datetime.now(timezone.utc).isoformat(), 'status': 'abstained' if reason else 'provider_unavailable',
               'failure_code': reason or 'provider_unavailable', 'attempts': 0, 'model_identity': None,
               'response': None, 'raw_reply': None, 'reply_sha256': None, 'output': None}
    if reason:
        return attempt
    client = None
    try:
        client = client_factory(Settings('ollama', MODEL, max_output_tokens=1600, timeout=PROFILES[profile]))
        identity = client.verify_free()
        if (type(identity) is not dict or identity.get('provider') != 'ollama' or identity.get('model') != MODEL
                or type(identity.get('model_digest')) is not str or not re.fullmatch('[a-f0-9]{64}', identity['model_digest'])):
            raise ValueError('model_mismatch')
        attempt['model_identity'] = {k: identity[k] for k in ('provider', 'model', 'model_digest')}
        attempt['attempts'] = 1
        response = client.request('POST', '/api/chat', json=body, timeout=PROFILES[profile])
        if type(response) is not dict:
            raise ValueError('response_shape')
        attempt['response'] = {k: response.get(k) for k in ('model', 'done', 'done_reason', 'prompt_eval_count', 'eval_count')}
        reply = (response.get('message') or {}).get('content') if type(response.get('message')) is dict else None
        if type(reply) is not str:
            raise ValueError('response_shape')
        attempt['raw_reply'] = reply[:MAX_REPLY_CHARS]
        attempt['reply_sha256'] = sha256(reply.encode()).hexdigest()
        if len(reply) > MAX_REPLY_CHARS:
            raise ValueError('response_size')
        if response.get('model') != MODEL:
            raise ValueError('model_mismatch')
        if response.get('done') is not True or response.get('done_reason') != 'stop':
            raise ValueError('incomplete_generation')
        attempt['output'] = validate_prose(reply, context)
        attempt.update(status='llm_draft', failure_code=None)
    except (ProviderError, ValueError, TypeError, KeyError, OSError) as exc:
        code = str(exc)
        attempt['failure_code'] = code if code in FAILURES else 'provider_error' if attempt['attempts'] else 'provider_unavailable'
        attempt['status'] = 'rejected' if attempt['attempts'] else 'provider_unavailable'
    finally:
        if client:
            client.close()
    return attempt


def validate_bundle(bundle, result, corpus=None):
    keys = {'version', 'analysis_sha256', 'policy_sha256', 'attempts', 'legal_validation', 'semantic_validation', 'model_origin_authenticated', 'bundle_sha256', 'process_review_sha256'}
    if (type(bundle) is not dict or set(bundle) != keys or bundle['version'] != VERSION
            or bundle['analysis_sha256'] != result['analysis_sha256'] or bundle['policy_sha256'] != policy_hash()
            or bundle['process_review_sha256'] != result.get('process_review',{}).get('review_sha256')
            or any(bundle[k] is not False for k in ('legal_validation', 'semantic_validation', 'model_origin_authenticated'))
            or type(bundle['attempts']) is not list or not 1 <= len(bundle['attempts']) <= MAX_ATTEMPTS
            or bundle['bundle_sha256'] != digest({k: v for k, v in bundle.items() if k != 'bundle_sha256'})):
        raise ValueError('rag_bundle')
    corpus = corpus or Corpus()
    contexts = {}
    attempt_keys = {'finding_id', 'packet', 'packet_sha256', 'profile', 'request', 'request_sha256', 'generated_at',
                    'status', 'failure_code', 'attempts', 'model_identity', 'response', 'raw_reply', 'reply_sha256', 'output'}
    for row in bundle['attempts']:
        if (type(row) is not dict or set(row) != attempt_keys or type(row['finding_id']) is not str
                or row['profile'] not in PROFILES or type(row['generated_at']) is not str):
            raise ValueError('rag_attempt')
        context = contexts.setdefault(row['finding_id'], None)
        if context is None:
            context = contexts[row['finding_id']] = packet(result, row['finding_id'], corpus)
        if row['packet'] != context or row['packet_sha256'] != digest(context):
            raise ValueError('rag_packet')
        reason = context['abstention_reason']
        if reason:
            if (row['status'] != 'abstained' or row['failure_code'] != reason or type(row['attempts']) is not int or row['attempts'] != 0
                    or any(row[k] is not None for k in ('request', 'request_sha256', 'model_identity', 'response', 'raw_reply', 'reply_sha256', 'output'))):
                raise ValueError('rag_abstention')
            continue
        if row['request'] != request_body(context, row['profile']) or row['request_sha256'] != digest(row['request']):
            raise ValueError('rag_request')
        if type(row['attempts']) is not int or row['attempts'] not in (0, 1):
            raise ValueError('rag_transport')
        if row['status'] == 'llm_draft':
            identity, response, raw = row['model_identity'], row['response'], row['raw_reply']
            if (row['attempts'] != 1 or row['failure_code'] is not None or type(identity) is not dict
                    or identity.get('provider') != 'ollama' or identity.get('model') != MODEL
                    or type(identity.get('model_digest')) is not str or not re.fullmatch('[a-f0-9]{64}', identity['model_digest'])
                    or type(response) is not dict or response.get('model') != MODEL or response.get('done') is not True or response.get('done_reason') != 'stop'
                    or type(raw) is not str or len(raw) > MAX_REPLY_CHARS or sha256(raw.encode()).hexdigest() != row['reply_sha256']
                    or validate_prose(raw, context) != row['output']):
                raise ValueError('rag_answer')
        elif (row['status'] not in ('provider_unavailable', 'rejected') or row['failure_code'] not in FAILURES
                or row['output'] is not None or (row['status'] == 'provider_unavailable') != (row['attempts'] == 0)):
            raise ValueError('rag_failure')
        else:
            raw, response, identity = row['raw_reply'], row['response'], row['model_identity']
            if row['attempts'] == 0:
                if any(row[k] is not None for k in ('raw_reply', 'reply_sha256', 'response', 'model_identity')):
                    raise ValueError('rag_unavailable_transport')
                if row['failure_code'] not in ('model_mismatch', 'provider_unavailable'):
                    raise ValueError('rag_unavailable_code')
                continue
            if (type(identity) is not dict or identity.get('provider') != 'ollama' or identity.get('model') != MODEL
                    or type(identity.get('model_digest')) is not str or not re.fullmatch('[a-f0-9]{64}', identity['model_digest'])):
                raise ValueError('rag_failure_identity')
            if raw is None:
                if row['reply_sha256'] is not None or row['failure_code'] not in ('response_shape', 'provider_error'):
                    raise ValueError('rag_missing_reply')
                continue
            if type(raw) is not str or len(raw) > MAX_REPLY_CHARS or type(response) is not dict:
                raise ValueError('rag_failure_transport')
            if row['failure_code'] == 'response_size':
                if len(raw) != MAX_REPLY_CHARS or type(row['reply_sha256']) is not str or not re.fullmatch('[a-f0-9]{64}', row['reply_sha256']):
                    raise ValueError('rag_truncated_reply')
                continue
            if sha256(raw.encode()).hexdigest() != row['reply_sha256']:
                raise ValueError('rag_failed_reply_changed')
            failure = None
            if response.get('model') != MODEL:
                failure = 'model_mismatch'
            elif response.get('done') is not True or response.get('done_reason') != 'stop':
                failure = 'incomplete_generation'
            else:
                try:
                    validate_prose(raw, context)
                except ValueError as exc:
                    failure = str(exc)
            if failure is None or failure != row['failure_code']:
                raise ValueError('rag_failure_replay')
    return bundle


def latest(bundle):
    selected = {}
    for row in bundle['attempts']:
        key = row['finding_id']
        if key not in selected or row['status'] == 'llm_draft' or selected[key]['status'] != 'llm_draft':
            selected[key] = row
    return list(selected.values())
