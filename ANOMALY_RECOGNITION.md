# System 1: anomali türünü kaynak kayıtla gösterme

Bu sürüm iki ayrı çıktıyı açık tutar: öğrenilmiş modellerin **istatistiksel inceleme adayları** ve tanımlı kaynak/süreç kısıtlarının **türlendirilmiş bulguları**. Bir skorun yüksek olması tek başına iş hatası değildir. Bir süreç sırası sapması da doğrulanmış hile veya Türk mevzuatı ihlali değildir.

Hocaya gerçek olay günlüğü üzerinde süreç anomalisini göstermek için BPI 2019 satın alma kalemleri daha uygun ana örnektir. SAP SALT satış görüntüsü destekleyici kayıt tutarlılığı deneyidir; tutar/fatura/ödeme alanları olmadığı için uçtan uca satış hileleri doğrulanamaz. Deneylerin paydaları birleştirilmez. System 2 kullanılmaz.

## Satışta tanınan kayıt tutarlılığı türleri

`salt_audit.recognition.evaluate_order` tam sipariş paketini değerlendirir. Kalem önizlemesinin ilk 200 satırıyla sınırlı değildir. Müşteri/adres kaydının bulunamadığı sonucu yalnız doğrulanmış, ilgili bütün anahtarları kapsayan ana veri bağlamında verilir.

| Koşul | Çıktı |
|---|---|
| Sipariş/kalem birincil anahtarı yok | Eksik anahtar |
| Aynı kalem kimliği iki kez yer alıyor | Tekrarlanan kalem anahtarı |
| Aynı sipariş ve kalem numarası iki satırda bulunuyor | Tekrarlanan kalem numarası |
| Kalemin başlık bağlantısı yok/farklı siparişe bağlı | Eksik bağlantı veya paket üyeliği uyuşmazlığı |
| Mevcut müşteri referansı bütün ana veri aramasında bulunamıyor | Çözülemeyen müşteri referansı |
| Mevcut müşteri, bulunamayan adresi referans veriyor | Çözülemeyen adres referansı |
| Tam olarak sunulan paket kalemsiz | Kaynak kapsamı/sipariş durumu inceleme sinyali; kesin iş ihlali değil |

Aynı ürünün farklı kalemlerde bulunması, farklı teslimat alıcıları/payer, birden fazla tesis/sevkiyat noktası, sayısal kategori 0, boş isteğe bağlı kategori veya farklı başlık/kalem Incoterms tek başına ihlal sayılmaz. Bu koşulların bazıları gerçek SALT kaynağında zaten vardır. Verinin kalem tarihleri başlıktan kopyalandığı için süre/sıra kontrolleri yapılmaz. [SAP SALT](https://github.com/SAP-samples/salt), [yayınlanmış RelBench yükleyicisi](https://github.com/stanford-star/relbench/blob/6cee3c8de0757f096b21d10bd277ec484994e5cc/relbench/datasets/salt.py).

Tam yayımlanmış kaynakta 500.908 sipariş / 2.319.540 kalem bu anahtar/FK kısıtları bakımından tarandı; bu kısıtlarda **0 bulgu** görüldü. Bu sonuç 9.555 istatistiksel adayı aklamaz veya şirketin orijinal ERP veri kalitesini kanıtlamaz; işlenmiş yayıncı görüntüsünde tanımlı kısıtların ihlal edilmediğini gösterir.

## Kontrollü satış testi ve sınırları

2020 oluşturulma grubundaki, 1–80 kaynak kalemli 174.844 uygun siparişten sabit seed ile **2.400 farklı kaynak sipariş** seçildi. Model yeniden eğitilmedi/eşik değiştirilmedi. Kod, kaynak SHA değerleri, seed, senaryolar ve örnekleme kuralı sonuçlar üretilmeden kaydedildi.

**3.520 tam kayıt paketi**: yedi tanımlı kısıt türünde 1.120 müdahale, bunların 1.120 değişmemiş eşleri ve sekiz zor kontrol ailesinde 1.280 paket. Ürün/tesis/sevkiyat/kategori/zaman dahil orijinal 13 kalem alanı korunur; müşteri/adres bağlamı yalnız gerekli anahtarların açıkça belirtilmiş projeksiyonudur. Negatif kontroller tanımlı kaynak kısıtlarına uygundur; ticari meşrulukları uzmanlarca doğrulanmış değildir.

Bilinen kısıt müdahalelerinde TP=1.120, FP=0, FN=0, TN=2.400; tür eşleşmesi 3.520/3.520. **Bu yüzde 100 sonucu, doğrudan uygulanmış kısıt kontrollerinin spesifikasyon/doğrulama testidir. Gerçek hile tanıma veya daha önce görülmemiş iş anomalilerinde yüzde 100 başarı değildir.** Gerçek precision/recall `null` kalır. Paket üyeliği müdahalesi yanlış hazırlanmış tek-sipariş girdisini sınar; veritabanında makul görünen başka bir başlığa atamanın yanlışlığını bağımsız ticari belge olmadan belirleyemez.

Müdahale, etiket ve tahminler ayrı dosyalarda tutulur. Tahmin dosyası kalıcı olarak yazılmadan etiketler metrik hesabında okunmaz. Gerçek kaynak, muhasebe/SALT/BPI modelleri ve denetçi karar veritabanı değiştirilmez. `examples.json` hocaya kontrollü hatayı ve buna verilen bulgu türünü göstermek içindir.

## Gerçek satın alma olaylarının yorumu

[BPI Challenge 2019](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1) farklı süreç kategorilerini içerir. Faturanın mal kabulden önce gelmesine izin veren kategori, iki yönlü eşleştirme ve konsinye kalemleri ayrı ele alınır. Eşzamanlı olayların dosya sırasından önce/sonra sonucu çıkarılmaz. İptal/tekrar/değişiklik veya eksik geçmiş durumunda basit sıra sinyali kesin bulguya yükseltilmez.

Kaynak logunun tamamının okunması, dış ERP geçmişinin eksiksiz olduğunu kanıtlamaz. Gerçek logda görünmeyen fatura/mal kabul tek başına kesin yokluk iddiası değildir. Kontrollü testte bilerek kaldırılmış olay ile gerçek logdaki eksik olay ayrı değerlendirilir. Gerçek süreç kuyruğu, olay kimlikleri/zamanları ve beklenen kategori koşulu ile incelemeye sunulur.

Aktif `bpi2019_typed_controlled_interventions_v3`, **251.734 kaynak kalemin tamamını** taradı: **16 gözlenen sıra sapması** ve **663 inceleme sinyali**, toplam 679 farklı kalem. Gözlenen 16 sapma fatura-malzeme sırasının esnek olduğu BEFORE kategorisindedir; zorunlu mal kabulün kapatmadan önce gelmesi koşulu ayrıca kontrol edilir. Bunlar doğrulanmış hile sayıları değildir. Örnek `2000013508_00001`: fatura kapatma `2018-06-14T13:01Z`, mal kabul `2018-08-17T07:43Z`; sistem olay kimliklerini ve beklenen kategori sırasını verir.

Kaynak taraması vaka alanları `case_id`, `purchase_document`, `item_category`, `goods_receipt_required`, `trace_complete` ile olay alanları `event_id`, `activity`, `timestamp`, `source_order` kullanır. Bütün kalemler ve onların bütün kayıtlı olayları incelenir; bu **tam ERP belgelerinin/vergi/ödeme incelemesi değildir**. Anonim net değer, fatura tutarı veya parasal risk olarak kullanılmaz. Kaynakta eksik olaylar `trace_complete=False` ile yalnız inceleme sinyalidir.

Kontrollü değerlendirme 530 farklı kaynak kalemi üzerinde: **60 müdahale bulundu, 470 kontrol kesin bulgu üretmedi**; beklenen türlerin tam eşleşmesi 530/530, 78 beklenen türün 78'i tanındı. BEFORE faturanın önce gelebilmesi, iki yönlü eşleştirmede mal kabul olmaması, iptal/tekrar ve eksik geçmiş kontrolleri dahil edildi. Testte fatura-mal kabul sırasını ters çeviren yalnız **1 örnek**, geliştirmede kullanılmayan fatura kaldırma türünde **24 örnek** vardır; bu küçük paydalardan genel başarı çıkarılmaz. Test/development satın alma belgeleri ayrıdır; v1 sonuçları önceden görüldüğünden v3 yeni kör test değildir. Etiketler ve tahminler ayrı dosyalarda, kod/plan sabitlendikten sonra hazırlanır. Yaklaşık 8 dakikalık koşu bu bilgisayardaki kaynak doğrulama, hazırlık ve bütün taramanın toplamıdır; üretim SLA'sı değildir.

V1'in kaynak kodu ve sonuçları korunur. V2 yalnız değerlendirme öncesi protokol taslağıdır; sonuç üretilmeden kural geçerliliği düzeltilerek v3 hazırlanmıştır. Aktif API ve demo v3'ü kullanır; v1/v2 sonuçları yeni metriklere eklenmez.

## Çalıştırma ve API

```powershell
.\.venv\Scripts\python.exe -m salt_audit.recognition_benchmark
# Mevcut tamamlanmış çıktı doğrulanır; yeniden fit veya yazım yapılmaz.
.\.venv\Scripts\python.exe -m procurement.recognition_benchmark_v3 --root .
# İlk çalıştırma: kaynak doğrulama ve sonuçtan önce planı sabitleme.
# Protokolün kapsamını okuduktan sonra ilk değerlendirme:
.\.venv\Scripts\python.exe -m procurement.recognition_benchmark_v3 --root . --evaluate
# Tamamlanmış sürüm tekrar çağrıldığında çıktılar doğrulanır; sonuçlar yeniden yazılmaz.
.\run_web.ps1 -Rebuild
# /gercek-satis ve /gercek-veri: türlendirilmiş bulgular + kontrollü örnekler
```

Satış: `/api/sales-real/recognition-report`, `/recognition-examples`, `/recognition-examples/{id}`, `/documents/{document_id}/recognition`. Örnek JSON'ları yalnız kontrollü deneylerdir; kaynak sorgusu herhangi bir mevcut sipariş için çalışır, eski aday kuyruğuna üyelik gerektirmez. Hiçbir bulgu çıkmaması, kaydın normal olduğunun kanıtı değildir.

Satın alma: `/api/real-data/recognition-report`, `/recognition-source-findings`, `/recognition-examples`, `/recognition-examples/{id}`, `/cases/{case_id}/recognition`. Kaynak bulguları durum/sorgu ile sayfalanır; gözlenen sapmalar ve belirsizlik sinyalleri ayrı filtrelenir. Tür kodları sorguda aranabilir. Kaynak olayı JSON kanıtında görülebilir. Hiçbir uç nokta denetçi kararı yazmaz.

Kaynak/kod/plan/çıktı hash'i doğrulanmadan API kanıt sunmaz. Model/kural sürümü değişirse yeni çıktı sürümü gerekir. Bu mekanizma kuralları değiştirmeden mevcut koşunun tekrar gösterilmesini sağlar; imzalı yayın veya bağımsız üçüncü taraf denetimi değildir.

## Aşama 2 öncesi gerçek başarı kabulü

1. Kapsam, süreç kategorisi ve “anomali” tanımı hocayla somut kayıt örnekleri üzerinden sabitlenmeli.
2. Aday ve aday olmayan kayıtlardan hazırlanmış bağımsız örneklem, skor/tür önerisini görmeden etiketlenmeli; yetersiz kanıt ayrı işaretlenmeli.
3. En az iki inceleyici arasındaki anlaşmazlık ve kaynak belge eksikleri uzlaştırılmalı; nüfus tahmini için örnekleme ağırlıkları korunmalı.
4. Gerçek precision/recall ve güven aralıkları bundan sonra raporlanmalı. Kontrollü test doğruluğu bunların yerine konmamalı.
5. System 2'ye kaynak alanı, kontrol türü, gözlenen/beklenen ilişki ve belirsizlik aktarılmalı; hukuki gerekçelendirme ayrı doğrulanmalı.
