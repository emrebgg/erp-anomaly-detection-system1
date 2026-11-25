# Gerçek kaynak → bulgu → mevzuat bağlamı → yazılı model taslağı

10 Kasım 2026. V2 model protokolü/değerlendirme sonuçları korunur. Bu değişim
yeni bir başarı oranı iddiası veya bağımsız hukuk doğrulaması değildir.

## Değişen davranış

Veri kütüphanesinde önceki model yalnız izinli bulgu/kaynak kimliklerini
seçiyor, ekranda önceden hesaplanmış gerekçe gösteriliyordu. V3'te yerel
Gemma gerçekten Türkçe açıklama yazar: gözlem, inceleme nedeni, alternatif
açıklama, koşullu mevzuat ilişkisi ve istenecek belgeler. `draft.text` gerçek
yanıttaki `reasoning` alanıdır; hazır gerekçe ile değiştirilmez. İstek, ham
yanıt, kurulu model kimliği, analiz ve açıklama hash'leri korunur.

JSON biçimi ve bulguya izinli kayıt/kaynak kimlikleri denetlenir. `accepted`
bu denetimdir; `semantic_validation=false`, `legal_validation=false` kalır.
Serbest metin çıkarımlarının doğruluğunu uzman incelemelidir. En çok üç
bulgu yazılır; bu, bütün veri setinin LLM incelemesi değildir. Kesilmiş,
yanlış modelden gelen veya izinsiz kimlikli yanıt kabul edilmez. 32.768
bağlam ve 2.200 çıkış tokeni kullanılır; 28 KiB üstü istek, kanıtları sessizce
kesmek yerine reddedilir. Ücretli/cloud fallback yoktur.

Gerçek deneme metninde bütçenin oran karşılığı ile ayrı standart parasal
limitin karıştırıldığı görüldü. O yanıt anlam/hukuk açısından başarılı
sayılmadı; tarihsel makbuzu korunur. Güncel yıllık bütçe taslakları nitel
metinle sınırlıdır: üç metin alanında rakam üretimi istekte yasaklanır ve
yanıtta denetlenir. Tutar, tarih, yüzde ve eşikler hesaplanan
olgularda korunur. Bu önlem bütün olası dil/anlam hatalarını doğrulamaz.

Temel Türkiye bulgularında olgu kimliği üzerinden gelen kanıt bağının
kütüphane sınırında kaybolduğu da düzeltildi. Örneğin `O1`, motorun kanıt
kimliğidir; özgün kayıttaki `orders/o` ile eşlemesi ekranda açılır. Yeni
regresyon kontrolü bu eşlemeyi doğrudan özgün girdiye kadar izler.

Yerel sağlayıcının bütçe metnini kesip bozuk JSON ürettiği bir deneme de
reddedildi. Şema `pattern` kısıtı kaldırıldı; rakam denetimi uygulamada
zorunlu kaldı. Bu değişimden sonra aynı yerel uygulama istemcisiyle iki
önceden sınırlanmış deneme, ilk istekte geçerli nitel taslak verdi. Kesilmiş
yanıtta yalnız aynı tam isteğe en çok bir tekrar vardır; bütün ham yanıtlar
ve gerçek POST sayısı makbuzda tutulur. Tekrar da eksikse taslak reddedilir.
İzinsiz kimlik, yanlış sayı veya anlam hatası onarılarak kabul edilmez.

Hesaplama motoru kimliği yalnız skoru/olguları üreten modüllere bağlanır.
Yazım ve mevzuat getirme sürümü ayrı `explanation_engine_sha256` ile kayda
geçer. Bir açıklama metni değişikliği hesaplanmış skorları değiştirmiş gibi
gösterilmez; skor/özellik/kaynak değişikliği ise önceki analizi geçersiz kılar.

Tamamlanan çoklu çalışmalar ve bütün model yanıtları artık veri klasöründe
atomik olarak saklanır. Yerel özel anahtarla bütünlük doğrulanır; anahtar
dağıtıma/yedeğe eklenmez. Açılışta kaynak/etiket dosyalarının kimliği,
hesaplama sürümü, bütün raporlar ve model makbuzları denetlenir. Uyumsuz,
bozuk veya eksik kayıtta eski sonuç sessizce kullanılmaz. Kalıcı yazma
başarısızsa hesaplanan sonuç bu açılışta korunur ve kullanıcıya indirmesi
gerektiği söylenir. Bu, yeni hesaplama veya model çağrısı değildir.

## Gerçek Avrupa kaynağı ve tarihler

Tam özgün BPI taramasındaki adaylar da aynı gerçek yazılı model üretimine
bağlandı. Özgün olay kimlikleri ve hesaplanan bulgular gönderilir; anonim
kurum için hukuk kapsamı doğrulanmadığından kaynak listesi boş ve çekimser
kalır. Deterministik tarama ile isteğe bağlı model yazısı ayrı tutulur.
Tarama hash'i yazıyla değişmez. Tam tarama ve ham model makbuzları özel
yerel anahtarla imzalı `dataset-full` önbelleğinde saklanır; bu klasör ve
anahtarı dağıtım paketine alınmaz. Yeniden açma model çağrısı yapmaz.

Gerçek ilk BPI metni fatura girişini mal kabulü sırasıyla karıştırdı.
Son sürüm model girdisini kontrolün kendi dayanak olaylarına daraltır.
Fatura giriş kontrollerinde gerekçe/hukuk metnindeki mal kabulü, teslim ve
ödeme sözcükleri ihtiyatla reddedilir; eksik bilgi fatura ve kapatma
kayıtlarını istemelidir. Bu dar kontrol genel anlam doğruluğu değildir.
Eski gerçek yanıtlar hata geçmişi olarak korunur, başarılı hukuk sonucu
sayılmaz. Son örnek metin ve kanıtı ayrıca yeniden incelendi.

[Yayıncı veri paketi](https://zenodo.org/records/17595875), aynı 18.807
etiketi bilinen kayıttır; yeni bağımsız veri ailesi değildir. 3.842.670
etiketsiz gözlem negatif yapılmaz. Ham `.Rdata` kimliği
`fb660073a9bee5cd5eae992718b675c07863147ad28cf386e2af5f191b82f588`
doğrulandı; iki ilan sütununun `Date` sınıfı özgün dosyada yeniden okundu.
[R'nin resmî Date belgesi](https://www.stat.ethz.ch/R-manual/R-devel/library/base/html/Dates.html)
uyarınca 1970-01-01 sonrası tam gün ofsetleri takvim gününe dönüştürüldü.
Eksik/kesirli/uygunsuz değerler tarih olarak doldurulmaz; ham ofset kanıtta
korunur. Bu işlem, kaynak ilanının bağımsız belge doğrulaması değildir.

32.460 ilan olayı vardır. Teklif/sözleşme imzası/ödeme olayı eklenmedi.
Kaynak ihale kimliği vermediğinden olaylar ve geçişler tekil ihale sayısı
olarak sunulmaz. Aynı gün farklı etkinlikler sıralanmaz. Ülke/para birimi
ayrı tutulur. Yalnız üç kalibrasyon bileşeni olduğundan 15 bağımsız grup
gerektiren bekleme eşiği kurulamadı; akış özeti gösterilir. Üç sonuç ilanı
çağrı ilanından önce görünür; ilan eşlemesi/düzeltme/aktarım için adaydır,
gerçek usulsüzlük veya zaman sırası kanıtı değildir.

Bu olaylar denetimli veya etiketsiz karşılaştırma modelinin özelliğine
eklenmedi. Model, eşik, öğrenme referansı, ayrım, confusion matrix ve
V2'ye karşı bütün metrikler değişmedi. Denetimli modele yeniden ayar yoktur.

## Mevzuat güzergâhı

[AB Yayınlar Ofisinin resmî özgün metni](https://publications.europa.eu/resource/cellar/ccccda77-8ac2-4a25-8e66-a5827ecd3459.0034.01/DOC_1)
yerel arşivde hash ile doğrulanır; 101. madde paragrafları arşivden yeniden
çıkarılıp paketle karşılaştırılır. Özgün belge hash'i
`c73c0c09eb9f0e53cbd14363577dce6fce8fef7bd303e514cda7c57b0b540682`.
2012/C 326/01 baskısıdır. EUR-Lex'in doğrudan sayfaları bu oturumda bot
kontrolü döndürdü; kullanılabilir resmî Publications Office arşivi kullanıldı.

Güzergâh yalnız yedi açıklanmış AB ülkesi ve 2013–2022 tam sayı ihale yılı
için, ML rekabet riski bulgusunda açılır. Etiket/kartel kimliği sorguya
girmez. Dar resmî metinde BM25 sıralaması yapılır; muafiyet koşulları da
korunur. Bu geniş mevzuat havuzundan kör doğru-madde bulma testi değildir.
Yılın ilk günü işlem tarihi yapılmaz. `historical_applicability_verified=false`
ve `applicability_proven=false` kalır. Anlaşma/uyumlu eylem, rekabet etkisi,
üye devletler arası ticaret etkisi, muafiyetler ve özgün işlem tarihindeki
hukuk sürümü ayrıca doğrulanmalıdır. Yalnız kaynak tarih sırası bulgusuna
rekabet hukuku bağlanmaz. Diğer yabancı kaynaklara Türk mevzuatı uygulanmaz.

## Kanıtların yorumu

`docs/benchmarks/library_flow_v3/` gerçek koşuların kabul makbuzlarını,
model yanıtlarını ve ekranlarını tutar. Tam raporlar `output/tests/`
altındadır. Kaynak/taşınabilir koşuları ayrı kaydedilir. Sentetik Türkiye
kontrolleri gerçek ERP başarısı sayılmaz; yayıncı simülasyonları da gerçek
kurum işlemi değildir. Dört gerçek kaynak ailesi Avrupa ihale, UK Contracts
Finder, UK NAO ödemeleri ve BPI2019'dur. Kaynakların sunmadığı modüller
zorla doldurulmaz; kapsam/eksik veri sonucu görünür.
