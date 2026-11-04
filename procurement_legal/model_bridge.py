"""Read-only handoff from locked model artifacts. No guessed ERP documents."""
from datetime import date, datetime, timezone
from copy import deepcopy
from math import isfinite
import re

from payables_model.evidence import assert_no_answers
from payables_system2.protocol import digest

DATE_FIELDS = {'timestamp', 'invoice_date', 'payment_date', 'allocation_date',
               'transaction_date', 'updated_at', 'changed_at', 'posting_date'}
NAMES = {'normal': 'Normal / geçerli istisna', 'invoice_repeat': 'Fatura tekrarı',
         'payment_validity': 'Ödeme geçerliliği ve tekrarı', 'payment_balance': 'Fatura–ödeme bakiyesi',
         'account_matching': 'Satıcı hesabı ve ödeme eşleşmesi', 'outside': 'Kapsam dışı anomali',
         'insufficient_evidence': 'Yetersiz kanıt'}
TARGETS = {'invoice_repeat', 'payment_validity', 'payment_balance', 'account_matching'}


def validate_decision(value):
    s = value['system1']
    if (s.get('predicted_class') not in NAMES or type(s.get('target_alarm')) is not bool
            or any(isinstance(s.get(k), bool) or not isinstance(s.get(k), (int, float))
                   or not isfinite(s[k]) or not 0 <= s[k] <= 1 for k in ('target_score', 'threshold'))):
        raise ValueError('Model kararı doğrulanamadı.')
    if ((s['target_alarm'] and (s['predicted_class'] not in TARGETS or s['target_score'] < s['threshold']))
            or (not s['target_alarm'] and s['predicted_class'] in TARGETS)
            or (s['predicted_class'] in ('normal', 'outside') and s['target_score'] >= s['threshold'])):
        raise ValueError('Model sınıfı, skoru ve alarm durumu tutarsız.')
    return s


def load_packet(root, model_case):
    from payables_model_v3.service import packet
    value = packet(root, model_case.cohort, model_case.identity)
    assert_no_answers(value)
    if value.get('version') != 'payables_model_v3' or value.get('provenance', {}).get('synthetic') is not True:
        raise ValueError('Desteklenen kilitli model paketi bulunamadı.')
    validate_decision(value)
    return value


def packet_dates(packet):
    dates = []
    for row in packet['records']:
        for key, value in row['fields'].items():
            if key not in DATE_FIELDS or value is None:
                continue
            try:
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    # SynB2B's feature contract explicitly uses finite epoch seconds.
                    # Numeric dates from other tables have no supported unit contract.
                    if row['table'] != 'transactions' or key != 'timestamp':
                        raise ValueError('unsupported_numeric_date')
                    parsed = datetime.fromtimestamp(value, timezone.utc).date()
                else:
                    text = str(value)
                    if re.fullmatch(r'\d{4}-\d{2}-\d{2}', text):
                        parsed = date.fromisoformat(text)
                    elif re.match(r'^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}', text):
                        parsed = datetime.fromisoformat(text).date()
                    else:
                        raise ValueError('unsupported_date_format')
                dates.append(parsed)
            except (ValueError, TypeError, OverflowError, OSError):
                raise ValueError('Model kaydının tarihi doğrulanamadı.') from None
    if not dates:
        raise ValueError('Model kayıtlarında denetim tarihi belirlenemedi.')
    return dates


def transfer(packet, model_case):
    validate_decision(packet)
    # Intentionally empty: neither dataset establishes all required header fields.
    return {'context': {'country': 'unknown', 'institution_type': 'unknown', 'procurement_scope': 'unknown',
            'budget_scope': 'unknown', 'scope_reference': '', 'audit_date': max(packet_dates(packet)).isoformat(),
            'data_origin': 'synthetic_model_evidence'},
            'invoices': [], 'payments': [], 'orders': [], 'receipts': [],
            'receipts_complete': False, 'payments_complete': False, 'provider': 'template',
            'model_case': model_case.model_dump()}


def attach(result, packet, audit_date):
    if max(packet_dates(packet)) > audit_date:
        raise ValueError('Denetim tarihi model paketindeki kayıtların tamamını kapsamıyor.')
    s = validate_decision(packet)
    evidence = []
    for i, row in enumerate(packet['records'], 1):
        item = {'id': f'M{i}', 'table': 'model_records',
                'source_record': {'id': str(row['record_id']), 'table': row['table'], 'role': row['role'],
                                  'fields': deepcopy(row['fields'])},
                'record': {'id': str(row['record_id']), 'source_table': row['table'],
                           'role': row['role'], **row['fields']}}
        evidence.append(item)
    result['evidence'].extend(evidence)
    links = [r['id'] for r in evidence if r['source_record']['role'] == 'primary']
    fids = []
    for label, value in [('Modelin önerdiği sınıf', NAMES.get(s['predicted_class'], s['predicted_class'])),
                         ('Kilitli model hedef skoru', str(s['target_score'])), ('Kilitli karar eşiği', str(s['threshold']))]:
        fid = f"F{len(result['facts']) + 1}"
        result['facts'].append({'id': fid, 'label': label, 'value': value, 'evidence_ids': links})
        fids.append(fid)
    status = 'review_candidate' if s['target_alarm'] else (
        'insufficient_evidence' if s['predicted_class'] == 'insufficient_evidence' else 'no_signal')
    result['controls'].append({'id': 'model_alarm', 'title': 'Kilitli model alarmı', 'status': status,
        'evaluated': 0 if status == 'insufficient_evidence' else 1,
        'excluded': 1 if status == 'insufficient_evidence' else 0,
        'limitations': ['Model sınıfı ve skoru hukuki delil değildir; getirilen kayıtlar tam geçmişi kapsamaz.']})
    if status != 'no_signal':
        result['findings'].append({'id': f"A{len(result['findings']) + 1}", 'control': 'model_alarm',
            'title': 'Modelin değerlendiremediği kayıt' if status == 'insufficient_evidence' else 'Model alarmının belge incelemesi', 'status': status,
            'observation': 'Model bu kayıt için yeterli değerlendirme üretemedi; alarm yokluğu normal kayıt sonucu sayılmadı.' if status == 'insufficient_evidence' else 'Kilitli model bu kayıt için alarm üretti; dayanak belge ve işlem türü henüz doğrulanmadı.',
            'fact_ids': fids, 'legal_references': [], 'legal_verdict': 'not_determined',
            'missing_information': ['Asıl fatura, ödeme dağıtımı ve banka mutabakatı',
                'Ülke, kurum statüsü, mevzuat kapsamı ve teslim/kabul belgeleri'],
            'alternative_explanations': ['Geçerli istisna, kısmi kayıt aktarımı veya model hatası olabilir.']})
    result['model_review'] = {'packet_id': packet['packet_id'], **packet['provenance'],
        'system1': s, 'classification_promoted': False, 'complete_required_evidence_verified': False,
        'record_count': len(evidence), 'decision_status': status,
        'primary_record_count': len(links),
        'retrieval_truncated': deepcopy(packet.get('retrieval', {}).get('truncated', [])),
        'source_date_policy': 'Kaynakta bildirilen gün; sayısal SynB2B zamanları UTC. Yasal işlem tarihi yerine kullanılmaz.'}
    result['analysis_sha256'] = digest({'analysis': result['analysis_sha256'], 'packet': digest(packet)})
