# Ön kayıt · ERP denetimi taze kör testi (defterler 911–916)

Yazıldığı an: 16 Aralık 2026. Bu dosya, koşudan **önce** commit edilip push edildi; git geçmişindeki
zaman damgası koşudan öncedir.

## Neden

901–906 kilitli testinin etiketleri ilk koşuda görüldü. v2 ve v3 bu bilgiyle yapılmış düzeltmelerdir, bu yüzden
tam kör değildir. Bu test, hiçbir değişikliğin görmediği yeni defterlerde boru hattını bir kez ölçer.

## Dondurulan sistem

| Parça | Özet (SHA-256) |
|---|---|
| Eşleştirici modeli `erp_audit/model/dup_lgbm.txt` | `fc9e6edfaff3f59932e8d05d4f2dd04e9cf7621d117063a600c27cbdab72150e` |
| Eşik | 0,30 (yalnız eğitim defterlerinde, defter-dışı F1 kuralıyla seçildi) |
| `synth.py` | `ab76c0d58a290a4be7fb04470e9a87bdaa6bac536f51d728a83ce381ee8d7707` |
| `duplicates.py` | `677254e221bcd64733fff96defd9e6f396be4de38e0fee017475ddc9b6e1c229` |
| `detect.py` | `639dd440e069439df386d4d9e6de6484b3a9aa6dfb7fc3b963f7adbe8f487804` |
| `legal_supplement.py` | `2c8ca8317b3e4796ad88215ac673173424f16ae90fb4e381b1943dc62f9654f9` |
| Mevzuat eki `supplement.json` | `dbdb46c03e2c74f2429d647ff3c2975956183103b1910fc40503b3ff38ffe3ad` |
| Ekli korpus `registry_sha256` | `9137c70317edf3e77b4c4f70114bc5b8864b9bc8fd1949dc0b2166996ad77d67` |

`benchmark.py` yalnız `fresh` komutu eklendiği için değişti; ölçüm kodu (`evaluate`) aynıdır.

## Test seti ve ölçüler

- **Defterler:** tohum 911, 912, 913, 914, 915, 916. Bu tohumlar daha önce hiç üretilmedi; kodda, testlerde ve
  örnek defter listesinde geçmiyor.
- **Komut:** `python -m erp_audit.benchmark fresh <commit>`. Komut, sonuç dosyası varsa çalışmayı reddeder.
- **Çıktı:** `fresh_blind_test.json`.
- **Ölçüler:** tür bazında ve toplam DP/YP/KÇ, isabet ve yakalama. Karşılaştırma için yalnız birebir numara
  kuralının mükerrer fatura yakalaması da raporlanır.

## Önceden yazılan beklentiler

Bunlar başarı iddiası değil, sonuçla karşılaştırılacak tahminlerdir. Tutmazsa öyle raporlanır.

- Toplam isabet ≥ %97, toplam yakalama ≥ %95.
- Mükerrer fatura yakalaması ≥ %90; yalnız birebir numara kuralı ≤ %35.
- Kural türlerinde (fazla ödeme, kabulden önce ödeme, bölünmüş alım, 22/d limiti) isabet ve yakalama ≥ %98.

## Kurallar

1. Tek koşu. Sonuç ne olursa olsun olduğu gibi raporlanır: belge, README ve ekran kartı.
2. Koşudan sonra 911–916'ya bakarak model, eşik, kural veya üreteç değiştirilmez.
3. Sonraki bir değişiklik ancak yeni ve önceden kaydedilmiş bir tohum setiyle ölçülebilir.
4. Etiketler üretecin enjeksiyon kaydıdır, geliştirici tanımlıdır. Sonuç sentetik veride ölçülür; gerçek kurum
   başarısı veya hukuki doğruluk iddiası değildir (`legal_validation: false`).
