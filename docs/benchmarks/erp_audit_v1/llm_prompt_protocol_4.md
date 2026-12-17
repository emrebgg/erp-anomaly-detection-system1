# Önceden kayıtlı istem karşılaştırması 4: `erp_roles_1` ve `erp_roles_2` (tekrar)

Bu dosya, karşılaştırma koşulmadan önce git'e kaydedildi.

## Neden

Üçüncü karşılaştırma (`llm_prompt_protocol_3.md`, 951–954) sonuçsuz kaldı. `erp_roles_2` koşusu yarıda kesilip
baştan tekrarlandı ve tekrarın başında yerel model yüklenmediği için 14 deneme modele hiç ulaşamadı. Önceden
yazılan kural tutmadı ve varsayılan `erp_roles_1` kaldı.

Aynı iki istem, aynı kuralla, yeni defterlerde yeniden ölçülüyor. Kurala bir altyapı maddesi eklendi.

**Önceden görülen veri.** 951–954 sonuçları görüldü: modele ulaşan denemelerde `erp_roles_2` daha çok taslak
geçirdi ve `prose_text` reddi 0'dı. Bu bilgi bu karşılaştırmanın beklentisini etkiler; bu yüzden ölçüm yalnız hiç
kullanılmamış defterlerde yapılır. İstemler, seçim ve kontrol değiştirilmedi.

## Sabitlenen dosyalar (LF baytları, SHA-256)

| Dosya | Özet |
|---|---|
| `erp_audit/rationale.py` (değişmedi) | `86d0a4698a8f4fd91f67387c33492b4a5c0887280dba7ff2829c162105e01ef7` |
| `erp_audit/prose_lint.py` (değişmedi) | `a892adfd3e4bb79c36ba5624badaf5ad0e0f999d8f4ca25bbf2f1965879d22e2` |
| `erp_audit/llm_eval.py` (altyapı yeniden denemesi eklendi) | `f272188747a54506cb38f38a5d822f25a2c382295714ec09af43a4be56480af7` |

## Ölçüm

- **Defterler:** 955, 956, 957, 958. Hiçbir denemede, tespit testinde veya eğitimde kullanılmadı.
- **Seçim ve model:** her türün ilk 4 uyarısı, yedi tür, `gemma4:12b-it-q4_K_M`, sıcaklık 0.
- **Koşu sırası:**
  1. Koşulardan önce modeli belleğe yüklemek için ayrı bir ısınma çağrısı yapılır. Bu çağrı ölçüme girmez.
  2. Ardından her istem bir kez koşulur.

```
python -m erp_audit.llm_eval --seeds 955 956 957 958 --per 4 --prompt erp_roles_1 --out llm_prompt_roles1_955.json
python -m erp_audit.llm_eval --seeds 955 956 957 958 --per 4 --prompt erp_roles_2 --out llm_prompt_roles2_955.json
```

## Karar kuralı (sonuç görülmeden yazıldı)

**Altyapı maddesi.** Her koşuda modele ulaşamayan deneme sayısı 0 olmalı (`provider_unavailable`,
`provider_error`). `llm_eval` bu durumda yeniden dener; model yine ulaşılamazsa toplu ölçümü durdurur.

- Bir koşu durursa ya da sonuç dosyasında böyle bir deneme kalırsa, o istemin koşusu baştan tekrarlanır.
- Yarım dosya kullanılmaz ve tekrar protokole yazılır.
- İki istem de eksiksiz koşulamazsa karar verilmez ve varsayılan değişmez.

Ölçütler üçüncü karşılaştırmayla aynı:

- **Birincil ölçüt:** V3 doğrulayıcısından geçen taslak sayısında `erp_roles_2`, `erp_roles_1`'den kesin olarak
  fazla olmalı.
- **Koruma ölçütü 1:** kabul edilen taslaklardaki rol uyarısı `erp_roles_2`'de `erp_roles_1`'den fazla olmamalı.
- **Koruma ölçütü 2:** diğer metin uyarıları `erp_roles_2`'de `erp_roles_1`'den fazla olmamalı.

Altyapı maddesi ve üç ölçüt tutarsa `DEFAULT_PROMPT` `erp_roles_2` olur; tutmazsa `erp_roles_1` kalır. Kural,
istemler, seçim ve kontrol koşudan sonra değiştirilmez.

**Sınır.** Üçüncü karşılaştırma, sıcaklık 0'ın ayrı koşularda aynı metni üretmediğini gösterdi: kabul/ret
sonucu aynı kaldı, metin değişti. Bu karşılaştırma da iki tek koşuya dayanır.
