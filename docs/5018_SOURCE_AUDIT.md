# 5018 m.33 için kaynak ve değişiklik bağlantısı denetimi

2 Kasım 2026. Bu dosya yeni kaynak araştırmasıdır; eski korpus veya deney sonuçları değiştirilmedi. **2005 değişiklik bağlantısı doğrulandı; 2026 güncellik zinciri tamamlanmadı.** Bu nedenle madde yeni bir LLM dayanağı olarak etkinleştirilmedi.

## Doğrulanan parça

TBMM'nin ilk kabul metnindeki 33. madde birinci fıkrasının ilk cümlesi, 5436 sayılı Kanun'un 10/a-9 hükmündeki son cümle değişikliğiyle birleştirildi. Elde edilen harf dizisi, mevcut HMB nüshasındaki birinci fıkra ile karşılaştırıldı. Metindeki değişiklik notu ayrıca ayrıldı; PDF çıkarıcısının Türkçe kelimelerin içine koyduğu boşluklar karşılaştırmada yok sayıldı. Harf, sayı ve noktalama değiştirilmedi. Bu bir metin eşleştirmesidir; bütün mevzuatın anlamsal/hukuki doğrulaması değildir. [TBMM ilk kabul metni](https://cdn.tbmm.gov.tr/KKBSPublicFile/D22/Y2/T1/KanunMetni/e8ca123e-02ca-4e98-abaa-3c565acb3261.html), [resmî kurumda sunulan 5436 nüshası](https://www.ab.gov.tr/files/_files/Strateji_Gelistirme_Dairesi/Mevzuat/Kamu_Mali_Yonetimi_Mevzuati/5436_sayili_kanun.pdf).

5436'nın yürürlük hükmünde 10/a için özel listede 19, 20, 23 ve 24 numaralı bentler var. Seçilen 9 numaralı bent bu listede değil; 18/f'deki diğer hükümler kuralı 1 Ocak 2006 tarihini gösteriyor. Bu çıkarım yalnız incelenen değişiklik bendiyle sınırlı; kanunun bütün hükümlerine aynı tarih atanmadı. [5436, 4. ve 16. PDF sayfaları](https://www.ab.gov.tr/files/_files/Strateji_Gelistirme_Dairesi/Mevzuat/Kamu_Mali_Yonetimi_Mevzuati/5436_sayili_kanun.pdf).

Mevcut HMB nüshasının 20. sayfasındaki fıkra ile boşluksuz harf dizisi eşleşti. Aynı sayfadaki sonraki fıkraların 2018 notları, ilk fıkranın değişiklik bağlantısıyla karıştırılmadı. Üç ilgili PDF sayfası görsel olarak da incelendi. URL'deki `2024/07` yolu belgenin bütün hükümlerinin o tarihte doğrulandığına veya bugüne kadar değişmediğine dair kanıt sayılmadı. [HMB'de sunulan nüsha](https://ms.hmb.gov.tr/uploads/sites/23/2024/07/KAMU-MALI-YONETIMI-VE-KONTROL-KANUNU-1.pdf).

## Açık kalan parça

Güncel konsolide PDF ve Resmî Gazete'nin ilgili arşiv adresine bu ortamda yapılan doğrudan erişimler bağlantı hatası verdi; tarayıcı arama aracı da zaman aşımı bildirdi. Ticari bir mevzuat sitesindeki metin, ulaşılamayan resmî zincirin yerine konmadı. İlk kabul metni ve eski nüshanın eşleşmesi, sonradan başka değişiklik yapılmadığını tek başına göstermez.

Makine kaydında `historical_amendment_edge_verified=true`, `complete_amendment_chain_verified=false`, `current_2026_status=not_established`, `verified_through=null` ve `llm_source_promotion_allowed=false` tutuluyor. 2005 öncesindeki bütün yürürlük değişiklikleri ve somut kurumun kapsamı da bu küçük denetimin dışında.

## Dosyalar ve tekrar üretim

[Kaynak dosyaları ve kayıtlar](research/5018_source_audit_2026-11-02/audit.json): TBMM HTML'si, 5436 PDF'si, HMB nüshası, metin parçası, erişim hataları, dosya içerik özetleri ve yeniden hesaplanabilir denetim. Ham dosyalar indirildi; yalnız web arama metninden dosya özeti üretilmedi. İlk hazırlıkta PDF çıkarıcısının kelime içi boşlukları için ayrıştırıcı düzeltildi; kaynak dosyaları yeniden alınarak aynı baytlarla eşleşti ve ancak sonra kayıt kilitlendi.

```powershell
.venv/Scripts/python.exe -m research_tools.audit_5018_sources verify
.venv/Scripts/python.exe -m pytest tests/test_5018_source_audit.py -q
```

Sonraki kaynak sürümünün şartı: resmî konsolide metin veya ilgili tüm sonraki değişikliklerin yeterli delili edinilmeli; seçili hükmün aralığı, yürürlük istisnaları ve bütünlük testleri yeni korpus sürümünde sınanmalı. Mevcut görülmüş deneylerin raporları yeni kaynak eklenmiş gibi yeniden yazılmamalı.
