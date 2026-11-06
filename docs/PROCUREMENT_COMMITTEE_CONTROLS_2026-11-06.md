# Mal muayene ve kabul komisyonu kontrolleri

**Güncel devam · 1.15.0:** Açık ihale eşlemesine belli istekliler arasında ihale ve pazarlık usulü eklendi. [Yeni sürüm ve kanıtları](PROCUREMENT_COMMITTEE_METHODS_2026-11-06.md). Aşağıdaki 1.14.0 kayıtları kendi tarihli uygulamasını anlatır.

6 Kasım 2026. **1.14.0, doğrulanmış ZIP kopyasından çalışıyor.** Kullanıcının mevcut incelemesi, notları, geçmişi ve yedeği aynı; kullanıcı deposuna test kaydı yazılmadı. Genel proje hedefi aktiftir. Aşağıdaki ilk aday notları tarihsel kanıtı korur.

**Ek inceleme:** İlk aday pakette, görevlendirmenin duyurudan önce olması otomatik tutarsızlık sayılmıştı. Seçili hükümler bu genel sırayı koymadığı için bu ek koşul kaldırıldı. Duyuru tarihi geçiş kuralını seçmeye devam eder; bu değişiklik her önceki görevlendirmenin hukuken geçerli olduğunu söylemez. Eksik muayene tarihi, eski kurala bırakılan duyuru ve açık sıfır üye bildirimi için ayrı açıklamalar eklendi. Aşağıdaki 84 test ve iki model çağrısı ilk adayı belgeleyen tarihsel kanıttır; son adayın denetimleri ayrıca kaydedilir.

**Son kabul:** `11cf683` düzeltmesinde 89 odak test geçti. Duyurudan önceki görevlendirme karşı örneği iki gerçek API taslağı ve son pakette bir gerçek ekran üretimiyle sınandı; üçü de atıf/biçim denetimini geçti. Önceki iki çağrıyla birlikte beş gerçek çağrı kaydı vardır; bağımsız anlam/hukuk doğruluğu puanı yoktur. İlk adayın 1.379 testlik geniş koşusunda 1.378 test geçti; süreç başında yüklenen eski 13-örnek beklentisi başarısız oldu. Güncel 14-örnek testi nihai kaynakta ayrıca geçti. Nihai kodda tek temiz geniş koşu veya bu farklı koşuları toplayan bir başarı sayısı iddia edilmez. [Test kapsamının uzlaştırılması](benchmarks/committee_controls_v2/test-reconciliation.json).

Paketin kendi Python ortamında 14 karma inceleme, iki özgün 1.13.0 ayrı tıbbi koşul vakası dahil, aynı sonuç/not/durumla geri yüklendi. Ekranda üretilen yeni kayıtla birlikte temiz ZIP kopyasında 15 karma inceleme API ve arayüzde açıldı; yedek içeriği aynı kaldı. Kaynak koşulları görünür, atıf belirteçleri bağlı; 390 pikselde taşma ve istenmeyen model çağrısı yok. Kullanıcıya geçen uygulamanın sürümü ve 33/33 belge bütünlüğü ekranda görüldü. Bu sayı bütün mevzuatın güncelliğini veya hukuk doğruluğunu ifade etmez. [Nihai dağıtım kaydı](benchmarks/committee_controls_v2/release.json).

## Davranış ve sınırlar

Kabul miktarının ödenen miktarla eşleşmesi, muayenenin yetkili komisyonla yapılmış olduğunu göstermez. Her teslim/kabul kaydı için isteğe bağlı iki kontrol eklendi:

- Kuruluş: aktif üye sayısının en az üç ve tek olması; başkan, işin uzmanı ve yedek görevlendirilmesi; komisyonun tamamının ara denetimi gerçekleştiren personelden oluşturulmaması.
- Fiilî katılım: tek muayeneye katılan yetkili üye sayısının o muayenede görevli aktif üye sayısına eşit olması. Malın kabul edilmiş/reddedilmiş olması bu kontrolü kaldırmaz. İmza veya kabul onayından katılım çıkarılmaz.

Boş sayı bilinmiyor, `0` açık yokluk beyanıdır. Başka kabul kaydından bilgi ödünç alınmaz. Kişi adı/hasta bilgisi gerekmez. Asıl/yedek kişi eşleşmesi, yetki ve belgenin içeriği otomatik doğrulanmaz. Sayı eşitliği hukuki uygunluk onayı değildir; bir olay kaydı bütün muayenelerin tamlığını kanıtlamaz.

Otomatik yöntem eşlemesi yalnız açık ihale sonucu mal alımı içindir. Doğrudan temin dışlanır; diğer/bilinmeyen usul tamamlanmış inceleme sayılmaz. Hizmet/yapım komisyonları ayrı kaynak ve veri eşlemesi gerektirir. Önceki dış raporun eksik kimlik, komisyon sayısı ve tarihleri uydurulmadı; yeni çalışma örneği açıkça sentetiktir.

## Birincil metin ve tarih

[KİK güncel dosyasında](https://www.kik.gov.tr/DokumanDownload.aspx?DokumanID=1426) seçili m.6/1–2 ve m.7(b) kullanılır. Bu dosyanın doğrulanmış gözlemi 01.11.2026'dır; 06.11.2026 yeniden indirildiği iddia edilmez. Yeni denemeler bağlantı hatası verdi.

[KİK arşiv dizini](https://www2.ihale.gov.tr/mevzuat/yonet/mky/m.htm), [2005 değişikliği](https://www2.ihale.gov.tr/mevzuat/yonet/mky/muay.kab.zip) ve [özgün 2002 dosyası](https://www2.ihale.gov.tr/mevzuat/yonet/mky/malalim_uygkab.zip) 06.11.2026 tarihinde alındı. Değişiklik m.2, güncel m.6/1–2 ile eşleşti. M.14 ve dizin 22.07.2005 başlangıcını bağlar; geçici m.1 önce duyurulan işleri eski kurala bırakır. Kuruluş kontrolü bu nedenle ilan/yazılı duyuru tarihi ve referansı ister. Bu alan, yükleniciye muayene tarihini bildirme alanı değildir.

M.7(b) özgün ve güncel dosyada aynı; m.30 başlangıcı 01.01.2003. Tam yönetmelik, karar/oy hükümleri, ceza veya kamu zararı değerlendirmesi iddia edilmez. Dış rapordaki özel sözleşmenin on günlük bildirimi genel mevzuat kuralı yapılmadı.

`corpus_v6` değişmedi. Yeni `corpus_v7` özeti `a5877c318713fdb1ebff7fd938ea55ff5c0f8bfea551489d37283ebf292f3ea9`; 25 belge ve 51 seçili parça bütünlük denetiminden geçti. Bu sayılar hukuk doğruluğu oranı değildir. Eski m.2/24 kartı genişletilmedi; iki komisyon kartı ayrıdır. Eski hükümlerin kendi doğrulama son tarihleri korunur.

## Doğrulama

- Dört yeni test dosyasında tek temiz koşuda 84 test geçti: kaynak/tarih/bozulma, belirsizlik-sıfır, kapsam, bağımsız kayıtlar, Excel/JSON, eski kayıt ve karma yedek.
- Seçili 206 eski test son durumda geçti: ilk koşu 204 geçti; iki kaynak sayı/kart beklentisi güncellenip ayrıca geçirildi. Tek temiz 206 test koşusu diye sunulmaz.
- Beş özgün 1.13.0 incelemesi ve bir yeni komisyon incelemesi aynı yedekte geri yüklendi. Özgün sonuçlar aynı; 1.13.0 arşivi özeti `073668c0b58cbf2c6558627bb7154d16da03aece79b2c4e83fc11b2ca91c5361`.
- İki gerçek Gemma yazım çağrısı: kuruluş 22,273 saniye, katılım 3,015 saniye. Her istekte tek kaynak ve resmî parçaları vardı; ikisi de atıf/biçim denetiminde kabul edildi. Ham yanıtlar saklandı. Bağımsız anlam/hukuk doğruluğu puanlanmadı.
- Gerçek taslaklı kayıt raporlandı, kaydedildi ve yedekten aynı sonuçla geri yüklendi. Ekranda iki taslak kaynak adı/maddesiyle açıldı; bu açılışta model çağrılmadı.
- Edge üzerinde beş form sonucu, ondalığın kesilmeden reddi, kapatınca temizleme ve 390 piksel taşmama doğrulandı. Beklenen hatalı ondalık isteği HTTP 422 verdi; uygulama çalışma hatası yoktu. İlk taslak ekranı geçişi kaydedilmemiş örnek uyarısında durdu; sonraki tamamlanmış deneme kabul kaydıdır.
- Ekran derlemesi geçti; denetleyicide yalnız üç eski uyarı var. Kullanıcı sürümü, kayıt listesi, dosya/not/geçmiş tabloları ve yedek vakaları aynı. Kullanıcı deposuna test satırı yazılmadı.
- Önceki 276 yanıtlık ilişki deneyinin donmuş planı ve sonuç tekrarı aynı; yeni model çağrısı yapılmadı. Araştırma modülleri değiştirilmedi.

Model önceki donanım ölçümlerindeki `gemma4:12b-it-q4_K_M`; bu tur başka model veya bulut çağrısı yok. İki çağrı model sıralama deneyi değildir. Bu sonuçlar gerçek kurum başarımı veya bağımsız hukuk yeterliliğini kanıtlamaz.

Ücretsiz DeepSeek mimari inceleme ve tek dosyalık ekran uygulaması tamamlandı. Gemini mimari incelemesi doğru modelle tamamlandı; desteklenmeyen tarih değişikliği iddiası birincil metne göre kabul edilmedi. Son DeepSeek kontrol incelemesi zaman aşımına uğradı; başarı sayılmadı. Ana ajan dosyaları ve çıktıları kontrol etti.

## Açık işler

1.14.0 dağıtım kabulü tamamlandı. Gerçek kurum verisi, bağımsız etiketler ve hukuk değerlendirmesi eksik; yeni test sayısı bu açıkları kapatmaz. Yapım/götürü bedel sözleşme, diğer ihale usullerinin komisyon eşlemesi ve diğer hastane satın alma süreçleri tam kapsam değildir. Seçili komisyon metninin son güncel gözlemi 01.11.2026 kalır; kaynak tarihi ileri alınmadı. Genel hedefin tamamlandığı söylenmez.

## Paket

[Windows paketi](../output/releases/2026-11-06/committee/satinalma-inceleme-windows-x64-1.14.0.zip): 4.835 dosya, 306.905.391 bayt. SHA-256: `452b00a377871b199ad118a6e13713f05bdca889fe3e35bbfee42654d151872f`. Her dosya manifestle karşılaştırılıp yeni klasöre çıkarıldı; kullanıcı veri tabanı pakette yok. Çalışan uygulama: [yerel inceleme](http://127.0.0.1:8780).

Ham yerel kanıt: `output/acceptance-committee-20261106/`. Seçili yeniden inceleme kayıtları: [kanıt manifesti](benchmarks/committee_controls_v1/manifest.json).
