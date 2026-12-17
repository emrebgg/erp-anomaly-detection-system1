# Önceden kayıtlı istem karşılaştırması: `v3` ve `erp_roles_1`

Bu dosya, karşılaştırma koşulmadan önce git'e kaydedildi.

## Neden

İkinci LLM denemesinde (`llm_rationales_v4.json`, defterler 903–906) kabul edilen 99 taslağın 10'unda model
tedarikçi kimliğine "alıcı" dedi. Hepsi bölünmüş alım uyarısıydı; motorun gözlem metni "aynı alıcı ve ihtiyaç"
diyor. `erp_audit/rationale.py`, V3'ün paketini, istek gövdesini, JSON şemasını ve doğrulayıcısını değiştirmeden
kullanıyor. Sistem talimatının sonuna yalnız bir paragraf (`ROLE_NOTE`) ekliyor: buyer_id alıcı idare,
supplier_id tedarikçi; rol sözcükleri kayıttaki alana göre kullanılmalı.

**Önceden görülen veri:** Paragraf, 903–906 çıktılarında görülen hataya bakılarak yazıldı. Biçimin bozulmadığını
denemek için yalnız bir duman testi yapıldı: 904/E00061 uyarısında taslak V3'ten geçti ve ek metin kontrolü temiz
çıktı. Başka hiçbir deneme yapılmadı; paragraf bu testten sonra değiştirilmedi.

## Ölçüm

- **Defterler:** 941, 942, 943, 944. Bunlar hiçbir LLM denemesinde, tespit testinde veya eğitimde kullanılmadı
  (931–936 bir sonraki kör tespit testine ayrıldı).
- **Seçim:** her türün ilk 4 uyarısı, uyarı kimliği sırasıyla (`llm_eval.pick`). Seçim yanıtlardan önce ve iki
  istem için aynıdır.
- **Model:** `gemma4:12b-it-q4_K_M`, sıcaklık 0, sabit tohum. Ayarlar V3 isteğiyle aynı.
- **Koşular:** her istem bir kez koşulur.

```
python -m erp_audit.llm_eval --seeds 941 942 943 944 --per 4 --prompt v3          --out llm_prompt_v3_941.json
python -m erp_audit.llm_eval --seeds 941 942 943 944 --per 4 --prompt erp_roles_1 --out llm_prompt_roles_941.json
```

## Karar kuralı (sonuç görülmeden yazıldı)

- **Birincil ölçüt:** kabul edilen taslaklardaki rol uyarısı sayısı (`supplier_called_buyer` +
  `buyer_called_supplier`). `erp_roles_1`, `v3`'ten kesin olarak az olmalı.
- **Koruma ölçütü:** V3 doğrulayıcısından geçen taslak sayısında `erp_roles_1`, `v3`'ün en çok 3 altında olabilir.
- **Ek kontrol:** diğer metin uyarıları (çekincesiz ağır ifade, bilinmeyen kayıt) `erp_roles_1`'de `v3`'ten fazla
  olmamalı.

Üçü de tutarsa ekranın varsayılan istemi (`DEFAULT_PROMPT`) `erp_roles_1` olur; tutmazsa `v3` kalır. Sonuç her iki
durumda da yayımlanır. Koşudan sonra paragraf, seçim veya ölçütler değiştirilmez. Başka bir istem denenirse
yeni, hiç kullanılmamış defterlerle ve yeni bir protokolle ölçülür.

**Sınır.** Rol uyarısı, `prose_lint`'in sözcük temelli kontrolüdür; anlam doğrulaması değildir. Ölçüt, aynı
kontrolün iki istemde nasıl sonuç verdiğini karşılaştırır.
