# Mevcut satın alma verisinin geliştirilmesi - V2

2 Kasım 2026. Bu sürüm mevcut satın alma kontrol verisini tekilleştirir, yeni karmaşık işlem zincirleri ekler ve ilişkili kayıtların veri bölümleri arasında paylaşılmasını engeller. Eski veri seti, toplantı paketi ve kilitli SynB2B/FinRCA model deneyleri korunur.

## Kalite denetiminde bulunan durum

Önceki 720 geliştirici kontrol vakası **680 farklı doğrulanmış girdi** içeriyor. 40 girdi iki kontrol amacıyla yeniden kullanılmış. Bu regresyon sınaması için geçerlidir; 720 bağımsız işlem veya 720 farklı eğitim girdisi anlamına gelmez. Bu girdi eşleşmeleri, yalnız eski `group_id` ile bölümleme yapıldığında farklı gruplardaki aynı kaydın iki bölüme düşebilmesine izin veriyordu. Önceki deneyde böyle bir model eğitimi/bölümleme yapılmadı; mevcut ML deneylerine sızıntı olduğu iddia edilmiyor.

Yeni işlemde aynı girdi tek fiziksel kayda indirildi, ilgili bütün kontrol soruları ayrı cevap tablosunda korundu. Aynı girdiyi paylaşan gruplar ve bu grupların diğer karşı koşulları bağlantılı bileşen olarak birleştirildi. Sadece yinelenen satırı silip kalan ilişkili sürümleri ayırmakla yetinilmedi.

## Yeni veri

| Ölçü | Sayı |
|---|---:|
| Korunan eski kontrol vakası | 720 |
| Eklenen karmaşık geliştirici vakası | 372 |
| Toplam kaynak vaka | 1.092 |
| Tekilleştirilmiş farklı girdi | **1.016** |
| Bağlantılı vaka grubu | **244** |
| Ayrı kontrol sorusu | **1.152** |
| Korunan kaynak değerlendirme kaydı | 1.176 |

76 yinelenen girdi satırı tekilleştirmede birleştirildi. Aynı girdi ve aynı kontrol için tekrarlanan 24 değerlendirme, tek soru altında kaynak bağlantıları korunarak birleştirildi; aynı soru başarı ölçümünde iki kez ağırlıklandırılmadı. Birbiriyle çelişen etiketler otomatik seçilmez; üretim durur.

372 yeni vaka, on işlem düzeninde 31 farklı koşulun on iki tutar/miktar kurulumunu içerir:

- İki taksitin toplamı, bir kuruş aşımı ve farklı para birimi.
- Bekleyen ödeme, ters kayıt ve aynı banka referansının tekrar aktarılması.
- Birden fazla teslim/kabul kaleminin yeterli, eksik veya aynı gün olması.
- Asıl fatura kalemine bağlı miktar düzeltmesi, yetersiz düzeltme, bilinmeyen düzeltme türü ve aşırı alacak.
- Aynı siparişe bağlı iki faturanın toplamı ve bağlantısı eksik kalem.
- Birim fiyat karşılaştırmasında kutu/adet ve KDV esasının farklı olması.
- Ödeme öncesi ve sonrası mal iadesi.
- Kamu/özel kurum ve yabancı işlem kapsamında kaynak seçimi.
- Aynı vakada fazla ödeme ile eksik kabulün birlikte veya ayrı görülmesi.
- İptal edilmiş/alacak türündeki belge ile aktif mükerrer belgenin ayrılması.

Miktar ve fiyatlarla fatura/ödeme başlıkları birlikte güncellendi. Geliştirici beklentileri motor sonucu alınmadan yazıldı. Gerçek hastane olayı, uzman etiketi veya yeni bir mevzuat ihlali etiketi üretilmedi.

## Bölümleme

Geliştirme: 577 girdi / 139 grup; doğrulama: 246 girdi / 56 grup; değerlendirme: 193 girdi / 49 grup. Yaklaşık 60/20/20 oranı grup içerik özetine göre belirlendi; sınıf sonuçlarına göre bölümler ayarlanmadı. İlişkili grupların bölüm kesişimi yoktur. Kaynak grup adı yeniden yazılarak bu denetimin aşılması da sınanır.

Bu bölümlerin etiketleri geliştirme sırasında görüldü. `evaluation` adı bağımsız kör test demek değildir; `independent_holdout=false` ve `labels_seen_during_development=true` korunur. Gerçek kurum genellemesini ölçmek için ileride farklı kurum/dönemden bağımsız veri gerekir. Senaryo adı, kaynak kimliği, grup, bölüm ve cevaplar model özelliklerine alınmamalıdır.

## Değerlendirme ve açık kalan davranış

Mevcut motor 1.152 kontrol sorusunun **1.116'sında** geliştirici beklentisiyle eşleşti. İzinli kaynak listesi beklentileri **1.152/1.152** eşleşti. Bu son sayı hukuki gerekçe doğruluğu değildir.

**36 uyuşmazlık saklandı:** 12 bekleyen ödeme, 12 iptal belge ve 12 alacak belge örneğinde geliştirici aktif kayıtlar açısından “işaret yok” beklerken mevcut genel kontrol özeti “kanıt yetersiz” döndü. Motorun kapsam dışında bıraktığı kayıtlar genel özeti çekimser yapıyor. Bu vakalarda otomatik mükerrerlik alarmı veya kesin hile kararı üretilmedi. Sonuçları tamamen geçmiş gibi göstermek için etiketler değiştirilmedi. Bunlar mevcut muhafazakâr özet politikasının inceleneceği vakalardır; tek başına 36 gerçek hile hatası değildir.

Bu tur yeni model eğitilmedi; veri kapsamının artması model precision/recall değerlerinin iyileştiğini göstermez. LLM gerekçeleri bu veri üzerinde yeniden puanlanmadı. Uzman değerlendirmesi için ayrı, otomatik cevap içermeyen kayıt paketi hazırlandı; insan alanları boş.

## Kullanım

- Veri: `docs/benchmarks/procurement_data_v2/inputs.json`.
- Ayrı cevaplar: `answers.json`. Bir girdi birden fazla kontrol sorusu taşıyabilir.
- Bölümler: `partitions.json`; kalite ve tüm uyuşmazlıklar: `quality.json`, `evaluation.json`.
- İnsan incelemesine hazırlık: `expert_records_only.json`; uzman doğrulaması sayılmaz.
- İçerik envanteri: `manifest.json`. SHA-256 dosya tutarlılığı sağlar; imza veya dosya kaynağının kanıtı değildir.
- İnceleme API'sine yalnız `inputs.json` içindeki `items[].input` nesnesi gönderilir; cevaplar ve üst veriler gönderilmez.
- [Kullanım paketi](../output/meeting/satinalma-veri-v2-kullanim-2026-11-02.zip) veri dosyalarını, üretim kodlarının kopyasını ve uygulamaya doğrudan yüklenebilen on ayrı JSON örneğini içerir. İnceleme ekranındaki **Dosya yükle** düğmesiyle bir örnek seçilebilir.

33 ilgili Python testi geçti. On örneğin tamamı gerçek yerel API üzerinden önizlenip kontrol motoruyla incelendi; bu doğrulamada LLM çağrılmadı. Kayıtlar: `output/tests/procurement-data-v2.xml` ve `output/tests/procurement-data-v2-imports.json`.

Doğrulama: `.venv/Scripts/python.exe -m research_tools.procurement_data_quality --verify`. Yeni üretimde eski klasörün üzerine yazılmaz; `--output` ile ayrı klasör seçilir. Mevcut V1 paketi ayrıca kendi sabit içerik özetleriyle doğrulanmaya devam eder.

Bir sonraki veri katkısı, gerçek kimlikten arındırılmış satın alma belgeleri ve bağımsız uzman görüşleri olacaktır. ML eğitim verisi açısından ayrıca geçmişi uzun mükerrer işlemler, yeni satıcılar ve normal dönemsel alımların dengesi üzerinde yeni ve ayrı deney gerekir; mevcut kilitli test etiketlerine göre eşik ayarlanmaz.
