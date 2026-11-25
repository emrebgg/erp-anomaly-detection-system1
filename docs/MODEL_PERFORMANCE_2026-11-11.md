# Görünür model başarımı · 11 Kasım 2026

Sol menüde **Model başarımı**, başlangıçta **Model başarımını gör** ve
veri kütüphanesinde **Model başarımı** bağlantıları aynı ekrana açılır.
Yol: `/model-basarimi`. Kullanıcı mevcut sonuçları kaynak bazında karşılaştırır,
bir kaynağı seçer, sonra bulunan/kaçırılan hedef veya yanlış/doğru normal
kutusundan özgün kaydı açar. Kaçırılan kayıtlar da filtreye takılmadan açılır.

Bu değişiklik öğrenme, model seçimi, eşik veya tahminleri değiştirmez.
Tamamlanmış, kaynak ve motor kimliği doğrulanmış raporlara salt okunur bir
görünüm ekler. Hızlıca yüksek yüzde göstermek için etiketler veya sonuçlar
yeniden düzenlenmez.

## Görünen ölçümler

Genel doğruluk `(TP+TN)/N`, kesinlik `TP/(TP+FP)`, yakalama `TP/(TP+FN)`,
F1 `2TP/(2TP+FP+FN)`, dengeli doğruluk `(yakalama+özgüllük)/2`, yanlış
alarm `FP/(FP+TN)` ve kaçırma `FN/(FN+TP)` doğrudan tamsayı kararlardan
hesaplanır. Sıralama başarımı rapordaki average precision ölçümüdür;
tek karar eşiğinin doğruluğu değildir. Paydası sıfır olan oran **—** olur.
Tek sınıflı bölümde dengeli doğruluk ve average precision gösterilmez.

Yalnız etiketi bilinen ve ayrı değerlendirmede gerçekten puanlanmış kayıtlar
paydaya alınır. Bilinmeyen etiket normal sayılmaz. TP/FP/TN/FN kayıt
listesi ayrı yayıncı etiket dosyası ile saklanmış ML kararını karşılaştırır;
sayılar raporla eşleşmeden liste sunulmaz. Etiket, modele yeniden verilmez
ve açıklama isteğine eklenmez. Kural bulgusu ML tahmini sayılmaz.

Kaynak türü, aile, etiket desteği, grup sayıları ve öğrenme/doğrulama/
değerlendirme ayrımı görünür. Etiketsiz Isolation Forest tabanı yalnız aynı
bölüm kimliği ve sınıf desteğinde karşılaştırılır. **Denenen modeller**
tablosundaki sekiz model/referans adayının oranları doğrulama bölümündendir;
seçilmeyen adaylara değerlendirme başarımı uydurulmaz. Bu kaynaklar
geliştirmede görülmüştür; yeni bağımsız kör test olarak sunulmaz.

## Bu bilgisayardaki dondurulmuş sonuç

Çalışma `fe9ff3d5-e927-42da-b758-13093a75aab2`: 16 analiz paketi,
306.884 girdi; katalog 17 paket / 11 aile. Bunların beşinde etiketli ML
değerlendirmesi vardır. Diğer kaynaklar nedenleriyle listelenir. Aynı
kaynağın tabloları ve farklı kaynak türleri tek genel yüzdeye toplanmaz.

| Kaynak | Genel doğruluk | Dengeli doğruluk | Kesinlik | Yakalama | TP | FP | FN | TN |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| SynB2B, yayıncı sentetik | %99,49 | %89,17 | %87,64 | %78,52 | 234 | 33 | 64 | 18.781 |
| SAP muhasebe, yayıncı sentetik | %66,50 | %66,79 | %62,38 | %71,07 | 398 | 240 | 162 | 400 |
| SAP değişiklik, yayıncı sentetik | %84,67 | %82,55 | %83,54 | %73,91 | 340 | 67 | 120 | 693 |
| ERPsim, simülasyon | %99,86 | %79,95 | %31,58 | %60,00 | 6 | 13 | 4 | 12.426 |
| Avrupa ihale kartelleri, gerçek kaynak | %76,98 | %85,38 | %40,76 | %97,73 | 516 | 750 | 12 | 2.032 |

**Hiçbir kaynakta kesinlik ve yakalama birlikte %80'e ulaşmıyor.** Ekran
bunu `0 / 5` gösterir. Ortak hedef bayrağı ayrıca her sınıfta en az 20
etiketli kayıt ister; bu istatistiksel güven aralığı veya kurum onayı değildir.
ERPsim'de sadece on hedef vardır. Hiç alarm vermemek bile %99,92 genel
doğruluk verirdi; modelin %99,86 değeri tek başına yüksek başarı kanıtı
değildir. Ekran bu karşılaştırmayı ve sınırlı desteği açıkça gösterir.

## Başlık kapsamı ve ölçülmeyenler

Seçili kaynağın veri hazırlama, kural, ML, süreç, mevzuat getirme ve LLM
adımları ayrı görünür. LLM modeli ve gerçek çağrı/kaynak bağı kabul sayısı
kaydedilmiş özgün yanıtlarla eşleştirilir. Bu çalışmada SynB2B ve AB
kaynağında `gemma4:12b-it-q4_K_M` ile birer gerçek çağrı vardır. Kaynak bağı
kabulü anlam/hukuk doğruluğu değildir; iki doğruluk alanı da ölçülmedi kalır.

Tam BPI taraması ayrı gösterilir: 251.734 kalem, 1.595.923 olay, 79 aday.
Bu adetler kural doğruluğu veya etiketli ML başarımı olarak sunulmaz.
Bağımsız kurum/uzman anlam ve hukuk değerlendirmesi hâlâ gereklidir.

Kaynak dosyası bulunmayan, etiketsiz, değerlendirmesi boş veya henüz
analiz edilmemiş kaynaklara yüzde verilmez. Devam eden çalışmanın kısmi
oranları gizlenir. Motor değişimi veya yenileme hatasında önbellekteki eski
oranlar da ekranda tutulmaz. JSON bütün ölçüm durumlarını ve kimlikleri;
CSV Türkçe ondalık ayracıyla yüzdeleri ve boş ölçümleri korur.

## Doğrulama

Bu değişikliğin 51 hedefli Python ve 69 arayüz testi geçti; lint, tür
kontrolü ve üretim derlemesi başarılı. Önceki geniş 1.685 testlik V4
denetimi yeniden çalıştırılmış gibi sayılmaz.

Gerçek yerel uygulamada beş kaynağın sekiz oranı bağımsız hesaplandı;
20 hata grubu sorgusunun sayıları ve kaynak etiketleri doğrulandı.
Kaçırılan `TX00000326` özgün kayda açıldı. Model adayları, altı adım,
kayıtlı LLM bilgisi, JSON/CSV, 17 kaynak ve 375/768/1440/1920 pikselde
taşmayan yerleşim kontrol edildi. Eski motor, boş ve süren çalışma
durumları tarayıcıda kontrollü yanıtla sınandı; gerçek raporlar değiştirilmedi.
Bu kontroller analiz/model çağrısı başlatmadı. Bütün 16 rapor kimliği ve
LLM makbuz sayıları aynı kaldı; üç kullanıcı dosyası/yedi olayın bütün
alanlarının SHA-256 özeti değişmedi.

Tekrarlanabilir araç: `web/scripts/model-performance.mjs`.
Yerel servis adresi `BASE`, açıkça seçilen deney deposu `TEST_STORAGE_PATH`,
kanıt dizini `OUTPUT` ve beklenen ölçülmüş kaynak sayısı `EXPECTED_MEASURED`
ile çalışır. Üretim deposuna yazmaz.
[Kanıt dizini](benchmarks/model_performance_v1/README.md).

ZIP'ten yeni çıkarılmış V10 kopyasında da gerçek tarayıcı kabulü geçti.
Paketin kendi Python 3.14 ortamında saklanmış SynB2B ve AB raporları
yeniden hesap yapılmadan açıldı; iki kaynağın oranları ve sekiz karar grubu,
özgün kayıt, adaylar, altı adım, gerçek LLM makbuzları ve indirmeler doğrulandı.
17 kaynak görünür; ERPsim ve Invoice Agent lisans nedeniyle bulunmadığından
oranları yoktur. Bu paket kontrolü beş kaynaklı yeni öğrenme deneyi sayılmaz.
Ana uygulama gerçek kapat/aç sonrasında aynı 17 kaynak görünümünü, 16 raporu,
LLM bilgilerini ve tamamlanmış BPI taramasını geri getirdi; kullanıcı satırları aynı.

[V10 Windows ZIP](../output/local-build/releases/Cerno-20261111-performance-v10.zip):
478.534.567 bayt, 8.263 doğrulanmış dosya. 198 çalışma/arayüz dosyası güncel
kaynakla aynı; bütün arayüz varlıkları birebir. Kullanıcı veritabanı ve yerel
çalışma önbellekleri içermez. SHA-256:
`545ada6f743f7a166facb45f0ec668121817f4bd75252b773a42deaed4617c19`.
Bu dış kabul paketten sonra tamamlandı; paket içindeki belge üretim anını gösterir.

Tanımlar: [Google sınıflandırma ölçümleri](https://developers.google.com/machine-learning/crash-course/classification/accuracy-precision-recall),
[scikit-learn dengeli doğruluk](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.balanced_accuracy_score.html).
