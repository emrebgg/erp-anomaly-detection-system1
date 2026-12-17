# Ön kayıt · Doğrudan temin dosya uyarıları taze kör testi (defterler 931–936)

Yazıldığı an: 16 Aralık 2026. Bu dosya koşudan **önce** commit edilip push edildi. Koşu, bu commit'in kimliğiyle
`python -m erp_audit.benchmark_procedure fresh <commit>` komutuyla bir kez yapılır; komut ikinci koşuyu reddeder.

## Neyi ölçer

Aktif 22/d ve 22/f siparişleri için iki yeni uyarı türü (`erp_audit/procedure.py`). İkisi de tek vaka kural
motorunun var olan kontrolüyle teyit edilir ve aynı resmî kaynağa bağlanır (`TR-DT-4`, Doğrudan Temin Yöntemiyle
Yapılacak Alımlara İlişkin Tebliğ m.4):

- **Doğrudan temin belgesi eksik** (`direct_documents`): dosya tam bildirilmiş, onay veya piyasa fiyat araştırması
  referansı boş. Motor kontrolü `direct_documents`.
- **Onaydan önce fiyat araştırması** (`approval_sequence`): iki tarih de var ve fiyat araştırması onaydan önce.
  Motor kontrolü `approval_research_sequence`.

Kural adayı yalnız motor `review_candidate` dönerse uyarı olur. Kurallar motorun var olan kontrollerinden alındı;
hiçbir defterde ayarlanmadı. Eğitim ve geliştirme defterlerinde (101–108, 501–502) bir kez ölçüldü
(`procedure_dev.json`: 120 DP / 0 YP / 0 KÇ; 60 eksik dosya ve 60 aynı gün kaydı motorca geri tutuldu; 120 uyarının
120'si tarih kapılı mevzuat paketine hazır).

Uyarı boru hattı (`detect.py`, `synth.py`, `duplicates.py`, `legal_supplement.py`) değişmedi. 901–906 ve 911–916
defterlerinde bu türlerden aday yoktur (üreteç bütün referansları doldurur ve tarih yazmaz), dolayısıyla önceki
kör test ve kilitli test özetleri aynıdır.

## Dondurulan sistem

| Dosya | SHA-256 |
|---|---|
| `erp_audit/procedure.py` | `bfc789470dbbbc4b28539586a9a62b61fbb6bf9befa557d4677d031149f38631` |
| `erp_audit/synth_procedure.py` | `ff0d3f42c163c9c4667d92ca806c00d2677fa99082c1abe5561c72a40f6b1589` |
| `erp_audit/synth.py` | `a1252343fb20e429358908e5a535dfb0f3eac57caa3f313e7021fbbcdb9e1e51` |
| `erp_audit/benchmark_procedure.py` | `ea71dbe1c58e89efad168e1d542ab67573f9a3876450fc1bb360b5ce213916ec` |

Kural motoru (`procurement_legal/engine.py`, `medical_controls.py`) ve korpus mühürlüdür; bu çalışmada değişmedi.

## Test seti

- **Defterler:** tohum 931, 932, 933, 934, 935, 936. Bu tohumlar daha önce hiç üretilmedi; kodda, testlerde ve örnek
  defter listesinde geçmiyor (yalnız `FRESH` sabitinde).
- **Etiketler:** `synth_procedure.inject`. Her defterde her türden 6 pozitif. Ayrıca etiketsiz benzer-normaller:
  6 tam bildirilmemiş dosyada boş referans, 6 aynı gün onay/araştırma, 40 olağan tarihli dosya (onay, araştırmadan
  1–10 gün önce). Bunlar geliştiricinin tanımıdır ve sentetiktir.
- **Ölçüler:** tür bazında DP/YP/KÇ, isabet, yakalama; motorca geri tutulan adayların durum dağılımı; enjeksiyonsuz
  defterde aday sayısı (0 olmalı); tarih kapılı mevzuat paketine hazır uyarı sayısı.

## Önceden yazılan beklentiler

Bunlar başarı iddiası değil, sonuçla karşılaştırılacak tahminlerdir. Tutmazsa öyle raporlanır.

- İki türde de isabet ve yakalama %100 (72 DP, 0 YP, 0 KÇ).
- Geri tutulan: 36 eksik dosya (`not_confirmed`, motor kontrol dışı), 36 aynı gün (`insufficient_evidence`).
- Enjeksiyonsuz defterlerde 0 aday; 72 uyarının hepsi tarih kapılı pakete hazır.
- Bir tarih Tebliğ'in doğrulanmış yürürlük aralığının dışına düşerse uyarı geri tutulur ve KÇ sayılır; bu olursa
  olduğu gibi raporlanır.

## Kurallar

1. Tek koşu. Sonuç belgeye, README'ye ve ekrana olduğu gibi yazılır.
2. Koşudan sonra 931–936'ya bakarak kural, enjeksiyon veya üreteç değiştirilmez.
3. Kural türlerinde yüksek isabet, kuralın kendi tanımına ve motora uygun kodlandığını gösterir; gerçek kurum başarısı
   değildir. Asıl bilgi, benzer-normallerin (eksik aktarım, aynı gün) uyarıya dönüşmemesidir.
4. Uyarıların hiçbiri hukuki karar değildir (`legal_validation: false`, `semantic_validation: false`).
