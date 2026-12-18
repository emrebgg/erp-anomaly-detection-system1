# BPI 2019 gerçek arka plan + enjeksiyon ölçümü · ön kayıt (v1, 18.12.2026)

Bu dosya, ölçüm kodu yazılmadan ve hiçbir sonuç görülmeden önce yazıldı. SHA-256 değeri sonuç dosyasına yazılır;
koşudan sonra bu dosya değiştirilmez (değişiklik gerekirse "Ek" olarak, tarih ve gerekçeyle eklenir).

## Amaç ve iddia sınırı

Gerçek, bağımsız etiketli satın alma-ödeme verisi kamuya açık değil (bkz. `docs/GERCEK_VERI_2026-12-17.md` §1).
Literatürdeki standart yol (ör. Schreyer vd. 2017, gerçek SAP verisine enjeksiyon) izlenir: **arka plan gerçek**
(BPI Challenge 2019, gerçek SAP satın alma logu, 4TU, CC BY 4.0), **anomaliler bilinen biçimde enjekte**.
Ölçülen şey: sistemin gerçek verinin gürültüsü, yoğunlaşması ve eksik alanları içinde bilinen anomalileri ne kadar
doğru bulduğu. Ölçülmeyen şey: gerçek veride kendiliğinden bulunan anomalilerin oranı (etiket yok).

Kapsam yalnız ödeme tarafı türleridir: `overpayment`, `payment_before_acceptance`. Gerekçe: BPI'da fatura numarası
(mükerrer fatura eşleştiricisi için gerekli) ve alım yöntemi (22/d türleri için gerekli) yoktur; bu alanları uydurmak
arka planı gerçek olmaktan çıkarır. Bu türler bu ölçümün dışındadır ve raporda öyle yazılır.

## Eşleme sürümü (önceden sabit)

İçe aktarıcı v2 (`erp_audit/ingest_bpi.py`, `netting=True`): bir "Clear Invoice" yalnız açık (iptal edilmemiş,
henüz denkleştirilmemiş) bir fatura varsa ödeme sayılır. Açık fatura yoksa, kalemde o ana kadar görülen
"Cancel Invoice Receipt", "Vendor creates debit memo", "Record Subsequent Invoice", "Cancel Subsequent Invoice"
olaylarının sayısı kadar denkleştirme **mahsup** (ödeme değil) sayılır; bunu aşan tekrar denkleştirme v1'deki gibi ikinci
ödemedir. Gerekçe: 17.12 incelemesinde 100 uyarının 84'ü bu SAP mahsuplarından doğuyordu. Bu kural o incelemenin
ölçütüyle aynı mantıktadır; bu nedenle v2'de doğal uyarıların azalması **tasarım gereğidir, bağımsız isabet kanıtı değildir.**

## Enjeksiyon (önceden sabit)

- Tohumlar: **971–976**, her BPI parçası (ledger) için bir tohum, parça sırasıyla (parça 1 → 971). Parça sayısı 6'dan
  farklıysa tohumlar 971'den ardışık verilir.
- Her parçada, enjeksiyondan **önce** v2 ile tarama yapılır; doğal uyarısı olan faturalar/ödemeler aday dışı bırakılır.
- **Fazla ödeme (parça başı 50):** tek tamamlanmış ödemesi olan, iptal edilmemiş faturalar arasından rastgele.
  Yarısı mükerrer ödeme (tutar = fatura tutarı), yarısı kısmi fazla (tutar = fatura × U(0,02; 0,50), kuruşa yuvarlı).
  Tarih: ilk ödemeden 1–60 gün sonra. Etiket birimi: fatura kimliği.
- **Kabulden önce ödeme (parça başı 50):** mal girişi gerektiren (`kind: settlement`), tek ödemeli, ödemesi ilk
  kabulden sonra olan kalemler arasından; fatura tarihi ilk kabulden en az 2 gün önce olanlar. Ödeme tarihi
  [fatura tarihi, ilk kabul − 1 gün] aralığından düzgün rastgele seçilir. Etiket birimi: ödeme kimliği.
- Başka hiçbir alan değişmez. Uygun aday 50'den azsa hepsi kullanılır ve sayı raporlanır.

## Metrikler ve başarı ölçütü (önceden sabit)

- **Birincil (enjekte birimler):** tür başına TP/FN ve yakalama; enjeksiyonla ilgili olmayan doğal uyarılar ayrıca sayılır.
- **İsabet, iki biçimde:** (a) *katı alt sınır*: enjekte olmayan her uyarı yanlış sayılır; (b) *enjeksiyon kaynaklı*:
  yalnız enjeksiyonun yeni doğurduğu uyarılar (enjeksiyon öncesi taramada olmayan uyarı birimleri) üzerinden.
- Wilson %95 güven aralığı.
- Başarı ölçütü: her iki türde yakalama ≥ %95 ve (b) isabeti ≥ %95. Ölçüt tutmazsa sonuç olduğu gibi yazılır,
  ayar yapılmaz; düzeltme yeni sürüm ve yeni tohumlarla (ör. 981–986) olur.
- Ayrıca: 17.12 protokolündeki öneri 1'in ölçütü — v2 ile yeni tohumla (962) çekilen 100 doğal uyarılık örnekte,
  aynı yazılı ölçüte göre meşru süreç payı ≤ %20 ve kabulden-önce-ödeme deseninin korunması. Gözden geçiren Claude'dur,
  insan denetçi değildir.

## Sabit kod

`erp_audit/detect.py`, motor (`procurement_legal`), eşleştirici modeli ve `corpus_v7` değişmez. Sonuç dosyası
`docs/benchmarks/bpi_injection_v1/result_v1.json`; kod kimliği (dosya SHA-256'ları) sonuca yazılır.

## Ek 1 (18.12.2026, ilk koşudan önce)

Enjeksiyon kodunun hata ayıklaması için yalnız **geliştirme tohumu 101, yalnız parça 1** kullanılabilir (sentetikteki
501–502 geliştirme tohumlarına karşılık). Bu koşudan sonra yapılan her kod değişikliği sonuç raporunda listelenir.
Dedektör ve eşleme v2 bu koşudan sonra değiştirilmez; değişirse ölçüm yeni sürüm ve yeni tohumlarla yapılır.
