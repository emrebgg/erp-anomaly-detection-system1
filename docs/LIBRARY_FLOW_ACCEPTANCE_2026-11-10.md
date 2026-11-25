# Canlı çoklu veri kabulü

10 Kasım 2026. [Kapsam](PROJECT_SCOPE.md) ve
[davranış/kaynak sınırları](LIBRARY_FLOW_V3_2026-11-10.md).

Ana uygulamada 16 paketin 306.884 girdisi yeniden işlendi. Ayrıca özgün
BPI kaynağındaki 251.734 kalem ve 1.595.923 olay bütünüyle tarandı.
Katalogdaki 17 paket 11 ailedir; hepsi bağımsız gerçek kurum verisi değildir.
Gerçek kamuya açık kaynaklar BPI, Avrupa ihale kayıtları, UK Contracts
Finder ve UK NAO'dur. Diğer kaynakların yayıncı simülasyonu veya geliştirici
sentetiği olduğu ekranda korunur. Lisansı doğrulanmayan iki girdi ZIP'e alınmaz.

| Kapsam maddesi | Çalışan davranış ve kanıt |
|---|---|
| Kayıt hazırlama | Kaynak/etiket hash'leri, özgün kimlikler ve tarih sınıfı doğrulaması; `benchmarks/library_flow_v3/date-class-audit.json`, `final-recomputation.json` |
| ML ve kural | Kökenler ayrı; grup ayrımıyla model eğitimi/değerlendirme ve kaynak kayıtlı bulgular; `final_main/model-flow.json`, önceki `LIBRARY_LEARNING_V2_2026-11-10.md` |
| Süreç madenciliği | BPI tam özgün olaylarından altı kontrol ve 79 aday; `bpi_source_regression/acceptance.json`, `bpi_main/full-source-report.json`. Avrupa kaynağında gerçek takvim olayları; az referans nedeniyle bekleme eşiği kurulmadığı açık |
| Saklanan dayanak | Özgün olaylar, olgular, kaynak/analiz/yazım kimlikleri; ayrı rapor ve model makbuzları; `bpi_main/`, `final_main/` |
| RAG | Yerel Türkiye modüllerinde kapsam/tarih filtresi ve kaynak parçaları; gerçek AB ML örneğinde resmi metinden sorguyla koşullu bağlam; `source_final_changed_flow/`, `portable_v5/`. Uygulanabilirlik kanıtlanmış sayılmaz |
| Çekimserlik | Anonim BPI ve diğer kapsamı bilinmeyen yabancı kayıtlara kanun uydurulmaz; Avrupa tarih-sırası bulgusuna rekabet hukuku atanmaz |
| Gerçek LLM | Kütüphanede seçili adaylar için 18 gerçek POST; BPI'de dört gerçek geliştirme denemesi ve son kaynak bağlı taslak. Ham istek/yanıtlar korunur. Her kayıt LLM ile incelendi denmez |
| Yeniden açma | Tam BPI raporu/son makbuzu ve 16 paketlik analiz aynı kalır; yeni POST yok; `persistence/main_final/`, `persistence/second-reopen.json` |
| Arayüz | Görünür bulgu, dayanak olay, süreç, model metni, koşullu hukuk ve eksik belge; indirme ve 320/390/768/1440 ekran kontrolleri |
| Kullanıcı verileri | Üç dosya/yedi olayın bütün satırları aynı; `user-database-preservation.json`. Kullanıcı veritabanı ve özel anahtar dağıtılmaz |

Tablodaki göreli kanıt adları
[`benchmarks/library_flow_v3/`](benchmarks/library_flow_v3/README.md) altındadır.
98 Python ve 64 arayüz testi geçti; derleme ve lint başarılı.
Temiz V5 ZIP'te üç paket/19.835 girdi, bütün BPI kaynağı ve üç gerçek
model yazısı ayrıca geçti. Kaynak/ZIP sonuçları aynı; yeniden açıldığında
üç ham model makbuzu da birebir aynı ve yeni POST yok.

[Windows paketi](../output/local-build/releases/Cerno-20261110-flow-v5.zip):
476.382.423 bayt; 8.159 dosya manifest ile doğrulandı. SHA-256:
`842b77ffbe0667f1bd3467c660a0c628d50b370ca3525ce111e507560ee4e849`.
Paket üretiminden sonra oluşan temiz açılış kanıtları `portable_v5/`,
`portable_v5_bpi/` ve `persistence/portable_v5/` altındadır.

İlk bütçe ve BPI model metinlerinde gerçek anlam hataları bulundu; eski
yanıtlar `pre_budget_guard/` ve `pre_bpi_scope_guard/` altında korunur.
Dar sayı/olay/belge denetimleri eklendi. Kimlik ve biçim kontrolünden geçme,
genel anlam veya hukuki doğruluk değildir. Son BPI örneği faturanın sisteme
girişinden önceki muhasebe kapatma kaydını açıklar ve bu iki kaydın özgün
belgelerini ister. Bu bulgu nakit ödeme veya fiziksel teslim kanıtı değildir.

Ölçülmüş V2 başarımı değişmedi: SynB2B precision %94,71 / recall %72,15;
Avrupa kaynağı precision %40,76 / recall %96,02. Diğer metrikler önceki
rapordadır. **Precision ve recall birlikte %80 hedefine ulaşılmadı.**
Etiketsiz BPI'de precision/recall üretilmez. Testten eşik seçilmedi veya
etiketler hedef oranı yükseltmek için değiştirilmedi. Gerçek kurum doğruluğu,
bağımsız hukuk uzmanı değerlendirmesi ve ertelenen dış doğrulamalar yapılmış
sayılmaz. İşlevsel akışın çalışması bu ölçüm sınırlarını ortadan kaldırmaz.
