# Başvuru hazırlığı · 2209-A 2026

28 Ekim 2026. Yürütücü Emre Berk Güç; proje ortağı Ahmet Melih Bıçakçı; akademik danışman İsmet Karaduman.

## Mevcut durum

- [x] Dar araştırma kapsamı: satıcı faturası ve ödeme mutabakatı.
- [x] Ön çalışma ile destek döneminde yapılacak araştırma ayrı yazıldı.
- [x] Düzenlenebilir başvuru taslağı hazır: BASVURU_TASLAGI_2026.md.
- [x] Yerel Qwen3.5:9b-q8_0 ve EVREN DeepSeek V4.1 Flash bağlantı yanıtları doğrulandı.
- [x] EVREN kullanım koşulları kullanıcı tarafından kabul edildi; model fiyatları sıfır olarak kontrol edildi.
- [x] System 2 için ortak istem, doğrulanan çıktı, hata/çekimserlikte ML kararını koruma ve ayrı ölçüm altyapısı eklendi.
- [x] V2'de fatura/ödeme/banka ilişkilerinden kanıt getirme, yöntem kartlarıyla RAG, sayısal olgulara atıflı Türkçe gerekçeler ve ekranda kaynak inceleme eklendi.
- [x] V2, önceki örneklemle çakışmayan 100 kayıtta iki sağlayıcıyla tamamlandı. EVREN SynB2B recall'ını yükseltti, precision düştü; 6 hedefe karşı 5 yeni yanlış alarm var. FinRCA'da katkı yok. [Gerçek sonuçlar](../system2_v2/SONUCLAR_20261028.md).
- [x] 60 açıklamalık kör pilot puanlama formu hazırlandı; insan puanlaması henüz yapılmadı.
- [x] Arkadaşın 17 sayfalık PDF'si incelendi; eski genel muhasebe sonuçları güncel dört aileli fatura/ödeme sonuçlarından ayrıldı. [İnceleme notu](ARKADAS_TASLAGI_INCELEMESI_20261028.md).
- [x] V3'te atıf kapsamına bağlı sayı/tarih/kimlik desteği ve LLM başarısızlığında kaynak şablonuna dönüş eklendi. K0/K1/K2 tam karşılaştırması gelecek araştırma olarak yazıldı.
- [ ] İnsan puanlamasına başlamadan üniversitenin etik onay/muafiyet gerekliliğini danışmanla netleştirin; uzman erişimi ve paylaşım koşullarını teyit edin.
- [ ] Destek döneminde açıklamaların anlamsal doğruluğunu bağımsız değerlendiricilerle kör puanlayın. Bunun başvurudan önce tamamlandığı iddia edilmez; otomatik atıf kontrolü insan değerlendirmesi sayılmaz.
- [ ] [Üretken yapay zekâ kullanım notunu](UYZ_KULLANIM_NOTU.md) fiilen kullanılan araçlarla karşılaştırın; 2026 çağrısının 8.4–8.5 maddelerine göre yürütücü beyanı ve danışman içerik kontrolünü tamamlayın.
- [x] Gerçek100 kayıtlık iki-model pilotu tamamlandı; sonuçlar SYSTEM2_PILOT_SONUCLARI.md içinde. Precision/recall birlikte yükselmedi; sonuçlar korunuyor.
- [x] Kocaeli Sağlık ve Teknoloji Üniversitesi, Bilgisayar Mühendisliği, 4. sınıf bilgisi işlendi.
- [x] Danışman kabulü kullanıcı tarafından teyit edildi; altı aylık görev dağılımı inceleme için hazır. TYBS danışman onayı ayrı işlemdir.
- [ ] Üç aylık aday yazılım hizmeti için gider uygunluğu ve vergi/fatura dahil kesin TL teklif tamamlanacak. Baz tutar 60 USD; API bedeli değildir. Mevcut ücretsiz araçlara ücret yazılmadı.
- [x] SynB2B yayıncı kaydı ve lisansı doğrulandı; FinRCA ve ilgili yöntem kaynakları metin içi atıflarla eklendi.
- [ ] Nihai metin ve yapay zekâ kullanım beyanı danışmanla kontrol edilecek.

## TYBS işlemleri

1. Öğrencilerin ARBİS bilgilerini; danışmanın ARBİS/YÖKSİS bilgilerini güncelleyin.
2. Üniversite proje ofisiyle kuruluş yetkilisi e-imza sürecini netleştirin.
3. Taslağı TYBS'nin bilimsel nitelik, amaç/hedefler, yöntem, takvim, risk, olanaklar, etki ve kaynakça alanlarına aktarın. Eski Word yükleme sürecine göre ilerlemeyin; 2026'da öneri sistem tarafından oluşturuluyor.
4. Özet 25–450 kelime; bilimsel nitelik, amaç ve yöntem alanlarında en az 350 karakter koşulunu sağlayın. Sınırları yalnız asgari metin doldurmak için kullanmayın; yeterli bilimsel açıklama verin.
5. İş paketlerinin katkıları toplam 100 olmalı. Literatür taraması, rapor hazırlama, paylaşım veya satın alma ayrı iş adımı yapılmamalı.
6. Ön izlemede bütün metinleri, tabloları, kaynakları ve sayısal sonuçları kontrol edin.
7. Öğrenci başvurusu VE akademik danışman onayını **11 Kasım 2026 17.30** öncesinde tamamlayın; iç hedef10 Kasım olsun.
8. Kuruluş yetkilisi e-imzasını **16–23 Kasım 2026** döneminde takip edin. Başvuru yalnız taslağın hazır olmasıyla tamamlanmaz.

## Bilimsel kontrol

- Yeni pilot sonuçları, V3'ün üç eğitim tohumu ortalamalarıyla karıştırılmamalı: System 2 pilotu aynı11 numaralı dondurulmuş ML modeliyle eşleşir.
- Yalnız alarm verilen veya bilinen yanlış kayıtları seçerek genel recall iddiası kurulmaz.
- Örneklem P/R/F1 değerleriyle IPW evren tahminleri ayrı tutulur; bütün evrende LLM çalıştırıldığı ileri sürülmez.
- Geçersiz JSON, geçersiz atıf, zaman aşımı ve çekimserlik kayıtları paydadan çıkarılmaz.
- Mevcut V3 testleri önceden bilindiği için pilot bağımsız yeni kör test değildir.
- Olumsuz veya değişmeyen sonuçlar korunur; istem/eşik değişirse yeni deney adı ve ayrı doğrulama gerekir.
- Sentetik sonuçlar gerçek işletme, hile veya Türk mevzuatı doğrulaması olarak sunulmaz.
- Kaynak kayıt atıflarının varlığı semantik/hukuki doğruluğu tek başına kanıtlamaz.

## Resmî kaynaklar

- Program: https://tubitak.gov.tr/tr/burslar/lisans-onlisans/destek-programlari/2209-universite-ogrencileri-arastirma-projeleri-destekleme-programi
- Çağrı: https://tubitak.gov.tr/sites/default/files/2026-10/2209-A_2026_Yili_Cagri_Duyurusu.pdf
- İçerik: https://tubitak.gov.tr/sites/default/files/2026-10/2209-A_Basvuru_Icerigi_Bilgi_Notu.pdf

Başvuru gönderilmemiştir. Tüm kişisel bilgiler, uygunluk koşulları ve onaylar yürütücü ile danışman tarafından kontrol edilmelidir.

## 28 Ekim teslim paketi

Word, sekiz sayfalık PDF, TYBS alan kopyalama ekranı, ayrı metin/TSV alanları, ÜYZ açıklaması ve koşullu bütçe dosyaları hazır: output/tubitak2209a_2026. Tek arşiv: output/TUBITAK_2209A_BASVURU_PAKETI_2026.zip. Özet253 kelime, iş paketi katkıları toplam100, süre6 ay. Kesin bütçe ve resmî kişi/öğrenim onayları bekleniyor. Başvuru gönderilmedi.
