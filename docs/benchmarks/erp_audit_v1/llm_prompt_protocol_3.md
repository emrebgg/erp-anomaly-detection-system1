# Önceden kayıtlı istem karşılaştırması 3: `erp_roles_1` ve `erp_roles_2`

Bu dosya, karşılaştırma koşulmadan önce git'e kaydedildi.

## Neden

İkinci karşılaştırmada (`llm_prompt_protocol_2.md`) `erp_roles_1` rol hatalarını giderdi ve ekranın varsayılan
istemi oldu. Bedeli 5 `prose_text` reddiydi. Model iki tarafı da adlandırdığı için olgu özeti şemanın 500 karakter
sınırına çarpıyor ve cümle ortasında kesiliyordu.

`erp_roles_2`, `erp_roles_1`'e tek bir paragraf (`SHORT_NOTE`) ekler: olgu özeti en fazla üç kısa cümle ve 350
karakter olsun, her cümle nokta ile bitsin, tutar ve tarihler yalnız gerektiğinde ve verilen biçimde yazılsın.
V3 paketi, şeması ve doğrulayıcısı değişmez.

**Önceden görülen veri.** Paragraf, 945–948 çıktılarında görülen kesilmelere bakılarak yazıldı. Bir duman testi
yapıldı: 945/E00004'te (daha önce kesilen taslak) özet 310 karakter oldu ve taslak V3'ten geçti. Başka deneme
yapılmadı; paragraf bu testten sonra değiştirilmedi.

## Sabitlenen dosyalar (LF baytları, SHA-256)

| Dosya | Özet |
|---|---|
| `erp_audit/rationale.py` | `86d0a4698a8f4fd91f67387c33492b4a5c0887280dba7ff2829c162105e01ef7` |
| `erp_audit/prose_lint.py` (değişmedi) | `a892adfd3e4bb79c36ba5624badaf5ad0e0f999d8f4ca25bbf2f1965879d22e2` |
| `erp_audit/llm_eval.py` (değişmedi) | `f47e1f4172c51e200fc868b2775d0934d078a7658ada9eb81c96ad69d6bc1b67` |

## Ölçüm

- **Defterler:** 951, 952, 953, 954. Bunlar hiçbir denemede, tespit testinde veya eğitimde kullanılmadı.
- **Seçim:** her türün ilk 4 uyarısı (`llm_eval.pick`). v5'te yedi tür olduğu için, önceki karşılaştırmalardan
  farklı olarak "onaydan önce fiyat araştırması" da seçime girer.
- **Model:** `gemma4:12b-it-q4_K_M`, sıcaklık 0.
- **Koşular:** her istem bir kez koşulur.

```
python -m erp_audit.llm_eval --seeds 951 952 953 954 --per 4 --prompt erp_roles_1 --out llm_prompt_roles1_951.json
python -m erp_audit.llm_eval --seeds 951 952 953 954 --per 4 --prompt erp_roles_2 --out llm_prompt_roles2_951.json
```

## Karar kuralı (sonuç görülmeden yazıldı)

- **Birincil ölçüt:** V3 doğrulayıcısından geçen taslak sayısında `erp_roles_2`, `erp_roles_1`'den kesin olarak
  fazla olmalı.
- **Koruma ölçütü 1:** kabul edilen taslaklardaki rol uyarısı sayısı (sabitlenmiş `prose_lint`) `erp_roles_2`'de
  `erp_roles_1`'den fazla olmamalı.
- **Koruma ölçütü 2:** diğer metin uyarıları `erp_roles_2`'de `erp_roles_1`'den fazla olmamalı.

Üçü de tutarsa `DEFAULT_PROMPT` `erp_roles_2` olur; tutmazsa `erp_roles_1` kalır. Her rol uyarısı ve her
`prose_text` reddi raporlanır. Kural, paragraflar, seçim ve kontrol koşudan sonra değiştirilmez.

## Sonuç (koşudan sonra eklendi; yukarıdaki metin değiştirilmedi)

**Sonuçsuz. Kural gereği varsayılan `erp_roles_1` kaldı.**

| İstem | Deneme | V3'ten geçen | Modele ulaşamayan | `prose_text` reddi | Rol uyarısı | Diğer uyarı | Ortalama / en uzun özet |
|---|---:|---:|---:|---:|---:|---:|---|
| `erp_roles_1` | 124 | 116 | 0 | 5 | 0 | 0 | 295 / 500 karakter |
| `erp_roles_2` | 124 | 107 | 14 | 0 | 0 | 0 | 244 / 339 karakter |

**Ne oldu.**

- `erp_roles_2` koşusu ilk denemede 60/124'te yarıda kaldı: çalışan oturum kapandı. Kısmi dosya silinmedi, depo
  dışına taşındı ve koşu baştan tekrarlandı.
- Tekrarın başında yerel model henüz yüklenmemişti. İlk 13 uyarı 2 saniyede "model yok"
  (`provider_unavailable`) ile düştü, 14.'sü 97 saniyede zaman aşımına uğradı (`provider_error`). Sonra koşu
  normal devam etti.
- Birincil ölçüt bu yüzden tutmadı: 107, 116'dan fazla değil. Fark istemden değil altyapıdan geliyor. Kural, altyapı hatalarını
  öngörmüyordu; sonradan hatalar çıkarılarak karar verilmedi.

**Yalnız açıklama amaçlı (karar değil).**

- Modele ulaşan 110 denemede `erp_roles_2`'nin 107'si geçti (%97,3); `erp_roles_1`'de 124'te 116 (%93,5).
- `prose_text` reddi 5'ten 0'a indi; en uzun özet 500'den 339 karaktere düştü.
- Bunlar kısa özet paragrafının amaçlandığı gibi çalıştığını düşündürüyor, ama önceden kayıtlı bir sonuç değil.

**Belirlenimcilik bulgusu.**

- Kısmi koşu ile tekrarın ilk 60 uyarısı karşılaştırıldı. Altyapı hatası olmayan 46 uyarının hepsinde kabul/ret
  sonucu aynı çıktı, ama özet metinlerinin yalnız 14'ü birebir aynı.
- Sıcaklık 0 ve sabit tohum, ayrı koşularda aynı metni garanti etmiyor; muhtemelen model yeniden yüklenirken
  GPU hesaplamaları değişiyor.
- Bu, önceki karşılaştırmaların da tek koşuluk ölçümler olduğu ve metin düzeyinde tekrarlanamayabileceği
  anlamına gelir.

**Düzeltme.** `llm_eval` artık modele ulaşılamayan bir denemeyi 20 saniye arayla en çok 5 kez yeniden dener.
Modelin verdiği bir yanıt hiçbir zaman yeniden denenmez. Model yine yanıt vermezse toplu ölçüm durur ve yarım
dosya karar için kullanılmaz (`attempt_with_provider`, test edildi). Kısa özet istemi yeniden denenecekse yeni
bir protokolle, hiç kullanılmamış defterlerde (ör. 955–958) ölçülmeli; kurala altyapı hatası maddesi eklenmeli.
