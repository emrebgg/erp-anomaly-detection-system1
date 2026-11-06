"""Receipt-level, user-reported committee facts; signatures imply no attendance."""
from datetime import date

from .sources import applicability

TITLES = {'goods_committee_formation': 'Mal muayene/kabul komisyonunun kuruluşu',
          'goods_committee_attendance': 'Muayenede komisyonun fiilî katılımı'}
SOURCES = {'goods_committee_formation': 'TR-GOODS-COMMITTEE-6',
           'goods_committee_attendance': 'TR-GOODS-COMMITTEE-7B'}
STATES = {'yes': 'Var olduğu bildirilmiş', 'no': 'Bulunmadığı bildirilmiş', 'unknown': 'Bilinmiyor'}
TENDER_METHODS = {'open': 'Açık ihale', 'restricted': 'Belli istekliler arasında ihale',
                  'negotiated': 'Pazarlık usulü'}
ALTERNATIVES = [
    'Eksik aktarım, yanlış sayım veya belgeli yedek görevlendirmesi sonucu değiştirebilir.',
    'İmza ve kabul onayı fiilî katılımı kanıtlamaz; referansın yazılması belgenin içeriğini doğrulamaz.',
]


def control_titles(body):
    return TITLES if any(r.committee_recorded for r in body.receipts) else {}


def _check(body, row, order, control, corpus, sources):
    formation = control == 'goods_committee_formation'
    source_id = SOURCES[control]
    keys = [('receipts', row.id)] + ([('orders', order.id)] if order else [])
    values = [('Görevlendirilen aktif üye sayısı', str(row.committee_appointed_count)
               if row.committee_appointed_count is not None else 'Bilinmiyor')]
    if order and order.method in TENDER_METHODS:
        values.append(('Bildirilen ihale usulü', TENDER_METHODS[order.method]))
    if formation:
        values += [('Başkan', STATES[row.committee_chair]), ('İşin uzmanı', STATES[row.committee_specialist]),
                   ('Yedek üyeler', STATES[row.committee_reserves]),
                   ('Tüm üyelerin ara denetimi yapan personelden olması', STATES[row.committee_only_interim_inspectors])]
        dates = [d for d in (row.committee_notice_date, row.committee_appointment_date) if d]
    else:
        values += [('Bu muayeneye fiilen katılan yetkili üye sayısı', str(row.committee_attending_count)
                    if row.committee_attending_count is not None else 'Bilinmiyor')]
        dates = [row.committee_inspection_date] if row.committee_inspection_date else []

    def emit(status, observation, missing=()):
        return {'control': control, 'status': status, 'observation': observation,
                'evidence_keys': keys, 'values': values, 'dates': dates, 'source_ids': [source_id],
                'missing_information': list(missing), 'alternative_explanations': list(ALTERNATIVES)}

    if order and (order.status == 'cancelled' or order.method in ('direct_22d', 'direct_22f')):
        return emit('not_applicable', 'İptal veya doğrudan temin kaydı bu ihale sonucu mal alımı kontrolüne alınmadı.')
    if not order or order.method not in TENDER_METHODS:
        return emit('insufficient_evidence', 'Bağlı aktif mal ihalesi doğrulanamadı; diğer/bilinmeyen yöntem tahmin edilmedi.',
                    ['Bağlı aktif açık ihale, belli istekliler arasında ihale veya pazarlık usulü kaydı'])
    gate = applicability(sources[source_id], body.context, dates, corpus)
    if gate['eligibility'] == 'out_of_scope':
        return emit('not_applicable', 'Kurum veya mal kabul kapsamı bu düzenlemenin dışında.')
    if gate['eligibility'] != 'candidate':
        return emit('insufficient_evidence', 'Kurum veya ihale sonucu mal alımı kapsamı doğrulanamadı.',
                    ['Kurum ve ihale sonucu mal alımı kapsamı ve belge referansları'])

    if formation:
        if (not row.committee_notice_date or not row.committee_notice_reference
                or not row.committee_appointment_date or not row.committee_appointment_reference):
            return emit('insufficient_evidence', 'Görevlendirme dayanağı veya geçiş hükmü için ilan/yazılı duyuru tarihi tamamlanmadı.',
                        ['İlan/yazılı duyuru tarihi ve referansı; komisyon görevlendirme tarihi ve referansı'])
        if row.committee_notice_date < date(2005, 7, 22):
            return emit('insufficient_evidence', '22.07.2005 öncesi duyurulan iş, geçiş hükmü nedeniyle bu kuruluş sürümüyle değerlendirilmedi.',
                        ['Duyuru tarihinde yürürlükteki eski kuruluş kuralı ve asıl ihale dosyası'])
    elif row.committee_inspection_date is None:
        return emit('insufficient_evidence', 'Fiilî muayene tarihi bildirilmedi; katılım için geçerli hüküm tarihi seçilemedi.',
                    ['Bu muayenenin tarihi ve fiilî katılım dayanağı'])
    if gate['temporal_status'] != 'verified':
        return emit('insufficient_evidence', 'İlgili tarihteki seçili hüküm doğrulanamadı.',
                    ['İşlem tarihinde doğrulanmış resmî hüküm ve yürürlük dayanakları'])

    if formation:
        # The notice date selects the transitional rule. The selected provisions
        # do not impose a general notice-before-commission appointment sequence.
        missing = []
        failures = []
        count = row.committee_appointed_count
        if count is None:
            missing.append('Asıl üyeler veya usulüne uygun yedekleri kapsayan aktif üye sayısı')
        elif count < 3 or count % 2 == 0:
            failures.append('Bildirilen aktif üye sayısı en az üç ve tek sayı koşulunu karşılamıyor.')
        for field, label in [('committee_chair', 'Başkan'), ('committee_specialist', 'İşin uzmanı'),
                             ('committee_reserves', 'Yedek üyeler')]:
            state = getattr(row, field)
            if state == 'unknown':
                missing.append(label + ' görevlendirme bilgisi')
            elif state == 'no':
                failures.append(label + ' görevlendirilmediği bildirilmiş.')
        if row.committee_only_interim_inspectors == 'unknown':
            missing.append('Komisyonun tamamının ara denetim personelinden oluşturulup oluşturulmadığı')
        elif row.committee_only_interim_inspectors == 'yes':
            failures.append('Komisyonun tamamının ara denetimi gerçekleştiren personelden oluşturulduğu bildirilmiş.')
        status = 'review_candidate' if failures else 'insufficient_evidence' if missing else 'no_signal'
        observation = (' '.join(failures) if failures else 'Kuruluşun seçili koşulları için bilgiler tamamlanmadı.' if missing
                       else 'Bildirilen kuruluş bilgileri seçili sayı/rol/yedek ve ara denetim ayrımıyla tutarlı; yetki veya hukuki uygunluk onayı değildir.')
        return emit(status, observation, missing + (['Asıl görevlendirme, kişi yetkileri ve ara denetim kayıtlarının doğrulanması'] if failures else []))

    if row.committee_appointed_count == 0:
        return emit('insufficient_evidence', 'Aktif üye sayısı sıfır bildirilmiş; katılım kıyası için görevli komisyon belirlenemedi. Kuruluş koşulu ayrı incelenir.',
                    ['Muayenede görevli aktif komisyon ve asıl/yedek görevlendirme dayanakları'])
    if (row.committee_appointed_count is None
            or row.committee_attending_count is None or not row.committee_appointment_date
            or not row.committee_appointment_reference or not row.committee_attendance_reference):
        return emit('insufficient_evidence', 'Bu muayeneye ait aktif komisyon ve fiilî katılım bilgileri tamamlanmadı.',
                    ['Pozitif aktif üye sayısı; görevlendirme tarihi/referansı; fiilî katılım sayısı ve bu muayenenin dayanağı'])
    if row.committee_appointment_date > row.committee_inspection_date:
        return emit('insufficient_evidence', 'Görevlendirme muayeneden sonraya kayıtlı; muayenede yetkili komisyon belirlenemedi.',
                    ['Muayene tarihinde geçerli görevlendirme ve yedek değişiklik kayıtları'])
    absent = row.committee_appointed_count - row.committee_attending_count
    values.append(('Bildirilen katılmayan yetkili üye sayısı', str(absent)))
    return emit('review_candidate' if absent else 'no_signal',
        'Bildirilen fiilî katılım aktif üye sayısından az; her muayenede hazır bulunma koşulu incelenmeli.' if absent else
        'Bildirilen bu muayenede yetkili üye katılım sayısı tam; kişi kimliği, teknik kalite ve kabul geçerliliği doğrulanmış değildir.',
        ['Asıl/yedek kişi eşleşmeleri ve muayenede hazır bulunma kayıtları'] if absent else [])


def evaluate_committees(body, corpus, sources):
    orders = {r.id: r for r in body.orders}
    return [_check(body, row, orders.get(row.order_id), control, corpus, sources)
            for row in body.receipts if row.committee_recorded for control in TITLES]
