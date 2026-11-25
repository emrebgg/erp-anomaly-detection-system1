# Canlı faturadan saklanan incelemeye — 12 Kasım 2026

Canlı fatura akışı artık kanıt dosyası, kapsam değerlendirmesi, gerçek yerel model
gerekçesi, sürüme bağlı insan formu ve yazdırılabilir rapora bağlıdır.
Yazılı gerekçe için Ollama ve `gemma4:12b-it-q4_K_M` gerekir. Bunlar uygulama
ZIP'ine dahil değildir. Model bağlantısı yokken kanıt/kapsam dosyası ve rapor
kullanılabilir; başarısız model denemesi başarılı metin gibi gösterilmez.

## Gösterim

1. **Canlı fatura analizi** ekranından tamamlanan 100.000 işlem sonucunu açın.
   **Adayların inceleme dosyalarını hazırla** düğmesi 1.551 model adayı için
   kaynak kaydı, 74 model girdisi, önceki eş işlemler, gözlemler ve altı kapsam
   kontrolünü hesaplayıp saklar. Bu düğme yerel model çağırmaz.
2. **Fatura inceleme dosyaları** ekranında ayrı sayaçları gösterin: 100.000 taranan
   işlem, 1.551 aday/kanıt dosyası, 1.551 mevzuat kapsamı doğrulanamayan kayıt,
   gerçek model yanıtları ve doldurulan insan formları. **Kanıt paketi hazır**
   ifadesi bütün gerekçe ve insan incelemelerinin tamamlandığı anlamına gelmez.
3. Bir kaydı açın. **Bu işlem için yerel modelle gerekçe yaz** gerçek Ollama
   çağrısı yapar. İsterseniz belirlediğiniz sayıda kayıt veya tüm bekleyenleri
   sıraya alın. Yanıtlar tek tek saklanır. **Geçerli gerekçe bitince durdur**
   devam eden isteğin ardından sırayı durdurur; sonraki başlangıç tamamlanmış
   kayıtları atlar. Kayıt başına en fazla üç deneme vardır. Başarısızlar ayrı
   gösterilir ve açık seçimle yeniden denenir. Bir tur en fazla 5.000 kayıt işler.
4. **İnsan incelemesi** formunu doldurup kaydedin. Kimlik/uzmanlık doğrulanmaz;
   form tamamlanınca hukuk veya anlam doğruluğu yüzdesi üretilmez. Form tam
   olarak görüntülenen açıklama/kanıt sürümüne bağlanır. Yeni model denemesinde
   önceki form geçmişte korunur, yeni yanıt için form bekliyor durumuna döner.
5. **Yazdırılabilir raporu aç**: gözlem, ham kayıt, önceki işlemler, model skoru,
   kapsam sınırı, varsa gerçek model metni ve insan formu aynı rapordadır.
   **Bütün inceleme dosyalarını indir** bütün taramanın girdisini, skorlarını,
   ayrı değerlendirme etiketlerini ve hazırlanan dosyaları dışa aktarır.

**Kayıtlı dosyalar** ekranında fatura incelemelerine geçiş vardır. Eski hukuki
incelemeler ve faturalar kendi doğrulama biçimlerini korur; fatura girdisi
varsayımlarla hukuki inceleme şemasına dönüştürülmez.

## Gerçek doğrulama durumu

- Açık ekrandaki özgün 100 binlik çalışma, bütün skorları yeniden üretilip
  girdi kimliği doğrulanarak saklandı; güncelleme sırasında kaybolmadı.
- **1.551 adayın tamamında** kaynak/model bağı, daha eski eş işlemler, paket
  kimlikleri ve altı kapsam kontrolü bağımsız olarak kontrol edildi.
- **3 kayıtta gerçek yerel Gemma çağrısı** yürütüldü; istek, ham yanıt, model
  kimliği ve kaynak kayıt bağlantıları saklandı. Bu, 1.551 kaydın tamamında
  model çağrısı yapıldığı anlamına gelmez. Kalan 1.548 kayıt sıraya alınabilir.
- İnsan formları **bekliyor**. Arayüz doğrulamasında bir forma yalnız açıkça
  test olduğu yazan not kaydedilip yeniden açılması kontrol edildi; ardından
  yalnız bu test notu temizlenip form boş/bekliyor durumuna alındı. Test işlem
  geçmişinde korunur; bütün ölçütler bekliyor bırakıldı.
  **Uzman onayı alınmış sayılmaz.**
- Yeniden açma, önceden saklanan taramaya dönüş, rapor, dışa aktarım ve
  375/768/1440/1920 genişlikleri gerçek tarayıcıda kontrol edildi.

## Kapsam sınırı

Bu veri B2B fatura geçmişidir. Sipariş/kabul belgeleri, kamu kurumu/yöntem
kapsamı, ihale tarihleri, sözleşme değişiklikleri, banka hareketleri/ödeme
dağıtımları ve yıllık ödenek bilgileri yoktur. Ülke kodu tek başına hukuk
kapsamını kanıtlamaz. Bu nedenle ilgili kontrollerin gerektirdiği eksik alanlar
gösterilir; **mevzuat araması yapılmış veya madde bulunmuş gibi gösterilmez**.
RAG kapısı kapsamdan çekilir; modelin kaynak listesi boş kalır. Dayanaksız
madde numarası üreten yanıt için dar bir ret kontrolü vardır; bu kontrol genel
anlam/hukuk doğruluğu doğrulaması değildir.

Model isteğine değerlendirme etiketi veya TP/FP/FN sonucu verilmez. Aynı
donmuş model/eşik kullanılır; yeni eğitim yapılmaz. Benzer tutar veya hesap
değişimi gözlemi tek başına ihlal/hile kanıtı değildir. Girdi karşılaştırmaları
SHAP veya nedensellik olarak sunulmaz. Gerçek şirket başarısı doğrulanmamıştır.

## Saklama

Hazırlanan tarama girdisi ve model bağlamı bilgisayarın uygulama veri klasöründe
kimliği doğrulanan sıkıştırılmış arşivde; dosya sürümleri, model yanıtları ve
insan notları ayrı fatura inceleme deposunda tutulur. Bu kayıtlar yeniden açılır;
yeniden açmak model çağrısı yapmaz. Yeni canlı tarama eski saklanan taramaları
silmez. Model/girdi ve kayıt kimlikleri uymayan dosyalar reddedilir.

Genel hukuki dosya yedeği bu ayrı faturaları kapsamaz. Fatura ekranındaki
dışa aktarım bir kanıt kopyasıdır; başka bilgisayarda otomatik içe alma henüz
desteklenmez. Uygulama kapanmadan saklanmamış canlı tarama geçici kalır.

[Makineyle okunur test ve çalışma kanıtları](benchmarks/invoice_workflow_v1/README.md).
