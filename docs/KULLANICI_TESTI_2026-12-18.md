# Gerçek kullanıcı testi · 18 Aralık 2026

`main` (PR #19–#33 birleşik) üzerinde API (8780) ve web geliştirme sunucusu (5173) açıldı; akış tarayıcıda elle sürüldü.
Yerel model: Ollama `gemma4:12b-it-q4_K_M`. Bu belge yalnız gözlemi yazar; yeni ölçüm iddiası içermez.

## Çalışan akış

| Adım | Sonuç |
|---|---|
| ERP denetimi → örnek defter 901 → Defteri tara | 3,67 sn; 2.171 fatura; 89 uyarı (71 motor teyitli, 18 model adayı); 100 gerçek anomali yakalandı, 1 yanlış uyarı (901 geliştirme defteri, kör değil) |
| Uyarı aç → mevzuat bağı | 5018 m.33: sürüm kimliği, yürürlük 01.01.2006, resmî metin 03.11.2026'ya kadar doğrulandı, kaynak bağlantısı, sınır notu, "kesinleşmeden önce" kontrol listesi |
| Gerekçe üret (yerel model) | Taslak geldi: doğru roller (idare / tedarikçi), şartlı dil ("koşulları asıl belgelerle doğrulanırsa"), 5018 m.33 ve m.71/2(b) atıf düğmeleri. İlk çağrıda model soğuk yüklendi: ~80 sn "Yerel model yazıyor…" |
| Kendi defterim: CSV → `erp_audit.mapping` → JSON → yükle → tara | 0,07 sn; 4 faturalık defterde mükerrer fatura ve kabulden önce ödeme bulundu |
| Anomali analizi (kart, gerçek ULB verisi) | Yüksek güvenli: 60 uyarı, kesinlik %93,3 (GA 83,3–100), yakalama %74,7 (61,2–85,5); tüm uyarılar: %86,6 / %77,3 |

## Bulunan sorunlar

1. **Banka referansı yoksa fazla ödeme sessizce listeden düşer.** Planlı fazla ödeme (aynı faturaya iki ödeme) aday çıktı ama motor `payment_repeat`
   her ödemede banka referansı ister; yoksa `insufficient_evidence` verir ve uyarı listesine girmez. Ekran bunu "1 aday uyarıya yükseltilmedi" bandıyla
   söylüyor (dürüst), fakat adayın hangisi olduğunu ve nedenini (referans eksik) göstermiyor. Banka referansı olmayan gerçek ERP dışa aktarımlarında
   fazla ödeme yakalaması bu yüzden düşer. Motor dondurulmuş; çözüm arayüzde "tutulan adaylar" listesi ve eksik alan uyarısı olmalı.
2. **LLM beklemesi geri bildirimsiz.** İlk çağrıda ~80 sn yalnız "Yerel model yazıyor…" görünür. Model yüklenirken bunu söyleyen bir durum yok.
3. **Düzen:** ~700 px genişlikte özet kartında "₺25.037.395" ile "%99,0" üst üste biniyor.
4. 4 faturalık hızlı deneme tek örnektir; yakalama oranı kanıtı değildir.

## Bulut oturumunun gerçek veri sonuçları (birleşen PR #31–#33)

- Prozorro DASU (Ukrayna, bağımsız denetim etiketi, tek koşu): T1 kural F1 %4,7, lojistik regresyon F1 %10,6. "Yüksek doğruluk" **sağlanmadı**; etiket kayması nedeniyle v2 önerildi.
- BPI 2019 tam log (etiketsiz): 228.645 faturada 2.393 uyarı; 100 uyarılık örnekte 84'ü meşru süreç (eşleme varsayımı), 2'si gerçek kontrol sapması. Sentetik defterdeki %99 sayıları gerçek veriye taşınmaz.
- Sayıştay 44 karar (LLM'siz): sistemin hüküm atfı kesinlik %12,5, duyarlılık %1,4. Mevzuat bağı resmî gerekçeyle büyük ölçüde örtüşmüyor; en çok kaçan 4734 m.22 ve 5018 m.71/61.

**Sonuç:** uygulamanın uçtan uca akışı çalışıyor. "Gerçek ERP/satın alma verisinde yüksek doğruluk" ve "resmî gerekçeyle uyumlu mevzuat bağı" iddiaları bugün **desteklenmiyor**;
tek gerçek veri sonucu kart sahtekârlığıdır (ERP değil).

## Düzeltmeler (dal `feat/held-candidates`)

- **Tutulan adaylar listesi:** `service.status` artık `held_items` döndürür (kayıt kimlikleri, tutar, motor durumu, neden). Banka referansı eksik fazla ödeme için neden açıkça yazılır. Ekranda "Tutulan adaylar (N)" açılır listesi. Motor ve `detect.py` değişmedi. Testler: `tests/test_erp_audit_held.py`.
- **Model bekleme göstergesi:** gerekçe üretilirken geçen süre ve "İlk çağrıda model belleğe yüklenir; bu bir dakikayı bulabilir" notu. Tarayıcıda doğrulandı.
- **Ek bulgu (uyarı metni eklendi):** kullanıcı defterinde kurum bağlamı varsayılan bırakılırsa (`kapsam: bilinmiyor`, kapsam belgesi boş) hiçbir uyarıya mevzuat hükmü bağlanmaz ve model çağrılmaz.
  Bu tasarım gereğidir (`procurement_legal/sources.py`: belge referansı eksik), ama ekran nedenini söylemiyordu. Artık "kamu ihale, bütçe ve mal kabul kapsamı Kapsamda olmalı; Kapsam belgesi ve Mal kabul dayanağı dolu olmalı" diye yönlendirir.
  Alanlar doldurulunca aynı defterde kabulden önce ödeme uyarısına 5018 m.71/2(b) ve m.33 bağlandı ve yerel model şartlı dille gerekçe yazdı.
- Çözülmeyen: 700 px genişlikte özet kartı taşması.
- `test_comparison_3_is_confounded_and_left_the_default` bu makinede başarısız: `docs/benchmarks/erp_audit_v1/` altında izlenmeyen `llm_prompt_roles1_955.json` ve `llm_prompt_roles2_955.json` (karşılaştırma 4 çıktıları) uç noktayı değiştiriyor. Bu değişikliğin nedeni değil; karşılaştırma 4 commit'lenince test güncellenmeli.

