# Uzman erişimi olmadan açıklama deneyi: önceden belirlenen plan

2 Kasım 2026. Sürüm: `procurement_llm_v1`. Bu metin yeni model çağrıları başlamadan yazılmıştır. Makine planı, veri/cevap/olgu paketleri ve uygulama özetleri `output/procurement_llm_v1/plan.json` içinde dondurulur. Önceki model veya veri deneyleri değiştirilmez.

Kullanıcı uzman ve kurum verisine erişemediğini bildirdi. Çalışmanın mevcut kapsamı sentetik satın alma kayıtlarında kontrol işaretleri, seçili kaynakların tarih/kapsam politikası ve gerekçe üretiminin denetlenebilirliğidir. Hukuki doğruluk, insan okunabilirliği ve gerçek hastane başarısı bu deneyde **ölçülmez**. Uzman erişimi sonraki geliştirmelerin önkoşulu değildir; dış geçerlilik sınırı ve gelecek çalışma olarak kalır.

## Örnekler ve kollar

Önceki geliştirici stres üreticisinden 12 açık koşul × 4 farklı ekonomik/tarih ayarı = 48 vaka seçilir. Aynı aile ve ayarın varyantları aynı gruptadır. Bunlar önceki geliştirmede görülen arketiplerdir; yeni bağımsız test veya uzman etiketi sayılmaz. Mükerrer fatura, ödeme tutarı, eksik banka dayanağı, kabul belgesi/tamlık, doğrudan temin dosyası, kalem fiyatı/miktarı, onay sırası ve kapsam dışı kontrol bulunur. Kaynak/eksik belge beklentileri üretimden önce ayrı cevap dosyasındadır; modele gönderilmez.

| Kol | İşlem | Karşılaştırmadaki rol |
|---|---|---|
| Şablon | Hesaplanan gözlemi ve izinli kimlikleri aynen aktarır; model çağrılmaz | Açıklama için deterministik referans |
| JSON | Aynı talimat ve kanıt paketi, yalnız JSON nesnesi biçimi | Serbest alan değerleri olan LLM çıktısı; bütünüyle sınırsız sohbet değildir |
| Şema | Aynı talimat ve kanıt paketi, bulguya özel sabit kimlik dizileri ve çıktı şeması | Yapısal kısıtlamanın eşleşmiş karşılaştırması |

Her iki LLM kolunda yerel `qwen3.5:9b-q8_0`, aynı kurulu dosya özeti, sıcaklık sıfır, tohum 2209, bağlam 8192, çıktı sınırı 1800 ve 120 saniye bekleme sınırı kullanılır. Düşünme kapalıdır. Tek fark `format` alanıdır. Kol sırası vakalar arasında dönüşür. Boş bulgulu vakalar için iki kolda da çağrı yapılmaz; bunlar model başarısı sayılmaz. Isınma üretimi, otomatik tekrar, başka model, çıktı onarımı veya başarısız vakayı değiştirme yoktur. Kesilen çağrının tamamlanıp tamamlanmadığı bilinmiyorsa tekrar üretilmez; başarısızlık kaydedilir.

## Sonuçlar görülmeden belirlenen ölçüler

Birincil ölçü, çağrıya uygun **bütün vakalarda** şema kolu eksi JSON kolu ham çıktı sözleşmesi geçiş oranıdır. Başarısız/zamanı dolan üretimler paydada kalır. Sözleşme: ayrıştırılabilir katı şema, tam bulgu kapsaması, tam olgu/kaynak kimlikleri, rakamsız metin ve mevcut üretim doğrulayıcısının yasak sözcük/atıf denetimleri. Bu, doğru anlam veya doğru hukuk ölçüsü değildir. Şablondaki hesaplanmış rakamlar modelin rakamsız metin şartına tabi değildir; ortak kimlik/kapsama denetimi ayrıca verilir.

İkincil ölçüler ayrıştırma, kapsama, atıf, reddetme kodları, çağrı süresi ve token sayısıdır. Şablona geri dönüş LLM başarısına eklenmez. Ham reddedilen cevaplar korunur. Her kol için çağrısız vaka, başarısız çağrı ve gerçek çağrı sayıları ayrıdır.

Dört sabit sözcük örüntüsü deneme amaçlı inceleme bayrağı üretir: miktar vakasında ilk cümlede tutar/fiyat/bedel sözcüğü; araştırma referansı var olan dosyada ilk cümlede araştırma-eksiklik örüntüsü; eksik aktarımda kesin olumsuz kabul örüntüsü; izinli kaynak yokken mevzuat sözcükleri. Sonuncusu olumsuzlanan ifadeleri de sayar. Bayrakların yanlış pozitif/negatif oranı bilinmez; **hata etiketi, anlamsal doğruluk, çıkarımsal destek veya hukuk başarısı** diye yorumlanmaz. Hiç bayrak bulunmaması metnin doğru olduğunu göstermez. Ayrıştırılamayan çıktılar bayrak açısından değerlendirilemez; eksik gözlem gizlenmez.

Eşleşmiş fark için aynı aile/ayar grupları 2000 kez yeniden örneklenir; sabit hesap tohumu 20261102. Aralık, seçilmiş geliştirici örneklerine koşullu betimseldir; tek model/tohum ve ilişkili arketiplerle genel nüfus üstünlüğü veya doğrulanmış istatistiksel hipotez sonucu iddia edilmez. Hız ölçümü tek bilgisayarda yükleme/önbellek etkilerini içerir.

## Kayıt ve sonlandırma

1. Kod, örnek, etiket, olgu, kaynak ve model özetleri çağrılardan önce sabitlenir.
2. İstek niyeti çağrıdan önce, ham cevap ve süre her çağrıdan sonra kaydedilir. Devam işlemi tamamlanan çağrıları tekrarlamaz.
3. Bütün ham cevaplar kilitlenir; ancak bundan sonra ölçüler hesaplanır.
4. Rapor ve bütün dosyalar özetlerle doğrulanır; cevaplar görülerek bu sürümün istemi, örnekleri veya ölçüleri değiştirilmez.

Mevcut olgu paketindeki bilgi kaybı da sınırdır: örneğin eksik onay belgesi belirtilse bile mevcut piyasa araştırma belgesinin tam alanı modele aktarılmıyor. Şema bu bağlam eksikliğini kendiliğinden çözmez. Sonraki değişiklik yeni deney sürümü gerektirir.

Atıf ve doğruluğun ayrı boyutlar olarak ele alınmasına yöntemsel dayanak: [Gao ve diğerleri, ALCE, EMNLP 2023](https://aclanthology.org/2023.emnlp-main.398/). Buradaki dar sözleşme denetimleri ALCE'nin metriklerinin uygulandığı anlamına gelmez. Kullanılan JSON/şema mekanizması: [Ollama resmî belgeleri](https://docs.ollama.com/capabilities/structured-outputs), 2 Kasım 2026 tarihinde kontrol edildi.
