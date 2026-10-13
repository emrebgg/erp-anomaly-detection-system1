# SAP satın alma bağlam modelleri — 13 Ekim 2026

Bu çalışma, önceki etiketli SAP deneyini koruyan ayrı bir model sürümüdür. Amaç satırın tek başına görünümüne ek olarak, aynı muhasebe vakası ve aynı değişiklik belgesinin ilişkilerini kullanmaktır. **Önceki test incelendiği için bu sonuçlar geliştirme değerlendirmesidir; yeni kör test değildir.** Kaynak hâlâ yayıncının etiketlediği SAP IDES simülasyonudur. Gerçek şirket ve Türk mevzuatı başarısı ölçülmez.

## Veri ve desteklenen ilişkiler

Kaynak ve lisans: Schnepf ve arkadaşlarının [SAP-ERP-Fraud-Data deposu](https://github.com/JSch25/SAP-ERP-Fraud-Data), CC BY-NC 4.0; önceki veri commit'i, arşivler ve tuple-level `Fraud (2. Label)` hedefi değişmedi. Satın alma kapsamı özgün 1–22 şablonlarıdır: 39.080 muhasebe ve 34.120 değişiklik satırı. Muhasebe satırı ve değişiklik satırı ayrı değerlendirme birimleridir.

[SAP değişiklik belgesi açıklaması](https://help.sap.com/doc/saphelp_gbt10/1.0/en-US/48/dfd498ab14280de10000000a42189c/content.htm) bir nesnenin birden fazla tablo/satırını aynı belge altında toplar. Kaynakta değişiklik belgesi için `(MANDANT, OBJECTCLAS, OBJECTID, CHANGENR)` bileşik anahtarı kullanılır. Çakışan sentetik kimlikleri farklı şablonlar arasında birleştirmemek için özel grup ad alanına `_template_id` eklenir; değeri model girdisi değildir. `TABKEY` ve `OBJECTID` eşit varsayılmaz. Muhasebe ve değişiklik tablolarının `Prozess` sütunlarıyla bir vaka bağlantısı kurulmaz.

[Yayıncının üretim açıklamasına](https://github.com/JSch25/SAP-ERP-Fraud-Data/wiki/Generation-of-Synthetic-SAP-ERP-Data) göre meşru ve hileli senaryolar farklı sayılarda çoğaltılmıştır. Bu nedenle bir nesnenin farklı değişiklik belgeleri arasındaki frekansını model girdisine eklemedik: bu, iş ilişkisi yerine çoğaltma miktarını öğrenebilir. Belge bağlamı yalnız aynı gerçek bileşik değişiklik belgesinin satırları arasında hesaplanır. Yeni bir belge/vaka kimliği altında kopya eklemek önceki grubun özelliklerini değiştirmemelidir; bu test edilir.

## Özellikler

Muhasebe **107 özellik**: önceki hesap/tutar/yön özellikleri; SAP durum bayrakları; vaka ve belge içindeki işlem, borç/alacak ve hesap rolü sayıları; işlem koduna koşullu tutarlar; kullanıcıların ve isteğe bağlı `ZZBUSPARTN` karşı taraf anahtarının anonim sayıları/tutarlılığı; ödeme ve fatura olarak işaretlenmiş kayıtların büyüklük oranları. Bu oranlar **heuristic kayıt bağlamıdır, doğrulanmış ödeme mutabakatı değildir**. Ham kullanıcı/karşı taraf/belge kimlikleri çıktı özelliklerinde bulunmaz. Kaynak P2P vakaları bu incelemede tek şirket/para birimi bağlamı taşır; farklı şirket/para birimleri için ayrıca şema ve bağlam doğrulaması gerekir.

Değişiklik **42 özellik**: tablo, işlem kodu, alan ve değişiklik türü; aynı belgedeki alan/tablo/kullanıcı ve insert/update/delete sayıları; fiyat/sipariş, onay/durum ve banka/ödeme/adres alanlarının birlikte görünümü; açık tutar alanlarının değişim yönü; yalnız açık boolean/durum alanlarında semantik geçişler. Banka/hesap numarası, isim, serbest metin, zaman/sıra sayaçları, şablon ve etiket değerleri model girdisi değildir. Belge anahtarı eksikse ilgili bağlam ve `document_has_*` özellikleri bilinmeyen/NaN olarak kalır. Muhasebede eksik rol/yön alanları için bazı sayımlar sıfır olabilir; yeni eksik-veri şemaları bu kaynağın doğrulanmış alanlarıyla aynı kabul edilmez.

Bağlam tamamlanmış vaka/belge üzerinden hesaplanır; işlem anında henüz gelecekteki satırlar oluşmadan alarm verme deneyi değildir. Etiket değişimi ve kimliklere birebir yeni isimler verme, özellikleri değiştirmemelidir.

## Sabit model ve değerlendirme protokolü

Beş model ve eşit ağırlıklı bir skor topluluğu önceden belirtildi:

- Temel özelliklerle CatBoost, derinlik 4 / 350 iterasyon: özellik ablation karşılaştırması.
- Bağlamla CatBoost, derinlik 4 ve 6 / 350 iterasyon.
- Bağlamla LightGBM, 15 yaprak / 350 ağaç.
- Bağlamla Extra Trees, 200 ağaç / derinlik 10 / yaprakta en az 10 satır.
- Dört bağlam modelinin skorlarının aritmetik ortalaması; kalibre edilmiş olasılık iddiası yoktur.

Seed `20261013`. CatBoost/LightGBM öğrenme oranı 0,05, düzenleme katsayısı 5 ve dengeli sınıf ağırlıkları; Extra Trees dengeli sınıf ağırlıkları kullanır. Kategorik kodlayıcı ve eksik değer işlemesi yalnız eğitimde öğrenilir. CatBoost kategorileri doğrudan işler; dışarıda one-hot yapılmaz. Parametre ve uygulama kaynakları: [CatBoost](https://catboost.ai/docs/en/concepts/parameter-tuning), [LightGBM](https://lightgbm.readthedocs.io/en/stable/Parameters.html), [Extra Trees](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.ExtraTreesClassifier.html).

Eşik yalnız doğrulamada seçilir: önceki deneyle aynı 0,90 precision/recall ve en az 10 TP destek şartı, sağlanmıyorsa doğrulama maksimum F1. Model seçim sırası yalnız doğrulama hedef desteği, F1, AP, precision ve alfabetik model adıdır. Test skoruna göre model/eşik değiştirilmez.

Önceki eğitim/doğrulama/test ayrımı, geliştirme amaçlı doğrudan karşılaştırma için tekrar kullanılır. Buna ek olarak beş şablon grubu vardır:

| Grup | Şablonlar |
|---|---|
| 0 | 1, 6, 10, 15, 19 |
| 1 | 2, 7, 11, 16, 20 |
| 2 | 3, 8, 13, 17 |
| 3 | 4, 9, 18, 21 |
| 4 | 5, 12, 14, 22 |

Her turda grup `i` dış değerlendirme, sonraki grup doğrulama, kalan üç grup eğitimdir. Bir şablonun bütün kopyaları birlikte kalır; her kaynak satırı dönüşümlü dış değerlendirmede tam bir kez yer alır. Bu, beş ayrı şirket/koşu veya beş yeni veri seti değildir. Toplam yalnız **22 özgün satın alma şablonu** vardır; çoğaltılmış satırlar bağımsız vaka sayılmaz. Satır bağımsızlığı varsayımıyla güven aralığı üretilmez.

Havuzlanmış precision/recall/F1, bu dönüşümlü kararların TP/FP/FN/TN toplamından hesaplanır. Katlar farklı seçili modeller ve eşikler taşıdığı için havuzlanmış AP ve tek ortak eşik verilmez; her katın sonuçları ayrıca gösterilir. Önceki test bilgisi model geliştirmeye yol gösterdiği için bu gruplu sonuçlar da geliştirme olarak raporlanır.

`plan.json` model adaylarını/özellik kodunu/ayrımları eğitimden önce bağlar. Bütün 12 tablo/ayrım model paketleri ve eşikleri `freeze.json` ile bağlanmadan dış test skorları üretilmez. Tahminler etiketler katılmadan ayrı Parquet dosyalarına yazılır. Kaynak, kod, modeller ve sonuçlar SHA-256 manifestiyle doğrulanır; tamamlanmış paket üzerine yazılmaz. Önceki v1 deneyinin manifesti/raporu da yeni pakete hash ile bağlanır.

## Çalıştırma

```powershell
.\.venv\Scripts\python.exe -m labeled_erp.pipeline_v2
.\run_web.ps1
# http://127.0.0.1:8000/etiketli-erp
```

Deney çıktısı `outputs/sap_ides_context_v2`. Aktif paket `outputs/sap_ides_active.json` dosyasıyla açıkça seçilir; eğitim klasörünün varlığı eski çalışmayı otomatik değiştirmez. Seçicide sürüm ve tam analiz kimliği eşleşmelidir. Çalışan sunucunun seçicisi değişirse eski önbellek sessizce kullanılmaz; sunucu yeniden başlatılır. Önceki v1 modeller/raporlar yerelde ve küçük protokol kopyaları depoda korunur.

## Sonuç ve sınırların kaydı

Tamamlanan ve bütünlük doğrulaması geçen analiz kimliği: `c62ce904fd30ffb8dcf0f59922797c79020fee3171b5dc8db1aa8ba97b142971`. Metin manifesti, planı, dondurulmuş model hash'leri ve rapor `docs/benchmarks/sap_ides_context_v2/` altında saklanır. Modeller ve satır tahminleri yerel `outputs/sap_ides_context_v2/` dizinindedir.

Birincil holdout sonuçlarında doğrulama protokolünün seçtiği v2 modeli her iki tablo için de `base_catboost` oldu; bu aday v2 bağlam özelliklerini kullanmaz. Muhasebede precision 0,2769, recall 0,4087, F1 0,3301 ve AP 0,2588 elde edildi. v1'in seçilmiş modeli `catboost_d4` için aynı paydada F1 0,3323'tü. Değişiklik tablosunda v2 precision 0,4595, recall 0,5592, F1 0,5045 ve AP 0,6497; v1'in seçilmiş `catboost_d6` modeli F1 0,5089 ve AP 0,6536 elde etmişti. Böylece v2'nin seçilmiş birincil modeli iki tabloda da v1 F1 sonucunu geçmedi. v1 varsayılan ve aktif sürüm olarak kalır.

Bu birincil sonuç, v1'in ayrımı ve önce görülmüş test kümesini yeniden kullanan geliştirme karşılaştırmasıdır. Deneyde bulunan diğer adayların test skorları yeni model seçmek veya v2'yi tanıtmak için kullanılmadı; aday seçimi yalnız doğrulama ölçütleriyle yapılmıştır.

Beş katlı gruplu OOF değerlendirmesi muhasebe için 39.080 satırı, değişiklik tablosu için 34.120 satırı bir kez kapsar. Muhasebe katlarının ortalama F1'i 0,2827; kat kararlarının havuzlanmış precision/recall/F1 değerleri 0,2059 / 0,6555 / 0,3133'tür (TP 1.901, FP 7.333, FN 999, TN 28.847). Değişiklik tablosunda ortalama kat F1'i 0,4124; havuzlanmış precision/recall/F1 değerleri 0,1676 / 0,6236 / 0,2642'dir (TP 1.821, FP 9.046, FN 1.099, TN 22.154). Kat modelleri ve eşikleri ayrı seçildiği için havuzlanmış AP hesaplanmaz. Önceki test bilgisi bu çalışmadan önce görüldüğünden, gruplu OOF sonuçları da yeni ve bağımsız kabul testi sayılmaz.

Gerçek şirket veya Türk mevzuatı için precision, recall ya da doğrulanmış hile oranı ölçülmemiştir. Sonraki bağımsız kabul deneyi, mevcut şablonlardan ve çoğaltılmış satırlardan bağımsız, yeni etiketli kaynak/koşu gerektirir.
