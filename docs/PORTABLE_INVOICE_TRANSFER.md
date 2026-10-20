# Tek fatura modeli · kaynaklar arası aktarım V1

20 Ekim 2026. **Bir kez eğitilen tek CatBoost dosyası ve tek eşik, iki üreticinin altı yeni sentetik grubunda değişmeden çalıştırıldı. Kaynaklar arası başarı koşulu sağlanmadı.** Çalışan SynB2B V3 modeli korunuyor; bu aday üretime yükseltilmedi. Projedeki eski karşılaştırmaların ayrı modelleri de korunur. Bütün uygulamanın artık tek model kullandığı iddia edilmez.

[Canlı deney ve işlem açıklamaları](http://127.0.0.1:8000/karsilastirmalar) · [Dondurulmuş rapor](benchmarks/portable_invoice_transfer_v1/report.json) · [Eğitim öncesi plan](benchmarks/portable_invoice_transfer_v1/plan.json).

## Tek olan nedir?

- Eğitim: yalnız SynB2B; ilk kaynağın eğitimdeki 60.000 işlemi ve üç ayrı 100.000 işlemli kaynak ağı, toplam **360.000 kayıt**. CatBoost yalnız **bir kez** eğitildi; 600 ağaç, derinlik 6, CPU/4 iş parçacığı. Aday veya hiperparametre araması yapılmadı.
- Kalibrasyon: iki ayrı SynB2B ağında toplam 200.000 işlem. Her ağda precision en az %90 koşuluyla recall en yükseğe çıkarıldı. Planlanan yedek politika kullanılmadı. Kaynak kalibrasyonu P %90,38 / R %87,97.
- **Aynı model SHA-256:** `c9a22f7ec32551d9abef506bcf04fb2448d771c470a51f4f16f5ec2f911eb04f`.
- **Aynı karar eşiği:** `0.44785635597587015`.
- Hedefte eğitim **0**, hedefte eşik ayarı **0**. Veri kaynağına göre model veya eşik seçimi yapılmadı. Geçmişten özellik çıkarılması modelin yeniden eğitilmesi değildir.
- Ortak şemadan aynı **41 sayısal gösterge** çıkarılır. Değerlendirme etiketi ve hata türü girdi değildir. Ülke, sektör, banka hesabı veya mutlak para tutarı gösterge olarak kullanılmaz.

Plan ve hesap kodu `1426d86` commitinde eğitim ve yeni grupların üretiminden önce sabitlendi. Bu yerel Git kaydıdır; bağımsız bir dış kayıt sisteminde ön kayıt değildir. Önceki FinRCA seed42 sonuçları zaten biliniyordu. Bu deneyin altı yeni grubu, model ve eşik sabitlendikten sonra üretildi; altı grubun bütün tahminleri kilitlendikten sonra etiketler değerlendirildi. Üretici süreci etiketleri oluşturur; tespit süreci yalnız beyaz listedeki fatura alanlarını ve üç alanlı vaka yönlendirmesini okur. Bu ayrım OS düzeyinde erişim engeli değildir.

## Sonuçlar: her satırda aynı ağırlık ve eşik

Precision ve recall aşağıdaki tabloda yalnız **skorlanan vakalar** içindir. “Bütün pozitiflerde tespit”, karar verilmeyen pozitifleri de paydaya alır: TP / kaynaktaki bütün pozitif vakalar. Karar verilmeyenler normal sayılmaz ve sessizce çıkarılmaz.

| Kaynak / yeni tohum | Skorlanan / bütün vakalar | TP / FP / FN* | Precision | Recall* | Bütün pozitiflerde tespit | Karar yok |
|---|---:|---:|---:|---:|---:|---:|
| SynB2B / 2026102061 | 100.000 / 100.000 | 1.307 / 125 / 193 | %91,27 | %87,13 | %87,13 | 0 |
| SynB2B / 2026102062 | 100.000 / 100.000 | 1.299 / 140 / 201 | %90,27 | %86,60 | %86,60 | 0 |
| SynB2B / 2026102063 | 100.000 / 100.000 | 1.328 / 138 / 172 | %90,59 | %88,53 | %88,53 | 0 |
| FinRCA / 2026102051 | 939 / 2.250 | 99 / 44 / 501 | %69,23 | %16,50 | %6,60 | 1.311 |
| FinRCA / 2026102052 | 937 / 2.250 | 56 / 34 / 544 | %62,22 | %9,33 | %3,73 | 1.313 |
| FinRCA / 2026102053 | 939 / 2.250 | 53 / 44 / 547 | %54,64 | %8,83 | %3,53 | 1.311 |

\* FN ve recall yalnız skorlanan pozitiflere aittir. Her FinRCA grubunda ayrıca **900 pozitif vaka için karar yoktur**; bunlar FN sütununa eklenmemiştir, bütün pozitiflerde tespit paydasında bulunur. Her SynB2B grubunda 1.500, her FinRCA grubunda 1.500 pozitif vardır. Toplam 300.000 yeni SynB2B işlemi ve 6.750 yeni FinRCA vakası değerlendirildi.

Önceden belirlenen koşul, **her üç FinRCA grubunda** skorlanan P ve R'nin ve bütün pozitiflerde tespitin ayrı ayrı en az %90 olmasıydı. Sonuç `success: false`. SynB2B'deki yüksek kaynak içi sonuç, bu koşulun yerine geçmez. Kaynakların skorları tek bir başarı yüzdesinde birleştirilmez.

## Bu deney hangi soruyu yanıtlıyor?

**“Bir kaynakta öğrenilen fatura geçmişi modeli, değişmeden diğer üreticinin kayıtlarına uygulandığında ne olur?”** sorusunu ölçer. İki kaynak da sentetiktir. SynB2B etiketi enjekte edilmiş hile topolojisi, FinRCA etiketi finansal mutabakat hatasıdır. Dolayısıyla bu, görev ve kapsam farkını da içeren bir uygulanabilirlik stres testidir; aynı görevde temiz bir alan aktarımı, gerçek şirket başarısı veya SOTA karşılaştırması değildir.

FinRCA incelenecek başlangıç kaydını vaka içinde verir. Sonuç, bu yönlendirmeye koşulludur; bütün defterden vakaları kendiliğinden keşfetme precision/recall'u değildir. Tam tablolardan fatura geçmişi çıkarılsa da hedef vaka listesi yayıncıdan gelir. Faturadaki tarih ve alanlar son görünümden alınır; geçmişte o anda gerçekten bilindikleri kanıtlanmış değildir. Ödeme öncesi canlı tespit iddiası yoktur.

Ortak fatura görünümünde temsil edilen FinRCA pozitifleri F01/F02/F03/F04/F06/F07'dir; her grupta 600 vaka. Bunların hepsinin hata mekanizması yalnız fatura geçmişinden gözlenebilir değildir. Özellikle sipariş–fatura farkı, iki kez ödeme veya bakiye için ilişkili tablolar gerekir. F05 ve F08–F15, ödeme/onay/GL/banka gibi başka başlangıç kayıtlarına sahip olduğundan karar verilmez; her grupta 900 pozitif. Normal/geçerli istisna vakalarının da 411–413'ü kapsam dışıdır.

FinRCA F01'de özgün fatura ve kopyası aynı `created_at` değerini taşıyabilir. Özellik çıkarımı aynı zamanlı kayıtları birbirinin geçmişi saymaz. Bu nedenle mükerrerlik ipucu görünmeyebilir. Kimlik sırasından yapay bir zaman sırası üretilmedi. F01'de 100 vakadan sırasıyla yalnız 20/12/10 tespit vardır. Bunun yanında hatalı ödeme vadesi gibi bir gösterge yüksek katkı verebilir; bu, modelin ilgili mutabakat hatasının gerçek nedenini öğrendiği anlamına gelmez.

## Ortak veri sözleşmesi

Yedi alan: `record_id`, saat dilimli `observed_at`, `buyer_id`, `supplier_id`, `currency`, pozitif `amount`, varsa `payment_terms_days`.

- Kimlikler ilişki geçmişini bağlar; kimlik metni modele verilmez. FinRCA'da alıcı alanı açıkça belirtilmiş defter sahibi ad alanıdır. Satıcı ülkesi veya sektörü alıcı yerine geçirilmez.
- SynB2B'nin para birimi açıklanmadığı için `NOMINAL` kullanılır; USD varsayılmaz. FinRCA'nın açık para birimi korunur. Geçmiş para birimi bazında ayrılır; kur dönüşümü yapılmaz. Mutlak tutar yerine geçmişe göre oranlar kullanılır.
- Gözlem zamanı öncesindeki kayıtlar geçmişe katılır. Aynı zamanlı kayıtlar birlikte güncellenir. Gelecek kayıtlar geçmişe katılmaz. FinRCA'nın saat dilimsiz sentetik takvimi UTC yorumlanır; bu kaynak varsayımıdır.
- Negatif/sıfır tutar, geçersiz tarih veya eksik zorunlu alan kabul edilmez. Bilinmeyen vade eksik kalır. İptal/iade bu dar pozitif fatura sözleşmesiyle temsil edilmez.
- Tek JSON isteğinde 1–2.000 olay. Çıkarım durumsuzdur: karşılaştırma geçmişi isteğin içindeki önceki olaylardır. Geçmişi parçalayıp ayrı isteklerle göndermek aynı bağlamı korumaz; sunucuda kalıcı müşteri geçmişi tutulmaz.

## LLM olmadan açıklama ve demo

1. `/karsilastirmalar` ekranındaki **Tek model · farklı kaynaklarda yeniden eğitmeden test** bölümünü açın. Aynı model özeti, eşik, altı grup ve başarısız aktarım koşulu birlikte görünür.
2. Bir kaynak seçin; **Yanlış alarmlar**, **Kaçırılanlar** veya **Karar verilmeyenler** filtresini açın.
3. Vakanın **İncele** düğmesine basın. Skorlanan vakada 41 girdinin gerçek CatBoost TreeSHAP katkıları, kaynak tutarı ve birimi gösterilir. Bütün katkılar + başlangıç değeri = ham model skoru; sigmoid sonucu kayıtlı tahminle eşleşmelidir. Tolerans `1e-7`.
4. Karar verilmeyen vakada neden gösterilir; skor veya katkı uydurulmaz. Etiketler yalnız değerlendirme amacıyla gösterilir, açıklamanın girdisi değildir. Katkı istatistiksel ilişkidir, nedensellik veya mevzuat kanıtı değildir.

API: `GET /api/research/portable-invoices`, `/schema`, `/cases`, `/explanation/{cohort}/{case_id}`; `POST /api/research/portable-invoices/score`.

Örnek çıkarım isteği:

```json
{
  "schema_version": "portable_invoice_schema_v1",
  "events": [
    {"record_id":"INV1","observed_at":"2025-01-01T10:00:00Z","buyer_id":"BUYER1","supplier_id":"SELLER1","currency":"EUR","amount":"100.00","payment_terms_days":30},
    {"record_id":"INV2","observed_at":"2025-01-02T10:00:00Z","buyer_id":"BUYER1","supplier_id":"SELLER1","currency":"EUR","amount":"101.00","payment_terms_days":30},
    {"record_id":"INV3","observed_at":"2025-01-03T10:00:00Z","buyer_id":"BUYER1","supplier_id":"SELLER1","currency":"EUR","amount":"102.00","payment_terms_days":30}
  ]
}
```

Yanıt aynı model SHA'sını, sabit eşiği, `refitted: false` ve kayıt bazlı skorları içerir. Etiket/hata türü/eşik eklemek 422 ile reddedilir. Skor, hedef kaynağa kalibre edilmiş hile olasılığı değildir. Üretim terfisi yapılmamış araştırma API'sidir.

## Yeniden üretim ve bütünlük

Önce [SynB2B V3](SYNB2B_AUGMENTATION_V3.md) kaynak/eğitim ağları ve [sabitlenmiş FinRCA kaynağı](FINRCA_COMPARISON.md) hazırlanmış olmalıdır. Yerel `outputs/portable_invoice_transfer_v1` paketi varsa yalnız `verify` çalıştırın. Aşağıdaki sıra yeni, boş çıktı dizini içindir; mevcut donmuş çalışmanın üstüne yazma engellenir.

```powershell
.venv\Scripts\python.exe -X utf8 -m portable_invoices.pipeline prepare
# Oluşan planı inceleyip eğitimden önce kaydedin.
.venv\Scripts\python.exe -X utf8 -m portable_invoices.pipeline train
.venv\Scripts\python.exe -X utf8 -m portable_invoices.pipeline generate
.venv\Scripts\python.exe -X utf8 -m portable_invoices.pipeline predict
.venv\Scripts\python.exe -X utf8 -m portable_invoices.pipeline evaluate
.venv\Scripts\python.exe -X utf8 -m portable_invoices.pipeline verify
.venv\Scripts\python.exe -X utf8 -m pytest tests/test_portable_invoices.py -q
node web/e2e/smoke-portable-invoices.cjs
```

Kaynaklar hash ile sabitlenir. Altı üretim manifesti etiket dosyalarının da özetini taşır; tahmin kilidi bunları ve tahminleri bağlar. Değerlendirmeden önce altı grubun kaynakları ayrıca doğrulandı. API etiket okumadan önce ilgili üretim manifestini doğrular. Orijinal `evaluate` aşaması çıktı/tahmin kilidini doğrular; tek başına sonradan değiştirilmiş etiket dosyalarını tekrar özetlemez. Bu sınırlama gizlenmez: sonraki bir protokolde değerlendirme girişine de zorunlu kaynak doğrulaması eklenmelidir. Donmuş hesap kodu sonuçtan sonra değiştirilmedi.

[Yayımlanan küçük kayıtlar](benchmarks/portable_invoice_transfer_v1/publication.json), planı, modeli sabitleme kaydını, tahmin kilidini, raporu, çıktı manifestini ve altı üretim manifestini byte özetleriyle bağlar. Ham veri, satır tahminleri ve model ağırlıkları Git'e eklenmez. Yeni ortamda tekrar eğitim model dosyasının byte özeti için garanti değildir; rapordaki özete sahip özgün dosya yerel dondurulmuş pakettir.

Yerelde ortak şema, geçmişin gelecekten ayrılması, eşzamanlılık, para birimi yalıtımı, kimlik/tutar birimi dönüşümü, etiket sızıntısının reddi, dosya bozulması, altı gruptaki tek model kimliği, 41 katkının yeniden kurma hesabı ve yeniden eğitimsiz çıkarım sınandı. Gerçek Edge testi kuyruk/filtre, açıklama, karar verilmeyen vaka, mobil sayfa taşması ve bozuk model kimliğinde sonuç göstermeme davranışını geçti. GitHub CI'da ham veri/model gerektiren yerel testler atlanır; yayımlanmış kayıtların bağları ayrıca test edilir.

## Sonraki bilimsel adım

Bu sonuca göre modelin ağacını büyütmekten önce **hata mekanizmasının gözlenebilirliğini** düzeltmek gerekir. Satın alma için fatura, sipariş/kalem, mal kabul, ödeme/dağıtım, onay ve muhasebe bağlarını kapsayan ortak ilişkisel sözleşme kurulsun. Eksik ilişki ve gelecekte oluşan bilgi ayrı işaretlensin. Aynı tür hata ve aynı karar zamanı olan etiketler eşleştirilsin; farklı etiketleri tek pozitif başlığında toplamak tek başına yeterli değildir.

Ardından geliştirme kaynaklarının ayrılmış bölümlerinde **tek ortak model** eğitilebilir. Model/eşik ve kaynaklar arası kıyas protokolü yeni, görülmemiş şirket/üretici grupları açılmadan sabitlenmelidir. Bu altı grup artık geliştirmede görülmüştür; bunlarda iyileştirilen sonuç yeni kör başarı sayılmaz. Karşılaştırma, aynı girdileri ve ayrımları kullanan güçlü temel modele karşı yapılmalıdır. LLM bu eksik kanıtı tamamlayamaz; System 2 sonraki açıklama katmanı olarak kalır.

Kaynaklar: [SynB2B yayıncı kaydı](https://zenodo.org/records/21668281), [FinRCA yayıncı deposu](https://github.com/PratikGhawate/FinRCA-AI-Bench), FinRCA sabit commit `76c93ec32536e29826e2ab9e68b58e0351410bc7`. Ücretsiz OpenCode işçilerinin iki kamu kaynağı incelemesi tamamlandı; bir inceleme zaman aşımıyla sonuçlandı. İşçi önerileri doğrulanarak kullanıldı; bu incelemeler model başarısı kanıtı sayılmadı.
