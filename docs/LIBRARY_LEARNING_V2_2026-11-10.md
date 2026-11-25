# Veri kütüphanesi · ölçülmüş model iyileştirmesi V2

10 Kasım 2026. [Uygulama](http://127.0.0.1:8786/veri-kutuphanesi).
17 paket / 11 aile korunur. Uygun etiketli beş kaynakta model, kaynak
özelliklerinden öğrenir; seçim yalnız ayrı doğrulamada yapılır.
**Hiçbir kaynakta precision ve recall birlikte %80'i aşmadı.**

## Aynı düzeltilmiş bölümde taban → yeni model

| Kaynak | Precision | Recall | F1 | Pozitif / negatif değerlendirme desteği |
|---|---:|---:|---:|---:|
| SynB2B | %6,99 → **%94,71** | %24,50 → **%72,15** | %10,87 → **%81,90** | 298 / 18.814 |
| SAP muhasebe | %66,67 → %62,38 | %7,86 → **%71,07** | %14,06 → **%66,44** | 560 / 640 |
| SAP değişiklik | tanımsız → **%83,54** | %0 → **%73,91** | %0 → **%78,43** | 460 / 760 |
| ERPsim | %1,11 → **%31,58** | %60 → %60 | %2,17 → **%41,38** | 10 / 12.439 |
| Avrupa kartelleri | %15,09 → **%40,76** | %67,42 → **%96,02** | %24,66 → **%57,22** | 528 / 2.782 |

Taban, aynı girdi/etiket/bölümde yeniden çalışan etiketsiz Isolation Forest.
Yeni modeller öğrenme etiketlerini hedef veya normal referansı olarak
kullanır; bu bilgi farkı açıkça gösterilir. SAP muhasebede precision azalıp
recall/F1 yükseldi. SAP değişiklik tabanında alarm yoktu; precision %100
değil, tanımsızdır. ERPsim yanlış pozitifleri 536'dan 13'e indi; yalnız 10
pozitif test kaydı vardır. Kartellerde 737 yanlış pozitif kalır. Yüksek
recall tek başına güçlü ayırma değildir.

## Düzeltilen sorunlar

- SAP'nin 32 çoğaltılmış senaryo ailesi, ortak iş kayıtlarıyla 28 bileşende
  birleştirildi. Aynı şablon klonları ve belge/nesneler bölümler arasında
  paylaşılmaz. İki SAP tablosu aynı ayrımı kullanır. Testte yalnız üç
  bileşen vardır; yüzlerce satır bağımsız deney değildir.
- ERPsim'deki normal indirim/hurda olayları yanlış pozitif hedefti.
  `Mass_Discount`, `Individual_Discount`, `Scrap` negatif tutuldu: 17 belge
  düzeltildi; toplam 32 pozitif / 59.820 negatif belge. Dayanak:
  [kaynak makale §2.5–§3](https://arxiv.org/html/2206.04460v3).
- SAP'de muhasebe rolleri, borç/alacak dengesi, ödeme/fatura ilişkileri ve
  değişiklik anlamı; SynB2B'de alıcı içi fatura/tutar tekrarları ve banka
  ilişkileri; ERPsim'de muhasebe/stok-fiyat alanları geri kazanıldı. Bağlam
  kayıtları seçili vakada açılır. Kimlik/senaryo değerleri özellik değildir.
- ERPsim'de modelin gördüğü aynı kimliksiz işlem özetleri aynı bölümde
  tutulur. Dosya/koşu adı özellik değildir. İşlemler tamamlandıktan sonraki
  incelemedir; olay öncesi tahmin veya yeni koşu başarısı iddia edilmez.
- ExtraTrees, HistGradientBoosting, eşit ortalamaları ve negatif öğrenme
  kayıtlarıyla uydurulan Isolation Forest karşılaştırılır. Dönüşümler yalnız
  öğrenmede uydurulur. Değerlendirme etiketleri seçim işlevine verilmez.
- Yeterli doğrulama desteğinde precision/recall birlikte ≥ %80 öncelikli;
  uygun nokta yoksa F1 ve açık hedef karşılanmadı durumu. Testten eşik seçilmez.
- Ekranda F1/AP, yanlış pozitif oranı, TP/FP/FN/TN ve gerçek destek açıldı.
  ML ölçümü kural/süreç toplamından ayrılır; öğrenme kayıtları normal diye
  onaylanmaz. Önceki taban aynı bölümde görünür.
- Hazırlamaya devam ederken etiket dosyası kimliği de doğrulanır. Rapor
  ayarları kopyalanır; başka eğitimi değiştiremez. Taban karşılaştırmasında
  bulunan değişken gölgelemesi regresyon testiyle düzeltildi.

## Gerçek çalışma kanıtı

[Protokol ve bütün geliştirme kararları](LIBRARY_LEARNING_PROTOCOL_V2.md),
[nihai metrikler](benchmarks/library_learning_v2/evaluation.json),
[gerçek tarayıcı koşusu](benchmarks/library_learning_v2/source/acceptance.json),
[ekran oranlarının bağımsız hesabı ve model çağrısı](benchmarks/library_learning_v2/quality/quality-acceptance.json).

59 Python / 64 arayüz testi geçti; lint/derleme başarılı. Test etiketlerini
değiştirmek model/eşik seçimini veya skorları değiştirmez. Doğrulama etiketini
değiştirmek adayların eğitilmiş ağırlıklarını değiştirmez. Grup kesişimi,
tek sınıf, az pozitif, kaynak/etiket bütünlüğü ve meşru ERPsim kontrolleri
test edilir. Beş kaynağın CLI ve uygulama analiz kimlikleri birebir aynı.

Tarayıcıda 16 paket canlı çalıştı; kanıt/RAG, rapor indirme, yeniden yükleme,
320/390/768/1440 genişlikleri ve gerçek model yanıtı doğrulandı. Yeni
öğrenilmiş SynB2B bulgusunda yerel model çağrısı ayrıca sınandı.
Açık 8786 uygulaması 306.884 girdiyi yeniden işledi; üç kullanıcı dosyası
ve yedi olayının bütün veritabanı satırları aynı kaldı.

[Bütün kanıtlar](benchmarks/library_learning_v2/README.md). Tam satırlı raporlar
yerelde `output/research/library-v2-evaluation-fixed/` altında. V1 oranları
SAP bölmesi/ERPsim etiketi değiştiğinden doğrudan karşılaştırma değildir.

Görülmüş yayıncı/simülasyon kaynaklarında geliştirmedir; bağımsız kör test,
gerçek kurum/hukuk doğruluğu değildir. Kartellerde iki değerlendirme bileşeni
vardır; ERPsim'de az pozitif vardır. Etiketsiz kaynağa başarı oranı yazılmaz.
LLM sonlu kanıt seçer; anlam/hukuk doğruluğu onayı değildir. Yabancı veriye
Türk hukuku uydurulmaz. Lisansı belirsiz ERPsim girdisi ZIP'e alınmaz.

Yeni paket: [Cerno öğrenme V2 Windows ZIP](../output/local-build/releases/Cerno-20261110-learning-v2.zip),
463.266.018 bayt. SHA-256:
`d36418cc001cd799b5b95e44b75fb6bc78330a1cef7142611a545c501c7dcc3d`.
7.966 dosyanın manifest kimliği doğrulandı; kullanıcı veritabanı pakette yok.
16 kaynağın açık uygulamadaki bağımsız tekrarında bütün analiz kimlikleri aynı:
[tekrar kanıtı](benchmarks/library_learning_v2/repeatability.json).

ZIP'ten yeniden çıkarılan kopya, kendi Python 3.14.10 ortamında bütün 14
lisanslı paketi çalıştırdı; kaynak Python 3.13.14 ile kayıt sayıları ve bütün
metrikler birebir aynı. Model, kaynak/rapor indirme, yenileme, ekran boyutları
ve yeni öğrenilmiş SynB2B bulgusunda gerçek yerel yanıt geçti.
[Paket karşılaştırması](benchmarks/library_learning_v2/portable-comparison.json),
[paket ekran kabulü](benchmarks/library_learning_v2/portable/acceptance.json),
[paketteki gerçek model çağrısı](benchmarks/library_learning_v2/portable-quality/synb2b-model.json).
