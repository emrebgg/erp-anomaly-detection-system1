"""Audit-finding form of an alert: condition, criteria, effect, cause, recommendation.

Auditors write findings in this shape (Sayıştay and internal-audit reports use tespit / kriter / etki / neden /
öneri). Everything here is assembled from what the alert detail already holds: the engine's observation and
facts (condition), the dated legal sources (criteria), the alert's risk amount (effect). The cause cannot be
read from ledger records, so it is left to the auditor and said so. Recommendations are fixed per type and only
ask for verification steps; none states that an irregularity happened. Nothing here is a legal verdict.
"""
from .detect import TYPES

RECOMMENDATIONS = {
    'duplicate_invoice': ('İki faturanın asıllarını, tedarikçi cari hesap ekstresini ve ödeme kayıtlarını karşılaştırın. '
                          'Aynı alım için ikinci kez ödeme yapıldığı teyit edilirse fazla ödenen tutarın geri alınması '
                          've mükerrer kaydı önleyen fatura numarası kontrolünün güçlendirilmesi değerlendirilmelidir.'),
    'overpayment': ('Ödeme emri belgelerini, banka dekontlarını ve fatura tutarını karşılaştırın; ödemelerden biri '
                    'başka bir faturaya ait olabilir. Fazla ödeme teyit edilirse tutarın tedarikçiden geri alınması '
                    'veya sonraki alacaklarla mahsubu değerlendirilmelidir.'),
    'payment_before_acceptance': ('Muayene ve kabul tutanağının tarihini ve ödeme emri belgesindeki ekleri kontrol '
                                  'edin; avans veya kısmi kabul hükmü olup olmadığını inceleyin. Kabul yapılmadan '
                                  'ödeme yapıldığı teyit edilirse ödeme belgesi kontrolünün işleyişi gözden '
                                  'geçirilmelidir.'),
    'split_purchase': ('Alımların ihtiyaç tarihlerini, ihtiyaç listelerini ve onay belgelerini birlikte inceleyin; '
                       'ihtiyacın önceden bilinip bilinmediğini ve alımların tek bir ihtiyaç olup olmadığını '
                       'belirleyin. Bölünme teyit edilirse yıllık ihtiyaç planlaması ve ihale usulü seçimi '
                       'gözden geçirilmelidir.'),
    'limit_22d': ('Alımın KDV hariç tutarını, uygulanan limit yerini (büyükşehir sınırı) ve alım tarihinde geçerli '
                  'limiti doğrulayın; özel limit veya istisna dayanağı olup olmadığını inceleyin. Limitin aşıldığı '
                  'teyit edilirse uygun ihale usulünün uygulanmama nedeni yazılı olarak açıklanmalıdır.'),
    'missing_documents': ('Onay belgesi ve piyasa fiyat araştırması tutanağının dosyada veya arşivde bulunup '
                          'bulunmadığını kontrol edin. Belgeler yoksa doğrudan temin dosyası tamamlanmalı ve belge '
                          'kontrol listesi uygulanmalıdır.'),
    'research_before_approval': ('Onay belgesi ile piyasa fiyat araştırması tutanağının tarihlerini ve sıra '
                                 'numaralarını asıllarından doğrulayın. Sıra hatası teyit edilirse doğrudan temin '
                                 'işlem adımlarının sırası için iç düzenleme gözden geçirilmelidir.'),
}
CAUSE = ('Kayıtlardan belirlenemez. Nedeni (kayıt hatası, süreç eksikliği, yetki veya bilinçli işlem) denetçi '
         'ilgili birimle görüşerek ve belgeleri inceleyerek tespit etmelidir.')
EFFECT = {
    'duplicate_invoice': 'İkinci faturanın tutarı',
    'overpayment': 'Fatura tutarını aşan ödeme',
    'payment_before_acceptance': 'Kabulden önce ödenen tutar',
    'split_purchase': 'Bölündüğü düşünülen alımların toplamı',
    'limit_22d': 'Limiti aşan alımın tutarı',
    'missing_documents': 'Belgesi eksik alımın tutarı',
    'research_before_approval': 'Sırası hatalı alımın tutarı',
}


def build(detail):
    """The audit-finding form for an alert detail (as returned by ``service.detail``)."""
    alert, finding, legal = detail['alert'], detail['finding'], detail['legal']
    criteria = [{'source_id': s['source_id'], 'law': s['law'], 'article': s['article'], 'title': s['title'],
                 'version_id': s['version_id'], 'transaction_dates': s['transaction_dates']}
                for s in legal['sources']]
    explanation = detail.get('explanation') or {}
    accepted = explanation.get('status') == 'llm_draft' and bool(explanation.get('output'))
    return {
        'type': alert['type'],
        'title': TYPES[alert['type']],
        'condition': finding['observation'],
        'facts': [f['id'] for f in detail['facts']],
        'records': sorted({f"{r['table']}:{r['record']['id']}" for r in detail['records']}),
        'criteria': criteria,
        'criteria_note': None if criteria else (legal.get('abstention_reason') or 'Tarihli mevzuat dayanağı kurulamadı.'),
        'effect': {'label': EFFECT[alert['type']], 'amount': alert['risk_amount'], 'currency': alert['currency']},
        'cause': CAUSE,
        'recommendation': RECOMMENDATIONS[alert['type']],
        'rationale_status': 'accepted' if accepted else (explanation.get('status') or 'not_requested'),
        'legal_verdict': False,
    }
