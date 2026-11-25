"""Factual invoice dossiers; missing legal scope is an explicit result."""
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
import re

from .dataset_library import explanations, registry
from payables_system2.client import ProviderError

VERSION = 'live_invoice_dossier_v1'
CRITERIA = ('observation', 'numbers', 'law', 'limits', 'verdict')
ANSWERS = ('pending', 'supported', 'contradicted', 'not_assessable')


def canonical(value): return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)
def digest(value): return sha256(canonical(value).encode()).hexdigest()
def now(): return datetime.now(timezone.utc).isoformat()
def empty_review(): return {'reviewer': '', 'notes': '', 'answers': dict.fromkeys(CRITERIA, 'pending')}


def scope_checks():
    definitions = (
        ('procurement', 'Sipariş–fatura–kabul süreci', ['purchase_order', 'invoice_document', 'goods_receipt', 'acceptance_date']),
        ('tender', 'İhale süreci', ['public_institution_scope', 'procurement_method', 'notice_date', 'award_date']),
        ('contract', 'Sözleşme uygulaması', ['contract_document', 'contract_amount', 'amendments']),
        ('payment', 'Banka / ERP mutabakatı', ['bank_transactions', 'payment_allocations', 'invoice_balances']),
        ('budget', 'Yıllık alım sınırı', ['public_institution_scope', 'budget_year', 'annual_allocation', 'procedure_totals']),
        ('law', 'Mevzuat kapsamı ve dönemi', ['jurisdiction', 'public_institution_scope', 'transaction_legal_context']),
    )
    return [{'id': key, 'label': label, 'state': 'scope_abstention', 'missing_fields': fields,
             'reason': 'Fatura akışındaki alanlar bu kontrol için yeterli değil; uygulanmış veya ihlal bulunmuş sayılmaz.'}
            for key, label, fields in definitions]


def llm_inputs(packet):
    """Evaluation labels and outcome names never enter a generation request."""
    detail = packet['inference']; identity = detail['record']['transaction_id']
    evidence = [identity, *[r['transaction_id'] for r in detail['references']]]
    facts = [{'label': c['label'], 'value': c['value']} for c in detail['context']]
    facts.extend([{'label': 'Donmuş model skoru', 'value': format(detail['score'], '.17g')},
                  {'label': 'Sabit karar eşiği', 'value': format(detail['threshold'], '.17g')},
                  {'label': 'Modelin inceleme adayı kararı', 'value': detail['predicted']},
                  {'label': 'Kapsam sınırı', 'value': detail['explanation_limit']}])
    case = {'id': identity, '_dataset_id': 'synb2b_live', 'values': detail['record'], 'events': detail['references']}
    finding = {'id': 'live_invoice_model', 'title': 'Donmuş modelin inceleme adayı' if detail['predicted'] else 'Elle seçilen eşik altı işlem',
               'status': 'review_candidate', 'origin': 'machine_learning', 'evidence_ids': list(dict.fromkeys(evidence)),
               'facts': facts, 'observation': packet['observation'], 'expected': 'Kaynak belgelerle insan incelemesi gerekir.',
               'local_sensitivity': detail['sensitivity']}
    return case, {'findings': [finding]}


def build(detail, prepared_at=None):
    detail = deepcopy(detail)
    packet = {'version': VERSION, 'prepared_at': prepared_at or now(), 'run_id': detail['run_id'],
              'record_id': detail['record']['transaction_id'], 'input_sha256': detail['input_sha256'],
              'model_sha256': detail['model_sha256'], 'source_kind': 'synthetic_model_domain',
              'independent_real_world_test': False, 'legal_validation': False, 'semantic_validation': False,
              'input_origin': 'user_provided_unverified' if detail['source_label'] is None else 'bundled_synthetic_demo',
              'inference': detail, 'scope_checks': scope_checks(),
              'observations': [{'id': name, 'label': label, 'value': detail['features'][name],
                                'state': 'observed' if detail['features'][name] > 0 else 'no_signal',
                                'legal_verdict': False} for name, label in (
                  ('amount_negative', 'Negatif tutar'), ('amount_missing', 'Tutar eksikliği'),
                  ('supplier_bank_changed', 'Önceki tedarikçi hesabından değişim'),
                  ('pair_same_context_7d_count', '7 günde aynı hesap ve vadeyle yakın tutarlı geçmiş işlem'))],
              'observation': f"Model skoru {detail['score']:.8f}, sabit eşik {detail['threshold']:.8f}; "
                    + ('inceleme adayıdır.' if detail['predicted'] else 'eşik altındadır; model bu kaydı aday saymamıştır.'),
              'follow_up': 'Özgün fatura, muhasebe kayıtları ve hesap değişikliğinin yetkilendirme belgeleri incelenmelidir. '
                           'Tekrarlar dönemsel hizmet, taksit veya kayıt düzeltmesi de olabilir; dosyada bulunmaması belgenin gerçekte yokluğunu kanıtlamaz.'}
    case, row = llm_inputs(packet)
    packet['rag'] = {**explanations.legal_packet(case, findings=row['findings']), 'retrieval_performed': False,
                     'scope_checked': True, 'reason': 'Ülke kodu tek başına yetkili hukuk, kamu kurumu ve işlem türünü doğrulamaz. '
                         'Bu alanlar verilmediği için mevzuat araması ve madde eşleştirmesi yapılmadı.'}
    packet['packet_sha256'] = digest(packet)
    return packet


def validate_packet(packet):
    if type(packet) is not dict or packet.get('version') != VERSION: raise ValueError('invoice_packet_version')
    body = {k: v for k, v in packet.items() if k != 'packet_sha256'}
    if digest(body) != packet.get('packet_sha256'): raise ValueError('invoice_packet_changed')
    expected = build(packet['inference'], packet['prepared_at'])
    if canonical(expected) != canonical(packet): raise ValueError('invoice_packet_scope_changed')
    return packet


def generate(packet, client_factory):
    validate_packet(packet)
    case, row = llm_inputs(packet)
    class LiveClient:
        def __init__(self, settings): self.client = client_factory(settings)
        def verify_free(self): return self.client.verify_free()
        def close(self): self.client.close()
        def request(self, method, path, **kwargs):
            body = kwargs['json']
            hint = (' Bu fatura akışında kimlikleri yalnız kaynak başvurusu olarak kullan; '
                'kimlik biçiminden hedef veya suistimal türü çıkarma. Tutar, oran ve skorları yeniden hesaplama; '
                'bunlar raporda ayrıca korunur. Yalnız nitel gerekçe, makul alternatif ve istenmesi gereken belgeleri yaz. '
                'Vade ödeme yapıldığını, hesap kimliği banka hareketini kanıtlamaz. Ülke kodu tek başına hukuk kapsamı değildir.')
            if not body['messages'][0]['content'].endswith(hint): body['messages'][0]['content'] += hint
            body['options'].update(num_ctx=16384, num_predict=1800)
            if len(json.dumps(body, ensure_ascii=False).encode()) > 14*1024: raise ProviderError('Invoice prompt exceeds local context bound')
            return self.client.request(method, path, **kwargs)
    receipt = explanations.generate(case, row, packet['packet_sha256'], LiveClient)
    receipt['invoice_generation_protocol'] = 'live_invoice_grounded_draft_v1'
    receipt.pop('explanation_sha256', None)
    receipt['explanation_sha256'] = registry.digest(receipt)
    # A narrow unsupported-citation gate, not a semantic correctness score.
    if receipt['state'] == 'accepted':
        prose = ' '.join(
            str(d.get(k, ''))
            for d in receipt['draft']
            for k in ('text', 'legal_context', 'missing_information')
        )
        if re.search(
            r'\b(?:4734|4735|5018|TCK|UCC|KVKK|GDPR)\b|\b(?:madde|md\.?|kanun(?:\s+no\.?)?)\s*\d+|\b\d+\s+sayılı',
            prose,
            flags=re.I,
        ):
            receipt.update(state='failed', binding_validation=False, failure_code='unsupported_legal_citation', draft=[])
            receipt.pop('explanation_sha256', None)
            receipt['explanation_sha256'] = registry.digest(receipt)
    validate_receipt(receipt, packet)
    return receipt


def validate_receipt(receipt, packet):
    body = {k: v for k, v in receipt.items() if k != 'explanation_sha256'}
    if registry.digest(body) != receipt.get('explanation_sha256'): raise ValueError('invoice_receipt_changed')
    if receipt.get('case_id') != packet['record_id'] or receipt.get('analysis_sha256') != packet['packet_sha256']:
        raise ValueError('invoice_receipt_binding')
    if receipt.get('legal_validation') is not False or receipt.get('semantic_validation') is not False:
        raise ValueError('invoice_receipt_promotion')
    case, row = llm_inputs(packet)
    request = receipt.get('request', {})
    supplied = json.loads(request['messages'][-1]['content'])
    if supplied['case_id'] != case['id'] or supplied['analysis_sha256'] != packet['packet_sha256']:
        raise ValueError('invoice_request_binding')
    if supplied['case_facts'] != case['values']: raise ValueError('invoice_request_record')
    allowed = set(row['findings'][0]['evidence_ids'])
    if receipt.get('state') == 'accepted':
        if receipt.get('binding_validation') is not True or not receipt.get('responses'): raise ValueError('invoice_receipt_unexecuted')
        for draft in receipt['draft']:
            if not set(draft['evidence_ids']) <= allowed or not draft['evidence_ids'] or draft['source_ids']:
                raise ValueError('invoice_receipt_evidence')
    return receipt


def review_export(value, explanation_sha256):
    if set(value) != {'reviewer', 'notes', 'answers'} or set(value['answers']) != set(CRITERIA): raise ValueError('invoice_review_shape')
    if any(a not in ANSWERS for a in value['answers'].values()): raise ValueError('invoice_review_answer')
    complete = bool(value['reviewer'].strip()) and all(value['answers'][k] != 'pending' for k in CRITERIA)
    return {**value, 'reviewed_explanation_sha256': explanation_sha256,
            'status': 'self_reported_form_complete' if complete else 'pending', 'expert_identity_verified': False,
            'legal_accuracy': None, 'semantic_accuracy': None}
