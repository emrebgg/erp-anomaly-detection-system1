# Önceden kayıtlı istem karşılaştırması 2: `v3` ve `erp_roles_1`, düzeltilmiş rol kontrolüyle

Bu dosya, karşılaştırma koşulmadan önce git'e kaydedildi.

## Neden

İlk karşılaştırmada (`llm_prompt_protocol.md`, defterler 941–944) önceden yazılan ölçüt tutmadı ve ekranın
varsayılanı `v3` kaldı. Uyarılar okununca durum farklı çıktı: `erp_roles_1`'in 38 rol uyarısının hepsi
`prose_lint`'in yanlış alarmıydı, gerçek rol hatası `v3`'te 12, `erp_roles_1`'de 0 idi.

**Rol kontrolü nasıl değişti.** Eskiden kimliğin 30 karakter önündeki en yakın rol sözcüğü esas alınıyordu.
Şimdi kimliği adlandıran sözcük esas alınıyor:

1. Önce kimliğin hemen ardındaki iyelik veya "-li" ekli rol adı ("TED-1 tedarikçisine", "HASTANE-9 idaresi").
2. O yoksa kimliğin hemen önündeki yalın veya iyelikli rol adı ("aynı alıcı (TED-1", "Tedarikçi TED-1").
3. İlgi bildiren tamlayan ekleri ("kurumun TED-1'e ödemesi") rol sayılmaz.

**Önceden görülen veri ve sınırlar.**

- Kural, şu dört grubun çıktılarına bakılarak yazıldı: `llm_rationales.json`, `llm_rationales_v4.json`,
  `llm_prompt_v3_941.json`, `llm_prompt_roles_941.json`.
- Bu 333 kabul edilmiş taslakta bilinen 23 gerçek hatanın hepsini işaretliyor, başka hiçbir taslağı
  işaretlemiyor. Bu bir geliştirme ölçümüdür.
- "Bilinen gerçek hata" listesi, işaretlenen her taslağın okunması ve kaba bir rol deseniyle taramayla çıkarıldı;
  333 taslağın hepsi tek tek okunmadı.
- **Bilinen sınır:** "HASTANE-9 tedarikçisi" gibi bir isim tamlaması ("HASTANE-9'un tedarikçisi") yanlışlıkla
  kimliğin adı sayılır.

## Sabitlenen dosyalar (LF baytları, SHA-256)

| Dosya | Özet |
|---|---|
| `erp_audit/prose_lint.py` | `a892adfd3e4bb79c36ba5624badaf5ad0e0f999d8f4ca25bbf2f1965879d22e2` |
| `erp_audit/rationale.py` (değişmedi, `ROLE_NOTE` aynı) | `4c2a2ce296f101844d58fa70f72087ca11427ce722b8aadd5920c0019c1c977a` |
| `erp_audit/llm_eval.py` (değişmedi) | `f47e1f4172c51e200fc868b2775d0934d078a7658ada9eb81c96ad69d6bc1b67` |

## Ölçüm

- **Defterler:** 945, 946, 947, 948. Bunlar hiçbir denemede, tespit testinde veya eğitimde kullanılmadı.
  931–936 bir sonraki kör tespit testine ayrıldı.
- **Seçim, model ve ayarlar:** ilk karşılaştırmayla aynı (her türün ilk 4 uyarısı, `gemma4:12b-it-q4_K_M`,
  sıcaklık 0).
- **Koşular:** her istem bir kez koşulur.

```
python -m erp_audit.llm_eval --seeds 945 946 947 948 --per 4 --prompt v3          --out llm_prompt_v3_945.json
python -m erp_audit.llm_eval --seeds 945 946 947 948 --per 4 --prompt erp_roles_1 --out llm_prompt_roles_945.json
```

## Karar kuralı (sonuç görülmeden yazıldı; ilk protokolle aynı)

- **Birincil ölçüt:** kabul edilen taslaklardaki rol uyarısı sayısı (yukarıdaki sabitlenmiş `prose_lint`).
  `erp_roles_1`, `v3`'ten kesin olarak az olmalı.
- **Koruma ölçütü:** V3 doğrulayıcısından geçen taslak sayısında `erp_roles_1`, `v3`'ün en çok 3 altında olabilir.
- **Ek kontrol:** diğer metin uyarıları `erp_roles_1`'de `v3`'ten fazla olmamalı.

Üçü de tutarsa `DEFAULT_PROMPT` `erp_roles_1` olur; tutmazsa `v3` kalır. Her rol uyarısı koşudan sonra elle
okunur ve doğru/yanlış alarm olarak raporlanır, ama bu okuma kararı değiştirmez. Kural, paragraf, seçim ve
`prose_lint` koşudan sonra değiştirilmez.

## Sonuç (koşudan sonra eklendi; yukarıdaki metin değiştirilmedi)

| İstem | Deneme | V3'ten geçen | Rol uyarısı | Diğer uyarı | Okumada gerçek rol hatası |
|---|---:|---:|---:|---:|---:|
| `v3` | 108 | 99 | 8 | 0 | 8 |
| `erp_roles_1` | 108 | 96 | 0 | 0 | 0 |

**Karar: ölçütler tuttu.** Birincil ölçütte 8 > 0. Koruma ölçütü tuttu (96 ≥ 99 − 3, tam sınırda). Diğer uyarı
0 ≤ 0. `DEFAULT_PROMPT` artık `erp_roles_1`.

- **Okuma:** `v3`'teki 8 uyarının 8'i gerçek hata: "Aynı alıcı (TED-…)", hepsi bölünmüş alım. Kaba rol deseni
  taraması da aynı 8'i buluyor; `erp_roles_1`'de 0.
- **Bedel:** `erp_roles_1`'de 5 `prose_text` reddi var: 4 benzer numaralı mükerrer, 1 bölünmüş alım. `v3`'te bu
  ret hiç yok. Sıcaklık 0 ve sabit tohumla biri (945/E00004) yeniden üretildi; bu ölçüme eklenmedi. Nedeni şu:
  model iki tarafı da adlandırdığı için olgu özeti şemanın 500 karakter sınırına çarpıyor, cümle ortasında
  kesiliyor ve nokta ile bitmediği için reddediliyor. Geçen taslak sayısındaki 3'lük düşüşü bu açıklıyor.
- **Sonraki istem için:** kısa özet istemek bu kaybı giderebilir. Denenirse yine yeni defterlerde, yeni bir
  protokolle ölçülmeli.
