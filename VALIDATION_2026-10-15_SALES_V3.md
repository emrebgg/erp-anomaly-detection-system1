# 15 Ekim 2026 — satış v3 doğrulama kaydı

Yöntem, tüm çalışma noktaları ve uzman akışı: [SALES_PRICE_CONTEXT_V3.md](SALES_PRICE_CONTEXT_V3.md). Kaynak UCI Online Retail II, 1.044.848 kanonik satır / 53.628 belge. V1/v2 kaynağı ve modelleri değişmedi; son dönem daha önce görülmüştür. V3 bir bağımsız test değildir.

## Dondurulmuş çalışma

Analiz: `b8797ccc49b6fa07794bb37c1f7ce51fca0201a8ae255bb9449f0b6cd34b69fe`.

Ebeveyn v2: `4fe522c88ad7e97dbbd774abe5ab18c57a210ec24a5c23636e4000055f063c2d`.

GPU üzerinde iki sabit CatBoost Quantile modeli ve eğitimden desteklenen fiyat seviyeleri öğrenildi. Eğitim/test ayrımı, iki modelin parametreleri, kalibrasyon bütçeleri ve birincil seçim son dönem skorlamasından önce kaydedildi. Tam kanıt `outputs/sales_invoices_v3` altında; toplu rapor/kod/artifact hash'leri `docs/benchmarks/sales_invoices_v3` altındadır. Ham müşteri/fatura satırları veya modeller repoya eklenmez.

Birincil %1 fiyat seviyesi adayı: kalibrasyonda 92 yeni aday / 10.383 uygun fatura; son dönemde 321 fiyat sinyali, bunların 132'si v2 kuyruğuna ek. Birleşik 1.206 aday. Eski iki kat fiyat ailesi yine **0/80**; aynı 10 kontrollü aile sonucu **720/800**. Varsayılan API/arayüz **v2** kalır; v3 açık sürüm seçimiyle araştırma karşılaştırmasıdır. Gerçek precision/recall yoktur.

## Yerel doğrulama

- Tüm `tests/test_sales_*.py`: **113 geçti**, 110,99 saniye. V1/v2/v3 gerçek kaynak artifact kontrolleri bu sayıya dahildir.
- V3 gerçek artifact denetimleri: **6 geçti**. Saklanan iki modelden 221.205 son dönem satırının tüm ham fiyat skorları yeniden üretildi; birincil eşik/kararlar kaynak satırı kimliğiyle karşılaştırıldı. Bütün test faturalarında birleşik kuyruk, sıralama, bulgu kodları ve sayıları yeniden üretildi. İki adayın %1 çalışma noktasındaki destek/uyarı/ek aday toplamları kontrol edildi. Önceki ve eşleştirilmiş kontrollü fiyat hedeflerinin sonuçları yeniden hesaplandı.
- Kaynak v2 satırları v3'te birebir korundu; devralınan IsolationForest ve şirket koruma modeli hash'leri eşleşti. Model, kod, ebeveyn veya artifact değişikliğinde doğrulamanın kapanması fixture testleriyle sınandı.
- Uzman değerlendirme modülü: **14 geçti**, son CLI varsayılanı v2 ile tekrar doğrulandı. Farklı satır sırası, ağırlıklı ölçüm, anlaşmazlık/hakem, belirsiz etiket, eksik/çift kayıt, analiz kimliği, nonfinite nüfus ve dosya üzerine yazmama testleri bulunur. CSV'ler tek seferde okunan aynı byte dizisinden ayrıştırılıp hash'lenir; örneklem manifest'e bağlanır. Henüz gerçek uzman etiketi toplanmadı.
- `npm run build` geçti. `npm run lint` geçti; üç mevcut Fast Refresh uyarısı aynı kaldı.
- Edge GET-only v3 smoke: filtre, sayfalama, fiyat kanalı, bulgulu hedef satır, geçmişsiz SKU'da null kanıt/eşik, doğrudan fatura açma, CSV, 120 puansız uzman kimliği, puansız kaynak kanıtı geçti. 390 px mobil yatay taşma yok; kaynak 503 olduğunda eski rapor/kanıt gizlenir. Tarayıcı hatası ve GET dışı istek **0**.
- Aynı smoke v2'de tekrar geçti: aday sayısı **1.074**, aynı analiz kimliği ve mevcut akış korundu.

Görseller yerel `outputs/playwright/sales-invoices-v3/{price-context,desktop,mobile-390}.png` altında görsel olarak incelendi. Karşılaştırma tablosu bütçe ile ek inceleme yükünü yan yana gösterir; başlık 0/80 açığının kapanmadığını açıkça söyler.

## Sınır ve sonraki kapı

Ek uzman paketi modülü **6 testten** geçti; CSV formül kaçışı, 100'ü aşan satırların tamamı, ham alan beyaz listesi, analiz/satır sayısı eşleşmesi ve üzerine yazmama denetlendi. Değerlendirme modülünün nihai sürümüyle birlikte **20 test** geçti. Gerçek V2/V3 ZIP çıktıları ayrı olarak açıldı: sırasıyla 120 fatura / 4.869 satır ve 120 / 3.437 satır. Tüm arşiv girdisi hash'leri, kaynak satırı kimlikleri, ürün, miktar ve fiyatlar karşılaştırıldı; model alanı yok, etiket şablonu boş. ZIP dosyaları yerelde kalır; Git'e yalnız üretici kod ve test eklenir.

İlk PR CI turu (`f43842e`, run `38796593188`): **1.020 geçti, 156 veri/çıktı bağımlı test atlandı, 1 mevcut uyarı**, 149,12 saniye. Web ve GitGuardian geçti. Yereldeki tam veri denetimleri CI'de dağıtılmayan veri/model dosyaları nedeniyle ayrı koşulmuştur.

Yeni kuyruk adayları doğrulanmış anomali değildir. İnceleme kapasitesini artırmak gerçek recall ölçümü oluşturmaz. 80 kaynak faturanın 10 farklı çarpanı bağımsız 800 gerçek anomali sayılmaz. Uzman etiketleri kaynak alanlarının izin verdiği operasyonel anomali değerlendirmesidir; fraud/mevzuat etiketi değildir. Modelin kabulü için puansız iki uzman değerlendirmesi, anlaşmazlıkların üçüncü uzmanla çözümü ve ayrı sonraki dönem/şirket doğrulaması gerekir. Eksik değerlendirmeyle nüfus geneli metrik üretilmez; örneklem tahminlerinin güven aralıkları bu sürümde hesaplanmaz.
