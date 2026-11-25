# ERP anomali ve mevzuat gerekçelendirme denetimi

13 Kasım 2026. Hedef: ERP anomalilerini kaynak kayıtlarıyla tespit etmek;
uygun kurum, işlem ve tarih kapsamındaki resmî hükümlerle LLM/RAG açıklaması
üretmek. Anomali, hukuki ihlalin tek başına kanıtı değildir.

Bu denetimde bulunan teknik kusurlar aşağıda kanıtlarıyla kaydedilir.
Önceki kabul raporları güncel doğrulamanın yerine geçmez. Başlangıç commit'i `b9ec356`; dal
`codex/erp-comprehensive-audit-20261113`. Çalışma başında izlenen dosyalarda
kaydedilmemiş değişiklik bulunmuyordu.

## Denetim kapsamı ve başlangıç kanıtı

Kayıt hazırlama; ML/kural tespiti; süreç sırası, tekrar ve bekleme;
kanıt saklama; mevzuat kapsamı ve sürümü; RAG getirme; gerçek LLM yanıtının
denetimi; kayıt/rapor/yedek ve kullanıcı arayüzü birlikte incelenir.
Tarihsel deneyler güncel model başarısı sayılmaz.

- Başlangıçta dokuz Python modülündeki **215 test geçti** (142,15 saniye).
  Komut ve JUnit: `output/audit-20261113/baseline-core.xml`.
- Arayüzde **71 test**, ESLint ve üretim derlemesi geçti.
- Graphify ile kodun yapısal bağlantıları çıkarılıp sorgulandı. Çıktı
  `output/audit-20261113/graphify-out/` altında; belgeler için anlamsal
  çıkarım veya ücretli model çağrısı yapılmadı.
- İki ücretsiz DeepSeek okuma denetimi araç adımı sınırında kaldı.
  Tam denetim sayılmadılar; önerileri ana çalışmada ayrıca doğrulanıyor.

## 1. Farklı referanslı ters ödeme ve kabul kontrolü — düzeltildi

Aynı faturaya bağlı ters ödeme aynı banka referansındaysa kabul kontrolü
çekimser kalıyor, farklı veya boş referanstaysa ters kaydı atlayıp eksik
kabulü inceleme adayına yükseltiyordu. Ayrıca ters kayıt, bulgunun ve RAG
paketinin olgu kanıtlarına bağlanmıyordu.

Ters kayıtlar fatura kimliğiyle değerlendirilir. Açık ters işlem/dağıtım
bağı olmadan kısmi veya tam tutar mahsup edilmez; net banka mutabakatı
istenir. Başka faturanın ters kaydı asıl kontrolü kapatmaz. İlgili ters
kayıt bulgunun kanıtında ve RAG paketinde korunur.

Yedi yeni karşı örnek ve ilgili eski kontrollerle **71 test geçti**;
JUnit: `output/audit-20261113/acceptance-fix.xml`. Başlangıç motoruyla
üretilmiş bir kayıt, sabitlenmiş 1.20.1 okuyucusuyla değişmeden doğrulandı.
Mevcut RAG taşıma testindeki eski motor özeti sabiti, isteğin motoru
değiştirmediğini denetleyen önce/sonra karşılaştırmasına çevrildi.

## 2. RAG hükmünün bulguyla ilişkisi — düzeltildi

RAG paketinde işlem türüne uygun olup somut bulguya ait olmayan hükümler
de seçilebiliyor. Örneğin onay–fiyat araştırması sırası bulgusuna parasal
limit; kalem kabulü bulgusuna komisyon kuruluş/katılım hükümleri ekleniyor.
Yeni `procurement_rag_rationales_v3`, yalnız bulgunun kurum/tarih kapısını
geçmiş mevzuat bağlantılarından hüküm seçer. Kaynağın bu bulguyla sınırlı
bağlantısı model isteğine eklenir. İlgisiz kaynakların reddedilme nedeni
makbuzda korunur; bu kaynakların metni ve ret listesi model isteğine
girmez. Uygun tek kaynak yoksa model çağrısı yapılmaz. Veri kütüphanesi
de aynı kapıyı kullanır.

V1/V2 uygulamaları değiştirilmedi. Yeni makbuzlar V3, eski makbuzlar
kendi sürümleriyle doğrulanır. Beş kontrol ailesi, çapraz hüküm atfı,
yeniden özetlenmiş bozuk paket, kaynaksız çekimserlik, API/kayıt/rapor,
kütüphane ve eski sürüm tekrarında **39 test geçti** (57,33 saniye).
JUnit: `output/audit-20261113/rag-binding-fix.xml`. İlk koşudaki iki
başarısız eski testin kaynak paketi taklitleri yeni giriş noktasına
taşındı; nihai 39 testin tamamı geçti. Gerçek model ve tarayıcı kabulü
ayrı adımda sürüyor; bu sonuçlar henüz gerçek hukuk doğruluğu değildir.

## 3. Tarih bilgisinden saat üretilmesi — düzeltildi

Kayıt ekranındaki yalnız takvim günü içeren `created_at` değeri, biçimleme
sırasında gece yarısına çevrilip `00:00` gösteriliyordu. Gün bilgisi
yalnız tarih olarak kalır; gerçek zaman damgalarının saati korunur.
71 arayüz testi, lint ve derleme geçti. Aynı gerçek RAG kaydı mobil
tarayıcıda yeniden açılıp önce/sonra görünümü doğrulandı.

## Gerçek uygulama kabulü

V3 ile gerçek yerel `gemma4:12b-it-q4_K_M` çağrısı 42,82 saniyede kabul
edilmiş taslak üretti. Onay/fiyat araştırması bulgusunun yalnız `TR-DT-4`
dayanağı kullanıldı; kaynakla bağlı kronoloji, koşullu açıklama ve belge
sorusu korundu. Kayıt, yeniden açma ve HTML raporu geçti. Aynı sonuç
masaüstü ve mobil tarayıcıdan okundu. Bu, bağımsız hukuk/anlam doğruluğu
ölçümü değildir.

Tarayıcı duman kontrolünde 19 adım geçti: örnek inceleme, PDF/Word/Excel
indirme, kaydetme, durum değişimi, beş iş modülü ve yardımcı ekranlar.
Dosya indirme kabulü, PDF/Word sayfa düzeni denetimi olarak sunulmaz.

Altı resmî dosya yeniden indirildi; baytları ve seçili alıntıları mevcut
korpusla aynı. 2–13 Kasım ana dizinleri ve aylık Resmî Gazete dizininin
yerel HTTPS denemeleri bağlantı hatası verdi. Web aracında erişilen tekil
günler bütün yayın/mükerrer zincirinin yerine geçmedi.

## 4. Banka/ERP ters kayıtları ve hatalı iade bağı — düzeltildi

Farklı/boş banka referanslı ters ödeme, banka/ERP modülünde de bütün
kontrollerin `no_signal` kalmasına yol açıyordu. Artık fatura bazında net
mutabakat gerekir; kısmi ters tutar otomatik mahsup edilmez. Ters kayıt
bulgu kanıtında kalır. Asıl tamamlanmış ödemesi bulunmayan ters kayıt
ayrı kanıt eksiği olarak görünür. Ayrı fatura/banka hareketi temiz kalır.

Alacak hareketinin başka bir alacak hareketine asıl borç kaydı gibi
bağlanması da şemada reddedilir. Eksik asıl kayıt veya bilinmeyen yön
kanıt eksiği olarak korunur; bilinmeyen değer olumsuz varsayılmaz.

Bu sınırlar ve ilgili eski akışlarda **109 test geçti** (46,70 saniye).
İlk koşudaki altı yeni test yanlış çıktı alanına bakıyordu; kontrollerin
soru alanı kullanılarak düzeltildi ve son koşunun tamamı geçti.
Gerçek V3 dosyası, değişiklikten önce ayrı okuyucuyla sabitlendi; yeni
banka kodunda eski kayıt ve rapor değişmeden doğrulandı. Kaynak ve model
kanıtları [ayrı dizinde](benchmarks/erp_comprehensive_audit_v1/README.md).

## 5. Kesin hukuki hüküm kalıplarının kabulü — düzeltildi

`ihlal söz konusudur`, `kamu zararı vardır` ve benzer açık hükümler
önceki dar filtreden geçiyordu. Yeni V3 ve veri kütüphanesi açıklamaları
aynı yüzey kontrolünü kullanır. Bilinen kesin hüküm kalıpları reddedilir;
ham model yanıtı başarısız denemede korunur. Görünmez biçim karakterleri
sözcükleri bölerek denetimi aşamaz. Kütüphanenin görünen paragraf
sonları korunur; ihtiyatlı açıklamalar ve belirsizlik metinleri geçer.

Sekiz hüküm kalıbının iki üretim alanında sınanması, kütüphanedeki üç
alan, görünmez karakter, normal belirsizlik, kaynak bağları ve eski
V3 kaydının tekrarıyla **60 test geçti** (42,99 saniye). Bu dar denetim
genel anlam/hukuk doğruluğu kontrolü değildir; bütün olası ifadelerin
saptandığı iddia edilmez. JUnit:
`output/audit-20261113/prose-guard-fix.xml`.

## 6. Süreç açıklamalarındaki aynı açık — düzeltildi

Süreç politikası, kayıt ve kütüphane politikasının önceki dar denetimini
kullanmaya devam ediyordu. `suç oluşturmaktadır` ifadesi hem kaynaklı
iş akışı hem kaynaksız ML açıklamasında kabul edilebiliyordu. Paylaşılan
kesin hüküm/görünmez karakter denetimi süreç açıklamasına da bağlandı;
denetim dosyasının kimliği süreç politikasına eklendi.

Bu değişiklik, genel koşunun kaynaklarını değiştirmemek için
`codex/process-prose-guard-20261113` çalışma ağacında hazırlandı.
**56 test geçti**: iki açıklama modu, özet ve kaynak bağlantısı,
görünmez karakterler, eski kanıt eksiği sınırı, reddedilen ham yanıtın
korunması ve geçmiş kayıtların doğrulanması birlikte sınandı.

İki yeni gerçek model yanıtı da aynı dalda kabul edildi. Kabul–kesin
ödeme sırası `TR-5018-33` ile koşullu bağlandı; ML bulgusunda kaynak ve
hukuki bağlantı boş kaldı. Kaydet/yeniden aç/rapor aynı sonuçları verdi.
Bu mekanik kabuldür; tam anlam/hukuk doğruluğu değildir. Örneğin modelin
5018 m.33'teki kişi/komisyon seçeneklerini yalnız komisyon onayı diye
özetlemesi ayrıca incelenmelidir; uzman etiketi üretilmedi.

Önceki `a7158c8d...` hesaplayıcısı, 260 dosyalı ayrı okuyucuyla sabitlendi.
Önceki gerçek RAG ve 30 öğrenme/20 kalibrasyon süreçli ML kaydı bu
okuyucuyla değişmeden açıldı. Tarihsel kayda yeni model metni ekleme
istekleri çağrı yapılmadan reddedildi. Ana dalın genel koşusu tamamlandıktan
sonra `450d3c2` düzeltmesi ana çalışma dalına hızlı ileri birleştirmeyle
alındı. Son hesaplayıcı kimliği
`60b212d9071f9347897ed5feba707351733b0f0838173317c13e0cd03a07270a`.

## 7. Kanıt dosyalarının Git bayt bütünlüğü — düzeltildi

Kanıt dosyalarının Git dışa aktarımında satır sonu dönüşümüyle hash
değiştirdiği ayrıca yeniden üretildi. Bu klasörün gerçek baytları Git
özniteliğiyle korundu. Çalışma kopyası ve Git arşivini açıp bütün manifest
değerlerini karşılaştıran iki kontrol geçti; beklenen hash'ler bozuk
aktarıma uydurulmadı. Bu düzeltme ayrı commit olarak kaydedildi.

## Son işlevsel ve kapsam kontrolleri

Gerçek Excel aktarımı ve inceleme, notların güvenli kaydı/yeniden açılması,
yedekten dönüş ve bozuk yedeğin reddi, bilinmeyen kurum uyarısı,
geciken inceleme sonucunun yeni girdiyi ezmemesi, taslağın korunması ve
modül değişimi son kaynakta geçti. 12 ekran dört genişlikte yatay taşma
üretmedi; mobil menü klavyeyle açılıp kapandı. Sayfa hatası veya dış
istek bulunmadı. Sonuç `readiness-final.json` içindedir.

Canlı süreç örneğinde 30 öğrenme ve 20 kalibrasyon kaydından gerçek
Isolation Forest eğitildi. Olağan süreç eşik altında, uzun/tekrarlı
süreç eşik üzerinde kaldı. Kural, süreç madenciliği ve ML kökenleri ayrı
korundu; bu sentetik gösterim gerçek kurum başarı ölçümü değildir.
Canlı RAG API'si uygun geçmiş tarihte hüküm getirdi; yabancı kurum,
bilinmeyen kurum ve doğrulanmış tarihten sonraki işlemde çekimser kaldı.
Resmî Gazete'nin 4 Kasım dizini gerçek Edge tarayıcısında da
`ERR_CONNECTION_RESET` verdi; kaynak tarihleri genişletilmedi.

## Tamamlanan genel regresyon

İlk geniş koşu banka kusurunun ardından durduruldu; başarılı tam regresyon
sayılmadı. İlk beş düzeltmeyi içeren `e07bbd3` kodunda, hesaplayıcı
`a7158c8d...` ile **3.576 testin 3.575'i geçti, biri atlandı**.
Koşu 4.272,42 saniyede tamamlandı; hata ve başarısızlık yok. Komut:

```powershell
.venv/Scripts/python.exe -X utf8 -m pytest -vv --tb=short --durations=20 --junitxml=output/audit-20261113/regression-final.xml
```

Günlük `output/audit-20261113/regression-final.log`, özgün JUnit
`output/audit-20261113/regression-final.xml` altında. Atlanan
`test_selected_catboost_shap_logit_reconstructs_saved_component_score`,
dondurulmuş seçili aday CatBoost içermediği için uygulanmıyor.
16 uyarının 15'i pandas kullanımının ileride değişmesiyle ilgilidir;
bir sayısal taşma uyarısı, taşmada çekimserlik üreten kasıtlı karşı
örnekten gelir. Bu uyarılar başarısız test gibi veya gizlenerek sunulmaz.

Süreç koruması bu genel koşu sırasında ayrı çalışma ağacındaydı.
Dolayısıyla 3.575 sonucu son `60b212d9...` motorunda baştan çalıştırılmış
tam regresyon olarak sunulmaz. Birleştirme sonrası 16 modüldeki süreç,
RAG, saklama ve tarihsel okuyucu kontrollerinin **148'i de geçti**
(152,16 saniye; atlama, hata ve başarısızlık yok).

| Koşu | Kaynak / hesaplayıcı | Sonuç |
|---|---|---|
| Genel regresyon | `e07bbd3` / `a7158c8d...` | 3.575 geçti, 1 koşullu atlandı |
| Ayrı dalda süreç yaması | `450d3c2` / `60b212d9...` | 56 geçti |
| Birleştirme sonrası ilgili regresyon | `3018f22` / `60b212d9...` | 148 geçti |
| Son arayüz kabulü | Aynı birleştirilmiş kod | Excel/not/yedek ve 12 ekran × 4 genişlik; 7 grup geçti |
| Son başlatıcı ön kontrolü | Aynı birleştirilmiş kod | 25 resmî kaynak doğrulandı; boş denetim deposu |

Bu kümeler örtüşür; toplanarak farklı test veya doğruluk yüzdesi üretilmez.
Özgün JUnit dosyaları, motor/politika kimlikleri, atlama nedeni ve son
tarayıcı/başlatıcı sonuçları [kanıt dizininde](benchmarks/erp_comprehensive_audit_v1/README.md)
saklandı. Manifest çalışma kopyası ve Git dışa aktarımında ayrıca doğrulanır.

Son kodla ikinci gerçek RAG yanıtı 45,27 saniyede, kütüphane yolundaki
üçüncü gerçek yanıt 9,36 saniyede kabul edildi. İki yol da yalnız
`TR-DT-4` kullandı. Banka API'sinde iki ters referans, hatalı alacak bağı
ve eski V3 dosyasının değişmezliği dört kontrolde geçti. Başlatıcının
ayrı boş veri klasöründeki ön kontrolü 25 kaynakla geçti. Bunlar önceki
motorun kabulü diye karıştırılmaz; [son kanıtlar](benchmarks/erp_comprehensive_audit_v1/README.md)
ayrı adlarla saklanır.

Resmî kaynakların güncellik zinciri ayrıca inceleniyor. Bir sayfanın yeniden
erişilebilir olması, aradaki bütün değişiklik ve mükerrer yayınların
incelendiğini kanıtlamaz. Korpusun tarih kapsamı henüz genişletilmedi.

## Açık doğrulamalar ve kapsam sınırı

Yukarıdaki yedi teknik kusur giderildi. Aşağıdakiler doğrulanmış sonuç
olarak gösterilmez; önceki dış doğrulama ertelemesi korunur.

| Açık konu | Mevcut davranış | Tamamlanması için gereken kanıt |
|---|---|---|
| 2–13 Kasım yayın/değişiklik zinciri | Doğrulanmış hüküm tarihinden sonraki işlemler için hukuki dayanak üretilmez | İlgili resmî ana/mükerrer yayınların eksiksiz karşılaştırması |
| LLM hüküm koşullarına sadakat | Kaynak, atıf, sayı ve kesin hüküm kontrolleri vardır; gerçek kişi/komisyon daraltması ham yanıtta açık tutulur | Bağımsız uzman etiketli koşul/istisna ve karşı örnek değerlendirmesi |
| Kurumsal anomali başarımı | Mevcut veri seti ölçümleri ve sentetik işlev testleri kendi kapsamlarında gösterilir | Ayrı gerçek kurum etiketleriyle eğitimden bağımsız precision/recall ve getirim/gerekçe ölçümü |
| Bütün ERP alanları | Çalışan pilot satın alma, ihale, sözleşme, ödeme ve yıllık alım kapsamındadır | Yeni alanın veri sözlüğü, işlem kanıtı ve ilgili mevzuat kapsamının ayrı kurulması |

Denetim, bütün ERP kayıtlarının veya bütün mevzuatın kusursuz kapsandığı
anlamına gelmez. Kaynak eksikliği ve anomali, kesin hukuki ihlale çevrilmez.
