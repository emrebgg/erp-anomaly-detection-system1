# 17 Ekim 2026 · literatür hedefi kararı

Kullanıcının yeni önceliği, hastane alanı zorunlu olmadan genel bir veri setinde yayımlanmış modellerden daha yüksek sonuç elde etmekti. Önceki SynB2B, BidCorpus ve etiketsiz pilot korunarak ayrı bir deney kuruldu.

## Neden ADBench / fault?

- [ADBench ek materyali](https://papers.neurips.cc/paper_files/paper/2022/file/cf93972b116ca5268827d575f2cc226b-Supplemental-Datasets_and_Benchmarks.pdf) açık per-dataset AP tablosu verir. TabloD19'da tüm eğitim anomalileri etiketlidir; bizim bütün temel modellerimiz ve birleşimimiz de aynı etiketleri kullanır.
- [Yayıncı kodu](https://github.com/Minqi824/ADBench/tree/3dac8221081e190f157d78e93bfa8867f90d0965/adbench) tohum1/2/3, %70/%30 stratification ve eğitim MinMax dönüşümünü açıklar. NPZ dosyaları küçük ve kimlik bilgisi gerektirmeden erişilebilirdir.
- fault makale AP'si %83,70 ile tavanın altındadır. **Birincil hedef eğitim/test skorlarından önce seçildi.** PageBlocks ve Wilt ek kontrol olarak aynı anda sabitlendi; sonradan iyi çıkanı birincil hedef yapma yoktur.
- BidCorpus'ta makalenin beş-kat indeksleri ve F1 averaging tanımı doğrudan doğrulanamadığı için mevcut tek-HF-bölüm artışı makaledeki en iyi sonucu geçmek diye sunulamaz.
- [Fraud Dataset Benchmark](https://github.com/amazon-science/fraud-dataset-benchmark) açık sayısal hedefler ve prosedürler sunar; ancak bazı karşılaştırıcıları kapalı AutoML/AWS servisleri, bazı veri kaynakları da hesap/erişim koşulları içerir. Bu tur doğrudan tam yerel karşılaştırma için ADBench tercih edildi; FDB'nin sonuçları kullanılarak başarı iddiası yapılmadı.

## Sonuç ve iddia sınırı

fault'ta en güçlü yeniden çalıştırılan temel model CatBoost'un AP'si **%83,6979**; makaledeki %83,70'e yuvarlanır. Sabit cross-fit stacking **%87,1064** AP verdi. Artış **3,4085 yüzde puan**; üç tohumda olumlu; ortak girdi gruplarıyla koşullu bootstrap aralığı **+1,9576…+4,5359 puan**. Önceden sabitlenen birincil başarı ölçütü sağlandı. Eğitim/test aynı tam girdi grupları ayrıldığında da artış sürdü.

Bu, **ADBench2022'nin bu görevindeki temel modellere göre** iyileşmedir; bütün2026 literatüründe en iyi model veya yeni algoritma kanıtı değildir. Stacking standart bir yöntemdir, üyeleri tek temel modelden farklı ayarlara ve daha yüksek hesap maliyetine sahiptir. PageBlocks'ta gelişme olmadı. Wilt'te küçük artışın aralığı sıfırı içerir ve yayıncının en iyi FTTransformer AP'si geçilmez. Negatif/kararsız sonuçlar da raporlandı.

## Sonraki bilimsel çalışma

1. **Hesap bütçesi eşit karşılaştırma:** aynı iç eğitim/doğrulama bütçesiyle ayarlanan CatBoost/LightGBM karşısında stacking'in katkısını ayırmak. Şimdiki kazancın yalnız mimariden kaynaklandığı söylenemez.
2. **Ablation:** aynı üyelerle basit ortalama, tek güçlü üye ve grup cross-fit meta-öğreniciyi önceden belirlenen düzende karşılaştırmak. Sonuçlar yeni sürümde, mevcut testlerin görüldüğü belirtilerek raporlanmalı.
3. **Daha geniş kaynak testi:** üç kaynağın dışına önceden seçilen yeni görevler eklemek. Başarısız kaynakları çıkarmamak; çoklu karşılaştırma ve yeniden eğitim belirsizliğini değerlendirmek.
4. **Uygulama kapsamına dönüş:** genel benchmark başarısını fatura/satın alma başarısı saymadan, aynı değerlendirme disiplinini alan verisine taşımak. LLM gerekçesi, doğruluk etiketinin yerine geçmez.

## Araç doğrulaması

Bu tur ücretsiz DeepSeek araştırma görevlerinden biri başlamadı; diğeri hata/eksik çıktı ile bitti. Başarılı doğrulama sayılmadılar; birincil tablo ve kaynak kod ana ajan tarafından doğrudan kontrol edildi. Sonraki yalnız-yerel üç dosyalık kod incelemesi tamamlandı; önemli engel bildirmedi. SVM ayarları ve hesap maliyeti asimetrisi notları protokole işlendi. Ücretli yedek veya kullanıcının LLM API anahtarı kullanılmadı.

[Tam deney düzeni ve bütün sonuçlar](LITERATURE_BENCHMARK_V1.md).
