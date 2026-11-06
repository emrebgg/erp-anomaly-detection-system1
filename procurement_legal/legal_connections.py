"""Reviewed rule-to-fact explanations; these do not determine a legal violation."""
CONNECTIONS = {
    ('goods_committee_formation', 'TR-GOODS-COMMITTEE-6'): 'Bildirilen aktif üye sayısı, başkan/uzman/yedek görevlendirmesi ve ara denetim personeli ayrımı m.6/1–2 ile karşılaştırılır. Geçiş hükmü için ilan/yazılı duyuru tarihi gerekir; doğrudan temine otomatik uygulanmaz.',
    ('goods_committee_attendance', 'TR-GOODS-COMMITTEE-7B'): 'Bu muayenede görevli aktif üye sayısı ile fiilen katılan yetkili üye sayısının farkı, her muayenede hazır bulunma yükümlülüğüyle ilişkilidir. Yedek değişiklikleri ve kişi eşleşmeleri asıl kayıtla doğrulanır; imzadan katılım sonucu çıkarılmaz.',
    ('payment_repeat', 'TR-5018-71'): 'Bildirilen fatura karşılığı ile banka ödemeleri arasındaki aşım m.71/2(a) ölçütüyle ilişkilidir. Aynı borç, gerçek banka hareketi ve avans/mahsup doğrulanmalı; ayrıca m.71/1 kusur, hukuka aykırılık, nedensellik ve kamu kaynağı kaybı koşulları aranmalıdır.',
    ('acceptance_before_payment', 'TR-5018-71'): 'Ödeme karşılığında mal veya hizmetin fiilen alınmış olması m.71/2(b) ile ilişkilidir. ERP kabul kaydının eksik/geç olması teslimin yapılmadığını kanıtlamaz; avans, asıl belgeler ve m.71/1 koşulları ayrıca doğrulanmalıdır.',
    ('invoice_repeat', 'TR-213-230'): 'Tarih, tam belge numarası ve taraf kimlikleri aynı belgeyi ayırt etmeye yarar. ERP tekrarının aynı belgenin iki aktarımı mı ayrı belge mi olduğu asıl faturayla incelenir; bu hüküm tek başına tekrar ödeme yasağı olarak yorumlanmaz.',
    ('payment_repeat', 'TR-5018-33'): 'Fatura tutarı ile ayrı banka işlemlerinin toplamı arasındaki fark, gider belgeleri ve hak sahibine ödeme zincirinin incelenmesini gerektirir. Avans, mahsup ve diğer yükümlülüklere dağıtım sonucu değiştirebilir.',
    ('acceptance_before_payment', 'TR-5018-33'): 'Ödeme tarihine kadarki teslim ve kabul dayanağı, giderin gerçekleştirilmesi belgeleriyle ilişkilidir. Avans, özel ödeme usulü ve eksik aktarım olasılığı doğrulanmadan belge yokluğu ihlal sayılmaz.',
    ('line_acceptance', 'TR-5018-33'): 'Tam ödemeye bağlanan kalem miktarı ile ödeme öncesi net kabul miktarı, gerçekleştirme belgelerinin mutabakatı açısından karşılaştırılır. Miktar eşleşmesi yetkili kabul kararı veya ödemenin hukuki geçerliliğini kanıtlamaz.',
    ('line_acceptance', 'TR-GOODS-ACCEPTANCE'): 'Kalem ve kısmi kabul kayıtlarının kapsamı, ihale dokümanındaki kısmi kabul koşullarıyla birlikte incelenir. Doğrudan temine otomatik uygulanmaz; miktar hesabı teknik kalite değerlendirmesi değildir.',
    ('split_purchase', 'TR-4734-5'): 'Aynı ihtiyaca bağlı yakın tarihli alımlar, eşik değer altında kalma amacı yönünden inceleme sebebidir. Kullanılan gün aralığı araştırma sezgisidir; yasadaki süre veya bölünme amacının kanıtı değildir.',
    ('split_purchase', 'TR-DT-14'): 'İhtiyacın ihale usulüyle karşılanması ve parasal limit için bölünmemesi ilkeleri, ihtiyaç grubu ve yöntem seçimiyle ilişkilidir. Bağımsız ihtiyaçlar ve adına alım yapılan idare ayrıca doğrulanır.',
    ('split_purchase', 'TR-LIMIT-22D'): 'Yalnız aynı yürürlük dönemi, idare sınıfı, para birimi ve KDV esası doğrulanmış alımların toplamı standart limitle karşılaştırılır. Toplamın aşması bölünme amacını kanıtlamaz.',
    ('direct_22d_limit', 'TR-DT-14'): 'Bildirilen KDV hariç alım tutarı, adına alım yapılan idare ve parasal limit kolu, limit aşıldığında yöntem seçiminin incelenmesiyle ilişkilidir. Özel limit veya yanlış tutar beyanı sonucu değiştirebilir.',
    ('direct_22d_limit', 'TR-LIMIT-22D'): 'Karşılaştırılan sınır işlem tarihindeki yıllık tebliğden ve yararlanıcı idarenin konumundan seçilir. Bugünün sınırı geçmiş işleme taşınmaz; temsil/ağırlama ve özel limitler bu standart karşılaştırmaya girmez.',
    ('direct_documents', 'TR-DT-4'): 'Tebliğdeki onay ve piyasa fiyat araştırması dayanağı, bildirilen belge referanslarıyla karşılaştırılır. Eksik referans yalnız aktarımın tamlığı doğrulanmışsa inceleme işaretidir; yeni bir teklif sayısı koşulu üretilmez.',
    ('approval_research_sequence', 'TR-DT-4'): 'Onay belgesi düzenlenmesi ve ardından piyasa fiyat araştırması yapılması, bildirilen belge tarih sırasıyla karşılaştırılır. Aynı gün kayıtlarında saat olmadan sıra belirlenemez; asıl belgeler gerekir.',
    ('medical_22f_basis', 'TR-4734-22F'): 'Bildirilen tıbbi ürün grubu ve somut alım gerekçesi, seçilen doğrudan temin bendindeki niteliklerle karşılaştırılır. Tıbbi ürün olmak tek başına yeterli değildir; üst veri eşleşmesi, gerekçenin gerçekliğini veya bent kapsamını kesinleştirmez.',
}


def connection_for(control, source_id):
    return CONNECTIONS[control, source_id]
