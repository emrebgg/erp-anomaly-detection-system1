# Satış loglarında anomali tespiti — System 1 prototipi

Hocaya gösterilebilecek çalışan ilk sürüm: sentetik satış belgeleri ile olay loglarını eşleştirir, kural kontrollerini ve Isolation Forest / XGBoost / LightGBM modellerini karşılaştırır. Laya çok dilli modeli ayrıca yerel olarak denenebilir. Şüpheli kayıtlar, olaylar ve kontrol kanıtları bir inceleme ekranında gösterilir.

**Bu bir satış prototipidir. BPI 2019 satın alma verisi bu satış deneyine eklenmedi.** Gerçek şirket verisi üzerinde başarı ölçülmedi. Sentetik anomali etiketi, doğrulanmış mevzuat ihlali etiketi değildir.

## Çalıştırma

Bu bilgisayarda `.venv` ve ana bağımlılıklar hazırdır. PowerShell'de proje klasöründen:

```powershell
.\.venv\Scripts\python.exe demo.py
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

Arayüz: http://127.0.0.1:8501. Aynı iki adım `run_demo.ps1` ile de çalıştırılır. Terminalde Ctrl+C sunucuyu durdurur. `demo.py` demo verilerini ve sonuçlarını yeniden üretir; sonradan çalıştırılan Laya deneyini yenilemek için ayrıca Laya komutu gerekir.

Başka bir bilgisayarda kurulum:

```powershell
uv venv --python 3.13 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
```

## Laya

Kullanıcının seçtiği model ailesi: https://huggingface.co/convaiinnovations/laya.
Türkçe işlem bağlamında ailedeki `convaiinnovations/laya-multilingual` kullanılır. Resmî model kartı İngilizce kök sürümün İngilizce dışı girdiler için uygun olmadığını, skorların veri üzerinde kalibrasyon gerektirdiğini belirtir.

```powershell
uv pip install --python .venv\Scripts\python.exe -r requirements-laya.txt --torch-backend=auto
.\.venv\Scripts\python.exe demo.py --only-laya --laya-limit 200
```

İlk kullanımda model Hugging Face önbelleğine indirilir. Çıkarım yereldir; barındırılan Laya API'sine işlem gönderilmez. CUDA varsa GPU, yoksa CPU kullanılır. `--laya-device cpu` ile CPU zorlanabilir. Ağırlıklar olmadan sahte Laya sonuçları üretilmez: kurulum/çıkarım hatası açıkça hata verir.

Laya ham işlem alanları, olay akışı, aynı fatura kimliği için belge sayısı ve demo politikasını görür. Etiketler, diğer modellerin skorları ve kontrol sonuçları isteme verilmez. İki seçenekli `choice` sorusunun `A` skoru kullanılır. Eşik doğrulama döneminde seçilir. Skor hukuki ihlal olasılığı olarak sunulmaz; olasılık kalibrasyonu henüz yapılmadı.

Süreyi sınırlamak için doğrulama ve test dönemlerinin ilk 200 işlemi kullanılır. Laya ve diğer yöntemler aynı test alt kümesinde ayrıca karşılaştırılır. Tam test tablosunu alt küme tablosuyla doğrudan karşılaştırmayın. İstem `sales_audit/laya_adapter.py` içinde kayıtlıdır.

## Demo verisi ve değerlendirme

- 1.800 eğitim, 600 doğrulama, 900 test işlemi. Farklı ve çakışmayan olay zamanı pencereleri; tohum 42.
- Anomaliler: KDV hesap tutarsızlığı, fatura toplam tutarsızlığı, onaysız indirim, eksik sevkiyat olayı, fiyat sapması ve mükerrer fatura.
- Normal örnekler: onaylı yüksek indirim, hizmet satışı, izinli ön faturalama, iptal ve birden fazla ödeme olayı.
- Etiketler ayrı CSV dosyalarında. Özellikler yalnız işlem ve olay dosyalarından çıkarılır.
- Isolation Forest eğitim etiketlerini görmez; XGBoost ve LightGBM denetimli eğitilir.
- Eşikler doğrulama verisinde precision ≥ 0,90 hedefiyle recall maksimize edilerek seçilir. Hedef bulunamazsa en iyi F1 seçilir ve bu durum rapora yazılır. Bu hedef bir performans garantisi değildir.
- Hibrit alarm: kural alarmı **veya** XGBoost alarmı. Laya bu kararın içine otomatik eklenmez; ayrı deneydir.
- Precision, recall, F1, Average Precision (AP), TP/FP/FN/TN ve senaryo bazında alarm sayısı raporlanır. AP, PR eğrisinin trapez alanıyla aynı ölçü değildir.

**Araştırma sınırı:** denetimli modeller bazı kural sinyallerini özellik olarak kullanır. Sentetik üreteç ile kurallar ortak senaryo tanımlarına dayanır. Yüksek skorlar, bu tanımların kontrollü veride öğrenilebildiğini gösterir; gerçek hileleri ya da daha önce bilinmeyen anomalileri keşfetme başarısını göstermez. Sonraki deneyde farklı üreteçler, daha zor normal örnekler, bağımsız uzman etiketleri ve kural sinyallerinin çıkarıldığı model karşılaştırması gerekir.

## CSV yükleme şeması

Arayüze **iki CSV** yüklenir. Etiket gerekmez. Yüklenen veride accuracy/precision/recall gösterilmez. Modeller sentetik veriyle eğitildiği için yüklenen veri üzerindeki sonuçlar inceleme adaylarıdır.

`transactions.csv`: her `case_id` için bir satış belgesi/tek satırlı fatura kaydı.

| Alanlar | Anlam |
|---|---|
| `case_id` | Benzersiz işlem kimliği |
| `company_id`, `customer_id`, `product_id` | Şirket, müşteri, ürün kimliği |
| `invoice_number`, `fiscal_year` | Seri dahil tam fatura numarası ve mali yıl; iptallerde numara boş olabilir |
| `quantity`, `unit_price`, `reference_price` | Miktar, fiyat, katalog/sözleşme referansı |
| `discount_rate`, `discount_approved` | 0–1 indirim ve true/false onay |
| `net_amount`, `vat_rate`, `vat_amount`, `total_amount` | Belgedeki net tutar, 0–1 KDV oranı, KDV ve toplam |
| `shipment_required`, `prebilling_allowed`, `case_closed` | true/false süreç bağlamı |
| `currency` | İlk sürümde yalnız `TRY` |

`events.csv`: `event_id`, `case_id`, `activity`, `timestamp`, `actor_id`.

Aktiviteler: `order_created`, `shipment_recorded`, `invoice_issued`, `payment_recorded`, `order_cancelled`, `case_closed`. Diğer aktiviteler saklanabilir. Zamanlar ISO 8601 ve saat dilimi bilgisiyle verilmelidir. Aynı olayın birebir tekrarları elenir; aynı olay kimliği için çelişkili kayıtlar reddedilir. Bilinmeyen case kimliği, eksik log, bozuk oran ve eksik alanlar hata verir.

Hazır örnekler `data/demo/test_transactions.csv` ve `data/demo/test_events.csv`. Çok satırlı faturalar, iade faturaları, döviz, çoklu şirket politikaları ve kısmi sevkiyat miktarı kontrolü henüz bu şemaya dahil değil. Mükerrer fatura kontrolü şirket + mali yıl + seri dahil fatura numarası temelindedir.

## Mevzuat ve System 2 sınırı

Çalışan System 1 hesap ve süreç kontrolleri yapar. KDV tutarını **kayıtta bulunan oranla** karşılaştırır; ürün/tarih bazında doğru vergi oranını belirlemez. Demo oranları hukuki oran listesi değildir. Sevkiyat ve indirim kuralları şirket kontrol politikasına ait örneklerdir.

Bulgu paketlerinde aday mevzuat bağlantıları vardır:

- VUK 230/231: fatura şekli ve nizamı için inceleme adayı. Kaynak: https://istanbul.gib.gov.tr/mevzuat/kanun/434
- KDV Kanunu 20: matrah bağlamında inceleme adayı. Kaynak: https://gib.gov.tr/mevzuat/kanun/436

Bu bağlantılar RAG sonucu veya kanıtlanmış ihlal değildir. Vergi istisnaları, özel matrahlar, tevkifat, oranların tarihsel sürümleri, süre hesabı ve MASAK yükümlülükleri uygulanmadı. MASAK senaryoları işletmenin yükümlü statüsü ve gereken müşteri/ödeme verileri netleştirilerek ayrı hazırlanmalı.

`system2_input.json`: işlem kaydı, olay kimlikleri/zamanları, kontrolün gözlediği/beklediği değerler, model skorları/eşikleri ve aday kaynaklar. `legal_violation_confirmed=false`, `system2_status=not_implemented` açıkça taşınır. Sonraki katman SHAP açıklamalarını ve sürümlenmiş mevzuat parçalarını alarak kaynaklı rapor üretir; denetçi değerlendirmesi gerekir.

## Çıktılar ve kontroller

- `outputs/report.html`: sunucusuz açılabilen inceleme raporu.
- `outputs/metrics.json`: tam test sonuçları, eşikler ve ölçüm sınırları.
- `outputs/laya_metrics.json`: çalıştırıldıysa Laya ile aynı alt küme karşılaştırması.
- `outputs/predictions.csv`: işlem bazında skor/alarmlar.
- `outputs/models.joblib`: yalnız bu proje tarafından üretilen yerel model dosyası; güvenilmeyen joblib dosyaları yüklemeyin.
- `outputs/system2_input.json`: sonraki gerekçelendirme katmanına giriş.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Testler: etiketlerin özelliklere sızmaması, log tekrarlarının elenmesi, çelişkili olayların reddi, hizmet/ön faturalama/onay istisnaları ve fatura kimliği kapsamı.

## İlk çalıştırmanın bulguları

9 Ekim 2026 tarihinde tohum 42 ile: tam 900 test işlemindeki 73 anomalinin 72'si hibrit yöntem tarafından işaretlendi; yanlış alarm 0. Bu kontrollü sentetik veride precision 1,00 ve recall 0,986 anlamına gelir. LightGBM aynı kolay senaryolarda tüm etiketli anomalileri buldu. Bu skorlar gerçek veri doğruluğu olarak sunulmamalı.

Laya çok dilli 0.4.1, ilk Türkçe istemle 200 test işleminin tamamına alarm verdi: 14 doğru alarm, 186 yanlış alarm, precision 0,07. Aynı 200 işlemde XGBoost 14 doğru alarm ve 0 yanlış alarm verdi. Laya'nın doğrulama döneminde %90 precision hedefi karşılanmadı. Laya bu nedenle ana karar yoluna dahil edilmedi. Sonuç bu modelin her bağlamda başarısız olduğunu göstermez; bu istem ve veriyle hazır bir satış anomali dedektörü olarak başarılı olmadığını gösterir. Yeni istemler ve kalibrasyon için test kümesine bakılmadan ayrı doğrulama deneyleri tasarlanmalıdır.
