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

## Tamamlanan yeni test sonuçları

Altı grubun tamamında **precision ve recall ≥%90 hedefi sağlandı**. Karşılaştırma
hedefi olan aynı girdili güçlü HGB'ye ortalama AP üstünlüğü sağlanmadı.
AP, average precision ölçüsüdür; eşik değiştirerek iyileştirilmiş bir test sonucu değildir.

| Yeni grup | Kayıt / pozitif | V2 P / R | V1 P / R, aynı test | HGB P / R |
|---|---:|---:|---:|---:|
| synb2b 2026102131 | 100000 / 1500 | %90.12 / %92.47 | %90.53 / %84.73 | %90.59 / %93.67 |
| synb2b 2026102132 | 100000 / 1500 | %90.44 / %91.40 | %89.79 / %83.80 | %90.03 / %92.67 |
| synb2b 2026102133 | 100000 / 1500 | %90.19 / %92.60 | %90.74 / %84.27 | %90.34 / %93.53 |
| finrca 2026102121 | 2250 / 1500 | %96.48 / %98.73 | %96.66 / %98.53 | %95.98 / %98.67 |
| finrca 2026102122 | 2250 / 1500 | %96.62 / %99.00 | %96.86 / %98.73 | %96.35 / %98.60 |
| finrca 2026102123 | 2250 / 1500 | %96.91 / %98.40 | %96.90 / %98.07 | %96.90 / %98.07 |

Her kaynak için üç test grubunun aritmetik ortalaması:

- **SynB2B:** V2 P %90,25 / R %92,16; aynı kayıtlardaki V1 P %90,35 / R %84,27.
  Recall **+7,89 yüzde puan**. TP 3.792 → 4.147; FN **708 → 353**; FP **405 → 448**.
  Yeni model 380 eski kaçırmayı buldu, önceki modelin bulduğu 25 vakayı kaçırdı:
  **net +355 doğru tespit**. 144 yeni yanlış alarm, 101 kaldırılan yanlış alarm: **net +43**.
- **FinRCA:** V2 P %96,67 / R %98,71; aynı kayıtlardaki V1 P %96,81 / R %98,44.
  TP 4.430 → 4.442; FN 70 → 58; FP 146 → 153.
  18 yeni tespit, 6 kaybedilen tespit: **net +12 doğru tespit**, **net +7 yanlış alarm**.
- **HGB kontrolü:** SynB2B P %90,32 / R %93,29; FinRCA P %96,41 / R %98,44.
  SynB2B'de HGB daha iyi yakalama sağladı. FinRCA'da CatBoost daha yüksek P/R verdi.
  Altı grubun eşit ağırlıklı AP farkı CatBoost−HGB **−0,1652 yüzde puan**.
  Genel üstünlük, istatistiksel anlamlılık veya SOTA iddiası yok.

Bu deneyde yalnızca tek eğitim tohumu kullanıldı. Altı dünya aynı iki üreticinin
farklı rastgele tohumlarıdır; yeni şirket veya yeni veri kaynağı değildir.
FinRCA testlerinde pozitif oranı %66,7, SynB2B'de %1,5. Precision bu taban oranlarına
bağlıdır; gerçek şirketlerde aynı precision beklenebileceği gösterilmiş değildir.
Normal FinRCA vakalarında 153 / 2.250 yanlış alarm vardır (%6,8).

## Model ve doğrulama kaydı

- `joint_catboost`: eşik `0.3519451236340923`; SHA-256 `4d48a6ff9f3e324d8e6dfb3ec8f3df1bc58159caea1bced84f3f7a4b6f97673c`.
- `joint_hgb`: eşik `0.3599485854579891`; SHA-256 `e77e4406577dcd2c7b4478cee68711cd626a94f4d308ac9fdc061154b78c827c`.

Eğitim/kalibrasyonun **11 matrisinde eski 159 girdinin bütün değerleri birebir
aynı** doğrulandı. Sadece yeni 73 sütun eklendi. Plan `2e5347c` yerel Git
kaydıyla eğitimden önce sabitlendi. İlk kayıtta yalnız paket açıklama dosyasının
satır sonu byte'ları Git ile farklıydı; eğitimden önce düzeltildi. İlk kayıt da
`initial_registration_before_lf_correction.json` olarak korunur. Bu bağımsız
bir dış ön kayıt değildir.

Test tahminleri beş yöntem için bütün gruplarda kilitlendikten sonra test
etiketleri okundu. Kaynak, model, özellik ve tahmin hash'leri tekrar doğrulandı.
Sonuç, hata farkları ve hash zinciri [yayımlanan metadatada](benchmarks/joint_finance_v2/publication.json).
Ham veriler ve ağırlıklar Git'e eklenmedi. Önceki deneyler ve üretimdeki SynB2B V3
korunur. V2 ayrı araştırma adayıdır; tüm uygulamanın bütün veri setleri tek modele
dönüştürülmüş değildir.

## Hocaya gösterim: üç dakika

1. `/karsilastirmalar` sayfasında **Satın alma modeli · ek geçmiş bilgisinin etkisi**
   bölümünü açın. İki kaynağın sentetik olduğunu ve FinRCA'nın başlangıç kaydını
   sağladığını belirtin.
2. Aynı yeni testte V1/V2/HGB sütunlarını gösterin. Ana kazanım:
   SynB2B'de 708 kaçırma → 353; yanlış alarmlar 405 → 448. HGB'nin daha yüksek
   SynB2B recall değerini de gösterin.
3. **Ek doğru tespitler → İncele**. Kaynak kayıtlarını, model katkılarını ve
   varsa **Karşılaştırılan geçmiş faturalar** bölümünü açın. Geçmiş referansların
   gerçekten daha önce oluştuğu ve model girdileriyle aynı olduğu doğrulanır.
4. **Ek yanlış alarmlar** ve **Kaybedilen tespitler** filtrelerini gösterin.
   Ardından FinRCA 21'i seçip satın alma/ödeme kaydını inceleyin.

232 katkı native TreeSHAP ile aynı modelden hesaplanır; toplamı modelin ham
skorunu 1e-7 tolerans içinde geri verir. Gözlem cümleleri etiketlerden bağımsızdır.
Katkı, nedensel kök neden veya hukuki ihlal kanıtı değildir. Skor kalibre edilmiş
sahtecilik olasılığı olarak sunulmaz. LLM kullanılmaz.

API: `GET /api/research/joint-finance-v2`, `/cases`,
`/explanation/{cohort}/{case_id}`. İnceleme arayüzü kayıtları değiştirmez veya model eğitmez.

## Sonraki araştırma

Mevcut test artık görüldü; burada eşik/model ayarı yapılmaz. Sonraki sürümde
HGB'nin SynB2B avantajını geliştirme verisinde incelemek, hesap/ağ bağlamı için
ablation yapmak ve çoklu eğitim tohumuyla değişkenliği ölçmek gerekir.
Gerçek etiketli satın alma doğrulaması hâlâ açık ihtiyaçtır. Yeni denemede yeni
protokol ve yeni test grupları kullanılmalıdır.

Birincil veri kaynağı: [FinRCA-AI-Bench, sabit sürüm](https://github.com/PratikGhawate/FinRCA-AI-Bench/tree/76c93ec32536e29826e2ab9e68b58e0351410bc7).

## Uygulama doğrulaması

- İlgili yerel Python testleri: **44 geçti**; V2 etiket izolasyonu, zaman sırası,
  geçmiş referans doğrulaması, metadata zinciri, native SHAP ve yanlış alarm/kayıp filtreleri dahil.
- Gerçek Edge tarayıcısı: altı grup ve sabit model/eşik, her iki kaynakta 232 katkı,
  yanlış model metadata'sında sonuçları gizleme, mobil taşma kontrolü başarılı.
- Web derlemesi başarılı; lint yalnız üç önceden mevcut Fast Refresh uyarısı verdi.
- Ücretsiz OpenCode DeepSeek: ilk kapsamlı kaynak incelemesi 120 saniyede zaman
  aşımına uğradı; tamamlanmış inceleme sayılmadı. İkinci, yalnız sabit sürüm README'sini
  okuyan dar görev tamamlandı. Bulgular yerel sabit birincil kaynakla tekrar doğrulandı.
  Dış çalışana özel kod veya model dosyası verilmedi. Çalışanın görevi veri kaynağı
  kapsamını incelemekti; model başarısının ölçümü burada çalıştırılan testlerden gelir.
