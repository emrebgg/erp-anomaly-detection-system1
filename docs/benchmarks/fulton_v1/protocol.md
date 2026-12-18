# Fulton County satıcı ödemeleri · gerçek arka planda mükerrer fatura · ön kayıt (v1, 18.12.2026)

Bu dosya içe aktarıcı ve ölçüm kodu yazılmadan, sistem bu veride hiç çalıştırılmadan önce yazıldı. Koşudan sonra
değiştirilmez; gerekirse tarihli "Ek" eklenir.

## Neden bu veri

BPI 2019'da fatura numarası olmadığı için mükerrer fatura türü ölçülemedi. Mükerrer eşleştirici (kural + öğrenen
model) yalnız sentetik numaralarla ölçüldü; gerçek fatura numaralarının gürültüsü (aylık seri faturalar, benzer
numaralar, aynı tutarlı tekrar eden hizmetler) sınanmadı. Bu ölçüm onu sınar.

- Kaynak: Fulton County (Georgia, ABD) "Vendor Payments", `data.fultoncountyga.gov`, veri kümesi `mxhc-krcg`,
  lisans CC BY 4.0. 18.12.2026'da SODA API'den 5 parça CSV olarak alındı: 236.351 satır, mali yıl 2022–2026.
  SHA-256'lar `data/fulton_vendor_payments/raw/SHA256SUMS` dosyasında ve sonuç dosyasında.
- İndirmeden önce yalnız toplu sayılar ve alan yapısı incelendi (satır/belge sayıları, durum dağılımı, aynı fatura
  numarasının kaç ödeme belgesinde geçtiği). Sistem çalıştırılmadı.

## Eşleme F1 (önceden sabit)

- **Fatura kaydı** = (satıcı kodu, satıcı fatura no, ödeme belgesi `dis_doc_id`) grubu. Fatura no boş satırlar atlanır.
  Tutar = grubun satır tutarları toplamı; toplam ≤ 0 ise kayıt atlanır (sayılır). Tarih = `vendor_invoice_date`
  (yoksa `disb_date`). `invoice_no` = satıcı fatura no. Alıcı = `FULTON` (tek idare). Grubun bütün satırları
  `Cancelled` ise fatura `cancelled`, değilse `issued`.
- **Ödeme** = her fatura kaydı için bir ödeme: tutar = fatura tutarı, tarih = `disb_date`, durum `completed`
  (iptal edilmiş çekte `reversed`).
- Sipariş ve kabul kaydı yok (`receipts_complete: false`); kabulden önce ödeme ve 22/d türleri çalışmaz.
  `country: foreign`; Türk mevzuatı paketi kurulmaz.
- Parçalar: mali yıl başına bir defter (2022 → 2026). Bir parça yükleme sınırını aşarsa sınıra göre bölünür.

## Enjeksiyon (önceden sabit; sentetik üretecin mükerrer dağılımı aynen)

- Tohumlar **1001–1006**: parça sırasıyla (1001 = ilk parça). Parça sayısı 5 ise 1006 kullanılmaz.
- Her parçada enjeksiyondan önce tarama yapılır; doğal uyarısı olan faturalar aday dışıdır. `issued`, tutarı > 0
  faturalar arasından **60** fatura rastgele seçilir; her birinin kopyası yeni bir fatura kaydı olarak eklenir.
- Numara biçimi: `erp_audit/synth.py` içindeki `TYPOS` ve `TYPO_WEIGHTS` (exact %22, case %6, strip_prefix %13,
  strip_zeros %13, transpose %14, ocr %12, separator %10, digit %10). Gerçek numaraya uyarlanan tanımlar:
  case = küçük harf (harf yoksa exact); strip_prefix = ilk 2 karakter atılır (numara ≤ 4 karakterse exact);
  strip_zeros = rakam dizilerinin baştaki sıfırları atılır; transpose = son 6 karakterdeki iki komşu farklı rakam
  yer değiştirir; ocr = `synth.OCR` eşlemesinden bir karakter; separator = numaranın ortasına `-`, ` ` veya `/`;
  digit = son 3 karakterdeki bir rakam ±1. Değişiklik olmazsa exact sayılır.
- Tarih farkı ve tutar: üreteçteki dağılım aynen (gün farkı %70 0–7, %20 8–20, %10 21–40; %10 olasılıkla 1–3 gün
  önce; tutar %12 KDV oranı ×1,20/1,10/1,01, %13 yuvarlama ±0,01/0,1/1, gerisi aynı). Kopyaya %55 olasılıkla
  tamamlanmış ödeme eklenir (5–40 gün sonra, aynı tutar).
- Etiket birimi: çift (`ilk|kopya`). Başka alan değişmez.

## Metrikler ve başarı ölçütü (önceden sabit)

- Birincil: mükerrer fatura yakalaması (TP/FN), numara biçimine göre kırılım; enjeksiyon kaynaklı isabet (yalnız
  enjeksiyonla yeni doğan uyarılar); katı alt sınır isabet (doğal uyarılar yanlış sayılır). Wilson %95 GA.
- Karşılaştırma: yalnız birebir numara kuralı (öğrenen model olmadan) yakalaması.
- Ölçüt: yakalama ≥ %90 ve enjeksiyon kaynaklı isabet ≥ %90. Tutmazsa sonuç olduğu gibi yazılır, ayar yapılmaz.
- Eşleştirici modeli ve eşiği (`erp_audit/model`) sentetik eğitimdeki haliyle kullanılır; bu veride yeniden eğitilmez.

## Doğal uyarı örneği (önceden sabit ölçüt)

Enjeksiyonsuz taramanın mükerrer uyarılarından **tohum 965** ile 100 uyarı (azsa hepsi) çekilir ve aşağıdaki yazılı
ölçütle sınıflanır (gözden geçiren Claude; insan denetçi değil):

0. **iptal_yeniden_odeme**: kayıtlardan biri iptal edilmiş çeke ait (`cancelled`): çek iptal edilip yeniden
   ödenmiş (meşru). Bu sınıf önce uygulanır.
1. **iade_ile_dogrulanan**: aynı satıcıdan, sonraki ödeme tarihinden sonra, tutarı çiftin tekrarlanan tutarına eşit
   (±0,01) eksi bir satır (iade/mahsup) var: idare tekrar ödemeyi geri almış.
2. **mukerrer_odeme_adayi**: iki kaydın tutarı eşit (±0,01) ve ikisinin ödemesi de tamamlanmış; iade görülmüyor.
3. **kismi_odeme**: numara birebir aynı, tutarlar farklı: aynı faturanın taksitli/kısmi ödemesi (meşru).
4. **farkli_belge**: numaralar farklı ve tutarlar farklı: farklı belge (yanlış alarm).
5. **belirsiz**: yukarıdakilerin hiçbiri.

Raporlanan: sınıf sayıları; "yanlış alarm" payı = (iptal_yeniden_odeme + kismi_odeme + farkli_belge) / n.

## Sabit kod

`erp_audit/detect.py`, `erp_audit/duplicates.py`, motor, eşleştirici modeli değişmez. Yeni kod yalnız içe aktarıcı ve
ölçüm aracıdır. Geliştirme için yalnız **tohum 99, yalnız 2022 parçası** kullanılabilir.

## Ek 1 (18.12.2026, kilitli sonuç görülmeden)

Doğal örnek koşusu bir mali yılda eşleştiricinin bellek sınırına (`PairLimit`: aynı tedarikçide 250.000'den fazla aday
çift) takılıp durdu; kilitli enjeksiyon koşusu da aynı yılda duracağı için sonucu okunmadan durduruldu (dosya
yazılmadı). Sistemin kendi hata mesajındaki çözüm uygulanır: `PairLimit` veren mali yıl, mali dönemlere göre çeyreklere
(`fy_period` 1–3, 4–6, 7–9, 10–12) bölünür; diğer yıllar bölünmez. Tohumlar parça sırasıyla 1001'den ardışık verilir
(parça 6'yı aşarsa 1007, 1008, … kullanılır). Çeyrek sınırını aşan doğal çiftler görülmez; bu raporlanır.
Enjeksiyon, metrikler ve ölçütler değişmez.
