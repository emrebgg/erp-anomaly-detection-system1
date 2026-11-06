"""Conservative 22/f medical metadata and direct-procurement document sequence."""
from datetime import date

from .sources import applicability

TITLES = {
    'medical_22f_basis': '22/f tıbbi alım gerekçesi ve ürün grubu',
    'approval_research_sequence': 'Doğrudan teminde onay ve piyasa fiyat araştırması sırası',
}
MEDICAL_CATEGORIES = {
    'medicine': 'İlaç', 'vaccine': 'Aşı', 'serum': 'Serum', 'antiserum': 'Antiserum',
    'blood': 'Kan', 'blood_product': 'Kan ürünü', 'orthosis': 'Ortez', 'prosthesis': 'Protez',
    'medical_consumable': 'Tıbbi sarf malzemesi', 'test_consumable': 'Test tüketim malzemesi',
    'device': 'Tıbbi cihaz', 'non_medical': 'Tıbbi olmayan ürün', 'mixed': 'Karışık',
    'unknown': 'Bilinmiyor',
}
MEDICAL_REASONS = {
    'non_stockable': 'Stoklanması ekonomik olmayan ürün', 'emergency': 'Acil durumda kullanılacak ürün',
    'patient_specific': 'Hastaya özgü ürün', 'test_consumable': 'Test tüketim malzemesi',
    'other': 'Diğer', 'unknown': 'Bilinmiyor',
}
MEDICAL_CONDITIONS = {'yes': 'Karşılandığı bildirilmiş', 'no': 'Karşılanmadığı bildirilmiş', 'unknown': 'Bilinmiyor'}
_MEDICAL_22F = {'medicine', 'vaccine', 'serum', 'antiserum', 'blood', 'blood_product'}
_PATIENT_22F = {'orthosis', 'prosthesis', 'medical_consumable'}
_ALT = ['Sınıflandırma, belge tarihi veya referans aktarım sırasında hatalı olabilir; asıl belgeler sonucu değiştirebilir.']

def _g(row, name, default=None):
    return row.get(name, default) if isinstance(row, dict) else getattr(row, name, default)

def _as_date(value):
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None

def _card(sources, source_id):
    return sources.get(source_id)

def _gate(sources, card, context, dates, corpus):
    if card is None:
        return 'insufficient_evidence', ['Kaynak kartı ve işlem tarihindeki hüküm doğrulaması']
    result = applicability(card, context, dates, corpus)
    if result.get('eligibility') == 'out_of_scope':
        return 'not_applicable', []
    if result.get('eligibility') != 'candidate' or result.get('temporal_status') != 'verified':
        return 'insufficient_evidence', ['Kurum kapsamı ve işlem tarihindeki hüküm doğrulaması']
    return None, []

def _emit(control, status, observation, oid, values, dates, source_ids, missing, alternatives):
    return {'control': control, 'status': status, 'observation': observation,
            'evidence_keys': [('orders', oid)], 'values': list(values), 'dates': list(dates),
            'source_ids': list(source_ids), 'missing_information': list(missing),
            'alternative_explanations': list(alternatives)}

def _basis(order, context, corpus, sources):
    oid, when = _g(order, 'id'), _as_date(_g(order, 'date'))
    category = _g(order, 'medical_category', 'unknown')
    reason = _g(order, 'medical_22f_reason', 'unknown')
    reference = (_g(order, 'medical_reason_reference', '') or '').strip()
    values = [('Tıbbi ürün grubu', MEDICAL_CATEGORIES.get(category, category)),
              ('22/f gerekçesi', MEDICAL_REASONS.get(reason, reason)),
              ('Gerekçe referansı', 'var' if reference else 'yok')]
    dates = [when] if when else []
    status, missing = _gate(sources, _card(sources, 'TR-4734-22F'), context, dates, corpus)
    if status:
        observation = ('Kurum veya işlem kapsamı bu düzenlemenin dışında.' if status == 'not_applicable'
                       else '22/f kaynağının kurum ve tarih kapsamı doğrulanamıyor.')
        return _emit('medical_22f_basis', status, observation, oid, values, dates, ['TR-4734-22F'], missing, _ALT)
    if _g(order, 'medical_conditions_recorded', False):
        return _independent_conditions(order, category, reason, oid, values, dates)
    if category == 'test_consumable' or reason == 'test_consumable':
        missing = ['Test tüketim malzemesinin 22/f kapsamına ilişkin uzman değerlendirmesi']
        if not reference:
            missing.append('Gerekçe referansı (onay, stok veya tıbbi açıklama)')
        return _emit('medical_22f_basis', 'insufficient_evidence',
                     'Test tüketim malzemesine ilişkin 22/f nitelendirmesi uzman değerlendirmesi gerektiriyor.',
                     oid, values, dates, ['TR-4734-22F'], missing, _ALT)
    missing = [('Tıbbi ürün grubu' if category == 'unknown' else 'Baskın tıbbi ürün grubunun ayrımı')] if category in ('unknown', 'mixed') else []
    missing += [('22/f gerekçesi' if reason == 'unknown' else '22/f gerekçesinin somut dayanağı')] if reason in ('unknown', 'other') else []
    if not reference:
        missing.append('Gerekçe referansı (onay, stok veya tıbbi açıklama)')
    if missing:
        return _emit('medical_22f_basis', 'insufficient_evidence',
                     'Ürün grubu, gerekçe veya gerekçe referansı güvenilir biçimde doğrulanamıyor.',
                     oid, values, dates, ['TR-4734-22F'], missing, _ALT)
    if (reason in ('non_stockable', 'emergency') and category in _MEDICAL_22F) or (
            reason == 'patient_specific' and category in _PATIENT_22F):
        return _emit('medical_22f_basis', 'no_signal',
                     'Bildirilen gerekçe ve ürün grubu yalnız üst veri düzeyinde tutarlı; bu sonuç hukuki onay değildir.',
                     oid, values, dates, ['TR-4734-22F'], [],
                     ['Üst veri tutarlılığı asıl belge, yetkili onay veya alternatif bent incelemesinin yerini tutmaz.'])
    return _emit('medical_22f_basis', 'review_candidate',
                 'bildirilen gerekçe ve ürün grubu eşleşmiyor; alternatif bent ve asıl belge incelenmeli',
                 oid, values, dates, ['TR-4734-22F'],
                 ['Ürün grubu ve gerekçeyi eşleştiren asıl belge ile alternatif bent incelemesi'],
                 ['Ürün grubu veya gerekçe sınıflandırması hatalı olabilir; asıl belge ve alternatif bent sonucu değiştirebilir.'])


def _independent_conditions(order, category, reason, oid, values, dates):
    """Independent reported predicates; never infer the unselected OR branch."""
    stocking = _g(order, 'medical_stocking_condition', 'unknown')
    emergency = _g(order, 'medical_emergency_condition', 'unknown')
    stocking_ref = (_g(order, 'medical_stocking_reference', '') or '').strip()
    emergency_ref = (_g(order, 'medical_emergency_reference', '') or '').strip()
    values = [*values,
        ('Ürün özelliği ve kullanım süresi nedeniyle stoklanması ekonomik olmama koşulu', MEDICAL_CONDITIONS[stocking]),
        ('Stoklama koşulu belge referansı', 'var' if stocking_ref else 'yok'),
        ('Acil durumda kullanım koşulu', MEDICAL_CONDITIONS[emergency]),
        ('Acil kullanım koşulu belge referansı', 'var' if emergency_ref else 'yok'),
        ('Koşul bilgisinin niteliği', 'Kullanıcının kayıt/belge beyanı; asıl belgenin gerçekliği ve içeriği doğrulanmadı')]
    alternatives = ['Koşul sınıflandırması veya belge bağlantısı hatalı olabilir; asıl belgeler ve alternatif bent incelemesi sonucu değiştirebilir.']
    def emit(status, observation, missing):
        return _emit('medical_22f_basis', status, observation, oid, values, dates,
                     ['TR-4734-22F'], missing, alternatives)
    if category not in _MEDICAL_22F:
        return emit('insufficient_evidence',
            'Ayrı stoklama/aciliyet değerlendirmesi için hükmün ilk ilaç ürün grubuna ilişkin kapsam belirlenemiyor.',
            ['İlaç/aşı/serum/anti-serum/kan/kan ürünü sınıfı ve diğer 22/f kolları için somut kapsam değerlendirmesi'])
    missing = []
    if stocking != 'unknown' and not stocking_ref:
        missing.append('Bildirilen stoklama koşulunun belge referansı ve asıl belgeyle karşılaştırılması')
    if emergency != 'unknown' and not emergency_ref:
        missing.append('Bildirilen acil kullanım koşulunun belge referansı ve asıl belgeyle karşılaştırılması')
    if missing:
        return emit('insufficient_evidence', 'Bildirilen ayrı tıbbi koşulların belge bağlantıları tamamlanmadı.', missing)
    if stocking == emergency == 'no':
        return emit('review_candidate',
            'İlk ilaç ürün grubunda stoklamanın ekonomik olmaması ve acil kullanım koşullarının ikisinin de karşılanmadığı bildirilmiş; 22/f gerekçesi asıl belgelerle incelenmeli.',
            ['Her iki olumsuz koşul beyanının asıl stok/kullanım süresi ve ihtiyaç belgeleriyle doğrulanması',
             'Somut işlemde alternatif bent veya özel düzenleme bulunup bulunmadığı'])
    # The legacy field records the invoked justification, not an exclusive fact.
    # A contradictory explicit condition needs reconciliation, even if another
    # OR branch could apply; do not turn that alternative into legal approval.
    selected = {'non_stockable': stocking, 'emergency': emergency}.get(reason)
    if selected == 'no':
        return emit('insufficient_evidence',
            'İşlemde seçilen tekil gerekçe ile aynı koşulun ayrı kaydı çelişiyor; alternatif gerekçe ve onay dosyası incelenmeli.',
            ['Seçilen 22/f gerekçesi ile ayrı koşul kaydı arasındaki çelişkinin asıl belgelerle giderilmesi'])
    if 'yes' in (stocking, emergency):
        return emit('no_signal',
            'İlk ilaç ürün grubunda iki alternatif koşuldan en az birinin karşılandığı bildirilmiş; yalnız kayıt tutarlılığıdır, hukuki onay değildir.', [])
    return emit('insufficient_evidence',
        'İlk ilaç ürün grubunda stoklama/aciliyet koşullarından en az birinin karşılandığı belirlenemiyor; bilinmeyen koşul yanlış sayılmadı.',
        ['Bilinmeyen stoklama veya acil kullanım koşulunun somut belgeyle açıklanması'])

def _sequence(order, context, corpus, sources):
    oid = _g(order, 'id')
    approval, research = _as_date(_g(order, 'approval_date')), _as_date(_g(order, 'market_research_date'))
    approval_ref = (_g(order, 'approval_reference', '') or '').strip()
    research_ref = (_g(order, 'market_research_reference', '') or '').strip()
    values = [('Onay tarihi', str(approval) if approval else 'yok'),
              ('Piyasa fiyat araştırması tarihi', str(research) if research else 'yok'),
              ('Onay referansı', 'var' if approval_ref else 'yok'),
              ('Piyasa fiyat araştırması referansı', 'var' if research_ref else 'yok')]
    dates = list(dict.fromkeys(d for d in (_as_date(_g(order, 'date')), approval, research) if d))
    status, missing = _gate(sources, _card(sources, 'TR-DT-4'), context, dates, corpus)
    if status:
        observation = ('Kurum veya işlem kapsamı bu düzenlemenin dışında.' if status == 'not_applicable'
                       else 'Onay ve piyasa fiyat araştırması kaynağının kurum ve tarih kapsamı doğrulanamıyor.')
        return _emit('approval_research_sequence', status, observation, oid, values, dates, ['TR-DT-4'], missing, _ALT)
    missing = [label for value, label in (
        (approval, 'Onay tarihi'), (research, 'Piyasa fiyat araştırması tarihi'),
        (approval_ref, 'Onay belgesi referansı'), (research_ref, 'Piyasa fiyat araştırması referansı')) if not value]
    if missing:
        return _emit('approval_research_sequence', 'insufficient_evidence',
                     'Onay ve piyasa fiyat araştırması tarihleri ile referansları birlikte doğrulanamıyor.',
                     oid, values, dates, ['TR-DT-4'], missing, _ALT)
    if approval == research:
        return _emit('approval_research_sequence', 'insufficient_evidence',
                     'Onay ve piyasa fiyat araştırması aynı tarihte; saat bilgisi olmadan sıra belirlenemiyor.',
                     oid, values, dates, ['TR-DT-4'],
                     ['Saat bilgisi içeren onay ve piyasa fiyat araştırması zamanları'], _ALT)
    if research < approval:
        return _emit('approval_research_sequence', 'review_candidate',
                     'Piyasa fiyat araştırması tarihi onay tarihinden önce görünüyor; belge sırası incelenmeli.',
                     oid, values, dates, ['TR-DT-4'],
                     ['Asıl onay belgesi ve piyasa fiyat araştırması dayanakları'],
                     ['Belge tarihleri aktarım sırasında yer değiştirmiş olabilir; asıl belgeler sonucu değiştirebilir.'])
    return _emit('approval_research_sequence', 'no_signal',
                 'Onay tarihi piyasa fiyat araştırmasından önce; tarih sırasında işaret yok.',
                 oid, values, dates, ['TR-DT-4'], [], _ALT)

def evaluate_medical(body, corpus, sources):
    checks = []
    for order in _g(body, 'orders', []):
        if _g(order, 'status', 'active') != 'active':
            continue
        method = _g(order, 'method', 'unknown')
        if method == 'direct_22f':
            checks.append(_basis(order, _g(body, 'context'), corpus, sources))
        if method in ('direct_22d', 'direct_22f') and (
                _as_date(_g(order, 'approval_date')) or _as_date(_g(order, 'market_research_date'))):
            checks.append(_sequence(order, _g(body, 'context'), corpus, sources))
    return checks

def control_titles(body):
    keys = {c for order in body.orders if order.status == 'active' for c in (
        ['medical_22f_basis'] if order.method == 'direct_22f' else []) + (
        ['approval_research_sequence'] if order.method in ('direct_22d', 'direct_22f') and (
            order.approval_date or order.market_research_date) else [])}
    return {k: v for k, v in TITLES.items() if k in keys}
