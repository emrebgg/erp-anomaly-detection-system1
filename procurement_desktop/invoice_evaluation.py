"""Posthoc diagnostic sampling and limited, reproducible consistency checks."""
from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from pathlib import Path
import re
from uuid import NAMESPACE_URL, uuid5

from . import invoice_workflow as flow

VERSION = 'researcher_diagnostic_v1'
SEED = 20261112
PER_GROUP = 10
PROTOCOL_SHA256 = '98455d87c3095aa6c11fc670c0a89869950a70ce46f97ce73a44253a5cecf0f3'
PROTOCOL_PATH = Path(__file__).resolve().parents[1]/'docs/RESEARCHER_EVALUATION_PROTOCOL_V1.md'
RUBRIC = 'researcher_consistency_v1'


def protocol():
    if sha256(PROTOCOL_PATH.read_bytes()).hexdigest() != PROTOCOL_SHA256:
        raise ValueError('researcher_protocol_changed')
    return PROTOCOL_SHA256


def checker_identity():
    files = ('invoice_evaluation.py', 'invoice_evaluation_api.py')
    return flow.digest({name: sha256(Path(__file__).with_name(name).read_text(encoding='utf-8').replace('\r\n','\n').encode()).hexdigest() for name in files})


def select(job, created_at=None):
    protocol()
    labels = job['labels']
    if labels is None or set(labels) != set(job['index']) or any(type(v) is not bool for v in labels.values()):
        raise ValueError('researcher_labels_unavailable')
    summary = job['state']['summary']; groups = {k: [] for k in ('tp', 'fp', 'fn', 'tn')}
    for i, record in enumerate(job['records']):
        identity = record['transaction_id']; target = labels[identity]; predicted = bool(job['predicted'][i])
        outcome = ('tp' if target else 'fp') if predicted else ('fn' if target else 'tn')
        rank = sha256(f'{VERSION}|{SEED}|{summary["input_sha256"]}|{outcome}|{identity}'.encode()).hexdigest()
        groups[outcome].append((rank, identity))
    chosen = [{'record_id': identity, 'outcome': outcome, 'source_label': labels[identity]}
              for outcome, items in groups.items() for _, identity in sorted(items)[:PER_GROUP]]
    chosen.sort(key=lambda v: sha256(f'researcher_order_v1|{SEED}|{summary["input_sha256"]}|{v["record_id"]}'.encode()).hexdigest())
    entries = [{'ordinal': i+1, **value} for i, value in enumerate(chosen)]
    value = {'version': VERSION, 'id': str(uuid5(NAMESPACE_URL, VERSION+'|'+job['state']['run_id']+'|'+summary['input_sha256'])),
             'run_id': job['state']['run_id'], 'created_at': created_at or flow.now(), 'seed': SEED, 'per_group': PER_GROUP,
             'protocol_sha256': protocol(), 'input_sha256': summary['input_sha256'], 'model_sha256': summary['model_sha256'],
             'threshold': summary['threshold'], 'labels_sha256': flow.digest(labels),
             'scores_sha256': flow.digest(job['values'].tolist()), 'entries': entries,
             'population': {k: len(v) for k, v in groups.items()}, 'selected_counts': {k: min(len(v), PER_GROUP) for k, v in groups.items()},
             'target_size': 40, 'actual_size': len(entries), 'sufficient_support': all(len(v) >= PER_GROUP for v in groups.values()),
             'posthoc_diagnostic_only': True, 'new_independent_test': False, 'population_accuracy_estimate': False,
             'labels_used_for_model_fit': False, 'semantic_accuracy': None, 'legal_accuracy': None, 'expert_identity_verified': False}
    value['manifest_sha256'] = flow.digest(value)
    return value


def validate_selection(value, job):
    if value != select(job, value['created_at']): raise ValueError('researcher_sample_changed')
    return value


NUMBER = re.compile(r'(?<![\w])(?:%\s*|yüzde\s+)?[-+]?\d+(?:[.,]\d+)*(?:[eE][-+]?\d+)?(?:\s*%)?(?![\w])', re.I)
DATE = re.compile(r'\b\d{4}-\d{2}-\d{2}(?:[T ][0-9:.+Z-]+)?\b|\b\d{2}[/.]\d{2}[/.]\d{4}\b')
LAW = re.compile(r'\b(?:4734|4735|5018|TCK|UCC|KVKK|GDPR)\b|\b(?:madde|md\.?|kanun(?:\s+no\.?)?)\s*\d+|\b\d+\s+sayılı', re.I)


def interpretations(token):
    percent = '%' in token or 'yüzde' in token.casefold()
    raw = token.replace('%', '').lower().replace('yüzde', '').strip()
    values = []
    try:
        if ',' in raw and '.' in raw:
            separator = ',' if raw.rfind(',') > raw.rfind('.') else '.'
            other = '.' if separator == ',' else ','
            normalized = raw.replace(other, '').replace(separator, '.')
            parsed = Decimal(normalized); values.append((parsed, -parsed.as_tuple().exponent))
        elif ',' in raw or '.' in raw:
            separator = ',' if ',' in raw else '.'; parts = raw.split(separator)
            if len(parts) > 2:
                if not all(len(p) == 3 for p in parts[1:]): return [], percent, True
                values.append((Decimal(''.join(parts)), 0))
            else:
                parsed = Decimal(raw.replace(',', '.')); values.append((parsed, -parsed.as_tuple().exponent))
                if len(parts[1]) == 3 and parts[0].lstrip('+-') != '0' and not percent:
                    values.append((Decimal(raw.replace(separator, '')), 0))
        else:
            parsed = Decimal(raw); values.append((parsed, -parsed.as_tuple().exponent))
    except InvalidOperation: return [], percent, True
    if any(not value.is_finite() or abs(value.as_tuple().exponent) > 24 for value, _ in values): return [], percent, True
    return values, percent, len(values) != 1


def number_sources(value, path='request'):
    result = []
    if isinstance(value, dict):
        for key, item in value.items():
            if key.endswith(('_id', '_ids', '_sha256')) or key in ('timestamp','supplier_bank_account'): continue
            result.extend(number_sources(item, path+'.'+key))
    elif isinstance(value, list):
        for i, item in enumerate(value): result.extend(number_sources(item, path+f'[{i}]'))
    elif type(value) in (int, float): result.append((path, Decimal(str(value))))
    elif isinstance(value, str) and re.fullmatch(r'[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?', value):
        result.append((path, Decimal(value)))
    return result


def numeric_audit(text, packet, receipt):
    supplied = __import__('json').loads(receipt['request']['messages'][-1]['content'])
    sources = number_sources(supplied)
    for i, finding in enumerate(supplied.get('findings', [])):
        for j, fact in enumerate(finding.get('facts', [])):
            for match in NUMBER.finditer(fact.get('label', '')):
                choices, _, ambiguous = interpretations(match.group())
                if not ambiguous:
                    sources.extend((f'request.findings[{i}].facts[{j}].label', number) for number, _ in choices)
    identities = [packet['record_id'], *[r['transaction_id'] for r in packet['inference']['references']]]
    for record in [packet['inference']['record'], *packet['inference']['references']]:
        identities.extend(str(record[k]) for k in ('buyer_id','supplier_id','supplier_bank_account') if record.get(k))
    masked = text
    numeric_ids = {identity for identity in identities if re.fullmatch(r'[-+]?\d+(?:[.,]\d+)?', identity)}
    for identity in sorted(set(identities)-numeric_ids, key=len, reverse=True):
        masked = re.sub(r'(?<!\w)'+re.escape(identity)+r'(?!\w)', '[KAYIT]', masked)
    dates = DATE.findall(masked); masked = DATE.sub('[TARIH]', masked)
    mentions = []
    for match in NUMBER.finditer(masked):
        token = match.group(); choices, percent, ambiguous = interpretations(token); matches = []
        ambiguous = ambiguous or token.strip() in numeric_ids
        for value, decimals in choices:
            tolerance = Decimal('0.5') * (Decimal(10) ** -decimals)
            for path, actual in sources:
                compared = actual*100 if percent and 0 <= actual <= 1 else actual
                if abs(value-compared) <= tolerance+Decimal('1e-12'):
                    matches.append({'source_path': path, 'source_value': str(actual), 'rounding_tolerance': str(tolerance)})
        mentions.append({'token': token, 'status': 'ambiguous' if ambiguous else 'value_matched' if matches else 'unverified',
                         'percent_not_probability_validation': percent, 'matches': matches[:12]})
    allowed_dates = {datetime.fromtimestamp(float(r['timestamp']), timezone.utc).date().isoformat()
                     for r in [packet['inference']['record'], *packet['inference']['references']]}
    date_checks = []
    for raw in dates:
        try:
            parsed = raw[:10] if raw[4:5] == '-' else datetime.strptime(raw[:10].replace('.', '/'), '%d/%m/%Y').date().isoformat()
            status = 'value_matched' if parsed in allowed_dates else 'unverified'
        except ValueError: status = 'ambiguous'
        date_checks.append({'token': raw, 'status': status})
    return {'method': 'digit_value_cross_reference_v1', 'mentions': mentions, 'dates': date_checks,
            'written_number_words_checked': False, 'field_meaning_or_units_validated': False}


def audit_dossier(value, expected_score):
    packet = flow.validate_packet(value['packet']); detail = packet['inference']; checks = []
    def add(identity, label, status, text): checks.append({'id': identity, 'label': label, 'status': status, 'detail': text})
    passed = abs(detail['score']-float(expected_score)) <= 1e-12 and detail['predicted'] == (detail['score'] >= detail['threshold'])
    add('score_replay', 'Model skoru ve sabit eşik', 'passed' if passed else 'flagged', 'Donmuş modelin yeniden hesaplanan skoru ve eşik kararı karşılaştırıldı.')
    past = all(r['timestamp'] < detail['record']['timestamp'] and r['buyer_id'] == detail['record']['buyer_id'] and r['supplier_id'] == detail['record']['supplier_id'] for r in detail['references'])
    add('past_references', 'Daha eski eş işlem başvuruları', 'passed' if past else 'flagged', 'Kaynak kimlikleri arşivden doğrulanır; zamanlar aynı alıcı–tedarikçide kesin olarak daha erkendir.')
    add('packet_binding', 'Kayıt ve paket kimliği', 'passed', 'İmzalı dosya ile paket, girdi ve model bağları yeniden doğrulandı.')
    scope = packet['rag']['state'] == 'scope_abstention' and not packet['rag']['matches'] and not packet['rag']['retrieval_performed']
    add('scope_boundary', 'Mevzuat kapsamının sınırı', 'passed' if scope else 'flagged', 'Eksik kapsamda hüküm getirilmiş veya uygulanmış sayılmıyor.')
    latest = value['attempts'][-1] if value['attempts'] else None
    numbers = {'mentions': [], 'dates': []}
    if not latest or latest['state'] != 'accepted':
        add('model_text', 'Gerçek yazılı model gerekçesi', 'not_requested' if not latest else 'unavailable', 'Geçerli model metni yok; metin kontrolleri başarılı sayılmadı.')
    else:
        flow.validate_receipt(latest, packet)
        add('model_text', 'Model yanıtı ve kaynak bağları', 'passed', 'Gerçek yanıt, paket kimliği ve izinli kaynak başvurularıyla eşleşiyor; bu bir anlam doğruluğu onayı değildir.')
        text = ' '.join(str(d.get(k, '')) for d in latest['draft'] for k in ('text','legal_context','missing_information'))
        numbers = numeric_audit(text, packet, latest)
        states = [n['status'] for n in numbers['mentions']+numbers['dates']]
        status = 'flagged' if 'unverified' in states else 'needs_review' if 'ambiguous' in states else 'passed' if states else 'not_applicable'
        add('numeric_surface', 'Rakam ve tarih değerlerinin kaynakta bulunması', status, f'{len(states)} rakam/tarih ifadesi tarandı. Eşleşme anlam veya birim doğruluğunu kanıtlamaz; yazıyla sayılar kapsam dışıdır.')
        citations = LAW.findall(text)
        add('citation_markers', 'Dayanaksız mevzuat numarası kalıpları', 'flagged' if citations else 'passed', 'Numara/ad kalıbı bulundu; insan kontrolü gerekir.' if citations else 'Taranan dar kalıplarda mevzuat numarası bulunmadı; hukuk doğruluğu ölçülmedi.')
        decisive = re.findall(r'(?:kesin\s+(?:ihlal|suistimal|dolandırıcılık)|(?:hile|suistimal|ihlal)\s+kanıtlanmıştır|dolandırıcılıktır)', text, re.I)
        add('assertion_markers', 'Kesin hüküm sözcükleri', 'needs_review' if decisive else 'passed', 'Kesin hüküm olabilecek sözcükler bulundu; bağlamını araştırmacı değerlendirmeli.' if decisive else 'Taranan kesin hüküm kalıpları bulunmadı; tüm metin anlamı doğrulanmış sayılmaz.')
        directions = re.findall(r'(?:model\s+)?skor[^.!?]{0,100}eşi[ğk][^.!?]{0,40}(altında|üzerinde|üstünde)', text, re.I)
        inconsistent = any((direction.casefold() == 'altında') == detail['predicted'] for direction in directions)
        add('direction_markers', 'Dar skor/eşik yönü kalıpları', 'needs_review' if inconsistent else 'passed' if directions else 'not_applicable',
            'Kalıp ile model kararı çelişiyor olabilir; bağlamını araştırmacı değerlendirmeli.' if inconsistent else 'Yalnız eşleşen dar cümle kalıpları kontrol edildi; genel anlam doğruluğu ölçülmedi.')
    return {'record_id': packet['record_id'], 'basis_sha256': latest['explanation_sha256'] if latest and latest['state']=='accepted' else packet['packet_sha256'],
            'packet_sha256': packet['packet_sha256'], 'checks': checks, 'numeric_details': numbers,
            'model_text_available': bool(latest and latest['state']=='accepted'), 'semantic_accuracy': None, 'legal_accuracy': None,
            'expert_identity_verified': False}


def masked_dossier(value, researcher_review, ordinal, reveal=False, outcome=None):
    p = value['packet']; detail = deepcopy(p['inference']); detail.pop('source_label', None)
    latest = value['attempts'][-1] if value['attempts'] else None
    view = {'ordinal': ordinal, 'record_id': p['record_id'], 'run_id': p['run_id'], 'source_packet_sha256': p['packet_sha256'],
            'inference': detail, 'observation': p['observation'], 'follow_up': p['follow_up'], 'scope_checks': p['scope_checks'], 'rag': p['rag'],
            'draft_state': latest['state'] if latest else 'not_requested', 'drafts': latest.get('draft', []) if latest and latest['state']=='accepted' else [],
            'execution': {'model_identity': latest.get('model_identity'), 'executed_at': latest.get('executed_at'),
                          'elapsed_seconds': latest.get('elapsed_seconds'), 'receipt_sha256': latest['explanation_sha256'],
                          'request_sha256': flow.digest(latest['request']), 'response_count': len(latest.get('responses',[]))} if latest else None,
            'basis_sha256': latest['explanation_sha256'] if latest and latest['state']=='accepted' else p['packet_sha256'],
            'researcher_review': researcher_review, 'target_labels_hidden': not reveal, 'semantic_accuracy': None, 'legal_accuracy': None,
            'expert_identity_verified': False}
    if reveal: view.update(source_label=p['inference']['source_label'], outcome=outcome)
    view['view_sha256'] = flow.digest(view)
    return view
