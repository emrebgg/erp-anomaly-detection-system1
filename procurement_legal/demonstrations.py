"""Controlled, fictional teaching pairs. Never a held-out performance benchmark."""
from copy import deepcopy

from . import VERSION
from .examples import examples
from .schemas import ReviewRequest


def catalog():
    samples = {item['id']: item['payload'] for item in examples()['items']}
    pairs = []

    def add(identity, title, question, control, source_id, field, labels, before, after):
        pairs.append({'id': identity, 'title': title, 'question': question,
                      'control': control, 'source_id': source_id, 'changed_field': field,
                      'variants': [{'label': label, 'input': ReviewRequest.model_validate(data).model_dump(mode='json', exclude_none=True)}
                                   for label, data in zip(labels, (before, after), strict=True)]})

    before = deepcopy(samples['consistent']); before['receipts'] = []
    after = deepcopy(before); after['receipts_complete'] = False
    add('completeness', 'Belge yokluğu ile aktarım eksikliği',
        'Kabul kaydı aynı şekilde yokken, aktarımın tamlığı sonucu nasıl değiştiriyor?',
        'acceptance_before_payment', 'TR-5018-33', 'receipts_complete',
        ('Kabul aktarımı tam beyan edildi', 'Kabul aktarımı eksik beyan edildi'), before, after)

    before = deepcopy(samples['consistent'])
    before['orders'][0].update(date='2026-01-31', amount='900000.00')
    after = deepcopy(before); after['orders'][0]['date'] = '2026-02-01'
    add('transaction-date', 'Aynı tutar, farklı yürürlük dönemi',
        'Aynı varsayımsal alım tutarı işlem gününe göre hangi standart sınırla karşılaştırılıyor?',
        'direct_22d_limit', 'TR-LIMIT-22D', 'orders[0].date',
        ('31 Ocak 2026 tarihli alım', '1 Şubat 2026 tarihli alım'), before, after)

    before = deepcopy(samples['dated_limit'])
    after = deepcopy(before); after['context']['procurement_scope'] = 'exempt'
    add('scope', 'Aynı kayıt, farklı kapsam beyanı',
        'Kamu ihale kapsamı dışında olduğu beyan edilen alıma standart limit otomatik uygulanıyor mu?',
        'direct_22d_limit', 'TR-LIMIT-22D', 'context.procurement_scope',
        ('Kapsam içinde beyan edildi', 'Kapsam dışında beyan edildi'), before, after)

    before = deepcopy(samples['medical_22f_review'])
    after = deepcopy(before); after['orders'][0]['medical_category'] = 'medicine'
    add('medical-basis', 'Acil alımda ürün grubu ayrımı',
        'Acil durum gerekçesi aynı kalırken cihaz ve ilaç üst verisi aynı sonucu mu veriyor?',
        'medical_22f_basis', 'TR-4734-22F', 'orders[0].medical_category',
        ('Ürün grubu: tıbbi cihaz', 'Ürün grubu: ilaç'), before, after)

    return {'version': VERSION, 'kind': 'developer_controlled_demonstrations',
            'synthetic': True, 'independent_holdout': False, 'expert_validated': False,
            'legal_validation': False, 'calls_llm': False, 'items': pairs}
