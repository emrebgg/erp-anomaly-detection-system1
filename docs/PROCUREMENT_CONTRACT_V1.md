# Sözleşme uygulaması: iş artışı ve devir

3 Kasım 2026 · kullanıcı sürümü 1.3.0. Ayrı `procurement_contract_v1` modülü, fatura/ödeme ve ihale bildirimi incelemelerine sözleşmenin uygulanması aşamasını ekler. Önceki tespit motoru, mevzuat korpusu, gerekçe kuralları ve dondurulmuş deneyler değiştirilmedi.

## Çalışan kontroller

| Kontrol | Somut davranış | Dayanak / sınır |
|---|---|---|
| Birikimli iş artışı | Onaylı pozitif artışlar, ilk sözleşme bedelinin %20'siyle tam ondalık hesapla karşılaştırılır. Örnekte %12 + %10 = %22 inceleme adayıdır. Tam %20 aşım sayılmaz. | 4735 m.24/1; yalnız birim fiyatlı mal/hizmet alımları. İş eksilişi veya fiyat farkı netleştirmesi yapılmaz. |
| Artışın dayanak koşulları | Öngörülemeyen zorunluluk, proje içinde kalma, asıl işten külfetsiz ayrılamama ve aynı yüklenici beyanları incelenir. %20 altında kalmak diğer koşulları ortadan kaldırmaz. | Teknik/ekonomik gerçeklik otomatik doğrulanmaz; karar ve gerekçe referansları gerekir. |
| Sözleşme devri | Zorunlu hal, ihale yetkilisinin yazılı izni ve devralanın ilk ihale şartları; ayrıca izin–devir tarih sırası incelenir. | 4735 m.16. Aynı gün sıra bilinmiyorsa ve sözleşmeden önceye tarihlenen izin varsa kanıt eksik kalır. Üç yıllık geçmiş, fesih ve yasaklama hesaplanmaz. |

Kurumun 4734 kapsamı ve sözleşmenin ayrıca 4735 kapsamı belge referansıyla beyan edilir. Özel kurum, yabancı kayıt, doğrudan temin, yapım, götürü/karma bedel ve bildirilen özel/geçici rejim bu dar karşılaştırmaya alınmaz. Bilinmeyen tür veya kapsam, kapsam dışıymış gibi sessizce atılmaz; eksik bilgi gösterilir.

Tamlık, para birimi, tutar esası, asıl belge veya kaynak tarihi eksikse hesaplanan mekanik işaret görünür kalabilir; hukuki durum **dayanak/kanıt eksik** olur. Örneğin eksik olduğu bildirilen artış listesinde bilinen toplam sınırı aşsa bile asıl dosya, olası iptal/ters kayıtlar ve tutar esası doğrulanmadan hukuki endişe yükseltilmez. Bu bilinçli, ihtiyatlı sözleşme politikasıdır. Tamlık beyanı belge gerçekliği doğrulaması değildir.

## Kaynak delili

[Kaynak tanımı](../procurement_contract/source_registry.json), 03.11.2026 tarihinde indirilen [KİK 4735 resmî DOCX nüshasını](https://dosyalar.kik.gov.tr/genel/IhaleGovTr/Kanunlar/4735.docx) ve [TBMM 4964 kabul metnini](https://cdn.tbmm.gov.tr/KKBSPublicFile/D22/Y1/T1/KanunMetni/64e77265-29e5-4987-af1b-3403c4302a41.html) dosya özetleriyle sabitler. Seçili m.24/1 giriş, (a), (b) ve oran parçaları TBMM m.46 ile boşluk normalizasyonu sonrası eşleşir. KİK değişiklik tablosundaki 4964 satırı 15.08.2003 başlangıcını gösterir. m.16 için konsolide metinde değişiklik kaydı yoktur; m.40 başlangıcı 01.01.2003'tür. Ortak destek aralığı ihtiyatla **15.08.2003–03.11.2026** seçildi.

Bu, seçili standart hükümler ve eldeki nüsha için kaynak politikasıdır; bütün değişikliklerin, geçici rejimlerin, ikincil mevzuatın veya somut hukuki yorumun eksiksiz doğrulandığı iddiası değildir. İhale tarihi ve özel/geçici rejim dayanağı ayrıca değerlendirilmelidir. Sonraki tarihler otomatik güncel kabul edilmez. Eski kaynak paketleri terfi ettirilmedi; 5018 m.33 boşluğu sürüyor.

## Kullanıcı akışı ve LLM

**Sözleşme uygulaması** menüsünde form veya JSON aktarımı kullanılır. En fazla 40 sözleşme ve toplam 400 artış/devir kaydı desteklenir. Aktarım sınırı 1 MB'dır. Sonuç otomatik kaydedilmez. Kullanıcı açıkça kaydettiğinde ayrı sözleşme inceleme kimliği de eşleştirilir; not/durum, rapor, yeniden açma ve önizlemeli yedek/geri yükleme mevcut dosya akışını kullanır.

Her olgu, sözleşme/artış/devir kaynak kimliklerine bağlıdır. Rapor bu kaynak kayıtları, hüküm metnini, koşullu uygulamayı, eksik unsurları ve alternatif açıklamaları içerir. Sonradan değiştirilip özeti yeniden hesaplanmış gerekçe veya aykırılık iddiası, kayıt ve yedek doğrulamasında reddedilir.

İsteğe bağlı yerel model, yalnız tarih/kapsam/kanıt bakımından uygun bulgular için izinli dayanak ve takip önceliğini seçer. Seçilen dayanak ve belge öncelikleri ekranda gösterilir. Model yeni hüküm, olgu veya kesin sonuç ekleyemez. Model çalışmazsa kanıta bağlı gerekçe kullanılır. İlk gerçek tarayıcı denemesinde soğuk model yükleme/ilk istem işleme süresi 120 saniyelik sınırı aştı ve geri dönüş oluştu; model yüklendikten sonraki deneme kabul edildi. Bu başarısız ilk çağrı başarılı çağrı diye sayılmadı.

## Doğrulama

- `tests/test_procurement_contract.py`, mevcut ihale, masaüstü, hukuki gerekçe ve kaynak kontrolleriyle birlikte: **213 test geçti**. Kayıt: `output/contract-regression-tests.log`.
- [Kontrollü senaryolar](research/2026-11-03/contract-controls-v1/inputs-and-expectations.json): **46 farklı girdi, 47 durum kontrolü**, beklenen sonuçların tamamı karşılandı. [Rapor](research/2026-11-03/contract-controls-v1/report.json). Beklentiler geliştirici tarafından tanımlandı; uzman etiketi, bağımsız hukuk testi veya gerçek kurum başarımı değildir.
- Gerçek Edge akışı: `web/e2e/smoke-contract-review.cjs`. Form, birikimli toplam, devir, kaydetme, rapor, yeniden açma, tam %20 sınırı, kapsam dışı sözleşme, bir kabul edilen gerçek yerel model seçimi, bozuk aktarımda verinin korunması ve 390 px görünüm geçti. Kayıt: `output/playwright/contract-review/result.json`; ilk model denemesi yukarıda ayrıca açıklandı.
- Web derlemesi başarılı; lint hatası yok. Önceden bulunan üç Fast Refresh uyarısı devam ediyor.
- Yeniden doğrulama: `python -m research_tools.audit_contract_controls verify`. Kaynak dosyalarının ve seçili metinlerin bütünlüğü her incelemede doğrulanır.
- Resmî değişiklik karşılaştırmasını yeniden yürütme: `python -m research_tools.verify_contract_sources`; m.24 için dört metin parçası ve başlangıç tablosu yeniden karşılaştırılır.

## Kullanıma hazır dağıtım

[Windows x64 1.3.0 paketi](../output/releases/2026-11-03/satinalma-inceleme-windows-x64-1.3.0.zip), kendi çalışma ortamıyla birlikte 47.419.988 bayttır. 4.711 dosya manifestle doğrulandı; kullanıcı veritabanı içermez. Temiz klasöre çıkarılan kopya başlangıç kontrolünü geçti; önceki tarayıcı denemelerinden iki sentetik sözleşme dosyasını yedekten geri yükleyip raporlarını açtı. [Dağıtım kontrol kaydı](../output/contract-release-verification.json).

Önceki sürümle karşılaştırılan tespit, gerekçe, kaynak ve ihale modüllerinin **41 Python dosyası birebir aynı**: `output/contract-frozen-check.json`. 8780 kullanıcı uygulaması 1.3.0 ile başlatıldı; yeni kaynak kütüphanesinde 4735 araması, resmî metin paneli, yardım/kapsam ve kaynak sağlığı gerçek tarayıcıda doğrulandı. Geçici 8781 test hizmeti kapatıldı. Kullanıcı kayıtları değiştirilmedi.

## Sonraki geliştirme sırası

1. Farklı faturalarda aynı banka referansının kullanılmasını, toplu ödeme dağıtımlarını koruyarak ayrı bir mutabakat kontrolüne dönüştürmek.
2. 5018 m.33 için güncel resmî konsolide metin ve değişiklik zincirini tamamlamak; mevcut tarih/kapsam eşiğini gevşetmemek.
3. İhtiyaç kimliği eksik veya farklı olduğunda ürün/kurum/tarih ilişkilerinden bölünme inceleme adayları üretmek; bağımsız ihtiyaçları karşı örneklerle ayırmak.
4. İlan ve teklif değerlendirme aşamalarına geçmek: yaklaşık maliyet, teknik şartname, teklif gerekçeleri ve komisyon belgeleri için ayrı veri sözleşmesi ve resmî kaynak paketi.
5. HBYS/ERP alan eşleştirme, aktarım tamlığı ve belge izi; ardından bağımsız etiketli tespit değerlendirmesi ve hukuk uzmanı erişimi sağlanırsa kör gerekçe incelemesi.

Bu sürüm bütün satın alma süreçlerinin veya bütün mevzuatın otomatik hukuki denetimi değildir. Geliştirmeler kapsam ve kanıtları ayrı gösterilen yeni aşamalarla sürdürülür.
