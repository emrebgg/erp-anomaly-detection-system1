# Ön kayıt taslağı · eşleştirici eşiği 0,30 ile 0,72 kör karşılaştırması (defterler 1201–1240)

Yazıldığı an: 17 Aralık 2026. **Durum: tasarım. Koşulmadı.** 1201–1240 tohumları bu oturumda hiç üretilmedi.
Bu dosya ve koşu kodu (`erp_audit/benchmark_threshold.py`) koşudan önce commit edilir. Koşu ancak bu dosya `main`'e
girdikten sonra ve kullanıcı karar verirse yapılır. Koşulacaksa aşağıdaki özet tablosu koşu anındaki `main` ile
yeniden karşılaştırılır. Bir satır değişmişse önce bu dosya yeni bir commit'le güncellenir, sonra koşulur.

## Neden

- Eşik bugün **0,30**'dur. Kural, eğitim defterlerinde (101–108) defter-dışı F1'i en yüksek yapan eşiktir.
- `calibration.json` (§12) aynı eğrinin düz olduğunu gösterdi: F1, 0,16–0,95 arasında en yüksek değerin
  0,5 puan içinde. Defter-dışı isabeti ≥ %97 olan en düşük eşik **0,72**'dir.
- §12 bu kuralı "daha kararlı" diye önerdi. Bu karşılaştırma, 0,72'ye geçişin kör veride bedelini ve kazancını
  tek koşuda ölçmek için tasarlandı.

## Koşudan önce bilinenler (yalnız eğitim defterleri)

`python -m erp_audit.calibration --stability --write` → `threshold_stability.json`. Defter-dışı skorlar sabit;
eğitim defterleri yerine konarak 2.000 kez yeniden örneklendi. Model yeniden eğitilmedi, test defteri okunmadı.

| Kural | Tam örnekte | Bootstrap %5–%95 | Std. sapma | Tanımsız çekiliş |
|---|---:|---:|---:|---:|
| Arg-max F1 (bugünkü) | 0,30 | 0,07–0,79 | 0,282 | 0 |
| İsabet ≥ %97 olan en düşük eşik | 0,72 | 0,05–0,79 | 0,311 | 586 / 2.000 |
| Düz bölgenin ortası (yalnız bilgi) | 0,56 | 0,30–0,84 | 0,141 | 0 |

- **Kararlılık iddiası desteklenmiyor.** İsabet tabanı kuralı arg-max kuralından daha az değil, biraz daha çok
  oynuyor. Çekilişlerin %29'unda hiçbir eşik %97 isabete ulaşmadığı için kural tanımsız kalıyor. En kararlı kural
  düz bölgenin ortası. Bu karşılaştırmanın kararına girmez; ayrı bir ön kayıt gerektirir.
- **İki eşiğin kararı ayrılan çiftler azdır.** Eğitimde birebir numara dışı çiftlerden yalnız 2'si
  0,30 ≤ skor < 0,72 aralığında (defter 105'te gerçek bir mükerrer, 0,531; defter 108'de bir benzer-normal, 0,714).
  Defter başına yaklaşık 0,25 çift. 40 defterde **yaklaşık 10 ayrışan çift** beklenir.
- **Güç notu.** 10 civarı ayrışan çiftle iki eşik arasındaki gerçek bir farkı istatistik olarak göstermek
  olası değildir. Bu test esas olarak 0,72'nin yakalamayı belirgin düşürüp düşürmediğini denetler. Güven aralığı
  sıfırı içerirse sonuç "fark gösterilemedi" diye yazılır. Kural yine uygulanır.

## Dondurulan sistem (depodaki LF baytları, SHA-256)

| Parça | Özet |
|---|---|
| Eşleştirici modeli `erp_audit/model/dup_lgbm.txt` | `fc9e6edfaff3f59932e8d05d4f2dd04e9cf7621d117063a600c27cbdab72150e` |
| `synth.py` (üreteç v3) | `c0faeedc88735a841c98b18e56cf9aae55276541d7b4ede0f329661d5df89851` |
| `duplicates.py` | `fc968eac3b942ff080da10e68f0de3fb8d04df8991b10a8497103881c1ab536e` |
| `detect.py` | `b16b8b7e7ee0bcc812cfc2c7f86f5fcfe3d2a6792d1da9522227a6d1ba894418` |
| `legal_supplement.py` | `2c8ca8317b3e4796ad88215ac673173424f16ae90fb4e381b1943dc62f9654f9` |
| `benchmark.py` (`evaluate`) | `668542e0c90ee4807cc1758956e9ec7156b1d9d08905a134706566f789260886` |
| Ekli korpus `registry_sha256` | `9137c70317edf3e77b4c4f70114bc5b8864b9bc8fd1949dc0b2166996ad77d67` |
| `benchmark_threshold.py` | koşu kodu; özeti bu dosyanın commit'indeki baytlardır (`git show <commit>:erp_audit/benchmark_threshold.py`) |

## Test seti

- **Defterler:** tohum 1201–1240 (40 defter). Bu tohumlar hiçbir eğitimde, testte, LLM denemesinde, ölçek
  ölçümünde (1001–1026) veya örnek listede kullanılmadı. Kayıt kimliklerinin önekleri 201–240 olur. Bu önekler
  başka hiçbir defterde geçmez.
- 9xx aralığı (961–966 tespit, 971–974 LLM) diğer çalışmalara bırakıldı. Çakışma olmasın diye ayrı aralık seçildi.

## Koşu

```
python -X utf8 -m erp_audit.benchmark_threshold fresh <bu protokolün main'deki commit'i>
```

- Aynı dondurulmuş model, aynı defterler. Üç kol yalnız `Matcher.threshold` ile ayrılır: 0,30, 0,72 ve bilgi için 0,56.
- Komut, `threshold_blind_test.json` varsa çalışmayı reddeder.
- Mükerrer dışındaki türlerin sonuçları üç kolda birebir aynı olmalıdır. Değilse koşu durur ve bu bir hata
  olarak raporlanır.

## Karar kuralı (sonuç görülmeden yazıldı)

Toplamlar 40 defterin mükerrer fatura türü üzerindendir (`duplicate_invoice`; birebir numara + model adayı).

- **0,72'nin kazancı:** 0,30'a göre azalan yanlış pozitif (YP) sayısı.
- **0,72'nin bedeli:** 0,30'a göre artan kaçırma (KÇ) sayısı.
- Eşik **0,72 olur**, ancak şu iki koşul birlikte tutarsa:
  1. Kazanç, bedelden **kesin olarak** büyük olmalı.
  2. 0,72'de mükerrer yakalaması ≥ %90 olmalı.
- Aksi hâlde, eşitlik dahil, **0,30 kalır**. Kanıt olmadan değişiklik yapılmaz.
- **Raporlananlar:**
  - her kolda DP/YP/KÇ, isabet, yakalama ve F1 (toplam ve defter başına),
  - F1(0,72) − F1(0,30) farkı için defter düzeyinde eşli bootstrap %95 aralığı (2.000 çekiliş, tohum 20261217),
  - 0,56 kolu yalnız bilgi içindir.

## Kurallar

1. Tek koşu. Sonuç ne olursa olsun olduğu gibi raporlanır. Kaçırılanlar dahil.
2. Koşudan sonra 1201–1240'a bakarak model, eşik, kural veya üreteç değiştirilmez. 1201–1240 kullanılmış sayılır.
3. Karar 0,72 çıkarsa `erp_audit/model/state.json`'daki eşik ayrı bir commit'le değişir. Eski kör sonuçlar
   (911–916, 921–926, 931–936) 0,30 ile üretilmiş olarak yerinde kalır. Ekranda hangi eşikle üretildikleri yazar.
4. Etiketler üretecin enjeksiyon kaydıdır. Sentetik veride ölçülür. Gerçek kurum başarısı veya hukuki doğruluk
   iddiası değildir (`legal_validation: false`).

## Öneri (bu oturumun görüşü, karar değil)

Eğitim içi kararlılık ölçümü 0,72'ye geçmek için güçlü bir neden göstermiyor. Beklenen ayrışma da 40 defterde ~10
çift. Bu yüzden öneri **0,30'da kalmak**. Kör testi koşmak, tohum harcamaya değecek bir soru varsa anlamlıdır.
Örneğin gerçek veride benzer-normal yanlış alarmlarının pahalı olduğu görülürse koşulabilir.
