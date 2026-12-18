# Birebir numara kuralı: yıl sınırı düzeltmesi · ön kayıt (18.12.2026)

Bu dosya kod yazılmadan ve düzeltmeyle hiçbir koşu yapılmadan önce yazıldı; koşulardan sonra değiştirilmez.

## Gerekçe

ERP katmanındaki birebir numara kuralı (`detect.candidates`) bir çifti ancak iki kayıt **aynı takvim yılındaysa**
"birebir numara" sayar; mevzuat motoru (`procurement_legal`, değiştirilmez) da tekrar faturayı taraf + numara +
**yıl** üzerinden gruplar. Gerekçesi doğru: Türkiye'de fatura sıra numarası her yıl yeniden başlar, başka yılda aynı
numara meşru yeni bir fatura olabilir. Ama aday çiftler zaten en çok 60 gün arayla kurulur; Aralık–Ocak arasında
**aynı numara ve aynı tutarlı** iki kayıt bu kurala girmiyor. College Station v3 ölçümünde (`matcher_v3`) kalan 6
model uyarısının 6'sı tam olarak buydu: bunlar ancak öğrenen modelin puanı eşiği geçerse uyarı oluyor ve uyarının
metni ("numaralar birebir aynı değil") olguyla çelişiyor.

## Düzeltme (önceden sabit)

1. **Yıl sınırını aşan birebir numara:** aynı tedarikçi, `exact_no` özniteliği 1, tarihleri farklı takvim
   yıllarında (aday penceresi gereği ≤ 60 gün arayla) **ve tutarları eşit (±0,01)** olan çift, model puanından
   bağımsız uyarı olur; yöntem `exact_number_cross_year`. Tutar farklıysa eskisi gibi yalnız model yolu.
2. Motor yıl bazlı grupladığı için bu çifti göremez; uyarı, model adayları gibi ERP katmanında türetilmiş bir bulgu
   olarak eklenir (`origin: rule_candidate`, `legal_verdict: not_determined`, `TR-213-230`, kendi bağlantı metni,
   aynı yürürlük/kurum kapısı). Alternatif açıklama: "Sıra numarası yeni yılda yeniden başlamış olabilir."
3. Model yolundan gelen bir çiftin numaraları birebir aynıysa gözlem metni artık bunu söyler (yanlış "birebir aynı
   değil" metni kalkar).
4. `Matcher.cross_year = True` varsayılan; `False` eski davranışı aynen üretir. Varsayılan numara kapısı v2 kalır.
   Model, öznitelikler, eşik değişmez. Sürüm `erp_audit_v2_1`.

## Ölçümler ve ölçütler (önceden sabit tohumlar)

**A. Sentetik kör test, tohum 1301–1306** (`fresh-v8`; hiç üretilmedi). Aynı defterler eski kuralla da taranır (eşli).
Ölçüt: mükerrer dışındaki altı türün TP/FP/FN değerleri iki kuralda **aynı**; yeni kuralda mükerrer isabeti ≥ %95 ve
mükerrer FP artışı ≤ 2.

**B. College Station, eşleme C1 (`matcher_v3`), yıl sınırı enjeksiyonu, tohum 1311–1313** (parça sırasıyla). Her
parçada, temel uyarılarına dokunmayan, 1–31 Aralık tarihli düzenlenmiş faturalardan 30 tanesi rastgele seçilir;
kopyası aynı numara ve aynı tutarla, 5–40 gün sonrasına (yeni takvim yılı; denetim tarihiyle sınırlı) eklenir;
%55'ine 5–40 gün sonra tamamlanmış ödeme eklenir. Eski ve yeni kural aynı enjeksiyonlu defterlerde koşulur.
Ölçüt: yeni kuralda yakalama ≥ %95; enjeksiyonun doğurduğu yeni yanlış uyarı ≤ 3. Eski kuralın yakalaması raporlanır.

**C. College Station doğal uyarıları:** yeni kuralın bulduğu bütün `exact_number_cross_year` uyarıları listelenir;
her biri için iki kaydın ödeme durumu ve aynı tutarlı sonraki iade sinyali raporlanır. Ölçüt yok (betimleyici);
okuyan Claude, insan denetçi değil.

Fulton (takvim yılı parçaları) ve Montgomery (ay parçaları) yıl sınırını parça içinde görmez; bu ölçümde kullanılmaz.
Ölçüt tutmazsa sonuç olduğu gibi yazılır; ayar yapılmaz, varsayılan eski kurala döner.
