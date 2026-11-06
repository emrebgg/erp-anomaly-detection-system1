# Yerel süreç incelemesi · sentetik kanıt

6 Kasım 2026, geliştirme 1.17.0. 50 geçmiş ve iki incelenen sentetik sipariş. 30 öğrenme, 20 ayrı kalibrasyon süreci; üç bulgu: bir ML adayı, bir uzun bekleme adayı, bir çoklu kabul/ödeme eşleştirme belirsizliği. İki aday aynı süreci işaretler. Bağımsız doğruluk, hukuki ihlal veya gerçek kurum başarısı ölçülmedi.

`manifest.json`, 11 dosyanın değişmez özetlerini içerir. Bu açıklama ve manifest kendi kapsamına dahil değildir. `policy/` altındaki dört dosyanın birlikte özeti doğrulayıcıda sabittir; tanınmayan kod çalıştırılmaz. Ana kayıt motoru da sabit kimlikle denetlenir. Makbuzdaki kütüphane sürümleriyle süreç ve model tekrar hesaplanır; LLM çağrılmaz.

`review-result.json` gerçek HTTP yanıtı, `saved-case.json` kaydedilip yeniden açılan sonuç, `surec-model-kayitlari.json` tarayıcıdan indirilen ek modüldür. Bunlar aynı koşudur. Rapor ve iki ekran görüntüsü aynı akışın çıktısıdır. `browser-summary.json` içindeki yerel çıktı yolu yalnız gözlem yeridir; başka bilgisayarda bulunması gerekmez. Önceki başarısız tarayıcı denemeleri bu son başarılı akışın kanıtı sayılmadı; sorunlar [yöntem notunda](../../PROCUREMENT_PROCESS_REVIEW_2026-11-06.md) açıklanır.

```powershell
.\.venv\Scripts\python.exe -m research_tools.verify_procurement_process_receipt docs/benchmarks/procurement_process_v1
```

Yazılım ve makbuz özeti, kaynak verinin gerçekliğini veya hukuki yeterliliği bağımsız doğrulamaz. Kullanıcı deposu bu çalışma için kullanılmadı.
