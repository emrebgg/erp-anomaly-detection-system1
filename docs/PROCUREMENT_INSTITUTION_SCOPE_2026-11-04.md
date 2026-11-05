# Kurum statüsü ve kamu ihale kapsamının birlikte doğrulanması · 1.9.4

4 Kasım 2026. Amaç, ERP/HBYS satın alma anomalilerinin ilgili mevzuatla LLM yardımıyla gerekçelendirilmesidir. Bu sürüm, yanlış kurum kapsamından kamu mevzuatı gerekçesi üretilmesini önler. Bütün satın alma aşamalarının, gerçek kurum başarısının veya gerekçelerin bağımsız hukuki doğruluğunun doğrulandığı iddia edilmez.

## Somut sorun ve değişen davranış

Önceki sürümde kurum türü `private_hospital` veya `private_company`, kamu ihale kapsamı ise `included` bildirilebiliyordu. Bir kapsam referansı da yazılınca ana satın alma motoru 4734 ve ilgili tebliğlerin seçili hükümlerini uygulanabilir aday sayıyordu. Bu hükümler yerel modele koşullu aykırılık gerekçesi olarak sunulabiliyordu. İhale, sözleşme ve yıllık bütçe modüllerindeki kurum politikasıyla da tutarsızdı.

Hata özgün 1.9.3 motorunda yeniden üretildi: özel hastane örneğindeki alım bölünmesi bulgusu için 4734 m.5, Doğrudan Temin Tebliği m.14 ve limit dayanağı `candidate` oluyordu. Yeni karşı testlerin altısı önceki davranışta başarısız oldu; ilk çıktı `output/scope-conflict-red.log` dosyasında korundu.

1.9.4'te özel kurum statüsüyle kamu ihale/kabul rejimi birlikte doğrulanmadan ilgili hükümler `unknown` kalır. Bu durum LLM'ye uygulanabilir kamu mevzuatı dayanağı olarak gönderilmez. Açık kapsam dışı beyanı yine kapsam dışıdır. Belgeli kamu hastanesi/kamu kurumu kapsamı ve fatura kimliği için VUK bağlamı korunur. Fatura tekrarı, ödeme aşımı ve bölünme işareti gibi operasyonel bulgular incelenmeye devam eder. Ekran ile rapor, kapsamın neden belirsiz olduğunu gösterir.

Bu bir “bütün özel hukuk tüzel kişileri muaftır” kuralı değildir. [KİK'in resmî 4734 metninin](https://dosyalar.kik.gov.tr/genel/IhaleGovTr/Kanunlar/4734.docx) kapsam hükümleri kamu kontrolü gibi ayrımları içerir; kurum etiketi ve serbest metin referansı bu statüyü kanıtlamaz. İlgili kurum hukuki statüsüyle ve somut işlem rejimiyle açıklığa kavuşturulmalıdır. Kaynak dosyası Windows TLS istemcisiyle yeniden alınmış, sabit dosyayla aynı bulunmuştur: SHA-256 `6c7a46ce12674732c00a50c0171ba75641328462b7d2ce578364e6bb297e5cbd`. Python HTTP istemcisindeki TLS hatası başarılı indirme sayılmadı. Çalışan mevzuat metni veya yürürlük zinciri değiştirilmedi; yeni bir hüküm eklenmedi.

## Kayıt ve model kanıtı

Özgün 1.9.3 kaynakları önceki Windows ZIP'inin manifestine karşı doğrulanıp 159 dosyalık arşive alındı. Arşiv SHA-256 `075ec034d8494d71a20ab31dd01326f621b5bbf00be3a140c3ad1b89d2e66a46`. Eski inceleme kendi sonucuyla açılır; güncel kapsam kararı açık yeniden incelemeyle elde edilir. Eski hukuki durum sessizce değiştirilmez. Değiştirilip yeniden özetlenen eski sonuç ve bozulmuş arşiv reddedilir.

Son Windows paketinin temiz çıkarılmış kopyasında gerçek yerel model iki örneği işledi:

- Özel hastane/kapsam çelişkisi: beş operasyonel bulgu korundu. Model yalnız fatura kimliği için VUK bağlamı seçti. Alım bölünmesinin kamu ihale gerekçesinde seçim yok; dayanak tamamlanmamış durumda kaldı.
- Belgeli kamu hastanesi/onay sırası: model `TR-DT-4` dayanağını ve koşullu aykırılık şüphesini seçti. Kaynak, hesaplanan tarihler, eksik asıl belgeler ve alternatif açıklamalar korundu.

İki çağrı da `llm_selection`, birer deneme ve gerçek model özetiyle kaydedildi; model `qwen3.5:9b-q8_0`. Bunlar geliştirici tarafından seçilmiş sentetik örneklerdir; bağımsız hukuk veya kurum başarısı değildir. Ayrıntılar, kayıtlar ve paket doğrulaması `output/goal-institution-scope/`; ekran görüntüleri `output/playwright/institution-scope/` altındadır.

Ücretsiz DeepSeek çalışanının ilk incelemesi aday sorunu bildirdi, ancak adım sınırı nedeniyle çalıştırarak doğrulamayı tamamlayamadı. Sorun ana ajan tarafından yeniden üretildi. Sonraki sınırlı dış kod incelemesi çıktı vermeden zaman aşımına uğradı; başarılı inceleme veya hukuk uzmanı onayı sayılmadı. Ücretli modele geçilmedi.

## Tamamlanma sınırı

Doğrulama: **974 ilgili Python testi geçti** (793,43 saniye). Bu toplam 16 yeni kapsam/arşiv kontrolünü içerir; önceki dar koşu ayrıca toplanmadı. Eski 16 özgün dosyaya karşı tarayıcıdaki değerlendirme paketi kitaplığının 106 uyumluluk kontrolü de geçti; bunlar yeni mevzuat doğruluğu ölçümü değildir. Son paketteki Edge akışında JSON aktarımı, beş operasyonel bulgunun korunması, kaynak ayrıntısında kapsam nedeni, kayıt/rapor ve 390 piksel görünüm doğrulandı. Tarayıcıda sıfır hata/uyarı gözlendi.

Windows ZIP'i 4.796 dosya, 178.678.286 bayttır; SHA-256 `f67d279d840cb73fc69f28ac0d509b642bbade1eef43963c5896ab9253fe384d`. Her dosya manifestle doğrulanarak yeni bir klasöre çıkarıldı. Kullanıcı veritabanı içermez. Yeni motor `9fd2ec625bdf7dcd7f1d849a85e3863d1145ef0a93499d9322ea0672882e7836`; paket kimliği `0fbbd6925a057cb2f4d8ab111371d7d903111e501e0364696de5488107af54ba`. Son paketin üretim Python dosyaları çalışma alanıyla eşleşir. [Windows paketi](../output/releases/2026-11-04/final/satinalma-inceleme-windows-x64-1.9.4.zip).

Çalışan kullanıcı uygulaması [yerel adreste](http://127.0.0.1:8780) 1.9.4'e geçirildi. Hemen geçiş öncesinde güncel yedek alındı. Mevcut bir kaydın bütün API alanları, notları, olay geçmişi ve snapshot içeriği aynı kaldı; yeni hizmet doğrulaması ve kayıtlı raporun açılması geçti. Kaynaklar 30/30 hazırdır. Sentetik test kayıtları kullanıcının deposuna eklenmedi. Geçici 8794 hizmeti ve tarayıcı test oturumu kapatıldı. `user-upgrade-verification.json` ile `acceptance.json` bu geçişin kanıtıdır.

Kullanıcı genel Excel/JSON aktarımını seçmiştir; canlı ERP/HBYS bağlantısı bu çalışmaya ek zorunluluk yapılmadı. Gerçek kurum verisi ve bağımsız uzman erişiminin henüz olmadığı önceki bağlamda bildirilmiştir; aynı bilgi yeniden istenmedi. Seçili kontroller ve kaynaklı LLM akışı teknik olarak doğrulanabilir; gerçek yanlış alarm/kaçırma oranı, bütün satın alma aşamaları ve bağımsız hukuki yeterlilik hâlen açık olduğundan hedef tamamlandı sayılmaz.
