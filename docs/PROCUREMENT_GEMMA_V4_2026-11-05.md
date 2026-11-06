# 1.12.1 · Gözlenen iki ifade hatasının dar düzeltmesi

5 Kasım 2026. Çalışan yerel uygulama: [Satın alma incelemesi](http://127.0.0.1:8780). Model `gemma4:12b-it-q4_K_M`; Ollama 0.40.14. Bu bilgisayarda ölçülen verimli adaydır; genel hukuk doğruluğunda en iyi model olduğu gösterilmemiştir.

Tıbbi gözlemde “arasındaki uyum kayıt tutarsızlığı” ifadesi, bildirilen uyumsuzluğu ters aktarıyordu. İş artışında “idareye külfet oluşturmaması şartıyla” ifadesi, asıl işten ayrılabilme koşulunu değiştiriyordu. İkisi ayrı 12 çağrılık V3 pilotunda gerçek model yanıtlarında görüldü. Kaynaklı uygulama açıklamaları ekranda ayrıca korunur.

Yeni V4 istemi gözlemin yönünü ve kaynak koşulunu korumayı açıklar. Seçili tıbbi kontrol ve sözleşme dayanağında bu iki gözlenen dar ifade reddedilir. “Uyumsuzluk”, “uyum sorunu” ve doğru asıl işten ayrılamama açıklaması karşı örneklerde kabul edilir. Bu örüntüler bütün eş anlamlı hataları veya kanuna aykırılığı tespit eden anlamsal doğrulama değildir; yeni model ifadelerinde hata kalabilir.

V3 verisi V4 diye yeniden etiketlenmez. 1.12.0 uygulaması yayımlanmış ve doğrulanmış paketin 162 dosyasından mühürlendi; eski kayıt, rapor ve yedek kendi motorunu kullanır. Arayüz V3'ün özgün denetimlerini korur, yeni iki ret yalnız V4'e uygulanır. Eski yanlış metinler tarihsel kayıt olarak özgün haliyle ve önceki sürüm uyarısıyla görünür.

| Kimlik | SHA-256 |
|---|---|
| 1.12.0 mühürlü uygulama ZIP | `8c35cbf6317c28209d72c8a2497c914b20441cf134f1bf37e0c3c834df9ee487` |
| 1.12.0 motor | `65f5fa96005ad973a8eced4a0b7763df3bd823469e98981c34cdb86f671ac0b8` |
| 1.12.1 motor | `caf0ad106c77598ffc3cb0b74b3d59a7aaec363e440360559856785c9d034c96` |
| V4 taslak politikası | `e668ddbc7750328dea3c1d099561cb0d5ff808a5b3e48f26c0f11b10d0983a62` |
| Windows 1.12.1 ZIP | `f414d0e36622e5d4c230e36d129722d887afb3ae03600ea2379bbf6774ca6283` |

## Kontroller

- 15 dar hata/eski kayıt testi geçti (304,30 sn). 167 ilgili taslak, tarihsel kayıt, kanıt, anlık görüntü ve araştırma protokol testi geçti (398,22 sn); iki küme ayrıdır. Toplam 182. Önceki 1.12.0'ın 1.065 testlik genel koşusu bu sürüm için tekrar edilmiş gibi sayılmaz.
- 263 arayüz sözleşme kontrolü, 22 sürüm/alan örneği ve dört alanda geçti. Derleme geçti; lint yalnız önceden bulunan üç bileşen yenileme uyarısı verdi.
- Altı sentetik bağlamda gerçek yerel taslak üretimi, kayıt, yeniden açma, rapor ve altı dosyalı yedekten dönüş geçti. İki gözlenen ifade bu altı üretimde tekrarlanmadı; bağımsız hukuk puanlaması yapılmadı. Sözleşme metni koşulu sıkıştırır; bütün hukuki unsurların yeterliliği onaylanmış sayılmaz.
- Doğrulanmış Windows paketinde ekran üzerinden bir ek gerçek V4 üretimi 40,414 sn sürdü; kaydedilen sonuç ve rapor alındı. Bu süreyi önceki yüklü model medyanlarıyla aynı ölçüm saymıyoruz; süre değişebilir.
- Son pakette altı yeni dosya ve beş özgün V3 dosya gerçek Edge ekranında açıldı. Eski iki yanlış ifade değişmedi, kaynak etiketi çözüldü, önceki sürüm uyarısı görüldü. 390 px ekranda yatay taşma ve JavaScript hatası gözlenmedi.
- ZIP'in 4.804 dosyası temiz klasöre çıkarılmadan önce bildirgeyle doğrulandı. 244 uygulama/korpus/arayüz dosyası çalışma alanıyla eşleşti. Paket kullanıcı veritabanı içermez.
- Kullanıcı uygulaması 1.12.1'e geçirildi. Bir mevcut dosyanın bütün kayıt/not/geçmiş alanları ve olay tablosu, yedek içeriği ve rapor erişimi korundu. Kullanıcı deposuna test dosyası eklenmedi. 30/30 kaynak dosyası doğrulandı.

İlk arşiv ekran denemesinde test yordamı, özgün örneğin kimliğini yeni kaydın kimliği sanarak olmayan dosyayı açtı; süre aşımı kaydedildi. Depodaki oturum→dosya kimliği eşleştirilince aynı 11 ekran kontrolü geçti. İlk paket bağlantısı hazır olmadan denenen yedek yükleme bağlantı hatası verdi; hazır olma doğrulandıktan sonra altı dosya eklendi. Bu yordam hataları başarılı sonuç diye sunulmaz.

Ücretsiz DeepSeek uyumluluk araştırması ve kaynak/metin taraması toplandı. Son kod inceleme işçisi engellenen araç çağrılarından sonra süreyi aştı; başarılı kod incelemesi sayılmadı. Rapor işçisinin yazdığı dosya ana ajan tarafından kontrol edilip düzeltildi. Bunlar bağımsız hukuk uzmanı değerlendirmesi değildir. Bütün altı işin sonuçları toplandı; çalışan iş bırakılmadı.

[Windows paketi](../output/releases/2026-11-05/gemma-v4/satinalma-inceleme-windows-x64-1.12.1.zip). Yerel kanıtlar `output/goal-gemma-v1121/` altında: `checks.json`, `focused-tests.xml`, `real-*.json`, `real-restore.json`, `sealed-v1120.json`, `package-source-identity.json`, `upgrade-final.json`, ekran görüntüleri ve işçi sonuçları. Paket model ağırlıklarını içermez; kurulmuş Ollama/model kullanılır.

## Hedefin açık kalan bölümü

[Ayrı mevzuat deneyleri](PROCUREMENT_STATUTE_REASONING_2026-11-05.md) toplam 20 geniş kaynak isteğini ve ayrı 12 çağrılık pilotu içerir. Doğru kaynak kimliği seçilmesi doğru hukuki gerekçe sağlamadı. Bulutun son on isteği altı HTTP 503 ve dört süre aşımı verdi; sıfır model yanıtından kalite veya harcama sonucu çıkarılmaz. Deneysel yazıcılar ve ikinci-model onayı uygulamaya alınmadı. Önceki kayıtların denetimi mühürlü eski politikayla çevrimdışı tekrarlanır; yeni kurallar eski yanıtları başarılı hale getirmek için kullanılmaz.

Asıl proje başlığının gerçek kurum koşullarında sağlandığı henüz gösterilmedi. Kullanıcı gerçek kurum verisi ve bağımsız uzman sağlayamadığını daha önce belirtti; tekrar istenmedi. Birden fazla hedef devamında aynı kanıt eksikliği sürdü. Kamuya açık denetim anlatısı eksik ERP satırlarını veya bağımsız uzman etiketlerini sağlamaz. Geliştiricinin hazırladığı örnekleri daha çok test etmek bu dış doğrulamanın yerine geçmez. Bu nedenle hedef tamamlanmadı; kalan doğrulama dış veri/değerlendirme engelindedir.
