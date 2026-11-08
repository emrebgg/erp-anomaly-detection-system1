# Cerno - hocayla 20 dakikalık uygulama ve yöntem gösterimi

8 Kasım 2026. Örnekler sentetiktir. Bu akış, çalışan Cerno arayüzündeki düğmeler üzerinden hazırlanmıştır.

## Toplantıdan önce

1. Uygulama klasöründeki **Toplanti_Baslat.cmd** dosyasını aç. Gösterim adresi: **http://127.0.0.1:8786/**. Günlük kullanım adresi 8780'dir; toplantı kayıtları ayrı tutulur.
2. Ollama açık kalsın. **Yardım ve yedek** ekranında **Model hazır** yazısını kontrol et. Model: `gemma4:12b-it-q4_K_M`.
3. İlk açılışta **Başlayalım**, ardından **Turu geç** düğmelerine bas. Tarayıcı yakınlaştırmasını %100 yap.
4. Bu rehberin yanındaki **ornekler** ve **raporlar** klasörlerini açık tut. Canlı çağrı aksarsa önceden üretilmiş raporları kullanabilirsin.
5. **Kayıtlı dosyalar** ekranında 01, 02 ve 03 örnekleri yoksa **Yardım ve yedek** -> **Yedek dosyası seç** -> rehberin yanındaki `Toplanti_Ornekleri.json.gz` -> **3 yeni kaydı ekle**. Bunu toplantıdan önce yap.

| Dakika | Gösterilecek bölüm | Ana mesaj |
|---|---|---|
| 00-02 | Başlangıç ve model durumu | Yerel çalışan, belgeye dayalı ön inceleme |
| 02-05 | Üç bulgulu satın alma örneği | Miktar ve fiyatı kontrol motoru hesaplar |
| 05-08 | Model seçimi ve kaynaklı açıklama | Model izinli dayanaklar ve olgularla çalışır |
| 08-10 | Kaydetme ve rapor | Sonuç, not ve kaynaklar tekrar açılır |
| 10-12 | Eşleşen belgeler | Normal karşılaştırmada aynı işaretler çıkmaz |
| 12-16 | Süreç ve ML | Geçmiş öğrenme ve kalibrasyon ayrı tutulur |
| 16-18 | İnsan değerlendirmesi | Açıklamalı ve sonuçları gizli dosyalar ayrı hazırlanır |
| 18-20 | Sınırlar ve danışman kararı | Gerçek başarı ölçümü için uzman ve ayrılmış veri planı |

**Açılış cümlen:** “Cerno, satın alma kayıtlarından inceleme adayları çıkaran ve bunları olgu, kaynak ve açıklamayla birlikte sunan yerel bir karar destek uygulaması. Önce hesaplanan farkı, sonra modelin katkısını ve süreçteki öğrenme adımını göstereceğim.”

**Ana örnekte beklenen:** sipariş 10 adet ve birim fiyat 10; fatura 12 adet ve birim fiyat 12; kabul toplamı 10 adet; ödeme 144. Üç bulgu: **Kalem birim fiyatı**, **Toplam fatura miktarı**, **Kesin ödenen kalemlerin kabul miktarı**.

<!-- pagebreak -->

## 1-6: Ana canlı gösterim

### 1. Başlangıçtan örneği aç

Sol menüde **Başlangıç** -> ana alandaki **Örnekle dene**. Bu düğme örneği yükleyip ilk kural tabanlı incelemeyi çalıştırır. Üç bulguyu göster; önce birim fiyatı, sonra miktarları açıkla.

**Söyle:** “Örnekteki farkı kontrol motoru hesaplıyor. Bu aşamada model çağrısı yapılmadan da sonuç alınabiliyor.”

### 2. Model katkısını aynı girdide göster

Alttaki kalem simgesine, **Verileri düzenle** düğmesine bas. **Yerel model dayanak ve belge önceliğini seçsin** anahtarını aç. **Değişikliklerle yeniden incele** düğmesine bas.

**Beklenen:** aynı üç hesaplanmış bulgu korunur. Modelin rolü, izinli dayanaklar ve takip soruları arasındaki seçimdir.

### 3. Bulgudan kaynağa in

Bulgu listesinden **A3 - Kesin ödenen kalemlerin kabul miktarı** satırını seç. Hesaplanan olguları göster. **Eşleme sınırı, tarih doğrulaması ve kaynak alıntıları** düğmesini aç.

**Söyle:** “12 adetlik ödeme kapsamı ile 10 adetlik kabul arasında inceleme gerektiren fark var. Bunun hukuki anlamı kaynak, tarih, kapsam ve asıl belgelerle ayrıca değerlendirilir.”

### 4. Gerçek açıklama üret

**Kaynaklı gerekçe taslağı yaz** düğmesine bas ve yanıtı bekle. Sonra aynı bulguda **Açıklama yaz** ile RAG denemesini göster. Metin kabul edilirse kaynak adlarını ve belirsizlik ifadesini işaret et. Yanıt reddedilirse ret mesajını göster; hesaplanan bulgu, kaynaklar ve kabul edilmiş önceki taslak korunur.

**Söyle:** “Model hesaplanan bulguyu değiştiremiyor. Üretilen metin doğrulamalardan geçerse taslak olarak ekleniyor; kabul edilmeyen metin yerine kaynaklı gerekçe korunuyor.”

### 5. Kaydet ve tekrar aç

**Ctrl+S** -> **İnceleme adı** alanına `Canlı demo - Miktar ve fiyat farkı` yaz -> **Kaydet**. Sol menüden **Kayıtlı dosyalar** -> az önce kaydettiğin dosyayı aç. **İncelemeye al** düğmesine bas; durum değişince **Notlar** alanına kısa bir belge isteği yazıp alan dışına tıkla.

### 6. Çıktıyı göster

Dosyanın **Dışa aktar** menüsünden **Yönetici özeti · PDF** indir ve aç. Ardından **Excel çalışma kitabı** indir. Excel'de **Bulgular**, **Olgular**, **Mevzuat** ve ham kayıt sayfalarını göster. Uzun tam raporu toplantı boyunca okumaya çalışma.

<!-- pagebreak -->

## 7-10: Karşılaştırma, öğrenme ve insan görüşü

### 7. Eşleşen kayıtlarla karşılaştır

Sol menü **İnceleme** -> **Örnekle dene** menüsü -> **Kalem eşleştirme · iki kısmi teslim, tam ödeme** -> **İncelemeyi başlat**. Bu örnekte fatura ve sipariş 10 adet, fiyat 10, kabul toplamı 10, ödeme 100'dür. Önceki üç miktar/fiyat işareti oluşmaz.

Kaydedilmemiş çalışma uyarısı çıkarsa **Önce kaydet** ile koru. Yeni örnek seçimi önceki sonuçları aynı ekranda birleştirmez.

**Söyle:** “Değişen veriyle kontrol sonucu da değişiyor. İşaret görülmemesi, bütün belgelerin veya bütün mevzuatın doğrulandığı anlamına gelmez.”

### 8. Süreçteki ML adımını göster

**Kayıtlı dosyalar** -> **03 · Süreç ve ML · Ayrı öğrenme ve kalibrasyon** dosyasını aç. **Sıra, bekleme ve geçmişe göre sapma** bölümüne in. Geçmiş süreçleri, öğrenme/kalibrasyon sayılarını ve işaretlenen süreci göster.

Canlı yeniden çalıştırmak için dosyadaki **Yeniden incele** düğmesine bas. İlk inceleme bitince **Süreç ve ML** sekmesini aç ve **Süreci incele** düğmesine bas. Kayıttaki geçmiş ve kalibrasyon tarihi otomatik taşınır.

**Yöntem:** Isolation Forest geçmiş süreçlerden öğrenir; eşik ayrı kalibrasyon süreçleriyle belirlenir. Sentetik örnekte 30 öğrenme ve 20 kalibrasyon süreci vardır. İncelenen iki güncel süreç eğitim verisine katılmaz. Skor, inceleme önceliğidir; hile olasılığı veya hukuki süre değildir.

Sıfırdan çalıştırmak istersen **Dosya seç** ile `ornekler/03-surec-kaydi.json` yükle -> **İncelemeyi başlat** -> **Süreç ve ML** -> **Bu örneğin geçmişini kullan** -> **Süreci incele**.

### 9. İnsan değerlendirmesine giden yolu göster

Kaydettiğin ana dosyayı aç. **Diğer işlemler** (aşağı ok) -> **İnsan değerlendirmesi için dosya hazırla**. İki seçenek vardır: **Yalnız kayıtlar ve kaynaklar** ve **Otomatik sonuç dahil**.

Sol menüden **İnsan değerlendirmesi** ekranını aç. **Dosya seç** ile `raporlar/02-aciklamali-gorus.json` dosyasını aç. Bir bulguda **Otomatik bulgu, dayanaklar ve model metni** bölümünü genişlet. **Taslak olarak indir** ile görüş dosyası hazırlanabilir.

**Söyle:** “Gerçek uzman puanları henüz toplanmadı. Bu ekran puan toplama ve aynı kayıt sürümündeki görüşleri karşılaştırma altyapısını gösteriyor.” Prova notlarını gerçek uzman görüşü gibi sunma.

### 10. Yöntemi bağla ve karar iste

“Kontrol motoru olguyu hesaplıyor; süreç modeli geçmişe göre sapma arıyor; yerel LLM izinli dayanakları ve açıklama taslaklarını destekliyor. Bundan sonraki değerlendirmeyi hangi kontrol ailesinde ve hangi uzman puanlama düzeniyle daraltmamızı önerirsiniz?”

<!-- pagebreak -->

## Sorulursa kısa cevaplar ve yedek yol

### “Yapay zekâ burada nerede?”

İki ayrı katkı var: süreçte Isolation Forest ile istatistiksel sapma; dayanak/soru seçimi ve kaynaklı açıklamalarda yerel dil modeli. Satın alma miktar ve tutar farkları açık kontrol kurallarıyla hesaplanır.

### “RAG ne yapıyor?”

Kayıtla ve uygun kaynak parçalarıyla bağ kurulmasını destekler. Kaynak, işlem tarihi ve kapsam sınırları korunur; üretilen metin insan değerlendirmesine açık bir taslaktır.

### “Başarı oranınız nedir?”

Bu gösterim için gerçek kurum doğruluğu veya hukuki başarı yüzdesi ilan edilmiyor. Ek 704 alan testi, 16 veri/bütünlük testi ve 64 arayüz testi yazılım davranışını sınadı. Önceki kapasite koşusunda 120 bağımsız sentetik dosyada 104.640 kayıt incelendi. Bunlar precision/recall ölçümü olarak yorumlanmaz. Gerçek başarı ölçümü için ayrılmış veri ve bağımsız uzman etiketleri gerekir.

### “Veri öğrenmeye karışıyor mu?”

Süreç gösteriminde geçmiş öğrenme, kalibrasyon ve güncel inceleme ayrı tutulur; belge/işlem kimliği çakışmaları ve zaman örtüşmeleri denetlenir. Eski tablosal sınıflandırıcı deneyleri kendi raporlarında ayrıca değerlendirilir.

### “Kaynaklar güncel ve hukuken yeterli mi?”

Uygulama paketindeki kaynakların bütünlüğü ve kayıtlı tarih/kapsam politikaları denetlenir. Bu denetim, tüm mevzuat değişikliklerinin bağımsız hukuk incelemesinin yerine geçmez. Bulgular koşullu ön inceleme çıktısıdır.

### Canlı model yanıtı gecikirse

**Yardım ve yedek** ekranından durumunu kontrol et. Gerekirse model anahtarını kapatıp kural tabanlı incelemeyi göster. Hazır dosyadan açıklama göstereceksen açıkça “Bu çıktı daha önce gerçek yerel modelle üretildi; şimdi kayıtlı sonucu açıyorum” de.

- `raporlar/01-inceleme.ozet.pdf`: kısa paylaşım.
- `raporlar/01-inceleme.pdf`: tam rapor.
- `raporlar/01-inceleme.xlsx`: ham kayıtlar ve inceleme sayfaları.
- `raporlar/01-kor-ilk-gorus.json`: otomatik sonuçlar gizli ilk görüş dosyası.
- `raporlar/02-aciklamali-gorus.json`: sonuç ve model metni dahil değerlendirme dosyası.

**Kapanışta üç karar:** odaklanılacak kontrol ailesi; uzman puanlama ölçütleri; ayrılmış gerçek/sentetik test verisi ve izinli pilot erişimi. Toplantıdan sonra **Toplanti_Durdur.cmd** ile gösterim uygulamasını kapatabilirsin.
