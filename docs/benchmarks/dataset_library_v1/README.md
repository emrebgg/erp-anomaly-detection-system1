# Çok kaynaklı gerçek uygulama kabulü

**Tarihsel V1 kanıtı.** [V2 düzeltmeleri](../../LIBRARY_LEARNING_V2_2026-11-10.md) geçerlidir: ERPsim indirim/hurda etiketleri ve SAP klon ayrımı değişti. Aşağıdaki eski oranlar güncel başarı değildir; eski kanıtlar değiştirilmeden korunur.

10 Kasım 2026. [Gösterim, kaynaklar ve ölçüm sınırları](../../MULTI_DATASET_2026-11-10.md).

Güncel kodda **50 Python / 64 arayüz testi** geçti; arayüz derleme ve lint
kontrolü geçti. Küçük test girdisinde sklearn'in örneklem üst sınırını
otomatik azaltmasına ilişkin üç uyarı var; başarısız test yok.

## Kaynak kurulumunda gerçek tarayıcı çalıştırması

- 17 paket / 11 aile görüldü; kurulu **16 paket / 306.884 girdi** canlı işlendi.
- Etiketler öğrenme/eşikte kullanılmadı; kaynak grubu kesişimi sıfır. 9 genel
  kaynakta öğrenilmiş Isolation Forest, ayrı geçmişli Türkiye süreç girdisinde
  30 öğrenme / 20 kalibrasyon / 2 hedef puanlama doğrulandı.
- Yeni OCEL/NAO kanıt kimlikleri, yabancı kaynakta Türk hukuku çekimserliği,
  Türkiye ihalesinde gerçekten getirilen doğrulanmış hüküm sınandı.
- **16 gerçek Gemma çağrısı / 16 kabul edilmiş kanıt seçimi**. Bu sayılar
  hukuk/anomali doğruluğu veya bütün kayıtların LLM değerlendirmesi değildir.
- Sayfadan ayrılıp dönüş, yeniden yüklemede çağrı kaydı, kaynak ve bütün
  satırlı rapor indirme, bağımsız JSON kimliği hesabı geçti.
- 320/390/768/1440 genişlikleri ve koyu görünümde taşma/ekran hatası yok;
  dış ağ isteği ve oluşturulan kullanıcı kaydı sıfır.

[source/acceptance.json](source/acceptance.json) gerçek tarayıcı koşusudur.
[source/analyses.json](source/analyses.json) her kaynağın girdi, motor, rapor,
model ağacı kimliklerini; bütün sayıları ve TP/FP/FN/TN ölçümünü taşır.
Bu klasördeki `*-model.json` dosyaları gerçek istek/ham yanıt/model özetini
taşır. Her çağrının SHA-256 değeri ve bağlı analiz kimliği
`research_tools/record_library_acceptance.py` ile tekrar doğrulandı.
Tam satırlı girdiler/raporlar depoya çoğaltılmadı; yerelde
`output/playwright/library-final/` altındadır.

[repeatability.json](repeatability.json): ayrı uygulama süreçlerinde 16/16
kaynak analiz kimliği aynı. İlk temiz ZIP ile son ZIP'in tekrar çıkarılmış
kopyasında 14/14 tam analiz kimliği aynı; kaynak sayımı ve etiket ölçümü de
kaynak kurulumuyla eşleşti. Bu tekrar edilebilirlik kontrolüdür; doğruluk
oranını yükselten bağımsız bir deney değildir.

## Temiz Windows paketi

Yeni paket, lisansı doğrulanmış 14 normalleştirilmiş girdi ve ayrıca tam BPI
özgün kaynağı içerir. ERPsim ve Invoice Agent girdileri lisansı belirsiz
olduğu için yeniden dağıtılmaz. Kaynak seçimi/katalog/atıfları paket içinde
durur. Kullanıcı dosyası veya Ollama model ağırlığı pakete alınmaz.

[bpi-portable/acceptance.json](bpi-portable/acceptance.json), ilk temiz ZIP
kopyasında tam BPI ekranının 251.734 kalem / 1.595.923 olay / 79 aday sonucunu,
kanıt kimliklerini, rapor indirmeyi, durdurmayı ve aynı hash ile tekrarı
doğrular. Son teslim dosyasında bu adayla aynı uygulama/girdi baytları,
ayrıca güncel atıflar ve kabul belgeleri bulunur.

Depodaki `package_build.json` / `package_verification.json`, son ZIP'in
kimliği ve bütün dosyaların manifest kontrolüdür; bir ZIP kendi son hash'ini
içermez. `portable/`, ilk temiz ZIP kopyasının 14 girdili ekran çalıştırmasını
ve bir gerçek model çağrısını taşır. Son ZIP atıflar/kanıtlarla yeniden
paketlenir; bütün uygulama, arayüz ve girdi baytlarının adayla aynı olduğu
`runtime_equivalence.json` ile doğrulanır. Son ZIP'ten tekrar çıkarılan
kopyanın ekran kabulü depoda `final-portable/` altındadır. Her taşınabilir
koşuda bir gerçek model çağrısı yapılır; diğer 13 kaynakta ikinci kez LLM
üretimi iddia edilmez. Python sürümü değişirse motor kimliği farklı olabilir;
kaynak girdileri birebir aynı kalır.

[main/acceptance.json](main/acceptance.json), kullanıcıya açık 8786
uygulamasında 16 paket / 306.884 girdinin gerçekten işlendiğini ve üç kayıtlı
dosyanın aynı kaldığını gösterir. [Gerçek NAO çağrısı](main/nao_payments-model.json)
bu açık çalışma kimliğine bağlıdır; sonuç tarayıcıda görünür bırakıldı.

## Kaynak ve olumsuz kanıtlar

[research/](research/) indirme makbuzu ve yayıncı üst verileridir.
Kartel lisansı yayıncı API'sinde CC BY-NC 3.0; SynB2B CC BY 4.0 olarak
yeniden doğrulandı. NAO ticari olmayan araştırma koşulları uygulanır.
Kanada HTTP 429 ve yeni OCEL HTTP 410 erişimleri veri sayısına alınmadı.
Süreyi aşan ücretsiz ek inceleme başarılı denetim sayılmadı.

İlk SAP pilotundaki metin–ikili etiket dönüşümü hatası giderildi; son
sayılarda negatif kayıtlar gerçekten negatiftir ve yayıncı pozitif toplamı
test edilir. Kapalı Ollama'daki `ConnectError` ve geliştirmede motor değişince
eski rapora verilen HTTP 409 nihai başarıya dahil değildir.

**Sınır:** Modellerin bazı kaynaklarda precision/recall değeri zayıftır.
Kaynak çeşidi başarı değildir; aday kesin anomali/ihlal değildir. Türkiye
girdileri geliştirici kontrolüdür. Model burada sonlu kanıt seçimi yapar;
hesap gerekçesini serbest metinle yeniden yazmaz. Bağımsız uzman hukuk
doğruluğu veya gerçek kurum başarımı bu kabulün kapsamında değildir.
