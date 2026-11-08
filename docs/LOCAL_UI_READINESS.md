# Yerel inceleme masası · 8 Kasım 2026

Bu dosya önceki arayüzün tarihsel kaydıdır. Güncel Cerno 2.0 kabulü: [Cerno son kullanıcı raporu](CERNO_USER_READINESS_2026-11-08.md).

Son kullanıcı girişi: depo kökünde `Baslat.cmd` → http://127.0.0.1:8780/. Kapatma: `Durdur.cmd`. `run_web.ps1` ayrı araştırma arayüzünü açar.

## Arayüz

- Lacivert menü, açık çalışma yüzeyleri, turkuaz vurgular; yerel çalışma alanına ait renk değişkenleri `web/src/index.css` içinde kapsamlıdır. Araştırma ekranlarının renkleri korunur.
- Gruplandırılmış menü ve küçük ekranlarda erişilebilir açılır menü. Escape ile kapanış, odağın menü düğmesine veya yeni sayfa içeriğine dönmesi ve masaüstüne geçince kapanış kontrol edilir.
- Açılışta ana inceleme, örnek dosya, diğer dört süreç alanı, son dosyalar ve ilk kullanım adımları gösterilir. Sayılar gerçek kayıt listesinden gelir.
- Boş yükleme ekranı açıklama ve Excel şablonu sunar. Yükleme hatası formun önünde görünür ve klavye odağını alır. Kaydetme alanı sonuç özetinden hemen sonra gelir.
- Ekran yüklemesi başarısız olduğunda Türkçe kurtarma ekranı gösterilir. Açık/koyu tema, azaltılmış hareket tercihi ve yazdırma görünümü desteklenir.

Ana dosyalar: `components/layout/local-shell.tsx`, `pages/local-home.tsx`, `components/local-case-list.tsx`, `components/app-error-boundary.tsx`.

## Doğrulama

- `npm run build`: başarılı.
- `npm run lint`: hata yok; mevcut button/badge/tabs dışa aktarımları ve budget-review effect bağımlılığı için dört uyarı sürüyor.
- `python -m pytest tests/test_procurement_desktop.py -q`: 17 test geçti.
- `npm run smoke:local -- http://127.0.0.1:8781`: ayrı, boş veri klasörüyle gerçek Excel aktarımı; inceleme; açık kaydetme; notların yeniden açılması; PDF/yazdırma; yedek indirme, önizleme ve geri yükleme; bozuk yedek; mobil menü/odak; tema; engellenmiş ekran dosyasından kurtarma başarılı. Dış bağlantı yapılmadı.
- Ek yerleşim kontrolü: 10 yerel sayfa × 320/390/768/1440 piksel; yatay taşma veya sayfa hatası yok. Hatalı yükleme odağı ve boş dosyada inceleme düğmesinin kapalı olması doğrulandı.
- Normal başlatıcı: yerel profil ve mevzuat kaynakları hazır, ana sayfa HTTP 200.
- Windows paketi kendi Python çalışma ortamıyla ayrı 8782 bağlantısında başlatıldı; aynı tam kullanım testi burada da geçti. Test kayıtları paket dışında tutuldu. Paket: `output/local-build/releases/Satinalma-1.20.3-20261108-UI-ready.zip`; kısa açılış rehberi `Beni_Oku.txt` içindedir.

Test kayıtları ve ekran görüntüleri bu bilgisayarda `output/playwright/ui-readiness-20261108/` içindedir. Testler kullanıcının kayıt klasöründe çalıştırılmadı. Bu arayüz çalışmasında yeni bir LLM üretimi veya mevzuat doğruluk değerlendirmesi yapılmadı.
