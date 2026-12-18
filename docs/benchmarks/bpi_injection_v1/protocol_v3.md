# BPI 2019 eşleme v3 · ön kayıt (18.12.2026)

v1 protokolünün (`protocol.md`) devamıdır; ölçüm yöntemi, metrikler ve enjeksiyon kuralları aynen geçerlidir. Bu dosya
v3 kodu yazılmadan ve v3 ile hiçbir koşu yapılmadan önce yazıldı. Koşudan sonra değiştirilmez.

## Değişiklikler (yalnız içe aktarıcı, `erp_audit/ingest_bpi.py`, `mapping=3`)

1. **Yeniden etkinleştirme:** "Reactivate Purchase Order Item" siparişi yeniden `active` yapar. Gerekçe: v1 koşusunda
   kaçırılan tek kayıt (`P:4507026116_00020:7`); silinip yeniden etkinleştirilen sipariş iptal sayılıyordu.
2. **Kaydı logda olmayan fatura:** açık fatura yokken gelen bir denkleştirme, mahsup havuzu (v2) boşsa ve kalemde
   tedarikçinin gönderdiği fatura sayısı ("Vendor creates invoice") o ana kadar oluşturulan fatura kayıtlarından fazlaysa,
   o tedarikçi faturası için bir fatura kaydı açılır (tutar = kalem tutarı, tarih = ilgili "Vendor creates invoice"
   olayı) ve denkleştirme onu öder. Gerekçe: v2 örneğinde 61 belirsiz fazla ödemenin 42'sinde fatura kaydı eksikti.

**Bilinen bedel (önceden yazılı):** tedarikçi aynı faturayı iki kez gönderip iki kez ödenmişse, v3 bunu iki ayrı
faturanın ödemesi sayar; kaynakta fatura numarası ve ödeme tutarı olmadığından gerçek çift ödeme ile log boşluğu
ayırt edilemez. v3 bu kayıtları fazla ödeme uyarısından çıkarır; sayısı (`unrecorded_invoice_clearings`) raporlanır.
Enjeksiyon ölçümü bu bedeli göremez (enjeksiyon dönüştürmeden sonra yapılır); bu yüzden ayrıca raporlanır.

## Ölçüm

- Enjeksiyon: tohum **981–986** (parça sırasıyla), parça başı tür başına 50; kurallar v1 protokolüyle aynı.
  Geliştirme koşusu yalnız tohum 102, parça 1.
- Doğal uyarı örneği: **tohum 963**, 100 uyarı, aynı yazılı ölçüt (`research_tools/bpi2019_alert_review.py`).

## Başarı ölçütü

1. Her iki türde yakalama ≥ %95 ve enjeksiyon kaynaklı isabet ≥ %95 (v1 korunur).
2. Yeni örnekte belirsiz fazla ödeme sayısı ≤ 30 (v2: 61/100).
3. Kabulden önce ödeme örnek uyarılarında meşru süreç = 0.

Ölçüt tutmazsa sonuç olduğu gibi yazılır; ayar yapılmaz.
