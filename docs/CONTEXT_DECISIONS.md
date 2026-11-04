# Eksik kanıt durumunda karar sözleşmesi

`context_decisions.decide` adaptörün doğruladığı geçmiş kullanılabilirliğini
alır. Geçmişin varlığı hedef etiketten, işlem türünden veya model puanından
tahmin edilmez. Kısmi geçmişin yeterli sayılıp sayılmadığı, modelin eğitim ve
kalibrasyon sözleşmesine göre adaptörde belirlenmelidir.

- Birincil model için kanıt yeterliyse kendi dondurulmuş eşiği kullanılır.
- Kanıt yetersiz ve önceden doğrulanmış bir temel model sağlanmışsa o modelin
  kendi dondurulmuş eşiği kullanılır.
- Temel model yoksa karar `None`, yol `insufficient_evidence` olur. Normal
  sınıfına sessizce dönüştürülmez. Kayıt ve pozitifler değerlendirme evreninde
  korunur; kapsama ve pozitif çekimserlik sayıları ayrıca ölçülür.

Bu yardımcı eğitim veya eşik seçmez. Araştırma modellerini üretime terfi
ettirmez. İkinci turdaki kontrollü geçmişsiz temel modele geçiş deneyi,
eksiklik durumunun bilindiği senaryoları karşılaştırır. Gerçek adaptör
kullanılabilirlik bayraklarının doğruluğu ayrıca doğrulanmadan üretim
başarısı iddia edilemez. Farklı model skorları bir araya getirilince ortak
kalibre olasılık veya karşılaştırılabilir sıralama olarak sunulmamalıdır.
