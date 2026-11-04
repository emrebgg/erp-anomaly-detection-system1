# Tipli kanıt ve sınırlandırılmış açıklama deneyi - ön plan

2 Kasım 2026. Deney sürümü `procurement_grounding_v1`. Yeni model çağrıları başlamadan yazılmıştır. Önceki `procurement_llm_v1`, 720 vakalık çalışma ve tespit modeli raporları değiştirilmez.

## Sorular ve tasarım

Önceki deneyde doğru kimliklere sahip metin miktarı tutara çevirebildi ve mevcut piyasa araştırması referansını eksikmiş gibi anlattı. Yeni soru: ölçü türü, karşılaştırmanın iki tarafı ve açık belge referansı durumunu eklemek **aynı serbest metin görevinin** sözleşme geçişini değiştiriyor mu? Ayrı mimari soru: LLM yalnız kanıttan üretilmiş atom ve izinli sunum seçebildiğinde, hangi içerik kısıtları uygulama tarafından korunabiliyor?

| Kol | Olgu paketi | Model görevi | Rol |
|---|---|---|---|
| `schema_base` | Önceki arındırılmış paket | Önceki talimat ve kimlik şemasıyla serbest metin | Aynı yeni vakalarda kontrol |
| `schema_typed` | Aynı paket + ölçü/karşılaştırma/belge durumları | Aynı talimat ve aynı kimlik şeması | Paket zenginleştirme etkisi; yalnız girdi eklenir |
| `bounded` | Hesaplanan atomlar ve izinli sunum seçenekleri | Serbest cümle üretmeden atom, biçim ve inceleme sorusu seçimi | Farklı mimari; serbest metinle aynı zorlukta bir görev değildir |
| `typed_template` | Aynı tipli kanıt | Model yok; ilk izinli sunum | LLM olmadan aynı içerik sınırını koruyan referans |

Birincil karşılaştırma `schema_typed` eksi `schema_base` **ham metin sözleşmesi geçiş oranı**dır. Aynı doğrulayıcı ve çağrıya uygun bütün benzersiz istek çiftleri kullanılır; başarısızlıklar paydadan çıkarılmaz. Kolların vakalara ağırlıklandırılmış sayımı ikincildir. Bu deney öğrenilmiş anlam doğruluğu veya hukuki başarı ölçmez.

`bounded` için ayrı doğal görev sözleşmesi, tam atom kapsaması, doğru bulgu bağlantısı ve izinli sunum ölçülür. Deterministik oluşturucunun kontrol ettiği tip/belge koşulları, **tasarım gereği sağlanan kısıtlar** olarak raporlanır. Bunlar modelin anlamsal doğruluk öğrendiğini veya bağımsız uzman onayını göstermez. Aynı içerik referansı model çağrısı olmadan üretilebildiği için LLM'nin okunabilirlik/yararlılık katkısı ölçülmüş sayılmaz.

## Veri ve bağımlılık

12 koşul × 5 sayısal/tarih ayarı = 60 yeni sentetik girdi. Miktar/sipariş, miktar/kabul, birim fiyat, birlikte miktar ve fiyat, yalnız onay referansı eksik, yalnız araştırma referansı eksik, iki referans eksik, tam dosya, kısmi aktarım, araştırmanın onaydan önce olması, aynı gün ve uyuşmayan birim bulunur. Aynı temel işlemden gelen koşullar aynı `lines`/`documents` ayar grubunda kalır: 10 grup. Geliştirme testleri ayrı altıncı ayarı kullanır; model çıktısına göre değerlendirme örnekleri değiştirilmez. Üretici etiketleri geliştiriciye aittir; bağımsız dış veri veya uzman etiketi değildir.

Beklenen karşılaştırma değerleri, birim ve belge durumları üreticide motor çağrısı olmadan yazılır. Ayrı cevap dosyası modele gönderilmez. Tipli paketin bu beklentilerle eşleşmesi hazırlıkta kaydedilir. Bu kontrol, motor ve oluşturucunun ortak hata ihtimalini veya gerçek belge eksikliğini doğrulamaz.

Bulgusuz vakalarda model çağrılmaz. Tam olarak aynı istek gövdesi aynı kol içinde tek çağrıya birleştirilir; üretilen ham cevap üye vakalarda tekrar kullanılır. Vaka sayısı, benzersiz istek sayısı, tekrar kullanım ve gerçek POST sayısı ayrı yazılır. Farklı kollar arasında cevap paylaşılmaz. Eşleşmiş karşılaştırmada aynı iki isteği paylaşan vakalar tek çift sayılır. Çok az ve ilişkili arketip nedeniyle nüfus üstünlüğü, p-değeri veya genel güven aralığı iddia edilmez.

## Denetim kapsamı

Tipli katman yalnız mevcut sayısal olgudaki aynı birim ve beyan edilen büyük/küçük/eşit ilişkisini; onay/araştırma referansının varlık alanını; aynı gün içindeki sıra belirsizliğini korur. Bilinmeyen kontrol/tip, ilk hesaplanan gözleme döner ve `typed_supported=false` kalır. Referans eksikliği gerçek belgenin veya işlemin yokluğu değildir. Kaynaklar önceki tarih/kapsam filtresinden gelir; yeni hukuki hüküm üretilmez. 5018 m.33'ün açık güncelleme zinciri bu çalışmayla kapanmaz.

Serbest metinde miktar vakasının ilk cümlesindeki tutar/fiyat/bedel sözcükleri ve mevcut referansın eksiklik sözcükleriyle yakınlığı yalnız **inceleme bayrağıdır**. Kapsama ve yanlış alarm oranı bilinmez; sıfır bayrak doğruluk kanıtı değildir. Modelin kendi onayı, LLM hakemi veya sözcük taraması hukuk uzmanı yerine kullanılmaz.

Yapay hata ekleme denetimi: ek serbest metin, başka bulgunun atomu, yinelenen/eksik/bilinmeyen bulgu, izin verilmeyen biçim ve takip sorusu. Bu sınıflar için yanlış seçimin reddi ve doğru referansa geri dönüş sınanır. Çoğaltılmış test sayısı bağımsız hata türü sayılmaz. Retler ham cevapta korunur.

## Koşu ve dondurma

Yerel `qwen3.5:9b-q8_0`, önceki aynı model dosya özeti; sıcaklık sıfır, tohum 2209, bağlam 8192, çıktı 1800, düşünme kapalı, 120 saniye sınır. Kol sırası vaka/istek boyunca dönüşümlü. Zaman aşımı veya ret için tekrar, istem onarımı ve farklı model yok. Çağrı niyeti önceden, ham cevap sonradan yazılır. Kesinti tamamlanmış olabilir ise yeni cevap üretilmez; belirsiz başarısızlık kaydedilir. Bütün ham cevaplar kilitlenmeden değerlendirme raporu hesaplanmaz. Kod, protokol, kaynak, girdi ve model özetleri çağrıdan önce sabitlenir.

Süre ve tokenlar ayrı görevlerin betimsel maliyetidir. Sunum seçimi ve serbest cümle üretiminin farklı bilgi gereksinimi olduğu açık yazılır; görev farkı gizlenerek hız üstünlüğü kurulmaz. Metinler görüldükten sonra bu sürümün istemi, etiketleri, ölçüleri veya veri seçimi değiştirilmez.

## Literatürle ilişki

Fang ve diğerleri (2023), kural tabanlı içerik seçimi ile izinli yanıt dilbilgisini kullanan hibrit bir diyalog üretim mimarisi tanımlar. Burada onun bütün dataflow/dilbilgisi yöntemi uygulanmıyor; önceden hesaplanan atomlardan sınırlı sunum seçimi fikri satın alma bağlamında küçük ve açık bir sözleşmeyle sınanıyor. İnsan değerlendirmesindeki bulgular bizim Türkçe/hukuki doğruluk sonuçlarımız değildir. [Birincil makale](https://aclanthology.org/2023.findings-acl.351/).

Thomson ve diğerleri (2023) veri görünümlerini üst düzey içerik planı olarak kullanır. Bizim tipli paketimizin karşılaştırma taraflarını ve belge durumunu açık taşıması bununla kavramsal ilişkilidir; yöntem ve veri farklıdır. [Birincil makale](https://aclanthology.org/2023.inlg-main.16/). Huang ve diğerleri (ICLR 2024) dış geribildirim olmadan içsel öz düzeltmenin sınırlılıklarını inceler; buradan bütün öz düzeltme yöntemlerinin işe yaramadığı sonucu çıkarılmaz. Bu deneyde kendini onaylayan model yerine hesaplanan kanıt denetimi kullanılır. [Birincil makale](https://arxiv.org/abs/2310.01798).
