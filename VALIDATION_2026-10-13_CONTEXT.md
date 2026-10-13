# 13 Ekim · etiketli ERP bağlam karşılaştırmaları

Bu sürüm System 1 araştırma prototipine SAP IDES bağlam karşılaştırması ve belge bazlı ERPsim değerlendirmesi ekler. Model seçimi geliştirme verisinde yapılır; geçmişte görülmüş test sonuçları yeni kör test olarak sunulmaz. System 2/LLM bu deneylere dahil değildir.

## Sonuç ve etkin sürümler

- SAP IDES v2 kimliği: `c62ce904fd30ffb8dcf0f59922797c79020fee3171b5dc8db1aa8ba97b142971`. Muhasebe ve değişiklik sonuçları v1'den iyileşmedi. Varsayılan SAP deneyi v1 olarak korunur. Beş katlı şablon geliştirme sonuçları ayrı gösterilir.
- ERPsim modeli: 32.558 geliştirme belgesi / 18 pozitif belge; 3 belge gruplu OOF katı. Sabit adaylar CatBoost, LightGBM, ExtraTrees ve yerel GPU'da TabICL'dir.
- ERPsim OOF seçimi LightGBM'dir. Önceden görülmüş 10.207 test belgesinde 7 TP / 2 FP / 7 FN / 10.191 TN; precision %77,78, recall %50, F1 0,609. Önceki belge modelinin F1'i 0,64 olduğundan yeni model üretim yükseltmesi olarak seçilmez.
- ERPsim UTF-8 paketi: `0a138003452d61e24f1341c44e082f33b8dc78dbca2cc8a95ba8b0da009df3fb`. Windows varsayılan kodlama hatası için ayrı paket oluşturuldu; eski paket saklandı. 25 model/veri çıktısında byte farkı yoktur. Tahminler, etiketler ve model/eşik seçimi değişmez.

Yayıncı etiketleri SAP simülasyonlarına aittir. BPI 2019 ve SALT gerçek kaynak verileridir; bağımsız anomali etiketleri bulunmadığından bu deneyler onların gerçek precision/recall ölçümü değildir.

## Yerel doğrulama

| Kontrol | Sonuç |
|---|---|
| Tam Python testi, ilk entegrasyon turu | 511 geçti, 1 atlandı; 759 saniye |
| Son UTF-8 paketi ve model inceleme filtresi için tüm ERPsim testleri | 40 geçti; 87 saniye |
| Seçili LightGBM modelini yeniden yükleyip 10.207 test belgesini puanlama | Dondurulmuş tahminlerle eşleşti |
| Kat 0 LightGBM OOF yeniden üretimi | Dondurulmuş tahminlerle eşleşti |
| TabICL'nin orijinal 1.024 belgeli GPU test bloğunu yeniden üretme | Skorlar tam eşleşti |
| Eski/yeni ERPsim model, tahmin, özellik ve etiket dosyaları | Byte byte aynı |
| SAP v1/v2 masaüstü ve mobil GET-only tarayıcı kontrolü | Geçti |
| ERPsim bütün modeller × TP/FP/FN/TN ve kanıt; masaüstü/mobil GET-only kontrolü | Geçti |
| Web üretim derlemesi | Geçti |
| Web lint | Geçti; mevcut üç Fast Refresh uyarısı |

TabICL farklı oluşturulmuş 256 belgeli bir blokta küçük skor farkları verdi; orijinal 1.024 belgeli blokta fark sıfırdır. Tekrar üretim kontrolü aynı blok düzenini kullanır. Bu aday deneyde seçilen model değildir.

Tarayıcı kontrolleri uzman etiketlerini kaydetmez; kanıt ve raporları yalnız GET ile okur. Testler geçici veritabanları kullanır. Yerel uv önbelleğindeki üçüncü taraf testlerin proje testlerine karışmasını engellemek için pytest keşfi `tests/` ile sınırlandırıldı.

## Öğretmene gösterim

1. `/etiketli-erp`: v1/v2 seçimi, şablon katları ve kaynak satırlara bağlı yanlış alarm/kaçırma kanıtı.
2. `/etiketli-erpsim`: geliştirme/test ayrımı, bütün adaylar, belirsizlik aralıkları ve negatif koşudaki yanlış alarm yükü.
3. ERPsim inceleme modelini değiştirerek aynı belgenin farklı model kararlarını karşılaştırma. Bu filtre deneyin OOF ile seçilmiş modelini değiştirmez.
4. `Corporate_Injury_I` ve `Larceny_I` gibi tamamen kaçırılan senaryoları gösterme; kapsamın tamamlandığını iddia etmeme.

Yöntem ve bütün ölçümler: [SAP bağlam raporu](LABELED_SAP_CONTEXT_V2.md), [ERPsim raporu](ERP_SIM_CONTEXT_VALIDATION.md). Ham veri, eğitim bağlamları ve model dosyaları Git'e alınmaz. Veri/model bulunmayan CI ortamında ilgili artifact testleri atlanır; CI, yerel CUDA ve kaynak veri testlerinin yerine geçmez.
