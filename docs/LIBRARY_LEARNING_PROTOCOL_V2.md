# Veri kütüphanesi model iyileştirme protokolü

10 Kasım 2026. Yeni sonuçlara bakmadan sabitlenen yöntem:

- Beş uyumlu yayıncı etiketi: SynB2B, SAP muhasebe/değişiklik, ERPsim, Avrupa
  kartelleri. Etiket bulunmayan kaynağa ölçülmüş başarı oranı yazılmaz.
- Denetimli öğrenmede yalnız öğrenme bölümünün etiketleri hedef olarak
  kullanılır. Kimlik, etiket, senaryo adı ve yayıncı yanıtı özellik olamaz.
- Aynı kaynak grupları %60 öğrenme / %20 doğrulama / %20 değerlendirme
  arasında paylaşılmaz. SAP'de bütün çoğaltılmış senaryo şablonları aynı
  bölümde tutulur; iki SAP tablosu aynı şablon ayrımını kullanır. ERPsim'de
  aynı kimliksiz operasyon özeti aynı bölümde tutulur. Bölme etiketten
  bağımsız, sabit SHA-256 kovalarıyla yapılır.
- İki önceden belirlenmiş aday: dengeli ExtraTrees (160 ağaç, yaprak alt
  sınırı 2) ve dengeli HistGradientBoosting (160 tur, 15 yaprak, otomatik
  erken durdurma kapalı). Özellik dönüşümleri yalnız öğrenmede uydurulur.
- Her adayın eşiği doğrulamada F1'i ençoklar. Model seçimi doğrulama F1,
  average precision, precision ve sabit ad sırasıyla yapılır. Test başarısı
  model/eşik seçimine katılmaz. Tek sınıf/yetersiz destek varsa çekimserlik.
- Ayrı değerlendirmede precision, recall, F1, average precision, FPR,
  TP/FP/FN/TN ve gerçek pozitif/negatif desteği birlikte gösterilir.
  Aynı ayrımda eski etiketsiz Isolation Forest tabanı da korunur.
- SAP'nin önceki bölmesi değiştiğinden eski oranla tek başına başarı artışı
  ilan edilmez; düzeltilmiş aynı bölümdeki tabanla karşılaştırılır.
- Görülmüş kaynaklarda geliştirme çalışmasıdır; bağımsız kör test veya
  gerçek kurum/hukuk doğruluğu değildir. Zayıf kaynaklar saklanmaz. Önce
  yanlış/eksik ölçümü düzeltmek, yüksek sayıdan önceliklidir.

Dayanak: [eşik seçimi ve ayrı doğrulama](https://scikit-learn.org/stable/modules/classification_threshold.html),
[veri sızıntısı ve dönüşümler](https://scikit-learn.org/stable/common_pitfalls.html),
[SAP yayıncısının çoğaltılmış senaryoları](https://github.com/JSch25/SAP-ERP-Fraud-Data).

## Değerlendirme açılmadan yapılan geliştirme

İlk doğrulama koşusunda SAP satır özellikleri ve ERPsim'in yalnız tutar/miktar
özeti zayıf kaldı. Model ailesi/eşik kuralı değiştirilmedi. SAP'de mevcut
etiketsiz işlem/belge bağlamı; ERPsim'de kaynak muhasebe ve stok-fiyat alanları
eklendi. Bağlamın kaynak kayıtları seçili vakada açılabilir. Bunlar tamamlanmış
işlem incelemesidir; olay öncesi tahmin değildir. Kimlik/senaryo değerleri
özellik değildir. Aynı şablon ve aynı işlem özetleri bölüm dışında paylaşılmaz.

ERPsim'in önceki `Label != NonFraud` eşlemesi, normal ikinci koşudaki
indirim/hurda olaylarını yanlış pozitif hedef yapıyordu. `Mass_Discount`,
`Individual_Discount`, `Scrap` negatif tutulur. Kaynak makalenin §2.5 ve §3'ü
bu normal kontrol faaliyetlerini açıklar:
[Open ERP System Data For Occupational Fraud Detection](https://arxiv.org/html/2206.04460v3).
Bu etiket/bölüm değişikliği nedeniyle eski oran doğrudan karşılaştırma değildir.
Yeni model ve etiketsiz taban aynı düzeltilmiş girdi/bölüm/etiketle karşılaştırılır.

Son değerlendirme açılmadan aday portföyüne iki sabit seçenek daha eklendi:
iki sınıflandırıcının eşit ağırlıklı ortalaması ve yalnız öğrenmede negatif
etiketli kayıtlarla uydurulan 160 ağaçlı Isolation Forest (örneklem üst sınırı
1.024). Amaç, öğrenmede görülmeyen anomali tiplerine karşı normal referansı da
sınamak. Her aday aynı grup ayrımını ve doğrulama F1/AP seçim kuralını kullanır.
Test sonucundan aday veya eşik seçilmez. Doğrulama seçim skorları test başarısı
olarak sunulmaz; az pozitif destek ayrıca gösterilir.

Son karar kuralı (değerlendirme açılmadan sabit): doğrulamada en az 20 pozitif
ve 20 negatif varsa hem precision hem recall ≥ %80 olan noktalar önceliklidir;
bunlar arasında F1, sonra precision/eşik seçilir. Hiçbiri uygun değilse en
yüksek F1'e dönülür ve hedef sağlanmış denmez. Model seçiminde de önce bu
ortak hedef, sonra F1/AP kullanılır. Böylece yalnız yüksek precision uğruna
neredeyse bütün pozitifleri kaçıran bir çalışma noktası başarı gösterilmez.
