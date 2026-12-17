# Ön kayıt · v4 taze kör testi (defterler 921–926)

Yazıldığı an: 17 Aralık 2026. Bu dosya koşudan **önce** commit edilip push edildi.

## Neden

v4 altıncı bir anomali türü ekler: **tam olduğu bildirilen 22/d dosyasında onay belgesi veya piyasa fiyat
araştırması referansı eksik.** Motorun `direct_documents` kontrolü bunu teyit eder ve dayanağı DT Yönetmeliği
m.4 (TR-DT-4) olur. Üreteç (v2) bu eksikliği ayrı bir rastgele sayı akışıyla yerleştirir. Ayrıca aynı sayıda
yanıltıcı örnek ekler: bunlarda da referans eksiktir, ancak belge aktarımının tam olmadığı bildirilmiştir.

## Koşudan önce bilinenler (açıklama)

- **Eğitim ve geliştirme defterleri (101–108, 501–502):** yeni türde 161 doğru, 0 yanlış uyarı, 0 kaçırma.
  Yanıltıcı örneklerin hepsi motorca dışlandı.
- **Gerilemesizlik kontrolü:** v4 kodu 901–906 ve 911–916'da yeniden koşuldu.
  - Eski beş türün sonuçları yayımlanan dosyalarla birebir aynı çıktı.
  - Bu kontrol sırasında yeni türün bu setlerdeki sonucu da görüldü: 98/0/0 ve 97/0/0.
  - Bu yüzden yeni tür için bu iki set kör değildir. Yeni türün kör ölçümü bu testtir.
- **Beklenti:** yeni tür kurala dayalıdır, motor da aynı alanları okur. %100 beklenir ve bu, zor bir tespit
  başarısı değildir. Testin değeri şunu göstermesidir: yanıltıcı örnekler hiç görülmemiş defterlerde de
  uyarıya dönüşmüyor ve eski türler yeni defterlerde de önceki düzeyde kalıyor.

## Dondurulan sistem

| Parça | Özet (SHA-256, depodaki LF baytları) |
|---|---|
| Eşleştirici modeli | `fc9e6edfaff3f59932e8d05d4f2dd04e9cf7621d117063a600c27cbdab72150e` (değişmedi) |
| Eşik | 0,30 (değişmedi) |
| `synth.py` (üreteç v2) | `6f0381c3e7c962fa68e8bb41e7fd4d78903f771cff8c640b9f2578d2c239a357` |
| `duplicates.py` | `fc968eac3b942ff080da10e68f0de3fb8d04df8991b10a8497103881c1ab536e` (değişmedi) |
| `detect.py` | `cd57c1676e38eb6723eae11d87dfeffd81ddcef3af43544f3324aac74895fa1d` |
| `legal_supplement.py` | `2c8ca8317b3e4796ad88215ac673173424f16ae90fb4e381b1943dc62f9654f9` (değişmedi) |
| Ekli korpus `registry_sha256` | `9137c70317edf3e77b4c4f70114bc5b8864b9bc8fd1949dc0b2166996ad77d67` (değişmedi) |

`benchmark.py` yalnız `fresh-v4` komutu eklendiği için değişti; ölçüm kodu (`evaluate`) aynıdır.

## Test seti ve ölçüler

- **Defterler:** tohum 921, 922, 923, 924, 925, 926. Bu tohumlar daha önce hiç üretilmedi; kodda, testlerde ve
  örnek defter listesinde geçmiyor.
- **Komut:** `python -m erp_audit.benchmark fresh-v4 <commit>`. Komut, sonuç dosyası varsa çalışmayı reddeder.
- **Çıktı:** `fresh_blind_test_v4.json`.
- **Ölçüler:** altı türün her biri ve toplam için DP/YP/KÇ, isabet ve yakalama. Ayrıca yalnız birebir numara
  kuralı ve motorun ham bölünme sezgisi.

## Önceden yazılan beklentiler

- Toplam isabet ≥ %97, toplam yakalama ≥ %95.
- Mükerrer fatura yakalaması ≥ %90; yalnız birebir numara kuralı ≤ %35.
- Kural türleri (fazla ödeme, kabulden önce ödeme, bölünmüş alım, 22/d limiti, eksik 22/d belgesi): isabet ve
  yakalama ≥ %98.
- Yeni türde yanıltıcı örneklerden hiçbiri uyarıya dönüşmez (YP = 0).

## Kurallar

1. Tek koşu. Sonuç ne olursa olsun olduğu gibi raporlanır.
2. Koşudan sonra 921–926'ya bakarak model, eşik, kural veya üreteç değiştirilmez.
3. Etiketler üretecin enjeksiyon kaydıdır. Sonuç sentetik veride ölçülür; gerçek kurum başarısı veya hukuki
   doğruluk iddiası değildir (`legal_validation: false`).
