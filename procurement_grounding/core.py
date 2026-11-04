"""Finite evidence predicates and Turkish realization; no legal truth claims."""
from datetime import date
from decimal import Decimal
import json
import re

from procurement_legal.explanation import payload_for
from payables_system2.protocol import digest

VERSION = 'procurement_grounding_v1'
COMPARISONS = {
    'line_quantity': ('quantity', 'Net fatura miktarı', 'Sipariş miktarı',
                      'Toplam fatura miktarı sipariş miktarını aşıyor.', 'order_lines'),
    'line_acceptance': ('quantity', 'Kesin ödenen birikimli miktar', 'Ödeme gününden önceki net kabul miktarı',
                        'Ödenen kalem miktarı ödeme öncesi net kabul miktarını aşıyor.', 'acceptance_records'),
    'line_price': ('unit_price', 'Fatura birim fiyatı', 'Belgeli sipariş birim fiyatı',
                   'Fatura birim fiyatı belgeli sipariş birim fiyatını aşıyor.', 'price_basis'),
    'payment_repeat': ('money', 'Tamamlanmış ayrı banka işlemlerinin toplamı', 'Bağlı faturanın toplamı',
                       'Tamamlanmış ödeme toplamı bağlı fatura tutarını aşıyor.', 'payment_reconciliation'),
}
FOLLOW_UPS = {
    'order_lines': 'Sipariş ve fatura kalemlerini, birimleri ve olası düzeltme belgelerini karşılaştırın.',
    'acceptance_records': 'Kabul ve iade kayıtlarının tamlığını ve işlem sırasını kontrol edin.',
    'price_basis': 'Sözleşme fiyatını, para birimini ve vergi temelini karşılaştırın.',
    'payment_reconciliation': 'Banka hareketlerini, avans ve mahsup dayanaklarını karşılaştırın.',
    'approval_reference': 'Onay referansını asıl alım dosyasıyla karşılaştırın.',
    'research_reference': 'Piyasa araştırması referansını asıl alım dosyasıyla karşılaştırın.',
    'both_references': 'Onay ve piyasa araştırması referanslarını asıl alım dosyasıyla karşılaştırın.',
    'dated_documents': 'Onay ve piyasa araştırmasının asıl tarih ve saat dayanaklarını kontrol edin.',
    'original_records': 'Hesaplanan gözlemi asıl kayıtlar ve aktarımın tamlığıyla birlikte inceleyin.',
}


class EvidenceError(ValueError):
    pass


def number(value):
    match = re.fullmatch(r'(-?\d+(?:\.\d+)?)\s+(.+)', value)
    if not match:
        raise EvidenceError('typed_value_not_supported')
    amount = Decimal(match[1])
    if not amount.is_finite():
        raise EvidenceError('nonfinite_value')
    return str(amount), match[2]


def linked_orders(finding, facts, evidence):
    refs = {eid for fid in finding['fact_ids'] for eid in facts[fid]['evidence_ids']}
    return [e for e in evidence if e['id'] in refs and e['table'] == 'orders']


def document_states(orders):
    return [{'evidence_id': e['id'],
             'approval_reference': 'present' if e['record']['approval_reference'] else 'missing_reference',
             'research_reference': 'present' if e['record']['market_research_reference'] else 'missing_reference',
             'extract_complete': e['record']['procurement_documents_complete']}
            for e in orders]


def item_for(finding, facts, evidence):
    selected = [facts[fid] for fid in finding['fact_ids']]
    by_label = {f['label']: f for f in selected}
    states = document_states(linked_orders(finding, facts, evidence))
    item = {'finding_id': finding['id'], 'control': finding['control'], 'status': finding['status'],
            'fact_ids': list(finding['fact_ids']), 'dimension': 'unclassified', 'comparison': None,
            'document_states': states if finding['control'] in ('direct_documents', 'approval_research_sequence') else [],
            'observation': finding['observation'], 'follow_up_ids': ['original_records'],
            'typed_supported': False}
    spec = COMPARISONS.get(finding['control'])
    if spec and finding['status'] == 'review_candidate' and all(label in by_label for label in spec[1:3]):
        dimension, left_label, right_label, observation, follow_up = spec
        left, right = by_label[left_label], by_label[right_label]
        lv, lu = number(left['value']); rv, ru = number(right['value'])
        if lu != ru or Decimal(lv) <= Decimal(rv):
            raise EvidenceError('computed_comparison_not_supported')
        item.update(dimension=dimension, typed_supported=True, observation=observation,
                    comparison={'operator': 'gt', 'left_fact_id': left['id'], 'right_fact_id': right['id'],
                                'left_value': lv, 'right_value': rv, 'unit': lu},
                    follow_up_ids=[follow_up, 'original_records'])
        if dimension == 'unit_price':
            refs = set(left['evidence_ids']) | set(right['evidence_ids'])
            lines = [e['record'] for e in evidence if e['id'] in refs and e['table'] in ('order_lines', 'invoice_lines')]
            units, bases = {r['unit'] for r in lines}, {r['price_basis'] for r in lines}
            if len(units) != 1 or len(bases) != 1 or 'unknown' in bases:
                raise EvidenceError('unit_price_basis_not_supported')
            item['comparison'].update(per_unit=next(iter(units)), price_basis=next(iter(bases)))
    elif finding['control'] == 'direct_documents':
        if len(states) != 1 or not states[0]['extract_complete']:
            raise EvidenceError('document_reference_scope_ambiguous')
        state = states[0]
        approval = state['approval_reference'] == 'missing_reference'
        research = state['research_reference'] == 'missing_reference'
        if not approval and not research:
            raise EvidenceError('missing_reference_not_supported')
        if approval and research:
            observation, follow_up = 'Onay ve piyasa araştırması referansları aktarımda bulunmuyor.', 'both_references'
        elif approval:
            observation, follow_up = 'Onay referansı aktarımda bulunmuyor; piyasa araştırması referansı mevcut.', 'approval_reference'
        else:
            observation, follow_up = 'Piyasa araştırması referansı aktarımda bulunmuyor; onay referansı mevcut.', 'research_reference'
        item.update(dimension='document_reference', typed_supported=True, observation=observation,
                    follow_up_ids=[follow_up, 'original_records'])
    elif finding['control'] == 'approval_research_sequence':
        if not {'Onay tarihi', 'Piyasa fiyat araştırması tarihi'} <= set(by_label):
            return item
        approval = date.fromisoformat(by_label['Onay tarihi']['value'])
        research = date.fromisoformat(by_label['Piyasa fiyat araştırması tarihi']['value'])
        if research > approval:
            raise EvidenceError('date_order_not_supported')
        observation = ('Piyasa araştırması tarihi onay tarihinden önce görünüyor.' if research < approval
                       else 'Onay ve piyasa araştırması aynı gün görünüyor; gün içindeki sıra belirlenemedi.')
        item.update(dimension='date', typed_supported=True, observation=observation,
                    comparison={'operator': 'lt' if research < approval else 'eq',
                                'left_fact_id': by_label['Piyasa fiyat araştırması tarihi']['id'],
                                'right_fact_id': by_label['Onay tarihi']['id'],
                                'left_value': str(research), 'right_value': str(approval), 'unit': 'date'},
                    follow_up_ids=['dated_documents', 'original_records'])
    return item


def build_packet(result):
    base = payload_for(result)
    facts = {f['id']: f for f in result['facts']}
    entries = [item_for(f, facts, result['evidence']) for f in result['findings']]
    permitted = {f['id']: f['source_ids'] for f in base['findings']}
    for entry in entries:
        entry['source_ids'] = permitted[entry['finding_id']]
        # The atomic proposition is immutable; the model may select presentation only.
        entry['atom_ids'] = [f"OBS-{entry['finding_id']}"]
    packet = {'version': VERSION, 'analysis_sha256': result['analysis_sha256'],
              'entries': entries, 'facts': base['facts'], 'sources': base['sources'],
              'legal_validation': False, 'semantic_validation': False,
              'validation_scope': 'finite computed comparisons and reference presence only'}
    packet['packet_sha256'] = digest(packet)
    return packet


def enriched_payload(result, packet):
    base = payload_for(result)
    base['typed_evidence'] = packet['entries']
    base['typed_evidence_limits'] = 'Referans eksikliği belgenin veya işlemin gerçekte yokluğu değildir. Ölçü türleri birbirine çevrilmez.'
    return base


def selection_schema(packet):
    branches = []
    for e in packet['entries']:
        branches.append({'type': 'object', 'additionalProperties': False,
                         'required': ['finding_id', 'atom_ids', 'style', 'follow_up_id'],
                         'properties': {'finding_id': {'type': 'string', 'const': e['finding_id']},
                                        'atom_ids': {'type': 'array', 'const': e['atom_ids']},
                                        'style': {'type': 'string', 'enum': ['direct', 'review']},
                                        'follow_up_id': {'type': 'string', 'enum': e['follow_up_ids']}}})
    items = {'anyOf': branches} if branches else {'type': 'object'}
    count = len(packet['entries'])
    return {'type': 'object', 'additionalProperties': False, 'required': ['selections'],
            'properties': {'selections': {'type': 'array', 'minItems': count, 'maxItems': count, 'items': items}}}


def selector_payload(packet):
    """Only presentation choices require model input; hashes are audit metadata."""
    needed = {key for e in packet['entries'] for key in e['follow_up_ids']}
    return {'entries': packet['entries'], 'follow_up_options': {k: FOLLOW_UPS[k] for k in sorted(needed)}}


def validate_selection(raw, packet):
    if digest({k: v for k, v in packet.items() if k != 'packet_sha256'}) != packet.get('packet_sha256'):
        raise EvidenceError('packet_integrity_mismatch')
    def unique(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise EvidenceError('duplicate_json_key')
            obj[key] = value
        return obj
    parsed = json.loads(raw, object_pairs_hook=unique)
    if type(parsed) is not dict or set(parsed) != {'selections'} or type(parsed['selections']) is not list:
        raise EvidenceError('selection_shape')
    expected = {e['finding_id']: e for e in packet['entries']}
    seen = set()
    for selection in parsed['selections']:
        if type(selection) is not dict or set(selection) != {'finding_id', 'atom_ids', 'style', 'follow_up_id'}:
            raise EvidenceError('selection_fields')
        fid = selection['finding_id']
        if type(fid) is not str or fid not in expected or fid in seen:
            raise EvidenceError('selection_coverage')
        seen.add(fid)
        entry = expected[fid]
        if selection['atom_ids'] != entry['atom_ids']:
            raise EvidenceError('unsupported_atom')
        if selection['style'] not in ('direct', 'review') or selection['follow_up_id'] not in entry['follow_up_ids']:
            raise EvidenceError('unsupported_presentation')
    if seen != set(expected):
        raise EvidenceError('selection_coverage')
    return parsed


def reference_selection(packet):
    return {'selections': [{'finding_id': e['finding_id'], 'atom_ids': e['atom_ids'],
                            'style': 'direct', 'follow_up_id': e['follow_up_ids'][0]} for e in packet['entries']]}


def render(selection, packet):
    # Validate again at the trust boundary. No free model text is rendered.
    selection = validate_selection(json.dumps(selection), packet)
    entries = {e['finding_id']: e for e in packet['entries']}
    claims = []
    for s in selection['selections']:
        e = entries[s['finding_id']]
        prefix = '' if s['style'] == 'direct' else 'Kayıt karşılaştırması: '
        source_sentence = ('Seçilen kaynak inceleme bağlantısıdır; somut işlem için hukuki sonuç belirlenmedi.'
                           if e['source_ids'] else 'Bu bulgu için tarih ve kapsamı doğrulanmış mevzuat dayanağı seçilmedi.')
        claims.append({'finding_id': e['finding_id'], 'statement': prefix + e['observation'] + ' ' + FOLLOW_UPS[s['follow_up_id']],
                       'source_note': source_sentence, 'fact_ids': e['fact_ids'], 'source_ids': e['source_ids'],
                       'dimension': e['dimension'], 'typed_supported': e['typed_supported'],
                       'atom_ids': e['atom_ids'], 'document_states': e['document_states']})
    return claims
