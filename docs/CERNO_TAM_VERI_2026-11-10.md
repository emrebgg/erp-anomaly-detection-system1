# Hocaya tam veri üzerinde canlı gösterim

10 Kasım 2026. **Tam veri setini tara** ana sayfa düğmesi ve **Tam veri taraması**
sol menüsü `/tam-veri-analizi` ekranını açar. `Toplanti_Baslat.cmd` kullanılırsa
adres `http://127.0.0.1:8786/tam-veri-analizi` olur.

Hazır [tam veri içeren Windows ZIP](../output/local-build/releases/Cerno-20261110-full-data-verified.zip)
temiz klasörde kendi ortamıyla doğrulandı. İnternet, Python kurulumu veya Ollama
istemeden özgün kaynağın tamamını tarar. Önceki Windows ZIP'leri değiştirilmedi.

## Neden bu değişim yapıldı?

Önceki ekran, özellikle seçilmiş 87 gerçek kalem üzerinde çalışıyordu; bütün
kaynakta bulunan 79 aday yalnız ayrı araştırma denetiminde görülebiliyordu.
Yeni ekran özgün kaynağın tamamını uygulamanın içinden yeniden tarar.
87 kalemlik hızlı gösterim `/veri-analizi` adresinde ayrı ve açıkça örneklem olarak kalır.

## Araştırma dayanağı

[Yayıncının veri tanımı](https://research.tue.nl/p/en/datasets/bpi-challenge-2019)
satın alma kalemleri için dört farklı akış belirtir. Mal kabulden önce fatura
girişine izin verilen akışta bile fatura kapatma için mal kabul beklenir.
İki yönlü eşleştirmede mal kabul şart değildir; konsinyede sipariş düzeyinde
fatura beklenmez. Bu ayrımlar kontrolün uygulanabilirliğini belirler.

Kaynak: van Dongen, B.F. (2019). **BPI Challenge 2019**. 4TU.ResearchData.
[Özgün DOI kaydı](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1), CC BY 4.0.
Kaynak SHA-256:
`af63bc687fc4152f2123b05c3af7772b37ef3fce2d3f67f812666c9e356baae7`.

Bir kalemde çok sayıda mal kabul/fatura bulunabileceğinden bu ekran yalnız
ilk olay sırası ve olay yokluğu kontrollerini yapar. Tutar eşleştirmesi, belge
mutabakatı, hile tespiti veya Türk mevzuatı değerlendirmesi yaptığını iddia etmez.
İptal/değişiklik veya eksik başlangıç içeren kalemlerde otomatik karar verilmez.

## Beş dakikalık gösterim

1. **Tam veri taraması** ekranını açın. 251.734 kalem / 1.595.923 olay /
   76.349 belge kapsamını ve özgün kaynak bağlantısını gösterin.
2. **Tam veri setini tara** düğmesine basın. İşlenen kalem/olay sayısının
   arttığını gösterin. İlerleme sabit bir zamanlayıcıdan değil gerçek okuyucudan gelir.
   Başka sayfaya gidip dönün; aynı çalışma devam eder.
3. Tamamlandığında **79 inceleme adayı, 210.125 işaretsiz, 41.530 kapsam dışı**
   kartlarını gösterin. İlk canlı yerel koşu yaklaşık 34 saniyedir; başka bilgisayarda süre değişir.
4. **Mal kabulden önce fatura kapatma** kontrolünü seçin: 14 aday.
   `2000013508_00001` kalemini açın. Kapatma 14 Haziran 2018 13:01 UTC,
   ilk mal kabul 17 Ağustos 2018 07:43 UTC; **63,78 gün önce kapatma** hesaplanır.
   `:11` ve `:12` kaynak olayları gerekçenin yanında görünür; altta bütün 13 olay bulunur.
5. **İşaret yok** ve **Kapsam dışı** kartlarını açın. Toplamların bütün kaynağı,
   listedeki 12 kaydın yalnız örnekleri gösterdiğini belirtin.
6. **Tam taramayı kanıtlarıyla indir** düğmesine basın. JSON'da bütün 79 adayın
   bütün olayları, kontrol sonuçları, sayısal olguları, gerekçeleri ve kimlikleri vardır.
   Aynı girdi/motor yeniden çalıştırıldığında analiz özeti aynı, çalışma kimliği yenidir.

## İlk tam koşunun sonuçları

| Kontrol | İşaretli kalem |
|---|---:|
| Mal kabul kaydı olmadan fatura kapatma | 51 |
| Mal kabulden önce fatura kapatma | 14 |
| Fatura giriş kaydı olmadan kapatma | 3 |
| Fatura girişinden önce kapatma | 11 |
| GR tabanlı akışta erken fatura girişi | 0 |
| Konsinye kaleminde fatura olayı | 0 |

Bütün sayılar [önceki tam kaynak denetiminin](benchmarks/bpi_demo_integrity_v1/README.md)
ayrı vektör tabanlı kontrol uygulamasıyla eşleşti. Bu eşleşme bağımsız uzman
etiketi veya hukuki doğruluk ölçümü değildir.

## Görünürlük ve doğrulama

- Tam kaynak, hızlı örneklemden ayrı menü ve ana sayfa düğmesiyle açılır.
- Sonuç kartları filtre görevi görür; altı kontrolün işaret ve uygulanma sayısı
  aday listesiyle aynı bölümde, kapalı bir ayrıntının arkasında olmadan görünür.
- Beklenen/gözlenen süreç, hesap, kaynak olay kimlikleri ve gerekçe aynı kalemdedir.
- İşaretsiz ve kapsam dışı örneklerin toplamdan ayrı olduğu hem ekranda hem raporda yazılıdır.
- Özgün XES, akış içinde okunan baytlarla SHA-256 doğrulanır; bütün kayıt sayıları
  ayrıca sınanır. Kaynak veya motor tarama sırasında değişirse sonuç yayımlanmaz.
- Aynı anda bir tarama çalışır. İptal veya hatada eski/kısmi sonuç gösterilmez.
  Kullanıcı kayıtları ve özgün kaynak değiştirilmez.
- Kaynaksız kurulumda çalışmayan düğme yerine açıklama ve hızlı gösterim yolu sunulur.

Tekrar testleri ve dağıtımın son kabul kaydı:
[Tam veri kabulü](benchmarks/bpi_full_live_v1/README.md).

## Söylenebilecek sonuç

“Özgün veri setinin tamamını yeniden taradık. Sistem 79 süreç inceleme adayı
buldu. Her adayın beklenen sürecini, gerçek olaylarını ve hesapladığı farkı
birlikte gösteriyor. Bunlar doğrulanmış hile veya hukuk ihlali etiketleri değil;
belge incelemesini yönlendiren hesaplanabilir işaretler.”
