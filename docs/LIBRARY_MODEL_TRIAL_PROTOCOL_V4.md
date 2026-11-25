# Model geliştirme deneyi V4 · önceden sabit plan

11 Kasım 2026. Bu plan yeni denemelerin sonuçları açılmadan kaydedilir.
Amaç, sınıf ağırlığı ve model kapasitesinin beş etiketli kaynağın
kesinlik/yakalama dengesine etkisini ölçmektir. Mevcut değerlendirme
sonuçları daha önce görülmüştür; bu çalışma bağımsız kör test değildir.

1. Mevcut kaynak kimlikleri, öğrenme/doğrulama/değerlendirme grupları ve
   izinli özellikler korunur. Veri, kimlik veya etiket özelliği eklenmez.
2. Mevcut dört modelin yanına altı sabit aday gelir: ağırlıksız ExtraTrees
   (240 ağaç, yaprak 1), dengeli/düzenlenmiş ExtraTrees (240, yaprak 8),
   dengeli RandomForest (240, yaprak 2), ağırlıksız mevcut HistGradientBoosting,
   daha fazla kapasiteli düzenlenmiş HistGradientBoosting (200 adım, 31 yaprak,
   minimum yaprak 10, L2=10) ve iki ağırlıksız modelin eşit ortalaması.
   Rasgelelik tohumu 2209; tek işlemci iş parçacığı. Ek parametre taraması yok.
3. SynB2B ve AB için mevcut öğrenme içi ve grup dışı referans tarifleri;
   diğer üç kaynak için mevcut tek tarif kullanılır. Referans, sözlük ve
   eksik değer dönüşümü yalnız öğrenmede kurulur. Değerlendirme satırları
   öğrenme veya model/eşik seçiminde kullanılmaz.
4. Eski dört aday içindeki en iyi yöntem ve genişletilmiş on aday içindeki
   en iyi yöntem aynı doğrulama kuralıyla seçilir: yeterli destekli ortak
   %80, sonra F1, AP, kesinlik ve sabit aday adı. Eşik mevcut kuraldır.
   Model adlarına bakarak kaynak bazında elle yöntem seçilmez.
5. Önce beş kaynağın tüm seçimleri, modelleri, bölümleri ve dosya özetleri
   dondurulur. Ayrı değerlendirme adımı yalnız bundan sonra çalışır.
   Sonuç görüldükten sonra aday/ayar/eşik değiştirilmez. Başarısız ve
   gerileyen sonuçlar da saklanır. Deney aktif çalışma raporlarını değiştirmez.
6. Genel doğruluk, dengeli doğruluk, kesinlik, yakalama, F1, AP, TP/FP/TN/FN
   ve grup/sınıf desteği birlikte raporlanır. Aynı kaynak için eski/yeni
   eşleştirilir. Farklı ailelere tek başarı yüzdesi verilmez.
7. Otomatik yayına alma yapılmaz. Ayrı değerlendirmede iyileşmeyen bir
   deneme canlı modele geçirilmez. Kurum/uzman ve yeni kaynak doğrulaması
   olmadan hukuk/anlam başarısı veya bağımsız genelleme iddiası kurulmaz.

Dayanaklar: [scikit-learn eşik ayarı](https://scikit-learn.org/stable/modules/classification_threshold.html),
[aynı öğrenme verisinde eşik ayarlamanın aşırı uyumu](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TunedThresholdClassifierCV.html),
[gruplu çapraz doğrulama](https://scikit-learn.org/stable/modules/cross_validation.html).
