# Hastane satın alımında gerekçe, belge sırası ve düzeltme zinciri

1 Kasım 2026 · `procurement_legal_v4`. Amaç: ERP/hastane satın alma kayıtlarında hesaplanabilir işaretleri, işlem tarihindeki ilgili hüküm ve somut belge ihtiyacıyla ilişkilendirmek. Mevcut ML ağırlıkları, eşikleri ve benchmark sonuçları değiştirilmedi.

## Kullanım ve eklenen kontroller

[Satın alma incelemesi](http://127.0.0.1:8775/satin-alma-inceleme) aynı iki adımı kullanır: kayıtları hazırla, bulguyu incele. Başlangıçta yalnız çalışma örneği ve yerel açıklama seçeneği görünür. Yeni alanlar mevcut **Kayıt ayrıntıları** bölümündedir. Tıbbi gerekçe yalnız 22/f, standart limit alanları yalnız 22/d alımlarında gösterilir. Hasta verisi gerekmez.

- **22/f gerekçesi:** ürün grubu, bildirilen alım gerekçesi ve bu gerekçeyi içeren onay/stok/tıbbi açıklama referansı karşılaştırılır. Referans yeni bir zorunlu tıbbi belge türü değildir. Eşleşme yalnız üst veri tutarlılığıdır. Bilinmeyen/karışık grup, eksik gerekçe veya test/tetkik sarfındaki nitelendirme uzman incelemesi bekler. Açık ürün–gerekçe uyuşmazlığı, asıl belge ve alternatif bent incelemesi gerektiren adaydır; kesin kapsam dışılık kararı değildir. İptal ve kapsam dışı işlemlerde aday üretilmez.
- **Onay–fiyat araştırması sırası:** aktif 22/d ve 22/f alımlarında tarihler verilmişse Tebliğ m.4/2 ile karşılaştırılır. Araştırmanın onaydan önce olması inceleme adayıdır. Aynı gün veya eksik tarih/referansta sıra tahmin edilmez. Sipariş kayıt tarihine keyfî bir belge tarihi anlamı verilmez. Eski döneme bugünkü Tebliğ uygulanmaz.
- **Bağlı alacak miktarı:** düzeltmenin türü açıkça miktar düzeltmesi olmalı; asıl kalem, aktif belgeler, taraf, sipariş, ürün, birim, para birimi, birim fiyat ve KDV esası eşleşmelidir. Birden çok doğrulanmış düzeltme toplanır. Asıl miktarı aşan alacak inceleme adayı olur; negatif net miktar üretilmez. Fiyat düzeltmesi veya bilinmeyen etki miktar iadesi sayılmaz. Alacak notundan mal veya nakit iadesi çıkarılmaz. Fiyat ve ödeme mutabakatındaki belirsizlik ayrıca korunur.
- **İlgili işlem ve tarih:** başka siparişe bağlı alacak, iptal kalemi veya sonraki tarihli kabul kaydı ilgisiz incelemeyi belirsiz bırakmaz. Ödeme sonrasındaki alacak veya banka tekrarı geçmiş kabul durumuna taşınmaz. Daha sonra tamamen ödenecek başka bir faturanın o tarihteki kısmi ödemesi ise dağıtım belirsizliğine katılır. Bir kabul miktarı birden çok faturada yeniden kullanılmaz.
- **Bulguyla mevzuatın ilişkisi:** her mevzuat bağlantısında kontrol olgusunun hükümle neden ilgili olduğu ve çıkarım sınırı gösterilir. Hesaplanan olgular, kaynak kayıtlar ve doğrulanan metin parçaları izlenebilir. Hukuki sözleşme dayanağı olmayan salt miktar/fiyat farkına mevzuat uydurulmaz.

Yeni örnekler: **Hastane · 22/f ürün ve gerekçe incelemesi**, **Hastane · 22/f gerekçesi eksik**, **Onaydan önce fiyat araştırması**, **Bağlı alacak notu · net fatura miktarı**. JSON indirme ve yeniden yükleme çalışır. Excel önizlemesi yeni isteğe bağlı kolonların Türkçe ve sözleşmedeki adlarını tanır; belge tarihlerindeki saat sessizce silinmez. Mevcut basit Excel şablonları korunur.

## 22/f için resmî kaynak zinciri

Paket artık **17 resmî dosya ve 26 seçili metin parçası** içerir. Yeni `TR-4734-22F` kartı bütün Kanunu doğrulanmış saymaz; yalnız m.22/1(f) için aşağıdaki delilleri kullanır:

1. [KİK güncel 4734 metni](https://dosyalar.kik.gov.tr/genel/IhaleGovTr/Kanunlar/4734.docx): bent metni ve 5812/8 değişiklik notu.
2. [TBMM resmî 5812 nüshası](https://www5.tbmm.gov.tr/tutanaklar/KANUNLAR_KARARLAR/kanuntbmmc093/kanuntbmmc093/kanuntbmmc09305812.pdf): PDF s.6 m.8 değişikliği; s.24 m.35(a), m.8 için yayım tarihinde yürürlük; s.1 yayım kaydı **05.12.2008 / 27075**.
3. [TBMM kanun bilgi kaydı](https://tbmm.gov.tr/Yasama/Kanun/f72877be-3ccb-037b-e050-007f01005610) ve [kabul edilen metin](https://cdn.tbmm.gov.tr/KKBSPublicFile/D23/Y2/T1/KanunMetni/590a7477-8a94-4407-b2cc-b5170cd1da36.html) ile karşılaştırma. Kabul tarihi 20.11.2008 başlangıç olarak kullanılmaz; başka maddelerin otuz/doksan günlük süreleri m.8'e taşınmaz.

Yeni PDF ve parçalar bayt/metin özetleriyle sabittir; çalışma sırasında internetten metin benimsenmez. Başlangıçtan önce, kontrol tarihi 01.11.2026'dan sonra veya kaynak bozulduğunda doğrulanmış hüküm iddiası yapılmaz. Paket özeti: `88249d5e694c1257c6559f708313125711720327d0bbcbda8e1dcb0e4113dc12`.

**5018 m.33'ün 2026 güncel değişiklik zinciri hâlâ doğrulanmadı.** HMB 2024 metni arşiv olarak gösterilir; tarih doğrulaması yapılmış LLM dayanağına yükseltilmez. Kurum kapsamı beyanı da somut hukuki kapsamın uzman tarafından doğrulanması yerine geçmez.

## Senaryolar, model denemesi ve sınırlar

Eski 44 V3 senaryosunun girdileri/etiketleri ve tarihsel raporu değişmedi. Ayrı dosyalarda **23 yeni geliştirici senaryosu** eklendi; beklenen sonuçlar motor çıktısından kopyalanmadan açıkça yazıldı. Toplam **67 senaryoda 136 kontrol ve 18 kaynak/tarih/kapsam beklentisi karşılandı**. [V4 raporu](benchmarks/procurement_legal_v4_scenarios.json). Kaynak paketi, kod veya senaryo dosyası değişirse eski rapor API'de gösterilmez.

Bu set geliştirmede kullanılan sentetik regresyondur; bağımsız kör sınama, uzman etiketi veya gerçek hastane precision/recall ölçümü değildir. BPI 2019 gerçek süreç verisidir fakat Türk hastane mevzuatı ihlal etiketi içermez. Mevcut SynB2B/FinRCA model etiketleri yeni hukuk değerlendirmesinin cevabı sayılmaz. Gerçek kurum belgeleri ve bağımsız uzman etiketleri gelmeden hukuki başarı oranı yayımlanmaz.

Yerel `qwen3.5:9b-q8_0` ile üç yeni örnek birer kez denendi: tıbbi gerekçe uyuşmazlığı ve eksik gerekçe taslakları mekanik kontrolleri geçti. Onay sırası örneğinde `citation_scope_mismatch` nedeniyle taslak reddedilip kaynak özetine dönüldü. Kontrol gevşetilmedi, başarısız deneme başarılı sayılmadı. Bu **iki/üç oranı hukuki doğruluk ölçümü değildir**; anlamsal/hukuki uzman puanlaması yapılmadı. Ham adlar, banka ve gerekçe belge referansları modele verilmez; yalnız hesaplanan olgular ve ilgili dönemi doğrulanan, kapsam adayı kaynaklar verilir.

Ücretsiz OpenCode çalışanı 23 odak testini hazırladı; ana oturum testleri ve eksik senaryoları bağımsız kontrol etti. Tıbbi modül çalışanı süre sınırına ulaştığı için tamamlanmış iş sayılmadı; ana oturum taslağı sadeleştirip yanlış kaynak yedeğini kaldırdı, entegre etti ve test etti. Ücretli modele geçilmedi.

## Tekrar doğrulama

303 ilgili Python testi geçti. Üretim web derlemesi ve lint kontrolü geçti; üç eski ortak bileşen uyarısı dışında hata veya yeni uyarı yok. Gerçek Edge ve gerçek API ile başlangıçtaki iki giriş, tek bulgu ayrıntısı, yeni tıbbi alanlar, mevzuat bağlantısı, tarih sırası, bağlı/boş alacak bağlantısı, kamu/özel kapsamı, Excel önizleme, hatalı ve gecikmiş yanıt sınırları, indirmeler, BPI bütünlüğü ve model aktarımı kontrol edildi. 390 pikselde ana akışta ve açık tıbbi ayrıntılarda yatay taşma ve tarayıcı hatası yok.

- Python kontrol/API/import/kalem/mevzuat/model sözleşmesi testleri: `tests/test_procurement_*.py` ve mevcut canlı fatura/System 2 sözleşme testleri. Ayrıntılı kayıt: `output/tests/procurement-hospital-v4.xml`.
- Web: `cd web`, `npm run build`, `npm run lint`, `npm run smoke:procurement -- http://127.0.0.1:8775`.
- Sabit değerlendirme: `.venv/Scripts/python.exe -m research_tools.evaluate_procurement --expert-pack`. Değişen rapor otomatik güvenilir sayılmaz; kontrolü sonrası rapor özeti ayrıca sabitlenir.
- Yeni senaryo dondurma aracı `research_tools/freeze_procurement_v4.py` yalnız yeni ek dosyaları üretir; tarihsel V3 setini değiştirmez. Uzman paketi boş insan değerlendirme alanları içerir; otomatik uzman cevabı üretilmez.

Gerçek pilot için sonraki adım: kimlikten arındırılmış kurum kayıtları ve asıl belge referanslarıyla uzman etiketli, geliştirmeden ayrı bir değerlendirme grubu oluşturmak; modelin gerekçe doğruluğunu ve yanlış alarm maliyetini bu grupta ölçmek.
