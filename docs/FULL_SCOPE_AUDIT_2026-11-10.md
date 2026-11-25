# Uygulamanın tüm işlev kapsamı: denetim

10 Kasım 2026. Kapsam, çalışan masaüstü uygulamasının beş iş modülü,
veri kütüphanesi, özgün BPI taraması, kayıt/yeniden açma/yedek, rapor ve
insan değerlendirmesi ekranlarıdır. Eski araştırma deneyleri bağımsız
ürün özelliği veya gerçek kurum başarısı sayılmaz.

Somut hatalar yeniden üretilip düzeltildi:

| Alan | Sorun ve düzeltme |
|---|---|
| Not kaydı | Bekleyen kaydın yanıtı yeni yazılan metni siliyordu. Kayıtlar sıraya alınır; yeni düzenleme önceki yanıtla değiştirilmez. Hata/çakışmada yerel metin korunur |
| Durum değişimi | Başarısız kayıttan sonra başarı bildirimi çıkabiliyordu. Yalnız başarılı kayıttan sonra gösterilir |
| Yalnız kayıtlar | PDF/Word ve kısa yollar otomatik bulguları sızdırabiliyordu. Altı biçimde ayrı kaynak-girdi çıktısı; sonuç/not/model metni eklenmez |
| CSV | Formül gibi başlayan kaynak metinleri Excel tarafından çalıştırılabilecek biçimde aktarılıyordu. Metin olarak korunur; işaretli sayılar sayısal kalır |
| Mevzuat bağı | Aynı vakanın başka bulgusuna ait hüküm kullanılabiliyordu. Kaynak parçaları bulgu kimliğine bağlanır; çapraz atıf reddedilir |
| Atıf ve çekimserlik | Kaynak mevcutken boş atıf reddedilir; seçilen taslakta hüküm yoksa başka bulgunun kaynağı bu taslağı hukuken dayanaklı yapmaz |
| BPI kalıcı kayıt | Büyük kaynağın yeniden doğrulanması ve disk yazımı tarama kilidini tutuyordu. Okuma kilidi dışında sıralı yazım; kayıt hatası doğrulanmış taramayı başarısız yapmaz |
| Taslak sürümü | Önceki yazım sürümünün gerçek yanıtı güncel denetimden geçmiş gibi görünebiliyordu. Ham yanıt değiştirilmeden geçmiş sürüm uyarısı eklenir |

Kanıtlar [`benchmarks/full_scope_audit_v1/`](benchmarks/full_scope_audit_v1/README.md)
altındadır. Gerçek Excel aktarımı, kaydetme, not, yedek/bozuk yedek,
eski yanıta karşı yeni düzenleme, beş modülde 19 örnek ve 12 ekranın
dört genişlikte görünümü sınandı. Altı rapor indirildi ve dosya içerikleri
ayrıca okundu; yalnız kayıt çıktısında otomatik sonuç ve not bulunmadığı
doğrulandı. PDF sayfaları da görsel olarak incelendi.

Yeni kaynak bağlarıyla gerçek yerel model çağrıları yapıldı. İlk ihale
yanıtı kaynak kimliği vermediği için reddedildi; başarılı yanıt sayılmadı.
İstek/yanıt silinmedi veya onarılmadı. Sonraki şema atıf zorunluluğunu
açıklar. Değişen alanların testleri ve temiz paket kabulü ayrı kaydedilir.
Geniş eski sürüm uyumluluk taramasının son sonucu kanıt dizinindedir;
bu belge paketlenirken bitmemiş kontrol başarılı ilan edilmez.

Son dış kabul: başlangıçtaki geniş regresyon taraması **104 modülde
1.672 test** ile bitti (53 dakika 43 saniye). Son değişiklikler ayrıca
**64 Python testi** ve gerçek uygulama akışlarıyla sınandı; **65 arayüz
testi**, derleme ve lint geçti. Bu kümeler örtüşür; sayıları benzersiz
test toplamı diye toplanmaz. Eski kayıt/yedekler ve kör değerlendirme
akışı da geçti.

Temiz V6 Windows paketinde not yarışı, altı dışa aktarım biçimi,
üç paketin 18.831 girdisi, tam BPI kaynağı ve **beş gerçek model üretimi**
geçti. Dört kütüphane ve bir BPI makbuzunun tamamı yeniden açıldığında
aynı; yeni model üretimi yok. Kaynak/paket skor, bulgu ve olguları aynı.
Mevcut üç kullanıcı dosyası/yedi olayın bütün satırları korunmuştur.

[Windows paketi](../output/local-build/releases/Cerno-20261110-flow-v6.zip),
478.015.239 bayt; 8.187 dosyası doğrulandı. SHA-256:
`cb42739feb9e72dc92621b2ceca15047547220f75bbc40be9538273afc27f76b`.
Paket içindeki bu belgenin önceki kopyası üretim anını, bu dış kabul ise
paket üretiminden sonraki denetimi gösterir.

Kaynak/etiket/model ayrımı ve önceki ölçüm protokolü değişmedi. Precision
ve recall birlikte yüzde seksen hedefine ulaşıldığı, model metinlerinin
anlam/hukuk doğruluğunun ölçüldüğü veya gerçek kurum uzman değerlendirmesi
yapıldığı ileri sürülmez. BPI gibi hukuk kapsamı bilinmeyen kaynağa madde
uydurulmaz. Sonuçlar inceleme adayı ve uzman öncesi taslaktır.
