# Gerçek veride ölçüm II · 18 Aralık 2026

**Kısa sonuç (hocaya gösterilecek tablo §1).** Gerçek SAP satın alma logu (BPI Challenge 2019; 251.734 sipariş kalemi,
1,6 M olay) üzerinde iki ölçüm yapıldı:

1. **Gerçek arka plan + bilinen enjeksiyon** (ön kayıtlı, tek koşu, tohum 971–976): 600 enjekte anomalinin **599'u**
   bulundu; enjeksiyonun doğurduğu **yanlış uyarı 0**.
2. **Gerçek veride kendiliğinden çıkan uyarılar** (yeni içe aktarma eşlemesi v2): uyarı sayısı **2.393 → 453**
   (%81 azalma). Rastgele 100 uyarıda kabulden-önce-ödeme uyarılarının **39/39'u** ham logda gerçek bir 3 yollu eşleme
   sapmasına karşılık geliyor; fazla ödeme uyarılarının ise hiçbiri doğrulanamadı (kaynakta ödeme tutarı yok).

Bu sonuçlar ödeme tarafı iki türle sınırlıdır. Mükerrer fatura ve 22/d türleri bu veride ölçülemez (fatura numarası ve
alım yöntemi kaynakta yok). Bu türler için gerçek, etiketli, kamuya açık bir veri bulunamadı (§4).

## 1. Ana tablo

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
  **içe aktarıcı hatasıdır**; protokol gereği bu sürümde düzeltilmedi (düzeltme = eşleme v3, yeni tohumlarla, ör. 981–986).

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

> "Sistem gerçek bir SAP satın alma logunda çalıştı. Bu loga bilinen 600 ödeme anomalisi eklendiğinde 599'unu buldu ve
> eklemeden kaynaklanan hiç yanlış uyarı vermedi. Logda kendiliğinden bulduğu kabulden-önce-ödeme uyarılarından örneklenen
> 39'unun hepsi ham kayıtta gerçek bir kontrol sapması. Fazla ödeme uyarıları bu kaynakta doğrulanamıyor, çünkü logda ödeme
> tutarı yok. Mükerrer fatura ve 22/d türlerinin gerçek veride ölçümü için etiketli veri yok; bunlar sentetik kör testle
> (P %99,3 / R %98,7) ölçüldü."

Söylenmemesi gereken: "gerçek veride %99 doğruluk" (yalnız iki tür, enjeksiyonlu), "fazla ödeme gerçek veride
doğrulandı", "Türk hastane verisinde ölçüldü".

## 3. Yeniden üretim

```
python -m research_tools.bpi_injection --write                     # Ölçüm A (~10 dk)
python -m research_tools.bpi2019_alert_sample --seed 962 --netting --out docs/benchmarks/erp_audit_v1/bpi2019_alert_sample_v2.json
python -m research_tools.bpi2019_alert_review --sample docs/benchmarks/erp_audit_v1/bpi2019_alert_sample_v2.json --out docs/benchmarks/erp_audit_v1/bpi2019_alert_review_v2.json
```

Veri: `data/bpi2019/normalized` (repo dışında; SHA-256'lar sonuç dosyasında). Testler: `tests/test_erp_audit_bpi.py`,
`tests/test_bpi_injection.py`.

## 4. Bu turda aranan diğer kaynaklar

- **Etiketli gerçek ödeme/mükerrer fatura verisi:** kamuya açık bulunamadı; literatür sentetik veya şirket içi veri kullanıyor.
- **İBB Açık Veri "Mal ve Hizmet Alım Giderleri":** yalnız yıllık özet bütçe tablosu (10 KB), işlem düzeyi değil.
- **EKAP doğrudan temin duyuruları:** DTN, alım adı, idare, tarih görünüyor; tutar ve belge tarihleri yok, toplu indirme yok.
  22/d limit ve bölünmüş alım için yetersiz.
- Önceki tur (Prozorro, SECOP, Opentender, TED): `GERCEK_VERI_2026-12-17.md` §1.

## 5. Sıradaki adım (önerilen)

Eşleme v3 (yeni ön kayıt, tohum 981–986): "Reactivate Purchase Order Item" siparişi yeniden etkinleştirir; fatura kaydı
eksik denkleştirmeler "Vendor creates invoice" sayısına kadar log boşluğu sayılır. Ölçüt: Ölçüm A sonucunun korunması ve
yeni 100 uyarılık örnekte açıklanamayan fazla ödeme payının düşmesi.
