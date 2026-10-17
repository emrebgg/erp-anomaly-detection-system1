# 17 Ekim 2026 · literatür karşılaştırması ve hastane satın alma

Toplantı sonrası hedef, aynı veri ve aynı ölçüm düzeninde bir temel modelden daha iyi sonuç üretmektir. “%80 → %81” ancak metrik, etiket, bölüm ve tekrar düzeni eşleşiyorsa anlamlıdır. Accuracy, micro/macro F1, AP ve recall birbirinin yerine kullanılamaz. Bu tur `develop` üzerinde üç ayrı çalışma yapıldı; SynB2B V1/V2/V3 paketleri değiştirilmedi.

| Kaynak | Veri/etiket niteliği | Bu tur yapılan | Kullanım sınırı |
|---|---|---|---|
| [BidCorpus](https://huggingface.co/datasets/tcepi/bidCorpus) / [makale](https://pmc.ncbi.nlm.nih.gov/articles/PMC11715116/) | Gerçek Brezilya ihale metinleri. `bidCorpus_gold` uzmanların işaretlediği 7 yeterlilik riskini içerir; diğer alt kümeler model veya zayıf etiket taşıyabilir. | Sadece gold: 1.454/182/182 yayıncı bölümleri indirildi, hash ve normalleştirilmiş metin kesişimleri denetlendi, iki TF-IDF modeli eğitilip ölçüldü. | Kesinleşmiş yolsuzluk, fatura veya ödeme hilesi etiketi değildir. Portekizce/Brezilya bağlamı. |
| [ADBench](https://github.com/Minqi824/ADBench) / [NeurIPS 2022](https://papers.neurips.cc/paper_files/paper/2022/hash/cf93972b116ca5268827d575f2cc226b-Abstract-Datasets_and_Benchmarks.html) | Genel tablo anomalisi karşılaştırması. Alt kümedeki sağlık etiketleri tanı/anomali sınıflarıdır. | Annthyroid, cardio, mammography, satimage-2, shuttle; 4 yöntem × 3 tohum × 2 ayrım = 120 ölçüm. Eğitimde etiket yok. | Hastane satın alma veya genel hile başarısı değildir. Güncel kütüphanelerle yeniden üretilen temel modeller; makaledeki sayıları geçtiğimiz iddia edilmez. |
| [Contracts Finder resmî API](https://www.contractsfinder.service.gov.uk/apidocumentation) / [GOV.UK OCDS açıklaması](https://www.gov.uk/government/publications/open-contracting) | Gerçek kamu ihale sonuç duyuruları; anomali etiketi yok. Paketler OGL 3.0 lisansı bildiriyor. | Ocak 2025 penceresinin 38 sayfası / 3.800 duyurusu alındı. NHS/hastane grubunda 334 geçerli aktif award, 123 yeterli benzer kayıt ve 3 inceleme adayı. | NHS merkezi birimleri de içerir; hastane ERP logu, birim fiyat veya ödenmiş fatura değildir. Gerçek precision/recall bilinmiyor. |
| [NHS SCMD](https://opendata.nhsbsa.net/dataset/finalised-secondary-care-medicines-data-scmd-with-indicative-price) | Gerçek hastane ilaç stok/dağıtım verisi, gösterge maliyetler. | Yayıncı açıklaması incelendi; fazla ödeme deneyi için kullanılmadı. | Gerçek sözleşme fiyatları gizli. Gösterge maliyetleri gerçek satın alma bedeli saymak yanlış olur. |
| [BPI 2019](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1) | Gerçek satın alma olayları; elde doğrulanmış anomali etiketi yok. | Mevcut sürüm ek süreç demosu olarak korundu. | Risk kuyruğu ve kural sapması, doğrulanmış hile/recall artışı değildir. |
| [BAF](https://github.com/feedzai/bank-account-fraud) | Banka hesap açılışına yönelik ayrı benchmark adayı. | Yayıncı deposu araştırıldı; bu tur veri indirilmedi veya ölçüm yapılmadı. | Hastane/satın alma alanı yerine ek finans genelleme deneyi olarak ayrıca değerlendirilir. |
| [Zenodo 14990053](https://zenodo.org/records/14990053) | Kamu satın alma başlıklı 2025 kaydı, `main.csv` ve Orange iş akışı; metadata CC BY 4.0 bildiriyor. | Resmî metadata ve dosya listesi kontrol edildi. | Açık başlık/lisans tek başına hedef etiketin kökenini, gerçekliğini veya yayınlanmış ayrımı kanıtlamaz. Bu tur eğitim için kullanılmadı. |

## Yapılan deneylerin sonucu

**BidCorpus:** aynı 182 test belgesinde kelime temel modelinin micro F1'i %84,71, kelime+karakter modelinin %88,89: **+4,18 yüzde puan**. Micro precision %81,82 → %84,58; micro recall %87,80 → %93,66. Etiket-karar sayımında TP 180→192, FP 40→35, FN 25→13. Bunlar 182 belge üzerindeki çoklu etiket kararlarıdır; 192 bağımsız hile vakası değildir. [Tam protokol ve türler](docs/BIDCORPUS_V1.md).

Makalede Tablo 9'un en yüksek F1'i JurisBERT için %92,93. Metin bunu beş kat ortalaması olarak açıklar; bizim HF kaydının tek yayıncı bölümündeki micro/macro sonuçlarıyla doğrudan eşitlenemez. Makaledeki F1 averaging tanımı ve kat indeksleri doğrulanmadan “makaleyi geçtik” denmez. İndeksler/öğrenme kodu eşleştirilirse bu doğrudan satın alma alanında iyi bir hedef olur. Bu veri ve test sonuçları artık görüldü; yeni ayarlar için aynı test kör test olarak sunulamaz.

**Etiketsiz öğrenme pilotu:** sabit üç-model birleşimi, tekrar grupları ayrılan denemede yalnız mammography'de ortalama AP'yi +0,85 puan artırdı; bir tohumda kaybetti ve diğer dört veri setinde belirgin kötüleşti. Genel üstünlük elde edilmedi; bu sürüm ana modele alınmadı. Negatif sonuçlar da rapora dahil edildi. [Tam protokol ve bütün sonuçlar](docs/GENERAL_BENCHMARKS_V1.md).

**NHS:** gerçek kaynaktan işlemsel veri erişimi ve kaynak kanıtı kuruldu. Üç aday yalnız toplam sözleşme tutarı bakımından sıra dışıdır; normal büyük sözleşmeler olabilir. Etiket olmadığından başarı ölçülmedi. [Kapsam ve tekrar üretim](docs/HOSPITAL_PROCUREMENT_V1.md).

## Etiketsiz veride doğru değerlendirme

1. **Etiket gizleme deneyi:** etiketli benchmark'ın eğitim etiketlerini kaldır; gerçek etiketleri yalnız test değerlendirmesinde aç. Modelin etiketsiz öğrenme kabiliyeti bu şekilde ölçülebilir. Ayrım için etiketle stratification yapılması ayrıca beyan edilir.
2. **Gerçek etiketsiz pilot:** alıcı/ürün/para birimi/süre gibi benzer koşulları kur; geçmişten öğren; sabit inceleme bütçesi, eksik alan oranı, dönemler arası değişim ve alarm kararlılığı raporla. Bunlar precision/recall değildir.
3. **Ayrı kontrollü değişiklikler:** kopya veride bilinen tutar/tekrar/zaman bozulmalarını ekleyerek geri kazanımı ölç. Kaynak kayıtlarını bütünüyle normal sayma; bu puanı gerçek hile recall'u diye adlandırma.
4. **Zayıf etiket sınırı:** kuralla üretilen etiketler iş kuralı testi içindir. Aynı kuralı modelle öğrenip aynı etiketlere yüksek puan vermek bağımsız hile doğrulaması olmaz. LLM yanıtı da uzman etiketi yerine geçmez.

## Sonraki araştırma sırası

- BidCorpus yayıncı eğitim/değerlendirme kodunu ve kat indekslerini elde ederek Tablo 9 ile gerçekten eşleşen yeniden üretim kurmak. Nadir sınıfları ve micro/macro ölçümleri ayrı vermek; performansı beş kat ve belirsizlik aralıklarıyla değerlendirmek.
- Genel benchmark'ta zayıf çıkan birleşimi körlemesine büyütmek yerine eğitim/geliştirme verisinde nedenlerini incelemek. Değişen her yöntem için yeni sürüm, görülmüş test kaydı ve mümkünse ayrı kaynak ayrımı.
- Hastane alanında birim fiyat karşılaştırması için ürün kodu, miktar/birim, sözleşme kapsamı ve gerçek fiyatı olan kaynak aramak. Mevcut 334 sözleşmede ürün fiyatı varmış gibi davranmamak.
- System 2/LLM, kaynak kayıtlarını ve model kararlarını açıklamak için sonraki katmandır; anomali doğruluk ölçümünün yerine geçmez.

## Araç doğrulaması

Ücretsiz DeepSeek ile mevcut deney envanteri incelemesi tamamlandı ve ana ajan tarafından kontrol edildi. İkinci görev başlatma sırasında hata verdi; ilk kod incelemesi 240 saniyede zaman aşımına uğradı. Bunlar başarılı inceleme sayılmadı. Sonraki dar kapsamlı `bidcorpus.py/service.py` incelemesi tamamlandı; önemli düzeltme gerektiren bulgu bildirmedi. “All-positive AP NaN olur” şeklindeki küçük not doğrulanmadı: average precision bu durumda tanımlıdır. Sayısal sonuçlar yerel kaynaklardan ve kaydedilen modellerden tekrar hesaplandı; ücretli yedek model kullanılmadı.
