# 13 Ekim 2026 · System 1 kapsam ve doğrulama

Prototip, hocanın önerdiği dar süreç kapsamında **BPI Challenge 2019 satın alma kalemlerini** inceler. Satış için ayrı SAP SALT modeli korunur. Bütün ERP anomalilerini, gerçek hileyi veya Türk mevzuatı ihlallerini yakalama garantisi verilmez.

## Gerçek kaynak ve yeni yöntem

**251.734 kalem / 1.595.923 olay / 76.349 satın alma belgesi** tam olarak işlendi. Yayıncı, dört farklı satın alma akışını ve çoklu teslimat/fatura olasılığını açıklar; onay iş akışları kaynakta yoktur. [BPI 2019 süreç tanımı](https://icpmconference.org/2019/icpm-2019/contests-challenges/bpi-challenge-2019/), [4TU kaynak kaydı](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1).

- Açık süreç koşulları: izin verilen fatura sırası, gerekli mal kabulünden/faturadan önce kapatma. Kesin sıralama, belirsiz eşzamanlılık ve eksik geçmiş farklı durumlar olarak döner.
- Girdi yeterliliği: boş iz, bilinmeyen kategori, geçersiz Boolean, bozuk olay ve saat dilimi sorunları görünürdür. Bozuk veya atlanmış olaylar kesin bulguya dönüştürülmez.
- Yerel sıra: eğitimden öğrenilmiş birinci/ikinci derece olay geçişleri, en yüksek ve üst yüzde 10 geçiş skoru. Aynı zamanlı olaylar sıralanmış çokluk kümesidir; aralarına yapay sıra konmaz.
- Yerel süre: kategori ve olay geçişine göre TRAIN süre dağılımı; kısa/uzun kuyruk seyrekliği. Yetersiz destek varsa daha geniş TRAIN gruplarına dönülür. TRAIN medyanları önceden saklanır; puanlama dağılımları değiştirmez.
- Yeni olay grubu: daha önce görülmeyen grup ayrıca işaretlenir. Bu, doğrulanmış iş hatası değildir.

Max ve tail aynı sıra sinyalidir; iki bağımsız dedektör gibi sayılmaz. Süre ve sıra da bağımsız kanıt kabul edilmez. Yüzdelikler VALIDATION sıralamasıdır; anomali olasılığı değildir.

## Veri ayrımı ve çalışma noktası

| Bölüm | Kalem | Birleşik inceleme adayı | Yeni yerel aday |
|---|---:|---:|---:|
| TRAIN | 84.387 | 2.095 | 677 |
| VALIDATION | 16.476 | 570 | 76 |
| TEST | 34.360 | 2.019 | 1.491 |
| Zaman penceresi dışında / sınır aşan belgeler | 116.511 | 10.291 | 8.695 |
| Toplam | **251.734** | **14.975** | **10.939** |

Öğrenme yalnız değiştirilmemiş TRAIN'dedir; bu veri uzman tarafından tamamen normal ilan edilmemiştir. Eşikler yalnız değiştirilmemiş VALIDATION'da, desteklenen kategori × iz uzunluğu grubunda kanal başına en fazla %0,5 kuyruk bütçesinden seçilir. Eşiğe eşit skorlar dışlanır; eşitlikler kuyruğu büyütmez. Seyrek gruplarda kategori/küresel doğrulama referansına dönülür. TEST sonuçlarıyla eşik ayarı yapılmaz.

Satın alma belgesinin bütün kalemleri aynı zaman bölümünde kalır. Yeni kontrollü değerlendirme, önceki değerlendirmede kullanılan **325 belgenin bütün kalemlerini** dışlar; 2.400 uygun yeni referanstan 520 paket üretir. 480 farklı kaynak kalemi kullanılır; senaryo aileleri içinde kaynak paylaşımı olabilir. İstatistiksel süre yöntemi önceki sonuçlar görüldükten sonra geliştirildiği için yeni sonuçlar **geliştirme doğrulamasıdır**, yeni kör gerçek doğruluk testi değildir.

Birleşik kuyruk önceki kontroller/Isolation Forest, önceki sıra/grup dedektörleri, türlendirilmiş kaynak bulguları ve yeni yerel sinyallerin birleşimidir. Yeni yerel katmanın önceki birleşik kuyruk dışında **9.958** adayı vardır. Kuyruk büyümesi doğruluğun yükseldiğini kanıtlamaz. Zaman penceresi dışındaki yüksek süre aday oranı dağılım farkını ve inceleme yükünü gösterir; bu kayıtlar doğruluk testine eklenmez.

## 520 kontrollü paket: sonuçlar ve açıklar

| Senaryo | Paket | Sonuç |
|---|---:|---|
| GR sonrası fatura gereken akışta erken fatura | 40 | 40 doğru tür kodu, 40 gözlenen sıra sapması |
| Faturadan önce kapatma | 40 | 40 doğru tür kodu, 40 gözlenen sıra sapması |
| İzden mal kabulü çıkarma | 40 | 40 doğru tür kodu; tamamı inceleme sinyali, kesin ihlal yok |
| İzden fatura çıkarma | 40 | 40 doğru tür kodu; tamamı inceleme sinyali, kesin ihlal yok |
| Orta aralığı 90 güne değiştirme | 40 | 26 süre adayı; 14 eşik altında |
| Orta aralığı 1 mikrosaniyeye değiştirme | 40 | **0 süre adayı; açık kalan duyarlılık sorunu** |
| Bilinen faaliyetle yerel dizi değiştirme | 40 | 31 aday; 19 yerel sıra sinyali; sinyaller örtüşür |
| Bilinmeyen kategori | 40 | 40 beklenen kategori kapsam sorunu |
| Geçersiz Boolean | 40 | 40 beklenen alan kapsam sorunu |
| Boş iz | 40 | 40 beklenen boş iz kapsam sorunu |
| Saat dilimsiz zamanlar | 40 | 40 beklenen saat dilimi kapsam sorunu |
| Değiştirilmemiş referans kontrolleri | 80 | 0 gözlenen sıra sapması; 1 istatistiksel aday |

Referans kontrolleri uzman onaylı normal değildir. Sıra, eksik geçmiş, göreli süre değişikliği ve kapsam sorunu tek bir doğru/yanlış anomali etiketine indirgenmez. Bu nedenle tabloyu birleştirip genel %100 precision/recall hesaplamıyoruz. 90 gün eklenmesi her geçişte gerçek ihlal demek değildir; sözleşme/SLA bulunmaz. Kısa aralık senaryosunun kaçırılması raporda korunur; bu testin sonucuna göre eşik gevşetilmez.

İlk yerel yöntem iki süre ailesinde de 0/40 aday üretmişti. Yeni yöntem farklı, belge düzeyinde ayrılmış kaynaklarda uzun aralık ailesinde 26/40 üretmiştir; **aynı örneklerde eşleştirilmiş iyileşme karşılaştırması değildir**. İlk `outputs/bpi_broad_v1/` denemesi eski `__main__` model serileştirme hatasıyla yarım kaldı. Çıktıları korundu; yalnız eski sınıf çözümlemesini uyarlayan `broad_runner` ile tamamlanan ilk deney `bpi_broad_v2/`, yeni süre deneyinin çıktısı `bpi_broad_v3/` içindedir. Eski model baytları ve eşikleri değiştirilmedi.

Aktif analiz kimliği: `85687d78d0c3e2b046aa0fc674e3fde346049cff4294836360bd41bc8c14d29d`. Model, eşikler, kaynaklar, deney kodu ve çıktılar SHA-256 ile bağlıdır. Mevcut tamamlanmış sürüm yeniden çalıştırıldığında doğrulanır; yeniden eğitilmez. Kontrollü beklentiler girdiden ayrıdır; tahminler beklentilerle birleştirilmeden önce ayrı dosyaya yazılır.

## Gerçek precision ve recall nasıl ölçülecek?

Yeni birleşik dedektöre bağlı **240 gerçek kaynak kalemi**, aday durumu × dört süreç kategorisinden seçildi. Her tabakada en fazla 30 kayıt, bilinen `N/n` ağırlığı vardır. Satış için ayrı 180 kayıtlık SALT örneklemi sürer. Önceki satın alma örneklemi/kararları yeni dedektörün sonuçlarıymış gibi kullanılmaz; kayıtlar örneklem, kaynak, dedektör, protokol ve CSV özetiyle ayrı bağlanır.

`/uzman-incelemesi` kaynak kanıtını, ayrı görüşleri, uzlaşma geçmişini ve ölçüm kapsamını gösterir. Belirsiz/değerlendirilemeyen/etiketsiz kayıtlar normal sayılmaz. Uzlaşma iki farklı **beyan edilen** değerlendirici adı ister; kimlik veya bağımsızlık uygulamada doğrulanmaz. Yeni görüş girilirse eski uzlaşma geçersizleşir. Etiketler yerel, eklemeli `expert_annotations.sqlite` veritabanındadır.

Kısmi etiketlerde tanımlanmış etiketlerin ağırlıklı TP/FP/FN/TN ve precision/recall'ı gösterilir; bütün örneklem için belirsiz kayıtların alt/üst sınırları ayrıca verilir. Tam etiket kapsamı olmadan güven aralığı gösterilmez. Tam kapsamda tabakalı, yerine koymalı bootstrap yaklaşık %95 aralığı üretir; sonlu nüfus düzeltmesi yoktur. Bu aralık gerçek hileyi veya hukuki doğruluğu ölçmez.

Kör kaynak incelemesi için ayrı süreç başlatın:

```powershell
.\run_web.ps1 -ExpertOnly -Port 8001
# http://127.0.0.1:8001/uzman-incelemesi
```

Bu mod araştırmacı/model API'lerini ve adaylık içeren CSV indirmelerini 403 ile kapatır; yalnız uzman ekranını açar. **Kimlik doğrulama ve rol yalıtımı değildir.** Normal araştırmacı sunucusu, dosyalar ve başka değerlendiricilerin geçmiş görüşleri inceleyici tarafından erişilebilir bırakılırsa tam körlük/bağımsızlık sağlanmaz. İnceleyici ataması, bilgi paylaşımı ve uzlaşma protokolü araştırmacının sorumluluğundadır.

## Araştırma kararı

[ECOD](https://arxiv.org/abs/2201.00382) ampirik kuyruk temelli tablosal yaklaşımı; [olay dizisi çalışması](https://arxiv.org/abs/1906.10896) yerel süreç sapmalarının incelenmesini; [nesne merkezli çalışma](https://arxiv.org/abs/2403.00775) tek vaka kimliğine indirgemede oluşan yapay sapma riskini inceler. Buradaki koşullu süre/yerel geçiş yöntemi bizim araştırma uyarlamamızdır; bu modellerin birebir replikasyonu veya teorem garantisi değildir. Ek sinir ağı çalıştırmanın doğru etiketi olmayan veride yüksek gerçek precision/recall kanıtı sağlamayacağı için önce veri ayrımı, kapsam ve bağımsız etiketleme güçlendirildi.

[SAP SALT](https://github.com/SAP-samples/salt) gerçek ERP tabloları için kullanılmaya devam eder. [SAP ERP Fraud Data](https://github.com/JSch25/SAP-ERP-Fraud-Data) etiketli ancak sentetik bir yardımcı kaynak adayıdır; gerçek fraud testi diye sunulmaz. [2026 ERP ensemble çalışması](https://www.nature.com/articles/s41598-026-57913-4) incelendi; bu projede yeniden üretilebilir bir açık gerçek anomali etiketi sağladığı doğrulanamadığından başarı iddiası için kullanılmadı.

## Hocaya demo ve ikinci aşama koşulu

1. `/kapsam`: desteklenen, yalnız inceleme sinyali üretilen ve alan eksikliği nedeniyle kullanılamayan kontrolleri gösterin.
2. `/gercek-veri`: yerel sinyal tablosundan bir kayıt açın; kaynak olaylar, eğitim karşılaştırması ve girdi kapsamını gösterin. `2000013508_00001` kaydında mal kabulünden önce kapatma bulgusu vardır.
3. Kontrollü aile tablosunda doğru sıra bulgularını, eksik geçmişin kesin ihlal sayılmadığını ve kısa süre testindeki açığı gösterin.
4. `/uzman-incelemesi`: aktif analize bağlı boş örneklem ve kanıtı açın. Demo/test adına gerçek karar veritabanına sahte uzman kararı yazmayın.

System 2'ye **kaynak olay kimlikleri, gözlenen koşul, beklenen süreç, kapsam ve belirsizlik** aktarılabilir. Yüksek gerçek precision/recall iddiasıyla geçiş için önce bağımsız uzman etiketleri, anomali türüne göre sonuçlar, iş yükü ve önceden belirlenmiş kabul ölçütleri gerekir. VUK/KDV/MASAK gerekçelendirmesi için ayrıca uygun ülke/tarih/işlem alanları gerekir; LLM eksik kanıtı tamamlamış sayılmaz.

## Çalıştırma ve doğrulama

```powershell
# Önce kaynak ve önceki sürümler hazırlanmış olmalı; README'deki veri komutları:
.\.venv\Scripts\python.exe -m procurement.broad_runner
.\.venv\Scripts\python.exe -m procurement.broad_pipeline_v3
.\run_web.ps1 -Rebuild
.\.venv\Scripts\python.exe -m pytest -q -rs
cd web
npm run lint
npm run build
npm run smoke:broad
```

Tam yerel regresyon koşusu: **339 geçti, 1 atlandı** (dondurulmuş seçili model CatBoost olmadığı için ilgili açıklama testi). Son model/API/uzman/kapsam/gerçek kaynak kontrolleri: **77 geçti**; bunların bir bölümü tam regresyonda da yer aldığı için sayılar toplanmaz. Son tam iz CSV'si ve kısmi yeni sürümde eski modele dönmeme kontrollerinde ayrıca **9 test geçti**. Arayüz derlemesi geçti; lint yalnız daha önce var olan üç Fast Refresh uyarısı verdi. Gerçek tarayıcı kontrolü 12 aileyi, süre filtresi ve olay kanıtını, seçili kaynak kaydını, aktif analize bağlı 240 kayıtlık boş uzman örneklemini ve kapsam ekranını doğruladı; karar yazmadı. GitHub CI kaynak ve ağırlık dosyalarını dağıtmaz, bunları gerektiren kontrolleri atlar.
