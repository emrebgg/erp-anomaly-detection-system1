# Ortak finans V2: gözlenen işlem geçmişi

## Test öncesi protokol

V1'in SynB2B recall açığını araştırıyoruz. V1 kodu, modelleri, eşikleri ve
sonuçları korunur. V2 ayrı deneydir; otomatik üretim terfisi yoktur.

- Aynı 366.750 eğitim kaydı, örnek ağırlıkları, iki öğrenici ve eğitim bütçesi.
- Aynı kalibrasyon kayıtları ve her kaynakta precision ≥%90 kısıtıyla tek eşik.
  Kalibrasyon daha önce kullanılmıştır; tekrar kullanım geliştirme yanlılığı
  yaratabilir. Son testler yenidir.
- Önceki 159 girdiye 72 sayısal geçmiş/banka/fatura çifti göstergesi ve
  `context_observed` eklenir: toplam 232. Kimlikler yalnız gruplama anahtarıdır.
  Kategori ve ülke kodları modele verilmez; eksiklik göstergeleri verilir.
- FinRCA'da fatura anındaki banka bilgisi doğrulanamadığı için yeni 72 alan
  **NaN**, gözlenme göstergesi 0 kalır. Güncel satıcı kartından geçmiş uydurulmaz.
- CatBoost: 1.000 ağaç, derinlik 6, seed 42; güçlü kontrol HGB: 300 iterasyon.
  Tek eğitim/yöntem, arama yok. Aday testten önce CatBoost olarak seçilir.
- Yeni testler: SynB2B 2026102131–33; FinRCA 2026102121–23. Modeller ve
  eşikler dondurulmadan üretilmez. Tüm yöntem tahminleri etiketleri açmadan kilitlenir.
- Aynı yeni testlerde V1 CatBoost ve V1 HGB de kendi dondurulmuş eşikleriyle
  ölçülür. Böylece eski testteki başarıyla yeni testteki başarı karıştırılmaz.
- Hedef: altı dünyanın her birinde precision ve recall ≥%90. Ayrıca aynı girdili
  HGB karşısında ortalama AP farkı ≥1 yüzde puan ayrı karşılaştırma hedefidir.
  Başarısız hedefler raporda açık kalır.

Bu bir özellik ekleme deneyidir; eğitim algoritması yeniliği veya SOTA iddiası
değildir. Her iki kaynak sentetiktir. FinRCA başlangıç kaydını verir; görev
verilen vaka üzerinde geriye dönük tutarsızlık tespitidir. Bütün defteri tarama,
gerçek şirket başarısı, erken uyarı, hukuki ihlal veya nedensel kök neden kanıtı değildir.

## Yeniden üretim

Ham kaynaklar ve eski dondurulmuş deney çıktıları yerel olarak gereklidir.

```powershell
.venv/Scripts/python.exe -X utf8 -m joint_finance_v2.pipeline prepare
.venv/Scripts/python.exe -X utf8 -m joint_finance_v2.pipeline train
.venv/Scripts/python.exe -X utf8 -m joint_finance_v2.pipeline generate
.venv/Scripts/python.exe -X utf8 -m joint_finance_v2.pipeline predict
.venv/Scripts/python.exe -X utf8 -m joint_finance_v2.pipeline evaluate
.venv/Scripts/python.exe -X utf8 -m joint_finance_v2.pipeline verify
```
