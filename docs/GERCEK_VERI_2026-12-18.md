# Gerçek veride ölçüm II · 18 Aralık 2026

**Kısa sonuç (hocaya gösterilecek tablo §0).** Gerçek SAP satın alma logu (BPI Challenge 2019; 251.734 sipariş kalemi,
1,6 M olay) üzerinde, her biri koşudan önce kayda alınmış iki eşleme sürümüyle ölçüm yapıldı. Son sürüm (v3):

1. **Gerçek arka plan + bilinen enjeksiyon** (tohum 981–986, tek koşu): 600 enjekte anomalinin **600'ü** bulundu;
   enjeksiyonun doğurduğu **yanlış uyarı 0**.
2. **Gerçek veride kendiliğinden çıkan uyarılar:** **2.393 → 453 (v2) → 218 (v3)**. Rastgele 100 uyarıda
   kabulden-önce-ödeme uyarılarının **85/85'i** ham logda gerçek bir 3 yollu eşleme sapması; kalan 15 fazla ödeme uyarısı
   belirsiz (logda ödeme tutarı yok).

3. **Mükerrer fatura, gerçek kamu ödeme defterinde** (Fulton County, ABD; 206.869 fatura kaydı; tohum 1001–1008):
   480 enjekte mükerrerin **421'i** bulundu (yakalama %87,7; ön kayıtlı ölçüt ≥ %90 **tutmadı**), enjeksiyonun yanlış
   uyarısı 9 (isabet %97,9). Ama defterde kendiliğinden **16.783** mükerrer uyarısı çıktı; örnek okuması öğrenen
   eşleştiricinin gerçek fatura numaralarında **çok fazla yanlış alarm** verdiğini gösteriyor (§6). Bu, sistemin gerçek
   veride ölçülmüş en önemli zayıflığıdır.
4. **Eşleştirici v2** (ön kayıt `matcher_v2/protocol.md`, §7): numara ilişkisi kapısıyla model uyarıları iki gerçek
   defterde **%96–97** azaldı (Fulton 15.226 → 605; Montgomery 79.278 → 2.538), eklenen mükerrerleri yakalama
   %82,7 / %81,6, enjeksiyon isabeti %99,0 / %99,3; sentetik kör test 961–966 genel %99,7 / %95,7. Ön kayıtlı ölçütler
   üçünde de tuttu. Ama kalan model uyarılarının koşu sonrası okumayla yalnız ~%10–16'sı olası mükerrer.
5. **Eşleştirici v3 denemesi** (§8): kalan uyarılar daha isabetli (okumada olası mükerrer %8–22 → %35–64; yeni
   College Station defterinde model uyarısı 65 → 6) ama yakalama 1–5 puan düştü ve ön kayıtlı ölçütlerin çoğu
   tutmadı. Varsayılan v2'de kaldı.

Ödeme tarafı sonuçları (1–2) iki türle sınırlıdır. Mükerrer fatura ve 22/d türleri bu veride ölçülemez (fatura numarası ve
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
> tutarı yok. Mükerrer fatura gerçek bir ABD ilçe ödeme defterinde sınandı: eklenen mükerrerlerin %88'ini buluyor, ama
> gerçek fatura numaralarında çok fazla yanlış alarm veriyor; bu türün gerçek veride iyileştirilmesi gerekiyor. 22/d
> türleri için gerçek etiketli veri yok; sentetik kör testle (P %99,3 / R %98,7) ölçüldü."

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

## 5. Sıradaki adımlar

1. ~~Arayüzde gösterim~~ yapıldı: ERP denetimi → Ölçüm kayıtları, "Gerçek veri" kartları.
2. ~~Yeni tohumlarla tekrar~~ yapıldı (§0, tohum 991–996, örnek 964).
3. ~~Mükerrer eşleştirici v2~~ yapıldı (§7). Öneri metni: Gerçek veride ölçülen hata kaynağına göre bir kapı: numaralar
   ilişkisizse (rakamlar ortak değil, düzenleme uzaklığı büyük) veya ardışık seri numarasıysa model adayı uyarıya
   dönüşmez; aynı numaralı farklı tutarlar "kısmi ödeme" olarak ayrılır. Ölçüm: yeni ön kayıt, Fulton'da kullanılmamış
   tohumlar (1011–1018, örnek 966) **ve** sentetik regresyon için yeni kör set (961–966). Fulton verisi bu ölçümden sonra
   bir kez daha kullanılırsa yeni bir gerçek veri kaynağı da eklenmeli (ör. Los Angeles Controller faturaları veya
   Chicago satıcı ödemeleri), çünkü kapı Fulton'a bakılarak tasarlanmış olacak.
4. Fazla ödeme türü hâlâ gerçek veride doğrulanmadı (BPI'da tutar yok; Fulton'da fatura tutarı ödeme tutarından türetiliyor).

## 6. Mükerrer fatura: Fulton County gerçek ödeme defteri

Ön kayıt `docs/benchmarks/fulton_v1/protocol.md` (commit `efa3764`; Ek 1 `0f61f93`: eşleştiricinin bellek sınırına
takılan 2025 mali yılı çeyreklere bölündü, karar sonuç görülmeden verildi). Kaynak: Fulton County (Georgia) "Vendor
Payments", `data.fultoncountyga.gov` `mxhc-krcg`, CC BY 4.0, 236.351 satır (2022–2026). Eşleme F1: fatura = satıcı +
satıcı fatura no + ödeme belgesi. Sonuç: `result_v1.json`, örnek `natural_sample_965.json`. Dedektör ve eşleştirici
modeli (sentetik eğitim) değiştirilmedi.

**Enjeksiyon** (8 parça × 60, sentetik üretecin mükerrer dağılımı aynen):

| | Değer [%95 GA] |
|---|---|
| Yakalama | **421/480 = %87,7** [84,5–90,4] (ölçüt ≥ %90: tutmadı) |
| Enjeksiyon kaynaklı isabet | %97,9 [96,1–98,9] (9 yeni yanlış uyarı) |
| Yalnız birebir numara kuralı | %41,0 |
| Katı alt sınır isabet (doğal uyarılar yanlış sayılırsa) | %2,4 |

Numara biçimine göre: exact 194/194, ocr 63/63, separator 40/40, strip_zeros 16/16, case 7/7, strip_prefix 51/57,
transpose 36/62, **digit 14/41**. Kaçırılan 59 kaydın 25'inde numara bir tarih veya dönem taşıyor (`05-2025`,
`MARCH_2026`, `RYW-03-2026`); bir rakamı değişince geçerli başka bir dönemin fatura numarası oluyor. Bu kopyalar
gerçek defterde ayrı bir aylık fatura ile ayırt edilemez; sentetik numaralarda bu durum yoktu.

**Doğal uyarılar.** Enjeksiyonsuz taramada 16.783 mükerrer uyarısı (1.000 faturada 81): 15.226'sı öğrenen
eşleştiriciden, 1.549'u birebir numara kuralından. Ön kayıtlı ölçütle 100 uyarılık örnek (tohum 965, okuyan Claude):

| Sınıf (ön kayıtlı ölçüt) | Birebir numara (12) | Öğrenen model (88) |
|---|---:|---:|
| İade ile doğrulanan | 1 | 11 |
| Mükerrer ödeme adayı (tutar eşit, ikisi de ödenmiş) | 1 | 59 |
| Kısmi ödeme (aynı numara, farklı tutar; meşru) | 10 | — |
| Farklı belge (yanlış alarm) | — | 18 |

Ön kayıtlı ölçüte göre yanlış alarm payı %28 [20–37]. **Ama bu ölçüt fazla cömert çıktı:** "tutar eşit, ikisi de
ödenmiş" sınıfı, aynı tutarlı tekrarlayan hizmet faturalarını da mükerrer aday sayıyor. Koşudan sonra numaralara
bakıldı (ön kayıtta yok, açıkça koşu sonrası): 88 model uyarısının yalnız **5'inde** numaralar ilişkili (aynı rakamlar
veya biri ötekini içeriyor, ör. `2000216741` / `INV2000216741`, 107.967,99 USD aynı gün); **27'si** ardışık
numaralı aynı tutarlı faturalar (`48627`/`48628`), **56'sının** numaraları ilgisiz (`009998`/`084120`). Bu okuma ile
öğrenen modelin gerçek veride isabeti yaklaşık **%6** [2–13]. İade sınıfı da zayıf bir kanıt: aynı tutarlı iade,
tekrarlayan aynı tutarlı faturalarda tesadüfen de bulunur.

**Yorum.** Sentetik kör testte mükerrer fatura isabet/yakalama %98,6/%92,8 idi. Gerçek numaralandırmada model aynı
tutar + yakın tarih + biçimce benzer numara görünce mükerrer diyor; gerçek defterde bu desen tekrarlayan normal
faturalarda çok yaygın. Birebir numara kuralı ise çoğunlukla kısmi ödemeleri yakalıyor. **Mükerrer fatura için gerçek
veride yüksek doğruluk iddiası yapılamaz;** düzeltme yeni sürüm ve yeni ölçüm gerektirir (§5).

## 7. Mükerrer eşleştirici v2: numara ilişkisi kapısı

Ön kayıt `docs/benchmarks/matcher_v2/protocol.md` (commit `27e1bd7`; Montgomery için Ek 1 `6c76a1d`, Ek 2 `36c7247`,
ikisi de sonuç görülmeden). Değişiklik tek: öğrenen modelin adayı ancak numaralar **ilişkiliyse** uyarı olur
(aynı metin, baştaki sıfır, önek/sonek, iki komşu karakterin yer değiştirmesi; `duplicates.numbers_related`).
Birebir numara kuralı, model, öznitelikler ve eşik değişmedi; kapı kapatılınca v1 aynen çıkar ve yayımlanmış v1–v5
sonuçlarını üreten testler artık kapıyı kapalı tutar. Bilinen bedel önceden yazıldı: tek karakteri değişmiş numaralar
(sentetikte %10) model yolundan yakalanmaz; gerçek defterde ardışık seri ve dönem numarasından ayırt edilemiyor.

**A. Sentetik kör test, tohum 961–966** (tek koşu, dondurulmuş commit `747bccd`): genel isabet **%99,7**, yakalama
**%95,7**; mükerrer fatura isabet **%98,4**, yakalama **%82,5** (v5: %97,3/%94,7). Diğer altı tür kusursuz.
Ölçüt (≥ %99 / ≥ %95; mükerrer ≥ %95 / ≥ %80) **tuttu**.

**B. Fulton County, tohum 1011–1018, örnek 966** (aynı parçalar kapı kapalı/açık):

| | v1 (kapı kapalı) | **v2 (kapı açık)** |
|---|---|---|
| Eklenen 480 mükerrerden bulunan | 429 (%89,4) | **397 (%82,7 [79,1–85,8])** |
| Eklemeden doğan yanlış uyarı | 9 (isabet %97,9) | **4 (isabet %99,0)** |
| Defterin kendi uyarısı (toplam / model) | 16.775 / 15.226 | **2.154 / 605** |
| Model uyarılarında numara ilişkisi | ilişkili 529, ardışık 4.330, ilgisiz 10.367 | ilişkili 605 |

Model uyarıları **%96** azaldı. Ölçüt (yakalama ≥ %80, enjeksiyon isabeti ≥ %95, model uyarısı ≥ %80 az) **tuttu**.
Türlere göre kayıp beklenen yerde: tek rakam 22/52 → 0/52; önek 56 → 50/59; baştaki sıfır 18 → 14/20; diğerleri aynı.

Örnek 966 (100 uyarı, okuyan Claude, yazılı ölçüt): ön kayıtlı yanlış alarm payı **%68** [58–76] ama bunun nedeni
artık model değil: 62 uyarı **birebir numara kuralından** gelen, aynı numaralı farklı tutarlı **kısmi ödeme**
(kural v1'den beri değişmedi). Okunan 31 model uyarısının **24'ü** aynı tutarlı ve ikisi de ödenmiş mükerrer ödeme
adayı, 1'i sonraki iadeyle doğrulanan, 6'sı farklı belge; hepsinde numaralar ilişkili. v1'de model uyarılarının
yaklaşık %6'sı ilişkiliydi.

Ön kayıttaki **iade sinyali beklentisi tutmadı**: aynı tutarlı sonraki iade bulunan uyarıların payı %8,6 → %2,8.
Sinyal zayıf: tekrarlayan aynı tutarlı faturalar, aynı tutarlı iadelerle de tesadüfen eşleşiyor.

**C. Montgomery County (MD), mali yıl 2024–2026, eşleme M1, tohum 1021–1057, örnek 967.** Kaynak
`data.montgomerycountymd.gov` `vpf9-6irq` (lisans belirtilmemiş; ham veri depoda yok, SHA-256'lar sonuç dosyasında).
744.533 satır → 638.708 fatura; 37 parça (mali ay; 2024/12 yarıya bölündü, Ek 1). Kapı bu defter taranmadan tasarlandı;
tasarımdan önce yalnız alan adları ve 12 örnek satır görüldü.

| | v1 (kapı kapalı) | **v2 (kapı açık)** |
|---|---|---|
| Eklenen 2.220 mükerrerden bulunan | 1.942 (%87,5) | **1.811 (%81,6 [79,9–83,1])** |
| Eklemeden doğan yanlış uyarı | 36 (isabet %98,2) | **13 (isabet %99,3)** |
| Defterin kendi model uyarısı | 79.278 (1.000 faturada 124) | **2.538 (1.000 faturada 4)** |
| Model uyarılarında numara ilişkisi | ilişkili 1.825, ardışık 14.699, ilgisiz 62.754 | ilişkili 2.538 |

Model uyarıları **%96,8** azaldı; ölçüt **tuttu**. Kayıp yine tek rakam (94/216 → 0/216) ve baştaki sıfır/önekte.
Örnek 967'de ön kayıtlı yanlış alarm payı %22 [15–31]; 76 uyarı "aynı tutar, ikisi de ödenmiş" sınıfında.

**Koşu sonrası okuma (ön kayıtta yok; iki defterin örneğindeki bütün model uyarıları satır satır):** ön kayıtlı
ölçüt yine fazla cömert. Montgomery'deki 99 model uyarısının **54'ü** aynı gün, aynı tutarlı (503 $) toplu
`HHS|1-…` ödeme serisinde iki komşu rakamı yer değiştirmiş numaralar: sıkı numaralı bir seride bu tesadüfen tutuyor.
**19'u** yalnız dönem etiketi farklı aylık faturalar (`…MAR24`/`…APR24`), 12'sinde tutar farklı. Olası mükerrer
görünen yalnız **~10** (ör. `WO-11312962`/`WO-11312962-1`, `021225`/`021225A`, aynı gün aynı tutar). Fulton'daki 31
model uyarısının çoğu harf kısmı bambaşka kişi/kod adı taşıyan aynı yıllı numaralar (`CHARLES-2022`/`FRANKS-2022`);
olası mükerrer **~5** (`404 M88-7948 948-0524`/`404M88-7948 948-0524`, `8DB8BV`/`8DB8BV-A`, `507548`/`507458`).

**Yorum.** v2, gerçek defterde iş yükünü 1.000 faturada 70–124 uyarıdan 4–10'a indirdi ve enjeksiyonların %82'sini
korudu; ölçütler iki gerçek defterde ve sentetik kör testte tuttu. Ama kalan model uyarılarının gerçek isabeti hâlâ
düşük (koşu sonrası okuma: Fulton ~%16, Montgomery ~%10). İki kapı kuralı delik bırakıyor: (1) "rakamlar aynı" kuralı
harf kısmı ilgisiz numaraları (kişi adı + yıl, ay adı + hesap no) geçiriyor; (2) yer değiştirme kuralı sıkı numaralı
toplu seride tesadüfen tutuyor. **Mükerrer fatura için gerçek veride "yüksek isabet" iddiası hâlâ yapılamaz;**
yapılabilecek doğru iddia "v1'in aşırı uyarısı %96 azaltıldı, kalan uyarı inceleme listesi olarak makul boyutta".

**Sıradaki iş (v3, yeni ön kayıt ve üçüncü bir gerçek defterle).** (1) "Rakamlar aynı" kuralı yalnız harf kısımları
da ilişkiliyse (biri boş veya ötekinin öneki) geçerli olsun; ay/dönem adı farkı ilişkisiz sayılsın. (2) Yer değiştirme
yalnız satıcının aynı gün ±100 numara aralığında başka faturası yoksa geçerli olsun. (3) Fulton'da birebir numara
kuralından gelen aynı numaralı farklı tutarlı kayıtlar çoğunlukla kısmi/parçalı ödeme. Bunları mükerrerden ayırmak (ör. tutar toplamı fatura tutarını aşmıyorsa
kısmi ödeme) yeni sürüm ve yeni ön kayıt ister; bu turda yapılmadı.

## 8. Mükerrer eşleştirici v3 denemesi (varsayılan olmadı)

Ön kayıt `docs/benchmarks/matcher_v3/protocol.md` (commit `56e4ad9`), kod dondurma `efa9c1c`. v2'nin §7'de bulunan
iki sızıntısı kapatıldı: (1) aynı rakamlı numaralarda harf kısımları da uyumlu olmalı; (2) komşu rakam yer
değiştirmesi, satıcının ±3 gün ve ±100 numara içinde 3+ başka faturası varsa (sıkı seri) ilişki sayılmaz. Model,
eşik, birebir numara kuralı değişmedi. Okuma ölçütü bu kez önceden yazıldı (sınıflar: `tutar_farkli`, `toplu_seri`,
`etiket_farkli`, `olasi_mukerrer`; sınıf 3'ün v3 kuralıyla tanım gereği örtüştüğü önceden belirtildi).

| Ölçüm | Ölçüt | v2 | **v3** | Sonuç |
|---|---|---|---|---|
| A. Sentetik kör 1101–1106, mükerrer yakalama | ≥ %80 | %74,3 | **%74,3** (isabet %100, 0 yanlış) | tutmadı |
| A. Genel yakalama | ≥ %95 | — | **%93,8** (isabet %100) | tutmadı |
| B. College Station (yeni), yakalama | ≥ %80 | %83,9 | **%78,3** [71,8–83,7] | tutmadı |
| B. Enjeksiyon isabeti | ≥ %95 | %98,1 | **%97,9** | tuttu |
| B. Doğal model uyarısı | v3 ≤ v2 | 65 | **6** | tuttu |
| B. Okuma | ≥ %50 (n ≥ 20) | %11 (n=65) | 6/6 (n=6) | karar verilemez |
| C. Fulton (tasarım verisi), yakalama | ≥ %80 | %82,7 | **%81,7** | tuttu |
| C. Okuma, olası mükerrer | ≥ %50 | %22 | **%64** [54–73] | tuttu |
| D. Montgomery (tasarım verisi), okuma | ≥ %50 | %8 | **%35** [26–45] | tutmadı |

**A'daki düşüş v3'ten değil:** 1101–1106'da v2 ve v3 aynı uyarıları veriyor (koşu sonrası tanı); v2 bu tohumlarda da
%74,3 bulur (v1 %92,8). v2'nin 961–966'daki %82,5'i olumlu bir tohum kümesiydi; v2 kapısının sentetik bedeli
sanıldığından büyük (tek rakam türü artık hiç yakalanmıyor).

**B'de** (`invoice_number` kurumun iç kayıt numarası) v3 kalan 6 model uyarısının 6'sı aynı iç numara + aynı tutarın
haftalar arayla iki ayrı çekle ödenmesi; yıl sonunu aştıkları için birebir numara kuralı (aynı takvim yılı şartı)
bunları kaçırıyor. Kaynakta çek iptali bilgisi olmadığı için kesin mükerrer ödeme denemez. Yakalama kaybı sıkı iç
numara serisinde yer değiştirme türünden (22 → 12 / 27).

**D'de** kalan gürültü 13 haneli sipariş numaralarında serinin ortasındaki yer değiştirmeler (`4508084237001`/
`4508084273001`): son sayı grubu farkı ±100'ü aştığı için "sıkı seri" sayılmıyor; bunların çoğunda tutar da farklı.

**Karar.** Ön kayıtlı ölçütlerin çoğu tutmadığı için varsayılan eşleştirici **v2'de kaldı** (projedeki kural:
ölçüt tutmayan değişiklik varsayılan olmaz). v3 `Matcher.gate = 3` ile kodda duruyor. Ölçüm şunu gösteriyor: v3
uyarıları belirgin biçimde daha isabetli (gerçek okumada %8–22 → %35–64) ama yakalamadan 1–5 puan veriyor; hangisinin
seçileceği denetçinin iş yüküne göre bir tercihtir. Bu turda tohumlar kullanıldı: sentetik 1101–1106, College Station
1201–1203 + örnek 971, Fulton 1111–1118 + örnek 969, Montgomery örnek 970.

## 9. Birebir numara kuralı: yıl sınırı düzeltmesi

Ön kayıt `docs/benchmarks/cross_year_v1/protocol.md` (commit `dcb4e2b`), kod dondurma `9f2c9a0`. Değiştirilmeyen
mevzuat motoru tekrar faturayı taraf + numara + **yıl** üzerinden gruplar (sıra numarası her yıl yeniden başlar);
ERP katmanı da bunu izliyordu. Yeni kural: aynı tedarikçi, birebir aynı numara, **aynı tutar** ve yıl sonunu aşan
(≤ 60 gün) iki kayıt, model puanından bağımsız uyarı olur (`exact_number_cross_year`, `origin: rule_candidate`,
kendi bağlantı metni ve "sıra numarası yeni yılda yeniden başlamış olabilir" alternatif açıklaması). Model yolundan
gelen birebir aynı numaralı çiftlerin metni de artık "numaralar birebir aynı değil" demiyor.

| Ölçüm | Ölçüt | Eski kural | **Yeni kural** | Sonuç |
|---|---|---|---|---|
| A. Sentetik kör 1301–1306: diğer altı tür | aynı kalmalı | — | aynı | tuttu |
| A. Mükerrer isabet / FP artışı | ≥ %95 / ≤ 2 | %100 (110/0/42) | %100 (110/0/42), artış 0 | tuttu |
| B. College Station, yıl sonu enjeksiyonu (tohum 1311–1313, 90) | ≥ %95, yeni yanlış ≤ 3 | 90/90 (model yolu) | **90/90** (kural yolu), yanlış 0 | tuttu |
| C. College Station doğal yıl sonu uyarıları | betimleyici | 6 (model adayı, yanlış metin) | 6 (ERP kuralı adayı) | — |

**Dürüst yorum.** Ölçütler tuttu ama düzeltme **yakalamayı artırmadı**: aynı numara + aynı tutar modelin de çok
güvendiği bir çift olduğundan eski sistem bunları model yolundan zaten buluyordu (sentetik üreteç ise yıl sonunu aşan
aynı numara hiç üretmiyor; A'da hiçbir şey değişmedi). Kazanç doğruluk ve açıklanabilirlik: bu uyarılar artık modele
bağlı değil, kuralla ve olguyla tutarlı metinle çıkıyor. C'deki 6 gerçek uyarının hepsinde iki kayıt da ödenmiş
(College Station iç kayıt numaraları; çek iptali bilgisi kaynakta yok, kesin mükerrer ödeme denemez). A'da mükerrer
yakalama %72,4: v2 numara kapısının sentetik bedeli (§8), bu düzeltmeyle ilgisiz.
