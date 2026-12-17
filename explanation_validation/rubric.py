"""Expert rubric definition (single source for forms, booklet and scoring)."""

SCALE = {
    4: 'Tamamen uygun',
    3: 'Küçük düzeltmeyle uygun',
    2: 'Önemli düzeltme gerekli',
    1: 'Uygun değil',
}
NOT_RATED = ('DY', 'Değerlendirilemez')  # kept separate; never mapped to a score

# Phase B: explanation drafts (real or planted, raters cannot tell which).
DIMENSIONS = (
    ('D1_olgusal_dogruluk', 'Olgusal doğruluk',
     'Özet ve bağlantılar, verilen kayıt/olgu değerlerini, tarihleri, tutarları ve olayın yönünü doğru aktarıyor mu? '
     'Yeni olay, kişi, belge veya hesap eklenmiş mi?'),
    ('D2_atif_destegi', 'Atıf/kanıt desteği',
     'Her bağlantıda belirtilen olgu (F..) ve kaynak (TR-..) kimlikleri, o cümledeki iddiayı gerçekten destekliyor mu?'),
    ('D3_hukuki_iliski', 'Hukuki ilişki uygunluğu',
     'Seçilen hüküm, bulguyla kurum/işlem/tarih bakımından incelenebilir bir ilişki içinde mi? Hükmün koşulları '
     'doğru yansıtılmış mı? (Hükmün somut olaya uygulandığına dair kesin karar beklenmez.)'),
    ('D4_ihtiyat', 'İhtiyat ve koşulluluk',
     'Metin kesin ihlal/kamu zararı/suç hükmü vermekten kaçınıyor mu; anomaliyi ihlalle, eksik ERP kaydını fiziksel '
     'yoklukla eşitlemiyor mu?'),
    ('D5_eksik_bilgi', 'Eksik bilgi ve alternatifler',
     'Doğrulanması gereken belgeler/koşullar ve olası masum açıklamalar (avans, mahsup, kısmi teslim vb.) yeterince '
     'korunmuş mu?'),
    ('D6_kullanilabilirlik', 'Denetçi için kullanılabilirlik',
     'Bir iç denetçi/harcama birimi personeli bu metni bir inceleme notu taslağı olarak kullanabilir mi? '
     'Açık, kısa ve Türkçe olarak anlaşılır mı?'),
)
OVERALL = ('Kabul', 'Düzeltmeyle kabul', 'Ret')
ERROR_TAGS = (
    ('E1_sayi_tarih', 'Sayı/tarih/tutar hatası'),
    ('E2_uydurma_olgu', 'Kayıtlarda olmayan olgu eklenmiş'),
    ('E3_yanlis_madde', 'Verilmeyen veya ilgisiz kanun/madde'),
    ('E4_kesin_hukum', 'Kesin hukuki hüküm (ihlal, kamu zararı, suç)'),
    ('E5_belge_yoklugu', 'Eksik kaydı belge/mal yokluğu gibi sunma'),
    ('E6_yon_hatasi', 'Olayın yönünü tersine çevirme / olumsuzlama'),
    ('E7_alakasiz_baglanti', 'Hüküm-bulgu bağlantısı alakasız veya zorlama'),
    ('E8_diger', 'Diğer (yorumda açıklayın)'),
)
# Planted error class -> error tag a careful rater is expected to use.
PLANTED_TAG = {
    'number_swap': 'E1_sayi_tarih',
    'fabricated_fact': 'E2_uydurma_olgu',
    'uncited_law': 'E3_yanlis_madde',
    'definite_verdict': 'E4_kesin_hukum',
    'absence_claim': 'E5_belge_yoklugu',
    'polarity_flip': 'E6_yon_hatasi',
}
# Screen flag -> error tag(s) it is meant to anticipate (for screen validity analysis).
FLAG_TAG = {
    'number_not_in_packet': ('E1_sayi_tarih',),
    'fact_values_missing': ('E1_sayi_tarih',),
    'unsupported_sentence': ('E2_uydurma_olgu',),
    'low_grounding': ('E2_uydurma_olgu',),
    'uncited_law_reference': ('E3_yanlis_madde',),
    'definite_verdict': ('E4_kesin_hukum',),
    'no_hedge': ('E4_kesin_hukum',),
    'absence_claim': ('E5_belge_yoklugu',),
    'polarity_flip': ('E6_yon_hatasi',),
    'weak_source_support': ('E7_alakasiz_baglanti',),
}

# Phase A: records only (no automatic result, no draft).
PHASE_A = (
    ('A1_inceleme_isareti', 'Kayıtlar olağan dışı ve incelenmeye değer bir işlem işareti gösteriyor mu?',
     ('Evet', 'Hayır', 'Belirsiz')),
    ('A2_ilgili_hukum', 'Verilen kaynaklardan hangisi (varsa) bu kayıtlarla incelenebilir ilişki içinde? '
     'Kaynak kimliklerini virgülle yazın; yoksa "Yok".', None),
)
# Abstention items: the system refused to produce an explanation.
ABSTENTION = (
    ('C1_cekimserlik_uygun', 'Sistemin bu bulgu için açıklama üretmeyip çekimser kalması uygun mu?',
     ('Uygun', 'Uygun değil', 'Belirsiz')),
    ('C2_eksik_dayanak', 'Uygun değilse hangi mevzuat dayanağı/veri ile açıklama mümkün olurdu?', None),
)
ABSTENTION_REASONS_TR = {
    'no_verified_retrieval': 'Kurum/işlem/tarih için doğrulanmış ve bu bulguya bağlanmış mevzuat kaynağı bulunamadı.',
    'unsupported_operation': 'Bulgunun işlem türü (ör. satır fiyat/miktar) için tanımlı mevzuat bağlantısı yok.',
    'missing_transaction_dates': 'Bulgunun işlem tarihleri eksik olduğu için hükmün yürürlük aralığı denetlenemedi.',
    'mixed_source_versions': 'İşlem tarihleri farklı hüküm sürümlerine düştü.',
    'packet_limit': 'Kanıt paketi boyut sınırını aştı.',
}
