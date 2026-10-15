# ERPsim v5 doğrulama · 15 Ekim 2026

## Sonuç ve kapsam

Beş sabit belge öğrenicisi, 15 kat modeli ve beş final modelinden oluşan deney tamamlandı. Analiz kimliği `cdf8cd2e8438ac344c5ace4c04236a0f7d00cd6c1e3a5bf34e63ed321052bbc5`. Eğitim/araştırma 14 Ekim, son tarayıcı ve ek kat benzerliği denetimi 15 Ekim yapıldı. Parametreler, eşikler ve seçim stres skorlamasından önce donduruldu.

Seçilen `doc_source_cb_nan_sqrt`, geliştirmede 12 TP / 10 FP / 6 FN; precision %54,55, recall %66,67 ve AP 0,38811 verdi. Önceden görülmüş `fraud_3` koşusunda 7 TP / 4 FP / 7 FN; precision %63,64, recall %50 ve AP 0,57766 verdi. Negatif `normal_1` koşusunda 17.087 belgede beş FP oluştu. Geliştirme kapısı ve birlikte %90 precision/recall hedefi karşılanmadı; varsayılan toplantı demosu v4, ayrıntılı ERPsim varsayılanı v1 kaldı.

Kaynak SAP ERPsim oyun simülasyonudur. 200.629 ham kaynak satırı, geliştirmede 32.558 belge/18 pozitif, stres `fraud_3` koşusunda 10.207 belge/14 pozitif ve negatif `normal_1` koşusunda 17.087 belge olarak değerlendirilir. Bu gerçek şirket uzman etiketli hile veya Türk mevzuatı uyumu ölçümü değildir. Aynı OOF skorları model/eşik seçimi için kullanıldığı ve stres koşuları daha önce görüldüğü için bağımsız kör başarı iddiası yoktur.

## Yerel kontroller

Model, pipeline, kesilme/devam, yerel TreeSHAP, API ve geriye uyumluluk kontrolleri birlikte **77 test** geçti. Özellik eşitliği denetiminin **10 testi**, gerçek model paketinin **beş testi** ve kat örtüşmesinin **sekiz testi** ayrı koşularda geçti; bunlar tek bir 100 testlik koşu olarak sunulmaz.

Gerçek paket kontrollerinde 15 kat modelinin skorları kayıtlı OOF skorlarıyla tekrar karşılaştırıldı; tüm adayların seçim/eşik/geliştirme kapısı hesapları yeniden üretildi. Ham kaynak etiketleri ve iki stres koşusunun eksiksiz belge paydaları, beş final modelinin skorları ve parametreleri doğrulandı. Ayrı kopyada değiştirilmiş dosya reddedildi. Bu kontroller, yeni bağımsız eğitim veya kör etiket doğrulaması değildir.

TreeSHAP üç model motorunun yerel katkı hesabını kullanır. Katkı toplamı ile ham log-odds ve sigmoid dönüşümü ile model skoru doğrulanır. XGBoost one-hot katkıları özgün alan altında toplanır; bu yeniden hesaplanmış grup Shapley değeri değildir. Katkı değerleri nedensellik veya hukuki ihlal kanıtı değildir.

## Gerçek tarayıcı ve arayüz

Microsoft Edge kontrolü **beş aday, 20 sonuç sayfası, beş aday kanıtı ve 27 API GET** ile geçti. Model skorları, eşikler, bayraklar, ham kaynak alanları, 412 girdi alanı ve katkı toplamları kontrol edildi. v4/v5 geçişinden sonra kanıt yeniden açılarak durum sıfırlaması doğrulandı. TreeSHAP ve model skorları açıkken **390 px** mobil genişlikte sayfa taşması yok; uzun model isimleri sarılıyor. Tarayıcı hatası ve GET dışı istek yok.

Arayüz `npm run lint` ve `npm run build` ile geçti. Önceden mevcut üç ortak UI dosyasındaki Fast Refresh uyarıları sürüyor. Yerel `outputs/teacher-demo-v5-desktop.png` ve `outputs/teacher-demo-v5-mobile.png` görüntüleri incelendi; görüntüler Git dışındadır. Yeniden çalıştırma:

```powershell
cd web
npm run smoke:erpsim-learners -- http://127.0.0.1:8000 --screenshots
```

## Benzerlik riski ve sonraki deney

Nihai v3 referansına göre 32.558 geliştirme belgesinin 22.703 farklı normalize girdisi var; 9.855 belge ilk örnek dışındaki tekrarlar. Aynı girdili gruplarda zıt etiket yok. 17 pozitif grubun biri iki belge içeriyor.

**2.724 grup / 11.940 belge** mevcut katlar arasında dağılıyor. İki pozitif belge içeren bir grup da katlar arasında dağılmış. Kat 0/1/2 doğrulamasındaki örtüşen grup belge sayıları 3.975/3.974/3.991. Katlara özgü referanslar farklı olduğundan bu, bütün kat girdilerinin aynı olduğunun kanıtı değildir. OOF genelleme yorumundaki olası benzerlik riskidir.

Denetimler yeni model eğitmez, stres sonucu okumaz ve eşik/seçim değiştirmez. Sonraki deney için etiketlerden bağımsız **ham işlem imzasıyla grup ayrımı**, her katta yalnız eğitimde kurulan referans/kodlayıcılar ve yeni bağımsız veri veya kör uzman doğrulaması önceliklidir. Örneklem içi etiket oracle'ının sayısı model performansı olarak kullanılamaz.

## Metadata ve CI

[Plan, freeze, rapor ve manifest](docs/benchmarks/erpsim_learners_v5/) tamamlanan yerel çıktının aynı byte'lı metadata kopyalarıdır; veri, etiket satırları, özellik matrisleri, tahminler ve model ağırlıkları Git dışındadır. İki ek denetim JSON'u kendi kaynak/kod bağlarını taşır ve model manifestine dahil değildir. Manifesti tek başına indirmek çalıştırılabilir paket sağlamaz.

Temiz CI klonunda yayımlanmayan veri/ağırlık gerektiren kontroller atlanır. Yerel gerçek paket ve tarayıcı kontrolleri bu yüzden ayrıca raporlanır. CI sonucu yayımlanacak pull request üzerinde izlenmelidir.
