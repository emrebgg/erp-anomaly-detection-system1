# Mükerrer eşleştirici v3 · ön kayıt (18.12.2026)

Bu dosya v3 kodu yazılmadan ve v3 ile hiçbir koşu yapılmadan önce yazıldı; koşulardan sonra değiştirilmez.

## Gerekçe (yalnız v2 koşu sonrası okuması, `docs/GERCEK_VERI_2026-12-18.md` §7)

v2 kapısı model uyarılarını %96–97 azalttı, ama örneklerdeki kalan model uyarılarının yalnız ~%10–16'sı olası
mükerrerdi. İki kural sızdırıyor:

1. **"Rakamlar aynı" kuralı** harf kısmı ilgisiz numaraları geçiriyor: `CHARLES-2022`/`FRANKS-2022`,
   `50005930800MAR24`/`50005930800APR24`.
2. **Komşu yer değiştirme kuralı** sıkı numaralı toplu seride tesadüfen tutuyor: aynı gün yüzlerce 503 $'lık
   `HHS|1-…` ödemesi.

## v3 kapısı (önceden sabit)

v2'nin dört kuralından ikisi daraltılır, başka hiçbir şey değişmez (birebir numara kuralı, model, öznitelikler, eşik):

- **Kural 2 (rakamlar aynı, ≥ 4 rakam)** artık harf kısımları da uyumluysa geçerli: `A`/`B` = numaranın yalnız
  harfleri (büyük harf); uyumlu = eşit, biri boş, ya da biri ötekinin başı veya sonu.
- **Kural 4 (komşu iki karakter yer değiştirmiş)** artık satıcının numara serisi o noktada **sıkı değilse** geçerli:
  aynı satıcının, iki kaydın dışında, iki kayıttan birinin tarihine ±3 gün içinde ve son sayı grubu (`tail_number`)
  ±100 içinde **3 veya daha fazla** düzenlenmiş faturası varsa yer değiştirme ilişki sayılmaz.
- Kural 1 (aynı metin / baştaki sıfır) ve kural 3 (önek/sonek, kısa ≥ 4) aynen kalır.

`Matcher.gate`: `False` v1, `2` v2, varsayılan `3` v3. Sürüm `erp_audit_v3`. v2 sonuçlarını üreten araç ve testler
`gate=2` ile sabitlenir.

## Ölçümler ve ölçütler (önceden sabit tohumlar)

**A. Sentetik kör test, tohum 1101–1106** (`python -m erp_audit.benchmark fresh-v7`; hiç üretilmedi).
Ölçüt: genel isabet ≥ %99, yakalama ≥ %95; mükerrer isabet ≥ %95, yakalama ≥ %80.

**B. College Station (TX) Open Checkbook, mali yıl 2024–2026, eşleme C1, tohum 1201'den, örnek 971 — asıl kanıt.**
Kaynak `data.cstx.gov` `y2v6-fvti`, yalnız `payment_type = Check` (109.521 satır; lisans belirtilmemiş, ham veri
depoda yok, SHA-256'lar sonuçta). Tasarımdan önce yalnız alan adları, yıl sayıları ve ~25 örnek satır görüldü.
**Önemli fark:** bu kaynaktaki `invoice_number` satıcının fatura numarası değil, kurumun bütün satıcılarda artan iç
kayıt numarası. Gerçek bir mükerrer burada iki ayrı iç numarayla görünür; numara benzerliği aramak bu veride zor bir
sınamadır. Enjeksiyon yine sentetik üretecin numara bozma dağılımıyla yapılır.
Eşleme C1: fatura = (satıcı, iç numara, çek no) grubu; tutar = satırlar toplamı (≤ 0 atlanır); tarih = ödeme tarihi;
grup başına bir `completed` ödeme; eksi satırlar iade sinyali için tutulur. Parça = mali yıl; `PairLimit` veren yıl
mali dönem çeyreklerine, o da sınırı aşarsa mali aylara bölünür. Üç mod aynı parçalarda koşulur: v1, v2, v3.
Ölçüt: v3 yakalama ≥ %80, v3 enjeksiyon isabeti ≥ %95, v3 doğal model uyarısı ≤ v2 doğal model uyarısı.

**C. Fulton County, eşleme F1, tohum 1111–1118, örnek 969** (tasarım verisi; regresyon). v2 ve v3 aynı parçalarda.
Ölçüt: v3 yakalama ≥ %80, enjeksiyon isabeti ≥ %95.

**D. Montgomery County, eşleme M1 (Ek 1–2 dahil), yalnız doğal uyarılar (enjeksiyon yok), örnek 970**
(tasarım verisi; yalnız okuma). v2 ve v3 aynı parçalarda.

## Okuma ölçütü (B, C, D; önceden sabit)

Her defterde v3'ün doğal **model** uyarılarından en çok 100 tanesi örnek tohumuyla rastgele seçilir (v2'den de aynı
tohumla ayrı bir örnek). Her uyarı ilk uyan sınıfa girer:

1. `tutar_farkli`: iki tutar 0,01'den fazla farklı;
2. `toplu_seri`: satıcının, iki kayıttan birinin tarihinde aynı tutarlı (±0,01) 5 veya daha fazla faturası var;
3. `etiket_farkli`: iki numaranın harf kısmı da boş değil ve hiçbiri ötekinin başı veya sonu değil;
4. `olasi_mukerrer`: geri kalan.

Ölçüt: v3 örneğinde `olasi_mukerrer` payı ≥ %50 (D ve C'de ayrı ayrı; B'de örnek 20'den azsa "karar verilemez").
**Bilinen örtüşme:** sınıf 3, v3 kural 2'nin yasakladığı durumdur; v3'te tanım gereği 0 çıkar. Sınıf 2 ile kural 4
kısmen örtüşür. Bağımsız kısım sınıf 1'dir; bu yüzden `olasi_mukerrer` satırları ayrıca Claude tarafından tek tek
okunup sonuçta yorumlanır (insan denetçi değil). C ve D tasarım verisidir; oradaki okuma kanıt değil, kontroldür.

Ölçüt tutmazsa sonuç olduğu gibi yazılır; ayar yapılmaz.
