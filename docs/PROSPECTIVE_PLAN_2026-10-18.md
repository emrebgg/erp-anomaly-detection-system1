# Yeni kaynaklarda ileriye dönük doğrulama: eğitim öncesi plan

Sürüm: `adbench_prospective_v1`. Önceki deneyler değişmez. Kaynak seçimi ve yöntem politikası yeni test skorları hesaplanmadan sabitlenmiştir.

## Kaynak seçimi

| Kaynak | Kayıt | Özellik | Pozitif |
|---|---:|---:|---:|
| Ionosphere | 351 | 32 | 126 |
| optdigits | 5.216 | 64 | 150 |
| pendigits | 6.870 | 16 | 156 |
| SpamBase | 4.207 | 57 | 1.679 |

Önceki proje kataloglarında, raporlarında ve yerel veri klasöründe bu dört kaynak bulunmadı. İlk indirmede yalnız dosya özeti, boyut, şekil, ikili etiket ve pozitif sayısı kontrol edildi; model veya test skoru hesaplanmadı. Tamamı ADBench'in önceki deneylerde de kullanılan sabit commitinden alınır; dosya SHA-256 değerleri kodda ve planda kayıtlıdır. [Resmî katalog](https://github.com/Minqi824/ADBench).

Radar, taranmış rakam, kalem hareketiyle rakam ve e-posta özellikleri kullanılır. İki rakam görevi aynı geniş alana aittir; dört bağımsız uygulama alanı iddia edilmez. Ionosphere küçüktür; optdigits/pendigits az pozitifli doğrulama/test içerir. Bunlar genel benchmark sınıflarıdır; şirket hilesi doğrulaması değildir.

İlk değerlendirilen landsat adayı, önceden kullanılan satimage-2 ile aynı özgün kaynak ailesinden geldiği için yeni bağımsız kaynak olarak dışlandı. Hiçbir aday kendi model/test başarısına göre seçilmedi veya elenmedi.

## Sabit protokol

- Her kaynak için tek grup ayrımlı %70/%30 dış bölüm: seed20261018. Dış eğitim gruplarının %20'si eşik doğrulaması; yaklaşık %56 model eğitimi, %14 doğrulama, %30 test. Örnekleme/kırpma yok.
- Model tohumları1/2/3; üç model tohumu **aynı eğitim, doğrulama ve test kayıtlarını** kullanır. Tekrarlanan test kayıtları veya TP/FP sayıları toplanmaz. Etiketler bölüm tabakalama için kullanılır; hava boşluklu etiket saklama sistemi değildir.
- Dört sabit üye: önceki çalışmanın CatBoost1000/depth6, LightGBM600/leaves15, ExtraTrees400 ve standardize SVM(C10). Yeni kaynakta hiperparametre araması yok. Ölçekleyiciler her iç eğitim katında ayrı öğrenilir.
- **Önceden belirlenen ana yöntem:** beş grup katındaki birleştirilmiş eğitim dışı AP ile dört üye arasından seçilen tek model. Eşitlikte ilk üye. Doğrulama/test etiketleri model ailesi seçmez.
- Eşit olasılık ortalaması ve aynı OOF tahminleriyle lojistik stacking sabit ek karşılaştırmalardır. Bunlardan testte yüksek çıkan sonradan ana yöntem yapılmaz.
- Beş yayımlanmış aile varsayılanı (RF/LGB/XGB/CatB/SVM), aynı model eğitim kayıtlarında yeniden çalıştırılır. Modern kütüphaneler ve farklı eğitim-doğrulama düzeni nedeniyle doğrudan TabloD19 veya evrensel SOTA karşılaştırması değildir.
- Her yöntem için sabit0.5 eşiği ve yalnız ayrı doğrulamada recall≥%90 veren en yüksek eşik; bağlı skorlar birlikte işaretlenir. Test hedefi garanti değildir. Precision/recall/F1, karışıklık sayıları ve inceleme yükü birlikte verilir.
- Her kaynak/tohum: 24 ortak temel fit +1 meta fit +5 varsayılan fit. Toplam12 paket,348 temel fit ve12 meta fit. Gerçek süreler tutulur; eşit CPU bütçesi iddia edilmez. Ana modelin24 fit iş akışı maliyeti bütün ablation üyelerini kapsar; optimize dağıtım20 OOF +1 seçilen yeniden fit olabilir. SVC dahili probability fitleri temel sayıya dahil değildir.
- **Bütün12 paketin modelleri, seçimleri ve eşikleri tamamlanıp dondurulmadan yeni test tahmini yok.** Fit ve evaluate ayrı komutlardır. Kod, veri, model ve seçim kayıtları SHA-256 ile bağlanır.

## Önceden sabit ölçüt

Dört göreve eşit ağırlık veren ortalama AP farkı: ana yöntemin üç tohum ortalama AP'si − aynı kayıtlardaki en güçlü beş varsayılan ailenin ortalama AP'si. Güçlü varsayılan karşılaştırma hedefi performans ölçümüdür; ana yöntem seçimi değildir.

Kontrol eşiği: makro fark≥1 AP puanı, dört görevin her birinde pozitif fark ve koşullu eşleştirilmiş grup bootstrap %95 alt ucu>0. Eşik sağlanmazsa açıkça başarısız raporlanır. Bootstrap1000/seed20261018; aynı test grubuna model tohumları arasında aynı ağırlık; her görevde varsayılan en iyi aile yeniden seçilir. Aralık eğitilmiş modellere ve bu dört sabit göreve koşulludur; yeniden eğitim belirsizliği veya tüm veri setlerine genelleme çıkarımı içermez.

Tüm yöntemler, görevler ve tohumlar; negatif sonuçlar dahil saklanır. Sonuçlar açıldıktan sonra bu testler görülmüş sayılır; sonraki geliştirmeler bunu açıklamalı veya yeni değerlendirme tasarlamalıdır.

Ücretsiz OpenCode işi `de4bf44282aa4b19a2c3b702401d7e51`, HTTP500 nedeniyle çıktı veya dosya değişikliği üretmeden başarısız oldu; `get_subagent` ile toplandı. Ücretli yedek kullanılmadı. Ana ajan yerel inceleme ve testleri yürüttü.

Yöntem kaynakları: [OOF stacking](https://scikit-learn.org/stable/modules/ensemble.html#stacking), [ayrı doğrulamada karar eşiği](https://scikit-learn.org/stable/modules/classification_threshold.html).
