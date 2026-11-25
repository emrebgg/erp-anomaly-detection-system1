# Canlı fatura analizi — 12 Kasım 2026

Önceki arşiv ekranının yanında, aynı donmuş V3 modeli artık uygulamada doğrudan
çalışır. Yol: `/canli-fatura-analizi`. Ayrı çalışma alanıdır; veri kütüphanesindeki
16 tamamlanmış analizi, modelleri, açıklamaları ve kullanıcı dosyalarını değiştirmez.

## Hocaya gösterim

1. **Canlı fatura analizi** menüsünü açın; sentetik veri sınırını gösterin.
2. **100 bin işlemi şimdi analiz et** düğmesine basın. Bu ağ daha önce araştırmada
   ölçüldü; burada hazır metrik okunmaz, bütün girdiden tahmin yeniden hesaplanır.
3. Tamamlanınca **1.400 TP / 151 FP / 100 FN / 98.349 TN** görünür.
   Alarm isabeti **%90,26**, yakalama **%93,33**, F1 **%91,77**, doğruluk **%99,749**.
   Hiç alarm vermeyen karşılaştırma doğruluğu **%98,5**, yakalaması **%0** olur.
4. **Kaçırılan hedefler** ve **Yanlış alarmlar** filtrelerinden birer işlem açın.
   Skor/eşik, önceki eş işlemler ve gerçek kaynak değerlerini karşılaştırın.
5. **Skor hangi girdilere duyarlı?** bölümünü açın. Her satırda yalnız bir
   hesaplanmış özellik eğitim ortancasına veya en sık kategoriye alınarak aynı
   model yeniden çalışır; diğer 73 değer sabittir. En büyük mutlak farkı veren
   altı karşılaştırma gösterilir. Bu yapay karşılaştırmalar geçerli bir gerçek
   işlem oluşturmayabilir; SHAP, toplanabilir katkı veya neden/ihlal kanıtı değildir.
6. İşlem kanıtını ve tüm çalışma sonucunu indirin. Modelin özgün ve taşınabilir
   ağırlık kimlikleri, girdi kimliği ve sabit eşik raporda bulunur.

Gösterimde ilk önceden belirlenmiş yeni ağın 100.000 satırının tamamı kullanılır
(seed 2026111101); sonuçlara göre örnek seçilmez. **Gerçek şirket doğrulaması yok.**
Üç yeni ağdaki 300.000 işlem, önceki araştırmadaki ayrı ağ değerlendirmesidir;
bu ekranı tekrar çalıştırmak yeni bağımsız test oluşturmaz.
Mevzuat ve uzman doğruluğu yüzdesi ölçülmüş sayılmaz.

## Kendi verisini yükleme

JSON dosyası 1–100.000 nesne içeren dizi olmalı; istek en fazla 64 MiB. Şablon
`/api/operator/live-invoices/template` adresinden de indirilebilir. Zorunlu anahtarlar:

| Anahtar | Anlam |
|---|---|
| transaction_id | Tekil, boş olmayan işlem kimliği; en fazla 128 karakter |
| timestamp | Saat dilimli ISO 8601 veya UTC Unix **saniyesi**; 2000–2100 aralığı |
| buyer_id / supplier_id | Alıcı/tedarikçi gruplama kimlikleri; eksikse null |
| amount | Sayısal tutar veya null; mutlak değer en fazla 10¹² |
| payment_terms_days | Sayısal vade veya null; −3650…3650 gün |
| supplier_bank_account | Opak hesap kimliği veya null |
| supplier_category / buyer_country | Kategori/ülke metni veya null |

Etiket, senaryo, skor ve bilinmeyen alanlar reddedilir. Tutar ve vade için NaN,
sonsuz ve boolean kabul edilmez. Zaman milisaniyesi, saat dilimsiz tarih, aynı
işlem kimliğinin tekrarı ve kontrol karakterleri reddedilir. Para birimi alanı
yoktur; karışık para birimleri önceden tutarlı ölçeğe dönüştürülmelidir.

Yalnız dosyada sağlanan daha eski geçmiş kullanılır. Aynı zamanlı kayıtlar
birbirini görmez; sıralama değişse de aynı girdiler aynı sonucu verir.
Eksik geçmiş normal işlem kanıtı değildir. Etiketsiz kullanıcı dosyası için
doğruluk/isabet/yakalama/F1 üretilmez. Kategori veya kurum değişimi için bu
modelin başarısı doğrulanmamıştır. Skor kalibre edilmiş suistimal olasılığı değildir.

Son çalışma yalnız süreç belleğinde tutulur. Yeni analiz öncekinin yerini alır;
uygulama kapanınca silinir. Sayfa adresi aynı çalışan süreçte yeniden açılabilir.
Kullanıcı girdisi mevcut dosya deposuna veya veri kütüphanesine yazılmaz.

## Sayısal doğrulama ve taşınabilirlik

- V3 `aug_catboost_d6`: 1.000 derinlik-6 ağaç, 74 geçmiş girdisi; özgün ağırlık
  SHA-256 `659f90a5c9af8a0f08c82d08e0e19d1e2d2e5538397beded243ada2e859d212a`.
- Sabit eşik **0.3520850197321028**; yeniden eğitim/seçim yok.
- Üç yeni ağın **300.000** özgün tahminiyle karşılaştırma: **0 farklı karar**,
  en büyük skor farkı **2,220446049250313×10⁻¹⁶**.
- Özgün Python dışa aktarımının ondalık sınır gösterimi, tam sınırda duran dört
  kaydın skorunda fark oluşturuyordu. Yerel değerlendirici hem girdiyi hem sınırı
  özgün modelin float32 alanına getirir. Dört durum ve bilinmeyen kategoriler
  20 satırlık özgün-model referans testinde de korunur.
- Model ve gösterim sıkıştırılmış JSON verisidir; yükleme sırasında pickle
  çalıştırılmaz. CatBoost kurulumu/yerel kitaplığı taşınabilir pakete gerekmez.
- Önceki geçmiş hesaplayıcılarının dosyaları değiştirilmedi. Model, kaynak kodu,
  gösterim ve bildirim kimlikleri sabittir; uyumsuz paket yeni çalışma başlatmaz.
- Yöntem: [CatBoost resmi model dışa aktarım belgesi](https://catboost.ai/docs/en/concepts/python-reference_catboostclassifier_save_model).
- Kaynak: Abhishek Sharma, **SynB2B Fraud** (2026),
  [yayıncı kaydı](https://zenodo.org/records/21668281), CC BY 4.0. Proje özgün
  üreticiyle yeni sentetik ağ üretti ve gruplama kimliklerine ağ ön eki ekledi.

Makineyle okunur doğrulama: [kanıt klasörü](benchmarks/live_invoices_v1/README.md).
