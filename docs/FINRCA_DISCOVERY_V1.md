# FinRCA: vaka listesi verilmeden bütün ana kayıtları tarama

21 Ekim 2026. `finrca_discovery_v1`, yeni sentetik `finrca_2026102241` defterinde tamamlandı. Önceki V2 CatBoost modeli ve **0,3519451236340923** eşiği değişmeden kullanıldı; yeniden eğitim veya testte eşik seçimi yok. Mevcut üretim modeli korunur.

## Görevde ne değişti?

Önceki FinRCA deneylerinde incelenecek başlangıç kaydını yayıncı vaka listesi veriyordu. Yeni tarama, tahmin sırasında bu listeyi kullanmadan dört operasyonel tablodan ana kayıtları kendisi listeler:

- Fatura: `invoices.invoice_id`.
- Ödeme: `payments.payment_id`.
- Banka hareketi: `bank_transactions.bank_transaction_id`.
- Muhasebe fişi: `gl_entries.journal_id`; çok satırlı aynı fiş bir kez listelenir.

Bunlar dört desteklenen başlangıç türüdür; bütün ERP nesnelerinin ayrı ayrı skorlandığı anlamına gelmez. İlişki göstergeleri 13 operasyonel tabloya bakar. `audit_log`, temiz veri, cevaplar, vaka metinleri ve etiketler tahmin girdisi değildir. Gözlenmeyen tarihsel banka bilgisi uydurulmaz.

Protokol **yeni defter üretilmeden önce** kaydedildi. Model dosyasının, kodun ve kaynak üretim protokolünün hash'leri bağlandı. Bütün operasyonel skorlar kilitlenmeden vaka listesi ve etiketler değerlendirmede açılmadı. Ortak kullanılan aynı defter için, ayrı `joint_finance_v3` deneyinin bütün tahminlerinin de kilitlenmesi beklendi. Bu yerel süreç ayrımıdır; OS düzeyinde körleme veya dış zaman damgası değildir.

## Tarama ve inceleme yükü

| Ana kayıt türü | Farklı kayıt | Sabit eşikte alarm |
|---|---:|---:|
| Fatura | 8.147 | 731 |
| Ödeme | 6.200 | 2.783 |
| Banka hareketi | 6.307 | 2.912 |
| Muhasebe fişi | 14.542 | 11.119 |
| **Toplam** | **35.196** | **17.545** |

**İnceleme yükü %49,85.** Bu büyük alarm kuyruğu, yüksek vaka tespitinin tek başına operasyonel kullanılabilirlik olmadığını gösteriyor. Model/eşik, seçilmiş vaka görevinde eğitilmiş ve kalibre edilmişti; tam defter dağılımında aynı precision varsayılamaz. Yeni yöntem üretime terfi ettirilmedi.

Bu makinede gösterge çıkarımı ve puanlama yaklaşık **746,67 saniye / 12,44 dakika** sürdü. Bu tek koşunun ölçümüdür, üretim SLA'sı veya optimize edilmiş tarama performansı değildir. Yayıncı özellik çıkarımındaki bazı banka/fatura taramaları bütün tabloyu tekrar dolaşır; geniş taramada indeksleme ve aynı sonuçları koruyan hızlandırma ayrıca araştırılmalıdır.

## Etiketler açıldıktan sonra bildiğimiz sonuç

- Yayıncının 2.250 etiketli vakasının **2.250 başlangıç kaydı** taramada kapsandı. Bu kapsam/kimlik eşleme kontrolüdür; %100 hile doğruluğu değildir.
- Bilinen 1.500 pozitif vakanın **1.474'ünde** alarm: **%98,27 bilinen pozitif vaka yakalama**; 26 kaçırma.
- Yayıncının 750 meşru istisna vakasının **54'ünde** alarm: bu tanımlı vaka alt kümesinde **%7,20** yanlış alarm.
- Bu vaka örnekleminden farklı olan binlerce diğer ana kaydın doğruluğu bilinmiyor. Bunlar normal yapılmadı. **Defter genelinde precision ve recall `null` bırakıldı.**

Etiket anlamı vaka temellidir ve her desteklenen ana kayda eksiksiz doğruluk etiketi sağlamaz. Bilinen pozitif yakalama, bütün defterdeki bütün hataların recall'u değildir. Alarm verilen bütün ek kayıtlar yanlış pozitif veya doğru pozitif diye adlandırılamaz. Aynı kaynak kaydı birden fazla vaka gerekçesiyle temsil edilebilirse vaka paydası ile farklı ana kayıt paydası da ayrıdır.

## Çıktılar

[Plan](benchmarks/finrca_discovery_v1/plan.json), [tür bazında yakalama, tarama sayıları ve en yüksek 20 skor](benchmarks/finrca_discovery_v1/report.json), [yayın bütünlüğü](benchmarks/finrca_discovery_v1/publication.json). Yerel `outputs/finrca_discovery_v1/features.parquet`, `predictions.parquet` ve `access_audit.json` bütün 35.196 kaydı ve erişim sınırını saklar; ham matris Git'e eklenmez.

API: `/api/research/finrca-discovery-v1`. Arayüz: `/karsilastirmalar` → **Bütün kayıtları tarama · vaka listesi verilmeden**. Kaynak kayıt kimliği, model skoru ve alarm durumu gösterilir. Skor doğrulanmış hile olasılığı veya nedensel gerekçe değildir.

```powershell
# Yeni sürüm ilk kurulurken: hedef test defteri henüz üretilmemiş olmalı.
.venv/Scripts/python.exe -X utf8 -m finrca_discovery.pipeline prepare
# Kaynak defteri, joint_finance_v3 model/eşik dondurulduktan sonra üretir.
.venv/Scripts/python.exe -X utf8 -m finrca_discovery.pipeline predict
# İki deneyin tahmin kilitleri tamamlandıktan sonra:
.venv/Scripts/python.exe -X utf8 -m finrca_discovery.pipeline evaluate
# Tamamlanmış yerel koşu:
.venv/Scripts/python.exe -X utf8 -m finrca_discovery.pipeline verify
```

Yeni sürümün geliştirme hedefi, bağımsız ve defterin tamamını temsil eden etiket örneklemiyle alarm yükünü kalibre etmek olmalı. Önce bu seçilim farkı ve bilinmeyen etiketler çözülmeli; mevcut testte eşiği değiştirip yeni kör başarı diye sunmak uygun değildir. Tek sentetik defter, gerçek şirket veya mevzuat başarısı yerine geçmez.
