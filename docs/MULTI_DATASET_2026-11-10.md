# Çok kaynaklı çalışan uygulama ve gösterim

10 Kasım 2026. Cerno'nun **Veri kütüphanesi** ekranı, kaynağı girdiden yeniden
işler; hazır alarm listesi yüklemez. Katalog **17 paket / 11 kaynak ailesi**.
Geliştirme kurulumunda 16 paket birlikte çalışır; BPI'nin bütün özgün kaynağı
ayrı tam tarama ekranında çalışır. Lisansı belirsiz iki girdi taşınabilir
pakete alınmadığı için ZIP'te 14 kütüphane paketi ve ayrıca tam BPI vardır.

## Hocaya gösterim

1. [Veri kütüphanesini açın](http://127.0.0.1:8786/veri-kutuphanesi).
   **Seçili kaynakları analiz et** ile hesaplamayı başlatın. İlerleme canlıdır.
2. Tamamlandığında **Sonucu incelenecek veri seti** seçimiyle yeni **OCEL**
   kaynağını açın. Gerçek kaynak olay kimliği, model skoru, ayrı kalibrasyon
   eşiği ve varsa gözlenen bekleme gerekçesi birlikte görünür.
3. **NAO** kaynağına geçin: gerçek ödeme satırının tutarı ve özgün alanlarını
   açın. Türkiye kapsamı bilinmediğinden Türk hukuku getirilmediğini gösterin.
4. **Türkiye · süreç ve ayrı geçmiş** kaynağına geçin. 30 öğrenme / 20
   kalibrasyon geçmişiyle iki hedef süreç puanlanır. Makine öğrenmesi ve süreç
   bulguları farklı kökenlerle görünür. Bu veri geliştirici kontrolüdür.
5. **Türkiye · ihale bildirimi** kaynağında `tender:0`: gözlenen 0 gün ile
   10 günlük alt sınırı, kaynak belge kimliğini ve getirilen 4734/41 hükmünü
   açın. **Yerel modelle açıkla** gerçek model çağırır. Bu çağrı, hesaplanmış
   bulgu ve kabul edilmiş kaynaklar arasından kimlik seçer; serbest hukuki
   görüş üretmez. Ham istek, yanıt ve model kimliği raporda korunur.
6. **Bu analizi kanıtlarıyla indir** ile bütün satırları ve çağrıları alın.
   **BPI tam taraması** ile 251.734 kalem / 1.595.923 özgün olayın tamamını
   ayrıca tarayın. [BPI kabul kanıtı](benchmarks/bpi_full_live_v1/README.md)
   korunur: 79 aday / 210.125 işaretsiz / 41.530 kapsam dışı.

Kaynak tablosunun yüksekliği sınırlıdır; başlıklar sabittir. Sonuç bitince
bulgulara kayılır. **Bulguları aç**, ana sonuçlara doğrudan döner. Ana sayfa
ve sol menü bu akışı görünür kılar. Kaynakların türü ve uygulanamayan her
adımın nedeni ayrı gösterilir.

## Gerçekte hangi veriler işlendi?

| Paket | Girdi birimi | Kaynak satırı | İnceleme adayı |
|---|---:|---:|---:|
| SynB2B | 100.000 | 100.000 | 1.045 |
| FinRCA | 8.147 fatura | 63.259 bağlı satır | 148 |
| SAP muhasebe | 48.160 | 48.160 | 496 |
| SAP değişiklik | 50.320 | 50.320 | 1.040 |
| ERPsim | 59.852 belge | 200.629 | 654 |
| Contracts Finder | 3.715 sonuç | 3.715 | 71 |
| Avrupa kartelleri | 18.807 bilinen etiketli satır | 18.807 | 2.359 |
| Invoice Agent | 50 fatura | 50 | 1 |
| Türkiye satın alma | 1.016 kontrol girdisi | 6.680 | 344 |
| Türkiye süreç | 1 girdi / 2 hedef süreç | 25 hedef satırı, ayrıca 50 geçmiş süreç | 1 girdi |
| Türkiye ihale | 12 kontrol girdisi | 12 | 10 |
| Türkiye sözleşme | 12 kontrol girdisi | 12 | 12 |
| Türkiye ödeme | 4 kontrol girdisi | 25 | 2 |
| Türkiye bütçe | 12 kontrol girdisi | 12 | 1 |
| Yeni OCEL SAP P2P | 16.245 sipariş görünümü | 67.706 bağlı olay referansı | 152 |
| Yeni NAO | 531 ödeme | 531 | 4 |

Toplam 306.884 kütüphane girdisi aynı çalıştırmada işlenir. Farklı birimlerin
bu toplamı, bağımsız olay/kurum sayısı veya başarı ölçüsü değildir. OCEL'de
özgün kaynak 24.854 olay / 74.489 nesnedir; paylaşılan olaylar farklı
sipariş görünümlerinde tekrar eder. SAP'nin iki tablosu aynı kaynak ailesi,
Türkiye varyasyonları tek geliştirici kontrol ailesidir.

## Yeni dış kaynak araştırması

- [OCEL Standard eski simülasyon kaynakları](https://ocel-standard.org/event-logs/simulations/legacy-logs/)
  üzerinden [Alessandro Berti'nin 2023 koleksiyonundaki P2P](https://zenodo.org/records/8433706)
  indirildi. Modern P2P kaynağıyla sayılar karıştırılmaz. ZIP kimliği
  `519c85cd0c28218fdef706ae1db0e4c324ac6f7612b366a339fc62c3715bb8e5`.
  Gerçek nesne niteliklerindeki sipariş kimlikleri kullanılır. Aynı olayı
  paylaşan siparişler aynı öğrenme/değerlendirme grubunda kalır. 1970 tarihli
  nesne nitelikleri olay yapılmaz. Lisans CC BY 4.0.
- [National Audit Office tedarikçi ödeme yayını](https://www.nao.org.uk/about-us/governance/transparency/payments-to-suppliers/)
  Ocak ve Mart 2026 CSV'leri gerçekten indirildi. İki dosyadan 531 geçerli
  satır; dipnotlar çıkarılır, negatif alacaklar ve özgün metinler korunur.
  Bu yayın eşik üstü ödemelerdir, bütün harcamalar değildir.
  [NAO kullanım koşulları](https://www.nao.org.uk/about-us/copyright-statement/)
  atıflı, ticari olmayan araştırma kullanımıyla sınırlar.
- [Kanada sözleşme açıklamaları](https://open.canada.ca/data/en/dataset/d8f85d91-7dec-4fd1-8055-483b77225d8b)
  için resmî CKAN kaynağı ve örnek yanıt bulundu. Sonraki indirme HTTP 429
  verdi. Çalışan katalog sayısına **alınmadı**.
- Daha yeni OCEL bağlantısındaki HTTP 410, eski doğrulanabilir koleksiyonun
  kullanılmasına yol açtı. Erişilemeyen yayın çalıştırılmış veri sayılmaz.

Yeni kaynaklar için [indirme betiği](../research_tools/acquire_additional_datasets.py)
sabit URL/SHA-256 ile çalışır. [Hazırlama betiği](../research_tools/prepare_dataset_library.py)
ham girdiyi normalleştirir. Kaynak sütunları/kimlikleri korunur; bütün ham
dosyanın kopyası olduğu iddia edilmez. Kaynak, seçim, lisans ve dosya
kimliklerinin tam listesi [kaynak kataloğunda](../procurement_desktop/datasets/library/catalog.json),
[atıflar ve dönüşümler](../procurement_desktop/datasets/library/README.md)
ayrı belgededir. ERPsim ve Invoice Agent lisansları doğrulanmadı; kullanıcıda
zaten olan yerel girdilerle çalışır, yeniden dağıtılmaz.

## Başlık kapsamı ve ölçüm

Kayıt hazırlama; kaynak kimliği, sayısı ve alan eşlemesini doğrular. Kurallar
yalnız kaynakta bulunan alanlara uygulanır. Genel model Isolation Forest;
kaynak grup kimliğiyle %60 öğrenme / %20 kalibrasyon / %20 değerlendirme
ayrılır. En çok 20.000 öğrenme / 10.000 kalibrasyon kaydı, kayıt kimliği
hash'iyle seçilir. %95 kalibrasyon eşiği etiket kullanılmadan hesaplanır.
Değerlendirme grubu dışındaki kayıtlar model puanlanmış gibi gösterilmez.
Bu ayrım geleceğe yönelik zamansal veya bağımsız kör test değildir.

Süreç özellikleri olay sayısı/tekrar/süre/beklemeyi kullanır. En az 15 ayrı
kalibrasyon grubunun gözlenen geçişlerinden bekleme eşiği çıkarılır. Tarih
duyarlılığı takvim günüdür; aynı gündeki farklı faaliyetlerden sıralama veya
geçiş uydurulmaz. Bu eşik mevzuat süresi değildir. Olay/geçmiş olmayan
kaynakta süreç veya öğrenme tamamlanmış gösterilmez.

Türkiye kontrol paketleri mevcut satın alma/ihale/sözleşme/ödeme/bütçe
motorlarını kullanır. Kurum, işlem ve tarih kapılarını geçen hükümlerde
sorgulu RAG uygulanır; yabancı/belirsiz kurumda çekimser kalır. Yerel model
hesaplanmış gerekçeler ve getirilen hüküm kimlikleri arasında seçim yapar.
Taslağın metni hesap çıktısından gelir. **Bu, serbest LLM hukuk gerekçesi
veya bağımsız anlam doğrulaması değildir.** Model kapalıysa çağrı başarısız
görünür; mevcut hesaplara LLM üretimi denmez.

Yayıncı etiketi olan kaynaklarda yalnız modelin ayırdığı değerlendirme
kayıtları için ölçüm:

| Kaynak | TP / FP / FN / TN | Precision | Recall |
|---|---|---:|---:|
| SynB2B | 73 / 972 / 225 / 17.842 | %6,99 | %24,50 |
| SAP muhasebe | 28 / 468 / 677 / 8.456 | %5,65 | %3,97 |
| SAP değişiklik | 475 / 565 / 409 / 8.855 | %45,67 | %53,73 |
| ERPsim | 4 / 650 / 11 / 11.261 | %0,61 | %26,67 |
| Avrupa kartelleri | 356 / 2.003 / 172 / 779 | %15,09 | %67,42 |

Bu sonuçlar bazı genel keşif modellerinin **zayıf** kaldığını gösterir.
Aday bulmak yüksek doğruluk sağlamak değildir. Avrupa kaynağının bilinmeyen
3.842.670 etiketi negatif sayılmadı; seçili bilinen etiketli altkümenin
oranı bütün pazara genellenmez. FinRCA'nın yayıncı soru/cevap birimi bu
fatura birimiyle aynı değildir; cevaplardan yapay doğruluk çıkarılmaz.
Türk geliştirici varyasyonları gerçek kurum başarımı sayılmaz. Bu çalışmada
bağımsız hukuki yeterlilik veya kesin ihlal ölçümü yapılmadı.

## Kanıtlar ve tekrar

[Kabul kanıtları](benchmarks/dataset_library_v1/README.md), tamamlanmış gerçek
tarayıcı çalıştırmasının özetlerini, bütün kaynakların rapor kimliklerini ve
gerçek model istek/yanıtlarını taşır. Tam satırlı raporlar yerelde
`output/playwright/library-final/` altındadır. Sonucun kendi SHA-256 değeri
Python ve tarayıcı tarafından bağımsız yeniden hesaplanır. Yeni kaynak
dosyalarının kimlikleri, bütün veri/kaynak sayıları ve modelin grup ayrımı
doğrulanır. Sayfadan ayrılıp dönüş, yeniden yükleme, kaynak/rapor indirme,
320/390/768/1440 genişlikleri ve koyu görünüm sınanır.

İlk pilotta SAP'nin `"0.0"` metninin Python doğruluk dönüşümüyle yanlış
pozitif etikete çevrildiği bulundu; katı ikili çözümleme ve yayıncı toplam
kontrolüyle düzeltildi. Son ölçümler düzeltmeden sonradır. İlk gerçek model
denemesi kapalı serviste `ConnectError` verdi; servis açıldı. Geliştirme
sırasında değişen motora eski raporla yapılan çağrı doğru biçimde HTTP 409
ile reddedildi; nihai kabul güncel motorla baştan yapıldı. Ücretsiz ek
inceleme işlerinden biri süreyi aştı; bağımsız geçmiş inceleme kabulü gibi
sayılmadı. Başarısız denemeler başarılı çalıştırma değildir.

Hesaplar ve kaynaklar çevrimdışıdır; Ollama/Gemma model dosyası ZIP'e dahil
değildir. Kütüphane çalışmaları bellektedir; uygulamayı kapatmadan raporu
indirin. Kullanıcının kayıtlı dosyaları bu analizlerle değiştirilmez.

Son teslim: [Windows ZIP](../output/local-build/releases/Cerno-20261110-multi-data-verified.zip),
457.138.444 bayt; SHA-256
`905a1ff4a92c9ced955e717e498f06589206e10d03edb8f540fa2a76912e2379`.
Manifestteki 7.939 dosya tekrar doğrulandı. 50 Python / 64 arayüz testi geçti.
Kaynak kurulumunda bütün 16 paket için gerçek model yanıtı alındı; açık
uygulama 306.884 girdiyi yeniden işleyip aynı 16 analiz kimliğini verdi.
Taşınabilir kopyada 14 kaynağın girdi, sayım ve ölçümleri eşleşti.
Son ZIP'ten yeniden çıkarılan kopyada 14/14 tam analiz kimliği de ilk
taşınabilir koşuyla aynı; gerçek model yanıtı ve bütün ekran akışı geçti.
[Açık uygulamanın ekranı](benchmarks/dataset_library_v1/live-app-screen.png)
gerçek NAO ödeme bulgusunu ve bu çalışma için alınan model yanıtını gösterir.
