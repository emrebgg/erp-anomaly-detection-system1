# fault: etiket ne anlama geliyor?

ADBench'in `12_fault.npz` kaynağı **1.941 kayıt, 27 özellik, 673 pozitif** içerir. UCI'nin [Steel Plates Faults](https://archive.ics.uci.edu/dataset/198/steel%2Bplates%2Bfaults) kaynağı aslında yedi farklı kusur türünün sınıflandırma problemidir. Sağlam levha / kusurlu levha ayrımı değildir.

18 Ekim 2026'da orijinal UCI arşivi ile sabitlenmiş ADBench dosyası doğrudan karşılaştırıldı:

- **1.941 etiketin tamamı**, UCI `Other_Faults` sütunuyla aynı sıra ve değerlerdedir: 673 pozitif. Diğer altı kusur türü bu ikili benchmark'ta negatif sınıftır. Negatif sınıfa “kusursuz levha” denemez.
- Yedi özgün sınıfın sayıları: Pastry158, Z_Scratch190, K_Scatch391, Stains72, Dirtiness55, Bumps402, Other_Faults673.
- ADBench özellikleri ham UCI ölçümleriyle birebir aynı sayılar değildir. UCI özelliklerine örnek standart sapması (`ddof=1`) ile sütun bazlı z-score uygulandığında bütün özellikler `rtol=atol=1e-9` toleransında eşleşir; azami mutlak fark **7,82×10⁻¹⁴**.
- Yeni kontrol deneyindeki her katın MinMax ölçeklemesi yalnız kendi eğitim kayıtlarından öğrenilir. Önceden uygulanmış pozitif eğimli sütun bazlı affine dönüşüm bu yeniden ölçeklemede cebirsel olarak giderilir; global z-score istatistikleri yeni model seçimi için kullanılmaz.
- Bu denetim model eğitimi, eşik ayarı veya yeni test skoru üretmedi. Dondurulmuş kaynak ve deneyler değiştirilmedi.

Dolayısıyla doğru iddia: **“ADBench'in yayımlanmış ikili fault görevinde aynı kaynak etiketlerini tahmin ediyoruz.”** Hatalı iddialar: gerçek fabrika satın alma usulsüzlüğü, sağlam/kusurlu levha tespiti, tüm ERP anomalileri veya bütün üretim hatalarını tanıma.

Doğrudan karşılaştırma ölçümleri ve kaynak SHA-256 değerleri [denetim kaydında](benchmarks/fault_source_semantics_v1/audit.json). UCI kaynağı CC BY4.0 lisanslıdır; atıf: Buscema, Terzi ve Tastle (2010), DOI [10.24432/C5J88N](https://doi.org/10.24432/C5J88N). Ham arşiv Git'e eklenmez.
