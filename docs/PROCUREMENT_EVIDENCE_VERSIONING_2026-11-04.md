# Sürüm kanıtlarının çalışma dosyalarından ayrılması

4 Kasım 2026. Uygulama 1.9.3 olarak çalışmaya devam eder; bu değişiklik masaüstü uygulamasını veya hesaplamaları değiştirmez.

1.9.2'nin kanıt indeksinde, daha sonra 1.9.3 notu eklenen ortak gereksinim belgesine bağlantı vardı. Özgün SHA-256 korunmuştu, fakat bağlantı artık yeni çalışma metnini gösteriyordu. Diğer üç son sürümün indeksindeki dosyalar beklenen özetleriyle eşleşiyordu.

Eski indeks veya özeti değiştirilmedi. Bilinen 1.9.3 ekinin geri alınmasıyla oluşturulan belge kopyası, 1.9.2 indeksindeki **7.262 bayt** ve `fb4cb2269ab0fa01553a86a74f1874320849e30cc71cd7a7a202e7c8568085cc` özetiyle birebir eşleşti. Bu kopya, şu anki çalışma belgesinin üzerine yazılmadan ayrı saklandı. Kurtarmanın şimdi yapıldığı kaydedilir; önceden sabitlenmiş olduğu iddia edilmez.

Yeni araç her sürümün indeksindeki çalışma kaynaklarını, o sürümün `source-snapshots` klasörüne alır. `source-snapshots.json` özgün indeksin özetini, dosya özetlerini ve kopyalama zamanını kaydeder. Sonuç JSON'ları, günlükler, ekran görüntüleri ve yedekler kendi özgün çıktı yollarında doğrulanır; değiştirilmiş sonuçlar başka dosyadan sessizce tamamlanmaz.

Doğrulama, çalışma kaynağı sonradan değişse bile sürümün aynı baytlarını denetler. Eksik veya değiştirilmiş kopya, farklı indeks, yönlendirilmiş yol ve bozulmuş çıktı reddedilir. Yanlış kurtarma adayı kabul edilmez; özgün beklenen özet yeni dosyaya uydurulmaz. İkinci çalıştırma mevcut kopya ve zaman bilgisini yeniden yazmaz. Bu kontroller için 20 test geçti.

Kapatılan bir çalışma için:

```powershell
.venv/Scripts/python.exe -m research_tools.procurement_evidence capture output/ÇALIŞMA_KLASÖRÜ
.venv/Scripts/python.exe -m research_tools.procurement_evidence verify output/ÇALIŞMA_KLASÖRÜ
```

`capture`, özgün `evidence-index.json` hazırlanmışken çalıştırılır. Kaynak zaten değişmişse yalnız özgün özet ve boyutu karşılayan açık kurtarma eşlemesi kabul edilir. Çıktı kanıtı değişmişse işlem durur; indeks güncellenerek geçerli gösterilmez. Yeni deneyler ayrı çalışma klasörlerinde tutulmalıdır.

Son dört sürüm için **248 indeks kaydı** ve **20 kaynak kopyası** doğrulandı. Önceki 1.9.2 belgesinin güncel çalışma yolunda farklı olması raporda ayrıca görünür; sürüm kopyası doğrulanabilir durumdadır. Mevcut belgeler düzenlenmeye devam edebilir; eski sürümün kanıtı değişmez.

Bu yöntem yerel içerik bütünlüğünü ve yeniden üretilebilirliği destekler. Kaynağın kimliğine ilişkin dijital imza, gerçek kurum başarısı, uzman hukuk doğruluğu veya bağımsız anomali etiketi sağlamaz. Uygulamanın bu konulardaki açıkları bu araçla kapatılmış sayılmaz.

Güncel durum denetimi `.venv/Scripts/python.exe -m research_tools.audit_procurement_readiness_v193` komutuyla yapılabilir. Her çalıştırma yeni zaman damgalı sonuç dosyası oluşturur; mevcut denetim dosyası üzerine yazılmaz. Bu araç hedef durumunu değiştirmez ve daha önceki sürüm denetimlerini yeni sürüm için yapılmış gibi kullanmaz.
