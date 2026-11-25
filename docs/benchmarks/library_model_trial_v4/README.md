# Model geliştirme deneyi V4 kanıtları

[Plan](../../LIBRARY_MODEL_TRIAL_PROTOCOL_V4.md) · [Sonuç ve sınırlar](../../LIBRARY_MODEL_TRIAL_V4.md).

- `frozen.json`: Bütün beş kaynakta 70 model/tarif karşılaştırması ve
  doğrulamada dondurulmuş seçimler. Bu anda değerlendirme açılmamıştı.
- `evaluation.json`: Bundan sonra yapılan ayrı değerlendirme. Önceki/yeni
  seçilmiş adaylar, bütün hata sayıları, AP ve diğer oranlar; gerilemeler dahil.
- `python.xml`: 56 hedefli Python testi geçti; hata/atlama yok.
- `frontend-summary.json`: 69 arayüz testi, lint, tür kontrolü ve derleme.
- `source-browser.json`: Gerçek uygulamada 50 bağımsız oran hesabı, canlı
  raporla beş eski modelin birebir hata sayısı, 70 adayın altı görünür
  tablosu, üst düğmeyle erişim, JSON indirme, dört genişlik ve değiştirilmiş
  kanıtta eski tablonun gizlenmesi. Yeni analiz/üretim isteği yok.
- `performance-regression.json`: Mevcut beş ölçüm, 20 karar grubu, özgün
  kayıt, gerçek LLM bilgisi, indirmeler ve boş/süren/eski motor durumları
  yeni ekranla da geçti; aktif raporlar aynı kaldı.
- `user-data-preserved.json`: Gerçek kapat/aç sonrası üç kullanıcı dosyası
  ve yedi olayın bütün alanlarının aynı özeti; içerikler yayımlanmaz.
- `git-byte-integrity.json`: Deney aracı, önceden sabit plan ve seçim/sonuç
  dosyalarının Git'te de aynı bayt ve özetlerle korunması.
- `package-*.json`: 8.276 ZIP dosyasının doğrulanması, güncel kaynakla 199
  çalışma/arayüz dosyasının ve sabit deney kanıtının birebir eşleşmesi.
- `portable-browser.json` / `portable-performance.json`: ZIP'ten çıkarılmış
  Python ortamında arşivlenmiş beş kaynaklı deney ve mevcut iki gerçek raporun
  arayüz/kayıt kabulü. Yeni model eğitimi yapıldığı iddiası değildir.
- `completion.json`: Bütün test ve uygulama kanıtları birlikte doğrulandı;
  70 aday karşılaştırmasının 56 eğitilmiş kestirici ve 14 birleşim olduğu
  ayrıca sayıldı. Canlı modeller ve kullanıcı satırları aynı kaldı.
- `external-review.json`: Ücretsiz DeepSeek incelemesinin sabit 1,25 kat
  referans yanlılığı iddiası sayısal karşı örnekle doğrulanmadı; önerilen
  yeniden ölçekleme uygulanmadı. İkinci dar inceleme 180 saniyede boş yanıtla
  zaman aşımına uğradı; başarılı denetim sayılmadı. Ücretli modele geçilmedi.

Asıl modeller ve tekil kaynak tahminleri yerel
`output/research/library-model-trial-v4/` altında kalır. Bu dizin ve
dağıtım paketi kullanıcı kayıtlarını, yerel anahtarları veya pickle
modellerini içermez. ERPsim'in özet ölçümleri kaynakta yapılmış geçmiş
deneydir; lisansı doğrulanmayan kaynak girdisi dağıtılmaz.
