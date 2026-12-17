# Ön kayıt · v5 taze kör testi (defterler 931–936)

Yazıldığı an: 17 Aralık 2026. Bu dosya koşudan **önce** commit edilip push edildi.

## Neden

v5 yedinci bir anomali türü ekler: **piyasa fiyat araştırması onay belgesinden önce tarihli.**

- **Dayanak:** DT Yönetmeliği m.4/2, onay belgesi düzenlenir ve ardından piyasa fiyat araştırması yapılır.
  Motorun `approval_research_sequence` kontrolü bunu teyit eder ve hüküm TR-DT-4'e bağlanır.
- **Önceki durum:** motor bu kontrolü zaten içeriyordu. Üreteç iki tarihi hep boş bıraktığı için kontrol hiç
  çalışmıyordu.
- **Üreteç v3:**
  - Kendi rastgele akışıyla bütün 22/d siparişlerine onay tarihi (siparişten 2–20 gün önce) ve fiyat araştırması
    tarihi (onaydan sonra, en geç sipariş günü) yazar.
  - Enjekte edilen dosyalarda (her iki referansı da olan etkin dosyaların %1,2'si) araştırma, onaydan 1–7 gün önce
    tarihlidir.
  - Aynı sayıda yanıltıcı örnekte iki tarih aynı gündür. Saat olmadan sıra belirlenemediği için motor bunlarda
    çekimser kalır (`insufficient_evidence`).
- **Aday kuralı:** araştırma ≤ onay olan her etkin doğrudan temin dosyası adaydır. Karar motordadır.

## Koşudan önce bilinenler (açıklama)

- **Eğitim ve geliştirme defterleri (101–108, 501–502):** yeni türde 157 doğru, 0 yanlış uyarı, 0 kaçırma.
  101 ve 501'de bütün aynı gün dosyaları (15 ve 16) motorca `insufficient_evidence` ile dışlandı.
- **Gerilemesizlik kontrolü:** v5 kodu, test takımında 901–906, 911–916 ve 921–926 üzerinde yeniden koşuldu.
  - Eski altı türün yayımlanmış sonuçları her üç sette birebir aynı çıktı (`_same_on_published_types`).
  - Bu testler yeni türün o setlerdeki sonucunu da hesapladı, ama sonuç yazdırılmadı ve bakılmadı.
  - Yine de bu setler yeni tür için kör sayılmaz. Yeni türün kör ölçümü bu testtir.
- **Örnek defterler değişti:** üreteç v3, 901–906 dahil bütün defterlere tarih ekledi. Ekrandaki örnek defterlere
  verilmiş denetçi kararları, defter özeti değiştiği için yeni defterlerle eşleşmez.
- **Beklenti:** yeni tür kurala dayalıdır, motor da aynı alanları okur. %100 beklenir ve bu, zor bir tespit
  başarısı değildir. Testin değeri şunu göstermesidir: aynı gün yanıltıcı örnekleri hiç görülmemiş defterlerde de
  uyarıya dönüşmüyor ve eski türler dördüncü bir taze sette de aynı düzeyde kalıyor.

## Dondurulan sistem

| Parça | Özet (SHA-256, depodaki LF baytları) |
|---|---|
| Eşleştirici modeli | `fc9e6edfaff3f59932e8d05d4f2dd04e9cf7621d117063a600c27cbdab72150e` (değişmedi) |
| Eşik | 0,30 (değişmedi) |
| `synth.py` (üreteç v3) | `c0faeedc88735a841c98b18e56cf9aae55276541d7b4ede0f329661d5df89851` |
| `duplicates.py` | `fc968eac3b942ff080da10e68f0de3fb8d04df8991b10a8497103881c1ab536e` (değişmedi) |
| `detect.py` | `b16b8b7e7ee0bcc812cfc2c7f86f5fcfe3d2a6792d1da9522227a6d1ba894418` |
| `legal_supplement.py` | `2c8ca8317b3e4796ad88215ac673173424f16ae90fb4e381b1943dc62f9654f9` (değişmedi) |
| Ekli korpus `registry_sha256` | `9137c70317edf3e77b4c4f70114bc5b8864b9bc8fd1949dc0b2166996ad77d67` (değişmedi) |

`benchmark.py` yalnız `fresh-v5` komutu eklendiği için değişti; ölçüm kodu (`evaluate`) aynıdır. Motor ve korpus
dosyalarına dokunulmadı.

## Test seti ve ölçüler

- **Defterler:** tohum 931, 932, 933, 934, 935, 936. Bu tohumlar daha önce hiç üretilmedi; kodda, testlerde,
  örnek defter listesinde ve LLM denemelerinde geçmiyor.
- **Komut:** `python -m erp_audit.benchmark fresh-v5 <commit>`. Komut, sonuç dosyası varsa çalışmayı reddeder.
- **Çıktı:** `fresh_blind_test_v5.json`.
- **Ölçüler:** yedi türün her biri ve toplam için DP/YP/KÇ, isabet ve yakalama. Ayrıca yalnız birebir numara
  kuralı ve motorun ham bölünme sezgisi.

## Önceden yazılan beklentiler

- Toplam isabet ≥ %97, toplam yakalama ≥ %95.
- Mükerrer fatura yakalaması ≥ %90; yalnız birebir numara kuralı ≤ %35.
- Kural türleri (fazla ödeme, kabulden önce ödeme, bölünmüş alım, 22/d limiti, eksik 22/d belgesi, onaydan önce
  fiyat araştırması): isabet ve yakalama ≥ %98.
- Yeni türde aynı gün yanıltıcı örneklerinden hiçbiri uyarıya dönüşmez (YP = 0).

## Kurallar

1. Tek koşu. Sonuç ne olursa olsun olduğu gibi raporlanır.
2. Koşudan sonra 931–936'ya bakarak model, eşik, kural veya üreteç değiştirilmez.
3. Etiketler üretecin enjeksiyon kaydıdır. Sonuç sentetik veride ölçülür; gerçek kurum başarısı veya hukuki
   doğruluk iddiası değildir (`legal_validation: false`).
