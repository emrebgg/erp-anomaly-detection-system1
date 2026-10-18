# LLM olmadan işlem açıklamaları

Bu katman System1 model skorunun nasıl oluştuğunu gösterir. LLM, harici API veya mevzuat yorumu kullanılmaz. Kaynak etiketleri yalnız değerlendirme ve filtreleme içindir; neden metni üretemez. Matematiksel skor katkısı ile hukuki/nedensel gerekçe farklıdır.

## Satış denetimi V2

`/satis-denetimi?version=v2` → kayıt → **Model katkıları**.

1. Karar: aynı kaydın skorunu ve doğrulamada dondurulmuş eşiği gösterir.
2. Ham gözlemler: ürün, miktar, tutar, birim tutar. Kaynakta para/ölçü birimi verilmediği açıkça belirtilir.
3. Referans: yalnız eğitim temsilcilerinin aynı ürün/miktar grubundaki medyanı; miktar grubu yoksa ürün medyanı. Destek sayısı da gösterilir. Etiketsiz eğitim kayıtları referansta olabilir; bunların hepsi normal sayılmaz.
4. Gerçek model katkıları: seçili ağırlıklı CatBoost'un native TreeSHAP değerleri. Pozitif ve negatif katkılar ayrı; bütün28 girdi teknik ayrıntıda. Başlangıç+katkılar=ham log-odds; sigmoid dönüşümü kayıtlı model skoruyla eşleşir.
5. Duyarlılık: yalnız `Val`, özgün `Quant × eğitim referans birim tutarı` ile değiştirilir. Bağımlı bütün özellikler aynı dondurulmuş bağlamla yeniden hesaplanır; aynı seçili modelle tekrar tahmin edilir. Ürün/miktar sabittir, yeni eğitim yoktur. Skor düşmek zorunda değildir; önerilen düzeltme veya en küçük karşıolgusal örnek değildir.

**2.442 kayıt** için ham skorlar tekrar doğrulandı; **2.379** kayıtta duyarlılık hesaplanabildi. Skor1.214'ünde arttı,1.161'inde azaldı; kalan4'ünde fark1e−12 içinde. Bunlar tespit başarısı ölçümleri değildir. Eksik referans/miktar için neden gösterilir; sayı uydurulmaz.

Satış V2, V1'de görülmüş testin geliştirme karşılaştırmasıdır ve varsayılan V1'in yerine geçirilmemiştir. Açıklama tohumu11 içindir. Toplam2442×28 katkı dondurulmuş ayrı pakette, yeni ham kanıt/duyarlılık da başka yan pakette tutulur. Önceki eğitim/rapor kodları değiştirilmedi.

```powershell
.\.venv\Scripts\python.exe -m sales_audit_v2.explain
.\.venv\Scripts\python.exe -m sales_audit_v2.narrative
```

`outputs/sales_audit_v2_evidence_v1/manifest.json` hem eğitim paketi hem TreeSHAP paketi manifestine bağlanır. Kendi kodunun ve kanıt dosyasının SHA256 değerleri doğrulanır. Skorlar uyuşmaz veya paket değişirse API503 verir; eski açıklama gösterilmez. Git yalnız iki toplu JSON metadata dosyası içerir.

## Satın alma / satıcı faturası V3

`/synb2b-inceleme?version=v3` → işlem/fatura kimliğine tıkla → **LLM olmadan model açıklaması**.

Gerçek yerel dondurulmuş raporda seçilen model **aug_catboost_d6**, yani tek genel CatBoost'tur. Yeni uç nokta rapordan seçimi okur; adaylardan testte daha yüksek çıkan bir modeli açıklamaz. Aynı dondurulmuş ağırlıklar ve o işleme ait74 geçmiş özellik kullanılır. Native TreeSHAP ham marjı ve skor dönüşümü kayıtlı işlem skoruyla doğrulanır. Etiket/topoloji açıklama girdisi değildir. Yeni model veya eşik eğitilmez.

Kod ayrıca kayıtlı seçim ileride `aug_t2_max` olan ayrı bir paketle çalıştırılırsa iki skordan yüksek olan **etkin dalın** katkısını destekler. Bu durumda max birleşiminin genel SHAP değeri olduğu iddia edilmez; dal değiştirme etkisi açıklanmaz. Bilinmeyen model ailesi için doğrulanmamış fallback yoktur. V1/V2 için bu uç nokta desteklenmez; yanlış sürüm422, eksik/bozuk paket503, bulunmayan işlem404, yazma isteği405.

`GET /api/invoice-benchmark/model-explanation/{network_seed:transaction_id}?version=v3` yalnız okunurdur. Model/özellik/source bütünlüğü mevcut V3 doğrulayıcısıyla kontrol edilir. Skor kalibre edilmiş hile olasılığı değildir. Geçmişteki benzer ham fatura ayrıca mevcut kaynak ilişkisi bölümünde korunur.

## Toplantıda izlenecek sıra

1. `/karsilastirmalar`: aynı veri/split üzerinde ham model ve geçmiş bağlamı karşılaştırması. AP ile precision/recall farkını anlat. Sentetik kaynak ve güçlü aynı-bilgi kontrolünü göster.
2. UCI ikinci kaynak tablosu: dokuz özellikte aynı sabit CatBoost politikası; ayrı öğrenilmiş ağırlıklar. Etiket ve ortak teklif veren sınırını belirt.
3. SynB2B T2 senaryo tablosu: kaçırılanları ve sıradaki hedefi göster.
4. Satın alma işleminden gerçek skor katkılarını aç. Sonra satış V2'de ham gözlemler ve tutar duyarlılığını göster.
5. Sonraki aşama: mevcut testte sonradan ayar yapmak yerine, eğitim/validasyonla yeni sürümü geliştirip yeni bir doğrulama kaynağını önceden kilitlemek. System2 daha sonra kanıta dayalı mevzuat/gerekçelendirme için eklenir.
