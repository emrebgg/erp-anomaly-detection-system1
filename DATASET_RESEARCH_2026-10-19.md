# Tez ve proje için veri seti araştırması · 19 Ekim 2026

**Karar:** Mevcut satış denetimi ölçümünü DMwR2 üzerinde koruyalım. Yeni literatür karşılaştırması için **Avrupa kamu ihale kartelleri** verisini; fatura–sipariş–ödeme–muhasebe bağlantılarını sınamak için **FinRCA-Bench** verisini önceliklendirelim. Gerçek sağlık satın alma fiyatları için **BPS**, şirket ilişkileri için **Brazilian Public Procurement Network** güçlü ek kaynaklardır. Bunlar farklı araştırma sorularını cevaplar; skorları birleştirilmez.

Bu taramada indirilebilir, Türkiye şirketlerine ait, uzman tarafından doğrulanmış fatura hilesi etiketleri ve bütün ERP bağlantılarını birlikte taşıyan bir açık kaynak teyit edilmedi. Bu, böyle bir kaynağın hiç bulunmadığı iddiası değildir. Buna karşılık önceki araştırmalara eklenebilecek somut ve erişilebilir kaynaklar bulundu.

## 1. Araştırmanın dayanağı ve kanıt düzeyi

Kapsam, en güncel [ana çalışma](docs/ANA_CALISMA.md), [satış denetimi V1](docs/SALES_AUDIT_V1.md), [V2](docs/SALES_AUDIT_V2.md) ve 9–17 Ekim araştırma notlarından çıkarıldı. Öncelik satış/fatura anomalileri, bağımsız etiket desteği, yanlış alarm yükü ve aynı protokolde literatür karşılaştırmasıdır. Hastane satın alma ve System 2 açıklama katmanı ek hedef olarak değerlendirildi.

Kaynaklar; özgün araştırmacı depoları, resmî açık veri portalları, veri yayınları ve makalelerin veri erişim bildirimleri üzerinden incelendi. Yalnız arama başlığında “fraud” geçmesi yeterli sayılmadı.

- **Dosya doğrulandı:** içerik indirildi; şema/sayım veya dosya özeti kontrol edildi.
- **Yayıncı bildirimi:** makale/veri kartı incelendi; bütün veri üzerinde bağımsız sayım yapılmadı.
- **Koşullu:** lisans, etiket kökeni veya tam erişim eksikliği var.
- **Önceki deney:** yerel deney kaydı incelendi; bu tur yeniden eğitim yapılmadı.

İndirilen ham dosyalar `data/research_2026_10_19/` altında yereldir ve bu klasördeki `.gitignore` ile Git kapsamı dışındadır. Makale kodları çalıştırılmadı; model eğitilmedi, eşik veya mevcut uygulama değiştirilmedi. Dosya kanıtları ve araştırma kayıtları [araştırma klasöründe](docs/research/2026-10-19/README.md) açıklanır.

## 2. Öncelik tablosu

| Kaynak | Gerçeklik / etiket | Bu tur kontrol | Tezde en iyi kullanım | Karar |
|---|---|---|---|---|
| [Avrupa ihale kartelleri](https://zenodo.org/records/17595875) | Gerçek sözleşmeler; doğrulanmış kartel dosyalarına firma/dönem eşlemesi | 51.604.665 bayt Rdata indirildi; yayıncı MD5 eşleşti; README ve R kodu okundu | Yayınlanmış çalışmayla aynı protokolde karşılaştırma | **Yeni akademik benchmark için ilk tercih** |
| [FinRCA-Bench](https://github.com/PratikGhawate/FinRCA-AI-Bench) | Sentetik; neden ve kanıt bağlantılı senaryo etiketleri | Depo, veri dosya listesi, şema, lisans ve istatistikler doğrulandı | Fatura, sipariş, ödeme, GL ve banka ilişkileri; System 1/2 | **İşlevsel kapsam için ilk tercih** |
| [BPS](https://dadosabertos.saude.gov.br/dataset/bps) | Gerçek sağlık satın alma kayıtları; fraud etiketi yok | 2025 CSV ve anahtarsız API okundu; 29.338 satır | Ürün/miktar/birim fiyat bağlamında gerçek saha pilotu | **Gerçek fiyat için ilk tercih; lisans alanı boş** |
| [Brezilya satın alma ağı](https://zenodo.org/records/17859755) | Gerçek kamu verilerinden derlenmiş ağ; şirket yaptırım kayıtları | Arşiv ve iç tablolar sayıldı; 468 yaptırımlı tedarikçi | Şirket ilişkileri ve pozitif–etiketsiz öğrenme | **Güçlü, ek doğrulama gerekli** |
| [DataCo V5](https://data.mendeley.com/datasets/8gx2fvg2k6/5) | Yayıncı şirket verisi olarak tanımlıyor; durum etiketi `SUSPECTED_FRAUD` | Özgün CSV ve sözlük indirildi; yayıncı SHA-256 eşleşti | Satış/sipariş bağlamında şüphe durumu tahmini | **Satışa yakın; teyit edilmiş hile benchmark'ı değil** |
| [Kore BAR verisi](https://github.com/gwiman/BAR-based-Hybrid-Deep-Learning-Framework-for-Bid-Rigging-Detection) | Gerçek ihale kayıtlarından türetildiği bildiriliyor; `bid_rigging_label` | 3.725 satır, 1.385 ihale, 483 pozitif ihale | Küçük, açıklanabilir ihale karşılaştırması | **Lisans ve etiket metodolojisi koşullu** |
| [Meksika yaptırım/PU çalışması](https://www.nature.com/articles/s41598-026-48873-w) | Gerçek satın alma ve şirket yaptırımları; etiketlenmemişler normal değil | Güncel makale, kod deposu ve `data.zip` erişim sayfası doğrulandı | Etiket eksikliği altında risk sıralama araştırması | **Metodolojik olarak güçlü; veri lisansı netleşmeli** |

Tablodaki sayılar aynı birimi ifade etmez: fatura, kalem, ihale, sözleşme, şirket ve senaryo birbirinin yerine kullanılamaz.

## 3. Yeni kaynakların ayrıntıları

### 3.1 Avrupa kamu ihale kartelleri: literatür karşılaştırması için en güçlü aday

[Özgün veri](https://zenodo.org/records/17595875), [üniversite veri kaydı](https://research.ceu.edu/en/datasets/public-procurement-cartels-a-large-sample-testing-of-screens-usin/) ve [makale kaydı](https://research.ceu.edu/en/publications/public-procurement-cartels-a-large-sample-testing-of-screens-usin/) birlikte kontrol edildi. Yayıncı yaklaşık 3 milyon sözleşme, yedi Avrupa ülkesi, 2004–2021, 73 doğrulanmış kartel ve kartel üyelerine verilmiş 15 binden fazla sözleşme bildiriyor. Bu toplamlar Rdata içeriğinden bu tur yeniden sayılmadı.

Dosyalar veri, `GTI_cartel_models_6.4.R`, `model_functions.R` ve açıklama içeriyor. Veri lisansı **CC BY-NC 3.0**; makalenin lisansından ayrı kontrol edildi. Rdata dosyasının MD5'i yayıncının `759708282c40e9bfbf16392a791d20ff` değeriyle eşleşti.

**Etiket anlamı:** `is_cartel=1` belgelenen kartel dönemiyle; `0` kartel sonrası dönemle ilişkilidir. Bunlar her sözleşme için ayrı mahkeme hükmü veya kusursuz negatif örnekler değildir. README, bazı ülkelerde kaydın teklif düzeyinden kazanan teklif seçilerek sözleşmeye indirildiğini açıklar. Sözleşme, kartel ve ülke ayrımıyla farklı testler sunulur. Makaledeki %70–84 accuracy aralığı bizim precision/recall değerleriyle karşılaştırılamaz.

**Bizim önerimiz:** önce yayıncı ayrımını ve temel modellerini yeniden üretmek; sonra aynı ayrımlarda bağlam/ilişki özelliklerinin katkısını ölçmek. Ek bir kartel veya ülke dışarıda bırakma testi aktarım için değerlidir. `cartel_id`, etiket türevleri ve gelecekteki dönem bilgileri özellik olamaz; ortalama/eksik veri işlemleri eğitim içinde kurulmalıdır. Bu değişiklikler yayıncı protokolünden ayrılıyorsa sonuçlar ayrı raporlanmalıdır.

### 3.2 FinRCA-Bench: proje kapsamındaki ilişkileri gerçekten içeren sentetik kaynak

[Depo](https://github.com/PratikGhawate/FinRCA-AI-Bench), [sabit sürüm istatistiği](https://github.com/PratikGhawate/FinRCA-AI-Bench/blob/76c93ec32536e29826e2ab9e68b58e0351410bc7/data/benchmark/dataset_statistics.md) ve [lisans](https://github.com/PratikGhawate/FinRCA-AI-Bench/blob/76c93ec32536e29826e2ab9e68b58e0351410bc7/LICENSE) incelendi. Paket MIT lisansı taşır. İstatistik dosyası 2.250 senaryo: 1.500 hata ve 750 meşru istisna bildiriyor. On beş hata türü yanında sipariş, fatura/kalem, onay, ödeme/dağıtım, muhasebe ve banka tabloları var. Yayımlanmış bozulmuş tabloda 8.147 fatura bulunması, yapılandırmadaki 8.000 başlangıç faturasıyla karıştırılmamalı.

Önemli farkı, yalnız etiket değil beklenen kanıt ve neden ilişkisi de sunmasıdır. Meşru kısmi ödeme, kur farkı, iptal ve bekleyen banka işlemleri yanlış alarmı sınamak için yararlıdır. Bu bütün kayıtlarıyla **sentetiktir**; yerleşik, hakemli bir alan standardı olduğu bu tur doğrulanmadı.

**Bizim önerimiz:** mevcut SynB2B sonucunu koruyup ayrı bir ilişki/kanıt deneyi açmak. Tespiti, doğru neden türünü ve kaynak kanıtını ayrı ölçmek. Yayıncı temel sonuçları önce yeniden çalıştırılmalıdır; burada modelin daha başarılı olduğu ölçülmedi. Cevap anahtarı, mutation log, temiz veri ve causal edges çıkarım girdisi olmamalıdır. Etikete bakılarak hazırlanmış kanıt paketleriyle tüm operasyonel tablolardan bağımsız erişim aynı görev değildir; karşılaştırma için kanıt erişim rejimi sabitlenmelidir.

### 3.3 BPS: hastane/sağlık fiyat analizi için gerçek veri

[Resmî portal](https://dadosabertos.saude.gov.br/dataset/bps), [yıllık dosyalar açıklaması](https://www.gov.br/saude/pt-br/acesso-a-informacao/banco-de-precos/bases-anuais-compiladas), [2025 ZIP](https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/BPS/csv/2025_csv.zip) ve [veri sözlüğü bağlantısı](https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/BPS/Metadados_BPS_07_04_2026.pdf) bulundu. CSV indirildi; API anahtarsız bir ürün için de yanıt verdi. Kaynak, kaydedilmiş satın alma fiyatlarını sunar; banka ödemesinin gerçekleştiğinin kanıtı değildir.

**Yerel sayım:** 29.338 satır ve benzersiz kayıt kimliği; 2.255 CATMAT ürün kodu, 212 alıcı ve 866 tedarikçi. Bunlar indirilen **2025 dosyasının 19 Ekim anlık görüntüsüdür**. `co_catmat`, `qt_medicamento`, `vl_preco_unitario`, `vl_preco_total`, tarih ve taraf alanları birlikte mevcut. 26.845 kayıt idari, 2.493 kayıt adli satın alma türünde. `sg_unidade_medida` 17.351 kayıtta boş; alternatif `un_fornecimento` yalnız beş kayıtta boş. Birimleri tek alan üzerinden değerlendirmek hatalı olur.

**Bizim önerimiz:** aynı ürün, doz/kapasite, ambalaj/birim, dönem, miktar ve satın alma koşulunda karşılaştırmalı fiyat kuyruğu. Önce birim uyumu ve tarihsel referans kapsaması ölçülmeli. Uzman etiketi olmadan gerçek fraud precision/recall hesaplanamaz. Portal metaverisinde `license_id` ve `license_title` boştur; girişsiz indirme, açık lisans teyidiyle eşitlenmedi.

### 3.4 Brazilian Public Procurement Network: ilişki modeli için somut yeni veri

[Yayıncı kaydı](https://zenodo.org/records/17859755) Santa Catarina belediye kapsamındaki 2021–2025 verisini tanımlar. `labels.zip` adı yanıltıcı ölçüde dardır: indirilen 39.781.437 bayt arşivde etiketlerin yanında düğüm ve ilişki tabloları da var. İçindeki lisans **CC BY 4.0**.

**Yerel sayım:** 799.554 sözleşme, 30.849 ihale ve 18.788 tedarikçi. Yaptırım dosyasında 468 benzersiz tedarikçi var; tamamı tedarikçi tablosuyla eşleşiyor. Gözlenen kaynaklar CEIS, CNEP ve ACORDOS. Ayrıca 1.894 ortak sahiplik çifti bulunuyor. Ortak sahiplik kendi başına hile etiketi değildir; yaptırımsız şirketlerin tümü doğrulanmış normal sayılamaz. Sözleşmeler toplam tutar içerir; ürün birim fiyat veri seti değildir.

**Bizim önerimiz:** satıcı–alıcı ilişkileri, şirket geçmişi ve ortak sahiplik bağlamıyla yaptırım ilişkili risk sıralaması. Pozitif–etiketsiz değerlendirme ve şirket/dönem ayrımı gerekir. Yaptırım tarihleri ve etiket sütunları hedef sızıntısına dönüşmemeli. Hazır, hakemli bir temel model/protokol bu tur teyit edilmedi; önce basit tablo modeli ve aynı veriye bakan ilişki modeli kurulmalıdır.

### 3.5 DataCo: satışa yakın ama hedefi doğru adlandırılmalı

[Özgün Mendeley V5 kaydı](https://data.mendeley.com/datasets/8gx2fvg2k6/5) veriyi DataCo Global şirketinin tedarik/satış verisi olarak tanımlar; **CC BY 4.0** bildirir. Özgün 95.910.149 bayt CSV ve veri sözlüğü indirildi, her iki yayıncı SHA-256 özeti eşleşti. Aynalardaki CC0 ifadesi özgün lisans yerine kullanılmadı.

**Yerel sayım:** 180.519 sipariş kalemi, 53 alan, 65.752 sipariş. `SUSPECTED_FRAUD` 4.062 kalemde, **1.488 farklı siparişte** bulunuyor; aynı siparişin durum etiketleri tutarlı. Bu etiket “şüphe” durumudur; denetimle kesinleşmiş hile açıklaması yoktur. Kaynağın üretim ve etiketleme mekanizması ayrıntılı biçimde açıklanmaz.

**Önemli tanı:** bütün şüpheli kalemler `TRANSFER` ve `Shipping canceled` değerinde. Ödeme türü bir işaret olabilir; sevkiyat sonucu ise karar anına göre sonradan oluşmuş bilgi olabilir. `Order Status` hedeftir; modele verilmez. Müşteri kimlik/bireysel bilgi alanları da model girdisi ve yayımlanan örneklerden çıkarılmalıdır.

**Bizim önerimiz:** satış siparişi şüphe durumunu tahmin eden ayrı deney. Kalemler önce siparişle gruplanmalı; müşteri ve zaman aktarımı ayrıca sınanmalıdır. Yalnız `SUSPECTED_FRAUD` olmayan bütün kayıtları “teyitli normal” diye sunamayız. Bu nedenle mevcut DMwR denetim ölçümünün doğrudan yerine konmaz.

### 3.6 Kore BAR: ham satırın bağımsız ihale olmadığını doğruladık

[Araştırmacı deposu](https://github.com/gwiman/BAR-based-Hybrid-Deep-Learning-Framework-for-Bid-Rigging-Detection), Kore PPS işlemleri ve FTC tarafından doğrulanmış vakaları kaynak gösteriyor. Açık CSV gerçekten mevcut. **Yerel sayım:** 3.725 satır / 712 pozitif satır; fakat yalnız **1.385 benzersiz ihale / 483 pozitif ihale** var. Aynı ihale içindeki hedefler tutarlı. Kaydın README'deki “her satır bir ihale” anlatımıyla birebir örtüşmediği görülüyor; rakip teklif satırları gruplanmalı.

Tahmini/baz fiyat, teklif sayısı, kazanan ve rakip teklif fiyatı/BAR alanları mevcut. Etiket kökeninin vaka bazında eşlemesi açık CSV'den doğrulanamaz. Standart açık lisans dosyası yok; README akademik/ticari olmayan kullanım bildiriyor. İlgili makalenin tüm modelini aynen çalıştıracak kod paketi doğrulanmadı.

**Bizim önerimiz:** lisans ve vaka eşlemesi netleştikten sonra küçük bir ikincil ihale deneyi. Ayrım en az `bid_notice_id` grubunda yapılmalı; bildirim satırlarının rastgele bölünmesi başarıyı şişirebilir. Firma/vaka kimliği üzerinden ek örtüşme denetimi gerekir.

### 3.7 Meksika: etiket eksikliğine uygun yöntem ve güncellenmiş erişim

[2026 dergi sürümü](https://www.nature.com/articles/s41598-026-48873-w), [kod deposu](https://github.com/mmedina-hdez/detecting_corruption_mexico) ve depodaki `data.txt` incelendi. Dergi sürümü 2.308.908 sözleşme, 259.534 tedarikçi ve yaptırımlarla eşleşen 1.690 tedarikçi bildiriyor. Ön baskının 2.301.278 sözleşme ve “talep üzerine veri” bilgisiyle güncel dergi sürümü karıştırılmamalı: dergi artık veri/kod deposuna bağlanıyor. Depo bir Google Drive `data.zip` bağlantısı veriyor; dosya görüntüleme sayfası açıldı, arşivin tamamı indirilmedi.

**Etiket sınırı:** yaptırım almış şirketin sözleşmelerine aktarılan pozitif etiket, her sözleşmede bağımsız kanıtlanmış hile değildir. Kalanlar etiketsizdir. Çalışma bu nedenle PU öğrenme, şirket ayrımı ve bilinen pozitiflerin sıralanmasına uygun ölçümler kullanır. Bizim önerimiz de aynı etiket rejiminde değerlendirmedir; klasik fraud precision/recall ile doğrudan karşılaştırmak uygun olmaz.

Depoda açık veri/kod lisansı doğrulanmadı; makale lisansı veri izninin yerine geçmez. Daha yüksek efor isteyen, yöntem açısından değerli ikinci aşama adayıdır.

## 4. Ek adaylar ve eleme gerekçeleri

| Aday | Doğrulanan bulgu | Karar |
|---|---|---|
| [FinMaster](https://github.com/JiangInsight/Finmaster) / [makale](https://arxiv.org/abs/2505.13533) | Sentetik finansal iş akışı ve 183 görev. Depoda hazır `audit*.csv` dosyaları var; bir örnek indirildi. Fatura metni, miktar, fiyat ve `risk_issues` taşıyor. GitHub metaverisinde lisans yok. | System 2 için güçlü ikincil aday; üretici cevapları girdiden ayrılmalı, lisans netleşmeli. Gerçek şirket verisi değil. |
| [FATURA2](https://zenodo.org/records/10371464) | CC BY 4.0 metaverisi doğrulandı. Şablondan üretilmiş 10.000 fatura içeriğinin beyaz/renkli görüntü sürümleri ve alan/bounding-box etiketleri. 690,7 MB ZIP listeleniyor; büyük görüntü arşivi indirilmedi. | OCR/belge alanı çıkarımı için uygun. Anomali veya hile etiketi sağlamaz; renk varyantları bağımsız fatura sayılmaz. |
| [DocTamper](https://github.com/qcf-568/DocTamper) | Özgün depo belge görüntüsündeki yapay müdahale bölgeleri için kaynak; belge görüntüsü adli analizi ayrı görev. | ERP işlem hilesi yerine görsel oynama lokalizasyonu için. Aynanın kod lisansı veri lisansı sayılmaz; kullanım koşulları ayrıca kontrol edilmeli. |
| [Samples of electronic invoices V2](https://data.mendeley.com/datasets/tnj49gpmtz/2) | Kart CC BY 4.0 ve IBAN görünümü değiştirilmiş otomatik örnekler bildiriyor; **özgün açık dosya API'si bu tur boş liste döndürdü**. | Sayfa var diye indirilebilir veri kabul edilmedi. Erişim düzelmeden uygulanabilir kısa listeye alınmaz. |
| [UCI Audit Data](https://archive.ics.uci.edu/dataset/475/audit%2Bdata) | CC BY 4.0. UCI sayfası 777 örnek yazıyor; indirilen iki CSV'nin her birinde 776 veri satırı var. `Risk`, `Audit_Risk > 1` kuralıyla **776/776** eşleşiyor. | Risk skoruyla hedefi aynı girdiye koymak döngüseldir. Yüksek sınıflandırma puanı bağımsız işlem hilesi başarısı sayılmaz; ana benchmark önerilmez. |
| [Public_Procurement_Fraud_Dataset](https://zenodo.org/records/14990053) | Özgün `main.csv` indirildi; yayıncı MD5 eşleşti. Doğru CSV okumasıyla 519 kayıt / 27 alan. `tag` bir OCDS yayın türü alanıdır; açıklanmış fraud hedefi yok. | Başlık yanıltıcı olabilir; etiket kökeni ve amaç açıklanmadan fraud eğitim kaynağı değil. İlk otomatik ayırıcı tespiti yanlış sonuç verdi; 519 sayısı standart CSV ayrıştırmasıyla düzeltildi. |
| [APEW-Fed ERP çalışması](https://www.nature.com/articles/s41598-026-60574-y) | Makale 243.531 gerçek ERP işlemi / 5.000 uzman etiketli anomali bildiriyor. Veri erişim bölümü gerçek verinin açık olmadığını, makul taleple sağlanabildiğini söylüyor; sentetik sonuçlar için gelecekte Zenodo ifadesi var. | İlgili literatür ve veri talebi adayı. Hazır indirilebilir veri diye listelenemez; vaat edilmiş arşiv erişilebilir dosya kanıtı değildir. |
| [Synthetic CFO](https://huggingface.co/datasets/syntheticcfo/synthetic-cfo-sample) | Sentetik SAP biçimi, özel `synthetic-cfo-sample-terms`; yeniden dağıtım ve rakip üründe eğitim/değerlendirme kısıtları kartta sürüyor. | Alan uyumu iyi; açık lisanslı FinRCA varken ilk tercih değil. Sayımda iş tablolarıyla cevap anahtarı ayrı tutulmalı. |
| [SEQ-FCT](https://arxiv.org/abs/2607.09712) | Makale 186.000 sentetik finans kaydı bildiriyor; gerçek üretim başarısı olmadığını açıklar. Bu tur indirilebilir veri paketi/lisans doğrulanmadı. | Şema ve kontrol tasarımı literatürü; erişilebilir benchmark yerine konmaz. |
| [BAF](https://github.com/feedzai/bank-account-fraud) | Yayıncı gerçek anonim banka verisinden veri üretim teknikleriyle oluşturulduğunu açıklar; kamuya yayımlanan veri doğrudan ham banka işlemi değildir. | Alan dışı ek finans stres testi; satış/fatura önceliğini karşılamaz. |

FinMaster, FinRCA ve FATURA gibi sentetik kaynakların üretim biçimleri farklıdır. Yeni bir yayıncının üreticisi üzerinde test, aynı SynB2B üreticisindeki yeni seed testinden daha geniş bir kontrol sağlar; yine de gerçek şirket doğrulaması olmaz.

## 5. Mevcut kaynakları nereye koyuyoruz?

| Mevcut kaynak | Korunacak rol | Bu araştırmanın değiştirmediği sınır |
|---|---|---|
| [DMwR2 sales](docs/SALES_AUDIT_V1.md) | Satışa en yakın mevcut yayıncı denetim etiketli ana ölçüm | Şirket/denetim yöntemi açıklanmıyor; `unkn` normal değil. V1 P/R %86,68/%85,64; V2 görülmüş testte geliştirme. |
| [SynB2B](docs/SYNB2B_AUGMENTATION_V3.md) | Sentetik fatura/işlem senaryoları | Aynı üreticideki P/R %90,37/%93,48 gerçek şirket sonucu değil. |
| [BidCorpus gold](docs/BIDCORPUS_V1.md) | Uzman etiketli gerçek ihale risk metni | Risk maddesi etiketi; kesinleşmiş yolsuzluk değil. Yayıncının kat/averaging rejimiyle eşleşmeden makale skoru geçildi denmez. |
| [BPI 2019](DATASET_RESEARCH.md) | Gerçek satın alma olayları, süreç kanıtı | Hazır doğrulanmış anomali etiketi yok. |
| [UCI Online Retail II](SALES_INVOICE_PILOT.md) | Gerçek fatura kalemi ve fiyat bağlamı | İptal/iade, tekrar veya sıfır fiyat otomatik fraud etiketi değil. |
| [DIB GL](KAPSAM.md) | Muhasebe fişi senaryoları | Sentetik tek şirket; belge ve satır paydası ayrılmalı. |
| [SAP IDES](LABELED_SAP_VALIDATION.md) / [ERPsim](ERP_SIM_GROUPED_V6.md) | SAP biçimi ve yayıncı senaryo etiketleri | Simülasyon, nadir pozitifler ve grup bağımlılığı. |
| [ADBench](docs/FAULT_LABEL_AUDIT.md) | Genel yöntem karşılaştırması | `fault` etiketi Other_Faults; sağlam/kusurlu veya satın alma hilesi değil. |

## 6. Önerilen deney sırası ve başarı ölçümleri

### A. Tezin akademik karşılaştırma hattı

**Veri:** Avrupa kartelleri. İlk çıktı veri birimi/etiket sayımı ve yayıncı temel modelinin yeniden üretimi olmalı. Eşleşen özellik, kat, metrik ve örneklem kurulmadan iyileştirme iddiası yapılmamalı. Ardından yalnız geliştirme verisinde bağlam ve ilişki yaklaşımı seçilir; dış kartel/ülke testinde dondurulmuş model değerlendirilir. Accuracy yanında AP, macro F1, tür/ülke kırılımı ve inceleme bütçesinde bilinen pozitif yakalama raporlanabilir; yayıncı hedefinden farklı ek metrik olduğu açıkça belirtilir.

### B. Projenin fatura ilişkileri ve açıklama hattı

**Veri:** FinRCA. Önce şema ve hazır verinin üretici kalite raporu bağımsız kontrol edilir. Tespit için kural tabanı ve eşit bilgiye erişen güçlü tablo modeli yeniden çalıştırılır. İlişki modelinin ek katkısı; tür bazında tespit, meşru istisna yanlış alarmı, doğru neden ve doğru kanıt kaydıyla ölçülür. Kanıtı hazır verilen görev ile kanıtı bütün tablolardan bulma görevi ayrı tutulur. Yeni senaryo aileleri/üretici dışı test olmadan genelleme iddiası sınırlıdır.

### C. Gerçek satın alma fiyatı hattı

**Veri:** BPS. Birim/ambalaj eşleme, geçmiş ürün desteği, kapsama ve dönemsel kararlılık ilk teslimattır. Türkiye/hastane fiyatı diye yeniden adlandırılmaz. Etiket olmadığı için başlangıç çıktısı inceleme kuyruğudur. Sonradan kör uzman etiketi bulunursa hem kuyruk içinden hem dışından örneklenmiş değerlendirme kurulabilir; hazır değilse bu eksiklik ana etiketli deneyleri engellemez.

### D. İlişkisel etiket eksikliği hattı

**Veri:** Brezilya ağı; Meksika ikinci kaynak. Yapılabilir araştırma sorusu: “Bağlam ve şirket ilişkileri, aynı inceleme bütçesinde bilinen yaptırımlı tedarikçileri bulmayı artırıyor mu?” Bu fraud oranını eksiksiz bildiğimiz bir görev değildir. Etiket tarihi ve ağın erişilebilirlik zamanı sabitlenir; tablolu ve ilişkisel yöntem aynı bilgiyle karşılaştırılır. Bilinmeyenler negatif kabul edilerek %90 precision iddiası kurulmaz.

**Kaynak seçimini yüksek skor alma beklentisiyle yapmayalım.** Veri, iddia edeceğimiz iş problemini ve değerlendirme rejimini desteklediği için seçilmeli. Mevcut testlere tekrar bakılarak yapılan geliştirmeler yeni kör başarı diye sunulmaz.

## 7. Bu tur çözülen ve açık kalan konular

**Çözülenler:** yeni açık lisanslı kartel benchmark'ının gerçek dosya erişimi; FinRCA'nın hazır veri ve çoklu tablo yapısı; BPS'de gerçek satın alma birim fiyatı; Brezilya ağında 468 yaptırım etiketinin tedarikçilerle eşleşmesi; DataCo'nun özgün dosya bütünlüğü ve sipariş düzeyi etiket paydası; Kore verisindeki satır/ihale ayrımı; UCI Audit Data'daki deterministik hedef ilişkisi; 14990053 kaydında bağımsız fraud hedefi bulunmaması.

**Açık kalanlar:** BPS'nin açık veri lisansı; Kore/Meksika/FinMaster için açık kullanım koşulları; Avrupa Rdata içeriğinin tam sayımı ve yayıncı modellerinin yeniden çalıştırılması; FinRCA kalite kapısının bağımsız çalıştırılması; arşivi indirilmeyen Meksika veri dosyasının bütünlüğü. Bunlar doğrulanmış başarı gibi sunulmadı. Peru, Prozorro ve EKAP için ürün düzeyinde toplu veri + birim fiyat + lisans üçlüsü bu tur tam doğrulanmadığından uygulanabilir kısa listeye alınmadı.

Tarama için üç ücretsiz DeepSeek görevi kullanıldı: yerel envanter görevi tamamlandı; iki web araştırma görevi adım sınırında **başarısız** sona erdi ve kısmi bulgu döndürdü. Kısmi çıktılar tamamlanmış araştırma kabul edilmedi. Öneri tablosundaki somut dosya ve sayımlar ana ajan tarafından kontrol edildi; bağlam çıktısındaki ERPsim/DIB sonuç karışıklığı aktarılmadı. Dördüncü, dar kapsamlı yerel inceleme tamamlandı; karşılaştırdığı sayım/lisans kanıtlarında önemli çelişki bildirmedi. Kapsamı dışındaki dış kaynak iddialarını onaylamış sayılmadı. Ücretli yedek model kullanılmadı.

Son dosya kontrolünde rapordaki yerel bağlantıların tamamı açılabilir bulundu, 10 JSON kanıt dosyası ayrıştırıldı ve manifestteki 52 yerel dosyanın boyut/SHA-256 değerleri yeniden kontrol edildi; uyuşmazlık yoktu. Brezilya arşivinin yayıncı MD5 değeri de eşleşti. Bu, dosya bütünlüğü kontrolüdür; yeni model başarısı ölçümü değildir.

**Son seçim:** aynı anda çok sayıda yeni model deneyi açmak yerine, önce **Avrupa kartelleri + FinRCA** ile iki açık ve ölçülebilir hedef kurulması; BPS ve Brezilya ağının ayrı gerçek veri pilotları olarak tutulması önerilir. Satış kapsamını dar tutma kararı ağır basarsa mevcut DMwR ana ölçüm olarak kalır; DataCo yalnız doğru adlandırılmış şüphe durumu deneyi olarak eklenir.
