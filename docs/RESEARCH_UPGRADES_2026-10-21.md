# 21 Ekim: tamamlanan araştırma geliştirmeleri

Önceki yol haritasının ilk uygulaması tamamlandı. Modellerin katkısını ve sınırlarını ayıran 36 yeni fit, gerçek satın alma karşılaştırması, yeni kalibrasyon/testler ve vaka listesi verilmeden tam kayıt taraması eklendi. Yeni modeller otomatik üretim terfisi almadı.

## Tamamlanan işler

| Geliştirme | Gerçek çalışma | Sonuç |
|---|---|---|
| Özellik katkısı ve kararlılık | Dört görünüm, CatBoost/HGB, üç eğitim tohumu; 24 fit | SynB2B CatBoost recall %67,25→%87,01; aynı girdili HGB %92,03 ile daha yüksek. |
| Yeni kalibrasyon ve test | 204.500 yeni kalibrasyon, 306.750 yeni test kaydı | Eski kalibrasyon yeniden kullanılmadı; bütün tahminler etiket değerlendirmesinden önce kilitlendi. |
| Eksik geçmiş stresi | Bütün girdili modelde 72 ek alan kaldırıldı | SynB2B CatBoost recall %87,01→%26,19. Eksik geçmişte sağlamlık sağlanmadı. |
| Gerçek Avrupa satın alma verisi | 15.616 filtrelenmiş etiketli kayıt; 12 fit; 3.525 test kaydı / 21 ayrı kartel | Temel CatBoost P/R %93,75/%93,18. Önceden seçilen bağlamlı aday %88,48/%91,27; bağlam AP'yi 1,35 puan düşürdü. |
| Vaka listesi verilmeden tarama | Yeni FinRCA defterinde 35.196 farklı ana kayıt | 1.500 bilinen pozitifin 1.474'ü yakalandı; 17.545 alarm / %49,85 inceleme yükü. Defter genelinde precision/recall bilinmiyor. |
| Ortak operasyonel ölçümler | Sabit %1/%5 inceleme bütçesi, 10.000 negatifte yanlış alarm, karar verilemeyen pozitiflerin korunması | Sadece yüksek precision/recall gösterilmesinin önüne geçen ek değerlendirme. |
| Belirsizlik ve bütünlük | Gerçek veride kartel grubu bootstrap; kod/kaynak/model/tahmin bağlama ve doğrulama | Etiket/tahmin eşleşmesi, değişen dosyaların reddi ve kesintiden devam kontrolleri. |

[Ortak finans V3 ayrıntıları](JOINT_FINANCE_V3.md), [gerçek kartel deneyi](CARTEL_GROUPED_V1.md), [tam kayıt taraması](FINRCA_DISCOVERY_V1.md).

## Çalışan arayüz ve uygulama

`/karsilastirmalar` sayfasına üç bölüm eklendi. Önce gerçek Avrupa verisi, sonra geçmiş girdilerinin katkısı ve kararlılık, ardından tam kayıt taraması gösterilir. SynB2B/FinRCA seçimi, bütün yöntemler, inceleme bütçeleri, yanlış alarm yükü, eğitim tekrarlarının değişkenliği ve eksik geçmiş sonuçları görülebilir. Negatif sonuçlar gizlenmez.

API istekleri eğitim veya veri indirmesi başlatmaz. Yayınlanmış rapor ve bağlı kod doğrulanamazsa sonuçlar sunulmaz. Model skorları hukuki ihlal, nedensel açıklama veya doğrulanmış hile olasılığı yapılmaz.

## Karar

Ek geçmiş bilgisi bu sınırlı eğitim bütçesinde faydalı; ancak CatBoost güçlü HGB kontrolünü aşamadı. Yeni gerçek veri görevinde de bağlam eklemek kazanç sağlamadı. Tam tarama adayları bulabiliyor, fakat yaklaşık yarım defterlik alarm yükü mevcut eşikle kullanışlı bir üretim sonucu değil. Bu nedenlerle önceki üretim modeli korunur.

Bu tur DataCo/Brezilya ağı/BPS için model deneyi yapılmadı. Avrupa karşılaştırması fatura/satış görevinin aynısı değildir; bu kaynaklara farklı hedef ve girdilerle ayrı eğitim gerekir. Gerçek şirket faturalarında bağımsız uzman etiketi ihtiyacı devam ediyor. Sonraki araştırmada mevcut açılmış testler yeni kör test olarak yeniden kullanılamaz.

## Ücretsiz işçiler ve doğrulama kaydı

Yalnız ücretsiz `opencode/deepseek-v4.1-flash-free` görevleri kullanıldı; ücretli yedek modele geçilmedi. Ortak metrikler, kartel veri/özellik altyapısı ve tarama listeleyicisi ayrı sınırlı işlere verildi. Ana ajan dosyaları inceledi, eksik kısımları tamamladı, testlerdeki iki yanlış beklentiyi ve nullable Boolean dönüşümünü düzeltti; deneyleri yerel olarak çalıştırdı.

İşçi durumları olduğundan farklı sunulmadı: ilk kartel işi adım sınırında kısmi kaldı; devam işi sohbet kesintisinde `interrupted` olarak döndü ve tamamlandı sayılmadı. Kalan kod ana ajan tarafından bütünleştirildi. Son dar test ve kayıt listeleme işleri tamamlandı. Kod denetimindeki bulgular kaynakla doğrulandı; mevcut hash listesinde zaten bulunan bir bağımlılığa ilişkin yanlış alarm benimsenmedi.

İlgili testler, Python paket doğrulamaları, arayüz derlemesi ve gerçek Edge görüntüleme kontrolü çalıştırıldı. Windows kısıtlı ortamının yerel socket çiftinde takılan API testleri normal yerel izinle yeniden çalıştırıldı; bu, ürünün API hatası değildi. Önceden bulunan üç Fast Refresh lint uyarısı devam eder. Ayrıntılı sonuç paketleri her deneyin `docs/benchmarks` altındaki yayın kontrolüne bağlıdır.
