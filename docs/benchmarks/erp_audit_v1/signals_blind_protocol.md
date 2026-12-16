# Ön kayıt · İnceleme işaretleri taze kör testi (defterler 921–926)

Yazıldığı an: 16 Aralık 2026. Bu dosya koşudan **önce** commit edilip push edildi. Koşu, bu commit'in kimliğiyle
`python -m erp_audit.benchmark_signals fresh <commit>` komutuyla bir kez yapılır; komut ikinci koşuyu reddeder.

## Neyi ölçer

Uyarı listesinden ayrı tutulan üç inceleme işareti (`erp_audit/signals.py`):

- siparişten önce tarihli fatura,
- siparişsiz faturaya ödeme,
- aynı banka referansıyla farklı faturalara ödeme.

Kurallar ERP mantığından yazıldı; hiçbir defterde ayarlanmadı. Eğitim ve geliştirme defterlerinde (101–108,
501–502) bir kez ölçüldü (`signals_dev.json`). Uyarı boru hattı (`detect.py`, `synth.py`, `duplicates.py`)
değişmedi; 911–916 kör testinin özetleri aynıdır.

## Dondurulan sistem

| Dosya | SHA-256 |
|---|---|
| `erp_audit/signals.py` | `cde3c6a9e7f6ec92cb3f4294d257de1630fa5e771183ef6b50003ba22be250cd` |
| `erp_audit/synth_signals.py` | `c1b624c6591e7f54e8d34c9af9bd6182cefbb456f7c812da2ad4eed67f340bbd` |
| `erp_audit/synth.py` | `a1252343fb20e429358908e5a535dfb0f3eac57caa3f313e7021fbbcdb9e1e51` |
| `erp_audit/detect.py` | `639dd440e069439df386d4d9e6de6484b3a9aa6dfb7fc3b963f7adbe8f487804` |

`benchmark_signals.py` yalnız ölçüm betiğidir; özeti rapora yazılır.

## Test seti

- **Defterler:** tohum 921, 922, 923, 924, 925, 926. Bu tohumlar daha önce hiç üretilmedi; kodda, testlerde ve örnek
  defter listesinde geçmiyor (yalnız `FRESH` sabitinde).
- **Etiketler:** `synth_signals.inject`. Her defterde her türden 8 enjeksiyon yapılır. Bunlar geliştiricinin
  tanımıdır ve sentetiktir.
- **Ölçüler:** tür bazında DP/YP/KÇ, isabet ve yakalama. Var olan uyarı etiketlerine denk gelen işaretler YP değil,
  `overlap_existing_labels` olarak ayrıca sayılır.

## Önceden yazılan beklentiler

Bunlar başarı iddiası değil, sonuçla karşılaştırılacak tahminlerdir. Tutmazsa öyle raporlanır.

- Üç türde de yakalama %100.
- Siparişsiz faturaya ödeme ve aynı banka referansı: isabet %100.
- Siparişten önce tarihli fatura: isabet %60–%90 arası. Üreteçteki benzer-normal kayıtlar YP olarak sayılır: 1 Ocak
  hizmet faturaları ve 2 Ocak'ta kaydedilen çerçeve siparişleri. Geliştirme ölçümünde isabet %74,8 idi.

## Kurallar

1. Tek koşu. Sonuç belgeye, README'ye ve ekrana olduğu gibi yazılır.
2. Koşudan sonra 921–926'ya bakarak kural, enjeksiyon veya üreteç değiştirilmez.
3. Kural türlerinde yüksek isabet, kuralın kendi tanımına uygun kodlandığını gösterir; gerçek kurum başarısı değildir.
   Ölçümün asıl bilgisi, benzer-normal kayıtlardan gelen yanlış işaret oranıdır.
4. Bu işaretlerin hiçbiri hukuki karar değildir (`legal_validation: false`). Siparişten önce tarihli fatura için
  mevzuat bağı kurulmaz.
