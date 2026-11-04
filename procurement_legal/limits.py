"""Compare only the explicitly documented standard monetary branch of 22/d."""
from decimal import Decimal

from .sources import applicability


def check_limit(order, context, corpus, sources):
    result = {'order_id': order.id, 'date': str(order.date), 'status': 'insufficient_evidence',
              'limit': None, 'above_limit': None, 'missing_information': [], 'legal_verdict': 'not_determined'}
    missing = result['missing_information']
    if order.status != 'active' or order.method != 'direct_22d':
        return {**result, 'status': 'not_applicable', 'missing_information': ['Bu kontrol yalnız aktif 22/d alımları içindir.']}
    eligibility = applicability(sources['TR-LIMIT-22D'], context, [order.date], corpus)['eligibility']
    if eligibility == 'out_of_scope':
        # An explicit exclusion is distinct from a missing/unknown scope.
        # This follows the submitted scope declaration; it is not legal approval.
        return {**result, 'status': 'not_applicable', 'scope_eligibility': eligibility}
    if eligibility != 'candidate':
        missing.append('Türkiye kurum/işlem kapsamı ve kapsam belgesi')
    if order.direct_22d_branch != 'monetary':
        missing.append('22/d parasal limit kolu ile temsil/ağırlama kolunun ayrımı')
    if order.special_limit_review != 'standard' or not order.limit_basis_reference:
        missing.append('Özel/artırılmış limit veya istisna uygulanmadığını destekleyen inceleme referansı')
    if order.vat_basis != 'excluding_vat':
        missing.append('KDV hariç alım/fiyat araştırması tutarı; otomatik KDV oranı varsayılmaz')
    if order.limit_location == 'unknown' or not order.limit_location_reference:
        missing.append('Adına alım yapılan idarenin büyükşehir sınırı durumu ve belge referansı')
    if order.currency != 'TRY':
        missing.append('Belgeli TRY tutarı; güncel veya varsayımsal kurla dönüşüm yapılmaz')
    if missing:
        return result
    limit = corpus.limit(order.date, order.limit_location)
    rule = corpus.resolve('TR-DT-14', order.date)
    if limit['status'] != 'verified' or rule['status'] != 'verified':
        return {**result, 'missing_information': ['İşlem tarihinde doğrulanmış limit/hüküm yok veya kaynak dosyasının bütünlüğü doğrulanamadı.'],
                'resolution_status': limit['status'] if limit['status'] != 'verified' else rule['status']}
    return {**result, 'status': 'compared', 'limit': limit, 'above_limit': order.amount > Decimal(limit['amount']),
            'amount': f'{order.amount:.2f}', 'currency': order.currency,
            'comparison_basis': 'supplied_excluding_vat_purchase_amount', 'evidence_attestation_verified': False}


def split_pattern(orders, checks):
    """Never combine across period, beneficiary class, currency or unverified basis."""
    rows = [checks[o.id] for o in orders]
    if any(r['status'] != 'compared' for r in rows):
        return {'status': 'not_compared', 'reason': 'Bütün alımların tarihli ve kapsamı doğrulanmış limit karşılaştırması yok.'}
    ids = {(r['limit']['version_id'], r['limit']['location'], r['limit']['amount'], r['limit']['currency'],
            r['limit']['effective_from'], r['limit']['effective_to']) for r in rows}
    if len(ids) != 1:
        return {'status': 'not_comparable', 'reason': 'Farklı limit dönemleri veya yararlanıcı idare sınıfları tek limite karşı toplanmadı.'}
    threshold = Decimal(rows[0]['limit']['amount'])
    total = sum((o.amount for o in orders), Decimal(0))
    return {'status': 'compared', 'version_id': rows[0]['limit']['version_id'],
            'limit_amount': f'{threshold:.2f}', 'combined_amount': f'{total:.2f}', 'currency': 'TRY',
            'each_at_or_below': all(o.amount <= threshold for o in orders), 'combined_above': total > threshold,
            'purpose_proven': False, 'legal_verdict': 'not_determined'}
