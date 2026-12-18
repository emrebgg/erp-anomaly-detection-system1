# Mükerrer eşleştirici v2: numara ilişkisi kapısı · ön kayıt (18.12.2026)

Bu dosya kapı kodu yazılmadan ve v2 ile hiçbir koşu yapılmadan önce yazıldı. Koşulardan sonra değiştirilmez.

## Gerekçe (yalnız Fulton v1 bulgusu)

Fulton County v1 ölçümünde (`docs/benchmarks/fulton_v1`) öğrenen eşleştirici gerçek defterde 15.226 uyarı üretti.
Örnek 965'te 88 model uyarısının yalnız 5'inde numaralar ilişkiliydi; 27'si ardışık numaralı (`48627`/`48628`),
56'sı ilgisiz numaralı (`009998`/`084120`) aynı tutarlı tekrarlayan faturalardı. Kapı yalnız bu hataya göre
tasarlandı; Montgomery County verisi tasarım sırasında hiç taranmadı.

## Kapı (önceden sabit)

Birebir numara kuralı değişmez. Öğrenen modelin bir adayı yalnız iki numara **ilişkiliyse** uyarı olur
(`erp_audit/duplicates.py::numbers_related`). `norm` mevcut normalleştirmedir (harf-rakam dışı atılır, büyük harf,
OCR harfleri rakama). İlişkili sayılan durumlar:

1. `norm(a) == norm(b)` (büyük/küçük harf, ayırıcı, OCR karışıklığı);
2. `digits(a) == digits(b)` ve boş değil (baştaki sıfır, harf öneki/soneki);
3. kısa olanın `norm` uzunluğu ≥ 4 ve biri ötekinin başı veya sonu (önek/sonek atılmış);
4. `norm` değerleri yalnız iki komşu karakterin yer değiştirmesiyle farklı (transpozisyon).

Tek karakter değişikliği (ör. `57613`/`57612`, `05-2025`/`05-2026`) **ilişkili sayılmaz**: gerçek defterde ardışık
seri numaralarından ve dönem numaralarından ayırt edilemez. **Bilinen bedel:** sentetik üretecin `digit` biçimli
mükerrerleri (ağırlık %10) model yolundan artık uyarı olmaz; yalnız birebir kural kalır.

Kapı `Matcher.gate` (varsayılan açık) ile çalışır; karşılaştırma koşuları için kapatılabilir. Model, öznitelikler ve
eşik değişmez. Sürüm `erp_audit_v2` olur.

## Ölçümler (önceden sabit tohumlar)

**A. Sentetik kör test, tohum 961–966** (`python -m erp_audit.benchmark fresh-v6`; bu defterler hiç üretilmedi).
Ölçüt: genel isabet ≥ %99, genel yakalama ≥ %95; mükerrer fatura isabet ≥ %95, yakalama ≥ %80.

**B. Fulton County, eşleme F1, tohum 1011–1018** (`fulton_v1` ile aynı enjeksiyon; parça sırası ve Ek 1 aynen) ve
doğal örnek **tohum 966**. Aynı parçalar kapı kapalıyken de taranır (eşli karşılaştırma).
Ölçüt: enjeksiyon yakalaması ≥ %80; enjeksiyon kaynaklı isabet ≥ %95; doğal model uyarıları v1'e göre en az %80 az.

**C. Montgomery County (MD) harcamaları, mali yıl 2024–2026, yeni eşleme M1** (aşağıda), tohum **1021'den ardışık**
(parça sırasıyla), doğal örnek **tohum 967**. Kapı açık ve kapalı eşli koşulur. Ölçüt B ile aynı.

**İade sinyali (iki veride, bütün doğal uyarılar üzerinden):** çiftin tekrarlanan tutarına eşit (±0,01), sonraki
ödemeden sonra tarihli, aynı satıcıdan eksi satır bulunan uyarıların payı. Beklenti: v2'de pay v1'den yüksek
(kapı gerçek mükerrerleri koruyup tekrarlayan faturaları eliyorsa). Bu bağımsız ama zayıf bir sinyaldir; tek başına
isabet sayılmaz.

Doğal örnekler `fulton_v1/protocol.md` içindeki yazılı ölçütle sınıflanır (okuyan Claude, insan denetçi değil) ve ek
olarak her model uyarısı için numara ilişkisi (ilişkili / ardışık / ilgisiz) raporlanır.

## Eşleme M1 (Montgomery)

Kaynak: `data.montgomerycountymd.gov`, `vpf9-6irq` "County Spending", 18.12.2026'da SODA API'den mali yıl 2024–2026
(alanlar: mali yıl/dönem, satıcı kimliği, fatura kimliği, ödeme kimliği, tutar, fatura ve ödeme tarihi, ödeme durumu).
Lisans belirtilmemiş; ham veri depoya konmaz, SHA-256'lar sonuca yazılır. Fatura = (satıcı, fatura no, ödeme kimliği)
grubu; tutar = satırlar toplamı (≤ 0 ise atlanır); tarih = fatura tarihi (ödeme tarihinden sonraysa ödeme tarihi);
ödeme = grup başına bir ödeme (`NEGOTIABLE` durumunda da `completed`). Parça = mali yıl; `PairLimit` veren yıl Fulton
Ek 1'deki gibi çeyreklere bölünür (dönem 1–3, 4–6, 7–9, 10–12). Enjeksiyon ve örnek ölçütü Fulton ile aynı.

Ölçüt tutmazsa sonuç olduğu gibi yazılır; ayar yapılmaz.

## Ek 1 (18.12.2026, Montgomery koşusundan hiçbir parça sonucu üretilmeden önce)

Montgomery kilitli koşusu ilk parçada `PairLimit` ile durdu: çeyrekler de eşleştiricinin bellek sınırını aşıyor.
Yalnız aday çift sayıları (algılama sonucu değil) sayıldı: mali dönem (ay) başına 36 parçadan biri (2024 dönem 12)
yine sınırı aşıyor. Bu yüzden M1'in parçası **mali dönem (ay)** olur; sınırı aşan ay fatura tarihine göre
**1–15 ve 16–son gün** diye ikiye bölünür. Tohumlar 1021'den parça sırasıyla ardışık devam eder; başka hiçbir şey
değişmez. Fulton (B) aynen `fulton_v1` parçalarıyla koşulur.

## Ek 2 (18.12.2026, Montgomery koşusundan hiçbir algılama sonucu okunmadan önce)

Ek 1 ile başlatılan koşu 2025 dönem 12 parçasında enjeksiyonlu defterin şema kontrolünde durdu: kaynakta 4 fatura
numarası satır sonu içeriyor (`1181807⏎-17` gibi); uygulamanın ayrıştırıcısı böyle bir defteri zaten reddeder.
Koşunun yalnız parça süreleri görüldü, sonuç dosyası oluşmadı. M1'e ekleme: fatura numarasındaki her boşluk dizisi
(satır sonu dahil) tek boşluğa indirilir, sonra 60 karaktere kesilip kırpılır. Koşu aynı tohumlarla (1021'den,
parça sırasıyla) ve aynı örnek tohumuyla (967) baştan yapılır. Fulton bu eklemeden etkilenmez.
