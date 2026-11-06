"""Explicit product scope; no arbitrary total-coverage percentage."""
def coverage():
    return {'version':'procurement_topic_scope_v1','coverage_percentage':None,
        'detection_method':'deterministic_record_controls','learned_models':'research_application_only',
        'supported_stages':[
            {'stage':'Alım yöntemi ve dosya dayanağı','controls':['Doğrudan temin onayı ve fiyat araştırması','Onay–araştırma tarih sırası','2025/2026 standart 22/d limitleri','Aynı ihtiyacın bölünme işareti']},
            {'stage':'Hastane tıbbi alım dayanağı','controls':['22/f ürün–gerekçe üst veri eşleşmesi']},
            {'stage':'Fatura ve sipariş','controls':['Fatura kimliği tekrarı','Kalem birim fiyatı','Net miktar ve asıl kaleme bağlı alacak notu']},
            {'stage':'Teslim, kabul ve ödeme','controls':['Ödeme öncesi kabul dayanağı','Kalem bazında net kabul','Ayrı banka işlemleri ve fatura tutarı mutabakatı']},
            {'stage':'Mal muayene ve kabul komisyonu','controls':[
                'Açık ihale, belli istekliler arasında ihale ve pazarlık usulüyle alınan mallarda bildirilen komisyon kuruluşu',
                'Tek muayenede aktif üye sayısı ile bildirilen fiilî katılım kıyası; imza tek başına katılım kanıtı sayılmaz']},
        ],
        'not_automatically_audited':['İhtiyaç planı ve yaklaşık maliyetin doğruluğu','Teknik şartnamenin rekabet koşulları',
            'İlan, teklif verme süreleri ve teklif değerlendirmesi','İhale komisyonu kararlarının hukuki denetimi',
            'İhale usulünün seçilme koşulları; komisyon üyelerinin kimlik, yetki ve fiilî katılımının asıl belgelerle doğrulanması',
            'Sözleşme değişiklikleri, fiyat farkı, cezalar ve yasaklama','Gerçek kurumda başarım ve uzman hukuk doğrulaması'],
        'institution_policy':'Kamu/özel hastane, kamu kurumu, özel işletme ve yabancı kayıt ayrıdır; kamu mevzuatı her kayda uygulanmaz.',
        'legal_policy':'Koşullu aykırılık şüphesi, bağlam ve eksik dayanak ayrıdır. Her anomali bir hukuk ihlali değildir.',
        'known_source_gap':'5018 m.33/1 için 01.01.2006, m.71/1 ve 71/2(a),(b) için 04.05.2007 başlangıcı; son kaynak gözlemi 03.11.2026. Diğer hükümler ve aralık dışı işlemler doğrulanmış sayılmaz. ERP farkı kamu zararı kararı değildir.',
        'legal_validation':False,'real_institution_validation':False}
