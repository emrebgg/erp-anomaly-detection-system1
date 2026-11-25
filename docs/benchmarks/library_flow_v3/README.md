# Gerçek uygulama akışı · son kabul

10 Kasım 2026. [Davranış, kaynak ve sınırlar](../../LIBRARY_FLOW_V3_2026-11-10.md).

## Güncel ana uygulama

`final_main/model-flow.json`: 16 paketin **306.884 girdisi** yeniden işlendi.
Her pakette seçilen aday ve ayrıca gerçek Avrupa ML/mevzuat örneği için
**17 gerçek yerel POST / 17 yapısal olarak kabul edilen yazılı taslak** var.
Yanıtlar, istekler, model kimliği, bağımsız hesaplama/yazım sürümleri ve
kanıt bağları ayrı makbuzlardadır. Her kayıt LLM ile incelendi denmez.

`final-recomputation.json`, bütün 16 raporun skor, eşik, metrik, satır,
bulgu ve olgu içeriğinin önceki tam tarayıcı koşusuyla aynı olduğunu
doğrular. Yalnız sürüm kimlikleri değişmiştir. Yeni model ayarı yoktur.
V2'deki precision/recall/F1 sınırları geçerlidir; birlikte yüzde seksen
hedefine ulaşıldığı iddia edilmez.

| Gerçek kaynak | Girdi | İnceleme adayı |
|---|---:|---:|
| UK Contracts Finder | 3.715 ihale sonucu | 71 kayıt |
| Avrupa ihale kaynağı | 18.807 kaynak satırı | 1.247 kayıt |
| UK NAO | 531 ödeme satırı | 4 kayıt |
| BPI2019, ayrı tam tarama | 251.734 kalem / 1.595.923 olay | 79 kalem |

Kontrol ve model işaretleri aynı kayıtta örtüşebilir; işaret sayıları
toplanarak tekil vaka sayısı yapılmaz. Bunlar doğrulanmış usulsüzlük sayısı
değildir. Diğer girdiler yayıncı simülasyonları veya açıkça belirtilen
Türkiye sentetik kontrolleridir. On yedi katalog paketi on bir ailedir;
aynı kaynağın tabloları bağımsız veri aileleri sayılmaz.

## Değişen akışın tarayıcı doğrulaması

`source_final_changed_flow/`: gerçek Avrupa kaydı **2951732**, ülke/yıl
kapsamı, resmî madde parçaları, kaynak olayları, gerçek yazılı LLM yanıtı,
koşullu hukuk bağı, eksik belgeler ve özgün kayıt eşlemesi. Ek bütçe
çağrısında tutarlar/ödenek oranı/standart limit hesaplanan olgularda kaldı;
modelin üç nitel metin alanında rakam yok. İki çağrı da ilk POST'ta geçti.
320/390/768/1440 genişliklerinde taşma, JavaScript hatası, dış ağ isteği ve
oluşturulan kullanıcı kaydı yok. Üç paket / 19.835 girdi bu değişim
kontrolünde işlendi; ana uygulamanın tam 16 paket koşusu ayrıca yukarıdadır.

`python-tests.xml`: **98 Python testi**, ayrıca **64 Vitest**, arayüz derleme
ve lint kontrolleri geçti. Kaynak değiştirme/yanlış kimlik/kesik yanıt/
yanlış model/yanlış sayısal bütçe metni/tek tekrar sınırı sınandı.

`user-database-preservation.json`: mevcut **3 dosya / 7 olayın bütün
satırlarının** önce/sonra kimliği aynı. Kullanıcı dosyaları örnek veriye
dönüştürülmedi, değiştirilmedi veya dağıtılmadı.

## Tam BPI kaynağı, model ve yeniden açma

`bpi_main/`: bütün özgün kaynak tekrar tarandı; 79 adaydan seçilen
**4507001456_00040** için gerçek yerel model yazısı, ham istek/yanıt,
dayanak olayları, rapor ve indirilen kanıt dosyası var. Fatura girişinden
önceki muhasebe kapatma kaydı yaklaşık 77,5 gün fark gösterir. Model,
karşı açıklama ve özgün fatura/sisteme giriş/kapatma belgelerini ister.
Anonim kurumun hukuk kapsamı bilinmediğinden mevzuat çekimserdir.

`pre_bpi_scope_guard/`: ilk deneme fatura girişini mal kabulüyle karıştırdı;
bu anlam hatası başarı sayılmaz. Ara denemelerde eksik belge ve ödeme
sözcüğü sorunları görüldü. Son sürüm, yalnız kontrolün dayanak olaylarını
gönderir ve fatura kontrollerinde bu gözlenen dar sözcük/belge sorunlarını
reddeder. Bu genel anlam doğrulaması değildir. Ham denemeler silinmedi.

`persistence/main_final/`: uygulama kapatılıp açıldı. Tam BPI taraması,
dört gerçek deneme ve son makbuz bütünüyle aynı; tarayıcıda yeni POST yok.
Aynı anda 16 paketin 306.884 girdili kütüphane analizi de yeniden açıldı.
`persistence/second-reopen.json` kütüphanedeki 18 gerçek POST'un korunduğunu
gösterir; bunlar BPI denemelerinden ayrıdır. Kayıt dosyasının özel anahtarı
ve kullanıcı veritabanı bu kanıt arşivine alınmaz.

Tam kaynak arayüzünün ilerleme, iptal/hata, tekrar, filtre, indirme ve
dar/koyu ekran kontrolleri `bpi_source_regression/` içindedir.

## Taşınabilir paketler

Güncel **V5**, BPI model yazımı ve kalıcı kayıt özelliğini de içerir.
8.159 dosya doğrulandı; 476.382.423 bayt. SHA-256:
`842b77ffbe0667f1bd3467c660a0c628d50b370ca3525ce111e507560ee4e849`.
Son paket kimliği ve temiz açılış kabulü bu klasörde `package_*_v5.json`,
`portable_v5/` ve `persistence/portable_v5/` dosyalarındadır. Bu dış kabul
paket üretildikten sonra oluşur; ZIP kendisinin son hash'ini içermez.
Paketin içindeki bu belge V5 paket denetiminden önceki kaynak kabulünü
belgeler. Kullanıcı veritabanı, özel önbellek anahtarı ve model ağırlığı
dağıtılmaz. Lisansı doğrulanmayan iki girdi dışarıda; 14 paket hazırdır.

`portable_v5_bpi/` temiz ZIP'in bütün BPI kaynağını taradığı ve bir gerçek
model yanıtı yazdığı kanıttır. `portable-v5-source-comparison.json`, BPI'nin
bütün rapor içeriğini (çalıştırma zamanı/kimliği dışında) ve üç kütüphane
paketinin bütün skor/olgu/metriklerini ana uygulamayla karşılaştırır.
`persistence/portable_v5/`, BPI ve AB/bütçe olmak üzere üç model
makbuzunun tamamını yeniden açıldığında birebir karşılaştırır; yeni POST
ve tarayıcı hatası yoktur. İlk açılış bitmeden yapılan bir kontrolün bağlantı
reddi kabul sayılmadı; başlatıcı hazır sonucundan sonraki bütün denetimler geçti.

Önceki **V4**, `portable_v4/` içindeki üç paket/19.835 girdi ve iki gerçek
model yanıtıyla sınandı; `persistence/portable-v4-reopen.json` bunları yeni
çağrı yapmadan yeniden açar. BPI yazım genişletmesi V4'te yoktur.

## Önceki paket kanıtları

`package_build_r3.json` ve `package_verification_r3.json`: önceki R3 ZIP'in
**8.059 dosyası** yeni klasöre açılmadan önce manifest ile doğrulandı.
SHA-256: `34fccd7ddadc5d0fcc5680364296903218f74c46e35b28d4451188a10ff1724e`.
Kullanıcı veritabanı ve model ağırlığı yoktur. Lisansı doğrulanmayan ERPsim
ve Invoice Agent girdileri dışarıda; 14 paket hazırdır. Tam özgün BPI kaynağı
da vardır. Yerel model ayrıca kurulu olmalıdır.

`pre_budget_guard/portable/`, hesaplama kodu aynı R1'in 14 paketlik tam
tarayıcı koşusudur. Son R3'ün değişen yolu, yeni açılmış gerçek paketten
`portable_final_changed_flow/` içinde üç paket ve iki gerçek model
çağrısıyla tekrar sınandı. `portable-final-comparison.json`: kaynak ve
R3'te bütün bu satırların skor/olgu/kararları, metrikleri ve sürüm dışındaki
rapor içeriği aynı. Python sürümleri farklı olduğundan sürüm hash'leri
aynı olmak zorunda değildir. Son koşu makbuzları ZIP üretiminden sonra
oluşur; bu dış kabul dosyaları kendilerini ZIP'in içine eklemez.

## Saklanan başarısız denemeler ve gerçek sınırlar

`pre_budget_guard/` ve `source/` eski tam koşulardır. İlk bütçe metni iki
farklı parasal sınırı karıştırdı; ID denetiminden geçmesi anlam/hukuk
başarısı sayılmadı. Bu hata nitel bütçe yazımı ve rakam reddi ile ele alındı.
`failures/` kesilmiş/bozuk bütçe yanıtını tutar; onarılıp başarılı cevap
yapılmadı. Şema regex'i kaldırıldı; rakam kontrolü uygulamada kaldı.
`budget-final-trial-*` aynı yerel istemciyle önceden ikiyle sınırlanmış
gerçek denemelerdir; ikisi de ilk POST'ta geçti. Otomatik olarak yalnız
kesilmiş yanıta en fazla bir aynı-istek tekrarı vardır; bütün yanıtlar ve
gerçek POST sayısı korunur. Süreyi aşan tarayıcı beklemeleri ve geliştirme
sırasında iptal edilen/eskimiş koşular başarı sayılmadı.

`accepted`, JSON ve izinli kimlik bağlarının kabulüdür. **Metin anlamı ve
hukuk doğruluğu otomatik doğrulanmış değildir.** TFEU kaynağı koşullu
bağlamdır; tarihsel uygulanabilirlik/anlaşma/ticaret etkisi/muafiyetler
kanıtlanmadı. Avrupa süreç referansı yetersiz olduğundan gecikme eşiği
uydurulmadı. Gerçek kurum doğruluğu veya bağımsız kör hukuk testi yoktur.
