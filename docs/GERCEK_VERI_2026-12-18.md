# Gerçek veride ölçüm II · 18 Aralık 2026

**Kısa sonuç (hocaya gösterilecek tablo §0).** Gerçek SAP satın alma logu (BPI Challenge 2019; 251.734 sipariş kalemi,
1,6 M olay) üzerinde, her biri koşudan önce kayda alınmış iki eşleme sürümüyle ölçüm yapıldı. Son sürüm (v3):

1. **Gerçek arka plan + bilinen enjeksiyon** (tohum 981–986, tek koşu): 600 enjekte anomalinin **600'ü** bulundu;
   enjeksiyonun doğurduğu **yanlış uyarı 0**.
2. **Gerçek veride kendiliğinden çıkan uyarılar:** **2.393 → 453 (v2) → 218 (v3)**. Rastgele 100 uyarıda
   kabulden-önce-ödeme uyarılarının **85/85'i** ham logda gerçek bir 3 yollu eşleme sapması; kalan 15 fazla ödeme uyarısı
   belirsiz (logda ödeme tutarı yok).

Bu sonuçlar ödeme tarafı iki türle sınırlıdır. Mükerrer fatura ve 22/d türleri bu veride ölçülemez (fatura numarası ve
alım yöntemi kaynakta yok). Bu türler için gerçek, etiketli, kamuya açık bir veri bulunamadı (§4).

## 0. Hocaya gösterilecek tablo (eşleme v3, ön kayıt `protocol_v3.md`, commit `6b5252a`)

| Tür | Enjekte | Bulunan | Yakalama [%95 GA] | Enjeksiyonun yanlış uyarısı | Gerçek veride kendi uyarısı | Örnekte doğrulanan |
|---|---:|---:|---|---:|---:|---|
| Fatura tutarını aşan ödeme | 300 | 300 | %100 [98,7–100] | 0 | 30 | 0/15 doğrulanamaz (belirsiz) |
| Kabulden önce kesin ödeme | 300 | 300 | %100 [98,7–100] | 0 | 188 | **85/85** gerçek sapma [95,7–100] |

- Gerçek veride kendiliğinden çıkan uyarılar yanlış sayılırsa (katı alt sınır) isabet: fazla ödeme %90,9, kabulden önce
  ödeme %61,5. Örnek, kabulden önce ödeme uyarılarının yanlış olmadığını gösteriyor (85'in 48'inde ödeme mal girişinden
  önce, 37'sinde hiç mal girişi yok); yani bu alt sınır gerçek isabeti çok düşük gösteriyor.
- Ön kayıtlı üç ölçütün üçü de tuttu: yakalama ve enjeksiyon isabeti ≥ %95; belirsiz fazla ödeme 15 ≤ 30; kabulden önce
  ödemede meşru süreç 0. Sonuç: `docs/benchmarks/bpi_injection_v1/result_v3.json`, örnek `bpi2019_alert_review_v3.json`.
- **v3'ün bedeli (önceden yazıldı):** 258 denkleştirme, logda kaydı olmayan tedarikçi faturasına bağlandı. Tedarikçi aynı
  faturayı iki kez gönderip iki kez ödenmişse bu artık uyarı vermez; kaynakta fatura numarası ve ödeme tutarı olmadığından
  ayırt edilemez. Enjeksiyon ölçümü bu bedeli göremez.
- **Bağımsız tekrar** (ön kayıt `protocol_v3_replication.md`, commit `6a6af15`; tohum 991–996, örnek 964; dedektör ve
  içe aktarıcı kod özetleri v3 koşusuyla birebir aynı): enjeksiyon yine **600/600**, enjeksiyonun yanlış uyarısı **0**;
  örnek 964'te kabulden önce ödeme **86/86** gerçek sapma [95,7–100], 14 fazla ödeme belirsiz. Ölçütlerin üçü yine tuttu.
  İki örnek 45 uyarıda çakışıyor; birlikte 218 doğal uyarının **155'ini** kapsıyor: kabulden önce ödemenin 131'i
  (188'den) okundu ve hepsi gerçek sapma (68 ödeme mal girişinden önce, 63 hiç mal girişi yok), fazla ödemenin 24'ü
  (30'dan) okundu ve hepsi belirsiz. Koşu sırasında yalnız `erp_audit/api.py` değişti (ekran kartı; taramayı etkilemez).
  Sonuç: `result_v3_replication.json`, `bpi2019_alert_review_v3_964.json`.
- Kalan 15 belirsiz fazla ödemenin 11'i aynı desende: tek fatura, tek tedarikçi faturası, iptal/dekont yok, iki denkleştirme.
  Bunlar denetçinin bakacağı gerçek çift ödeme adaylarıdır; kanıt değildir.

## 1. Eşleme v2 sonucu (ilk ön kayıt; v3'ün gerekçesi)

**Ölçüm A — gerçek SAP defteri arka planında bilinen anomaliler.** Protokol: `docs/benchmarks/bpi_injection_v1/protocol.md`
(SHA-256 `b1d82cd9…16a8d2`, koşudan önce yazıldı; Ek 1 yalnız geliştirme tohumu 101'i tanımlar). Sonuç:
`docs/benchmarks/bpi_injection_v1/result_v1.json`. Dedektör, motor ve eşleştirici modeli değiştirilmedi.

| Tür | Enjekte | Bulunan | Yakalama [%95 GA] | İsabet, enjeksiyon kaynaklı [%95 GA] | İsabet, katı alt sınır |
|---|---:|---:|---|---|---|
| Fatura tutarını aşan ödeme | 300 | 300 | %100 [98,7–100] | %100 [98,7–100] | %53,0 |
| Kabulden önce kesin ödeme | 300 | 299 | %99,7 [98,1–99,9] | %100 [98,7–100] | %61,5 |

- *Enjeksiyon kaynaklı isabet*: enjeksiyonun yeni doğurduğu uyarılar üzerinden (enjeksiyondan önce taramada olmayan
  uyarı birimleri). 0 yeni yanlış uyarı.
- *Katı alt sınır*: gerçek veride kendiliğinden çıkan ve etiketi olmayan her uyarı (266 fazla ödeme, 187 kabulden önce
  ödeme) yanlış sayılırsa. Bu bir alt sınırdır; o uyarıların bir kısmı gerçek sapmadır (Ölçüm B).
- Enjeksiyon: fazla ödemenin yarısı mükerrer ödeme (aynı tutar), yarısı kısmi fazla (fatura × %2–50); kabulden önce
  ödemede ödeme tarihi fatura ile ilk mal girişi arasına çekildi. Doğal uyarısı olan kayıtlara dokunulmadı.
- **Kaçırılan 1 kayıt** (`P:4507026116_00020:7`): motor "kanıt yetersiz" deyip çekimser kaldı. Koşudan sonra bakıldı:
  kalem önce silinmiş, sonra yeniden etkinleştirilmiş ("Reactivate Purchase Order Item"); içe aktarıcı yeniden
  etkinleştirmeyi işlemiyor, sipariş iptal sayılıyor, motor da iptal siparişte kabul zinciri kurmuyor. Bu bir
  **içe aktarıcı hatasıdır**; v2 sürümünde düzeltilmedi; v3 ile düzeltildi (§0).

**Ölçüm B — gerçek veride kendiliğinden çıkan uyarılar** (etiket yok; gözden geçiren Claude, yazılı ölçütle,
`research_tools/bpi2019_alert_review.py`; **insan denetçi değil**).

| | Eşleme v1 (17.12) | Eşleme v2 (18.12) |
|---|---:|---:|
| Toplam motor teyitli uyarı | 2.393 | **453** |
| 100 uyarılık örnek (tohum) | 961 | 962 |
| Meşru süreç (SAP mahsubu ödeme sayılmış) | 84 | 0 |
| Kabulden önce ödeme: gerçek sapma / belge eksikliği | 2 / 2 | **23 / 16** (39/39 doğrulandı, %95 GA 91–100) |
| Fazla ödeme: belirsiz | 12 | 61 |

- v2'nin tek değişikliği: SAP'nin iptal edilen fatura, borç dekontu veya sonradan gelen fatura için yaptığı
  denkleştirme ödeme sayılmaz (`erp_audit/ingest_bpi.py`, `netting=True`). v1'deki 84 meşru süreç uyarısı bu ölçütle
  tanımlandığından **sıfıra inmesi tasarım gereğidir**; bağımsız isabet kanıtı değildir. Bağımsız olan kısım şudur:
  kabulden önce ödeme uyarıları ham olay sırasıyla (mal girişi yok veya ödemeden sonra) teyit edildi.
- **Fazla ödeme hâlâ doğrulanamıyor.** Koşudan sonra bakılan kırılım: 61 belirsiz uyarının 42'sinde denkleştirme sayısı
  tedarikçinin gönderdiği fatura ("Vendor creates invoice") sayısını aşmıyor; logda faturanın kaydı ("Record Invoice
  Receipt") eksik görünüyor. Bunlar büyük olasılıkla log boşluğudur. Kalan 19 açıklanamıyor; kaynakta ödeme tutarı ve
  belge numarası olmadan çift ödeme olup olmadığı söylenemez. Bu gözlem v3 eşlemesinin gerekçesidir, bu sonucu değiştirmez.

## 2. Hocaya söylenecek doğru cümle

> "Sistem gerçek bir SAP satın alma logunda çalıştı. Bu loga bilinen 600 ödeme anomalisi eklendiğinde hepsini buldu ve
> eklemeden kaynaklanan hiç yanlış uyarı vermedi. Logda kendiliğinden bulduğu kabulden-önce-ödeme uyarılarından örneklenen
> 85'inin hepsi ham kayıtta gerçek bir kontrol sapması. Fazla ödeme uyarıları bu kaynakta doğrulanamıyor, çünkü logda ödeme
> tutarı yok. Mükerrer fatura ve 22/d türlerinin gerçek veride ölçümü için etiketli veri yok; bunlar sentetik kör testle
> (P %99,3 / R %98,7) ölçüldü."

Söylenmemesi gereken: "gerçek veride %100 doğruluk" (yalnız iki tür, enjeksiyonlu; örnek sınıflamasını Claude yaptı),
"fazla ödeme gerçek veride doğrulandı", "Türk hastane verisinde ölçüldü".

## 3. Yeniden üretim

```
python -m research_tools.bpi_injection --mapping 3 --seed 981 --write   # v3 (~10 dk); v2: --mapping 2 --seed 971
python -m research_tools.bpi2019_alert_sample --seed 963 --mapping 3 --out docs/benchmarks/erp_audit_v1/bpi2019_alert_sample_v3.json
python -m research_tools.bpi2019_alert_review --sample docs/benchmarks/erp_audit_v1/bpi2019_alert_sample_v3.json --out docs/benchmarks/erp_audit_v1/bpi2019_alert_review_v3.json
```

Veri: `data/bpi2019/normalized` (repo dışında; SHA-256'lar sonuç dosyasında). Testler: `tests/test_erp_audit_bpi.py`,
`tests/test_bpi_injection.py`. Kullanılan tohumlar: enjeksiyon 971–976, 981–986 (geliştirme 101, 102); örnek 962, 963.

## 4. Bu turda aranan diğer kaynaklar

- **Etiketli gerçek ödeme/mükerrer fatura verisi:** kamuya açık bulunamadı; literatür sentetik veya şirket içi veri kullanıyor.
- **İBB Açık Veri "Mal ve Hizmet Alım Giderleri":** yalnız yıllık özet bütçe tablosu (10 KB), işlem düzeyi değil.
- **EKAP doğrudan temin duyuruları:** DTN, alım adı, idare, tarih görünüyor; tutar ve belge tarihleri yok, toplu indirme yok.
  22/d limit ve bölünmüş alım için yetersiz.
- Önceki tur (Prozorro, SECOP, Opentender, TED): `GERCEK_VERI_2026-12-17.md` §1.

## 5. Sıradaki adımlar (önem sırasıyla)

1. **İnsan denetçi doğrulaması.** Örnek sınıflamasını Claude yaptı. 963 örneğinin 100 uyarısı (olay izleriyle,
   `bpi2019_alert_sample_v3.json`) bir denetçiye veya hocaya kör olarak sınıflatılır; Claude ile uyum (Cohen kappa)
   raporlanır. Protokol taslağı: `EXPERT_VALIDATION_PROTOCOL_2026-12-16.md`.
2. **Türk kurumundan gerçek defter.** Mükerrer fatura ve 22/d türleri için tek yol: bir idareden (ör. hastane) anonim
   bir yıllık satın alma-ödeme dökümü. Sistem bu biçimi zaten okuyor (JSON/Excel yükleme). Etiket, kurumun kendi
   iç denetim/Sayıştay bulgularından gelir.
3. ~~**Arayüzde gösterim.**~~ yapıldı: ERP denetimi → Ölçüm kayıtları, "Gerçek veri" kartları.
4. ~~Yeni tohumla tekrar~~ yapıldı (§0, tohum 991–996, örnek 964). Bir sonraki ölçüm için: enjeksiyon 1001–1006, örnek 965.
