# Uzman değerlendirme kitapçığı — B Aşaması · Otomatik açıklama taslakları

Örneklem: `expert_validation_sample_v1` · özet `3618641f810b93d1` · bütün veriler sentetiktir.

Puanları **rater_form.xlsx** dosyasına girin. Protokol: `docs/EXPERT_VALIDATION_PROTOCOL_2026-12-16.md`.

---

## EV-0CF3D3 · oturum 1 · sıra 1

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-10-31, data_origin=synthetic_demo
**Kontrol:** `medical_22f_basis` · **İşlem tarihleri:** 2026-10-10
**Gözlem:** bildirilen gerekçe ve ürün grubu eşleşmiyor; alternatif bent ve asıl belge incelenmeli
**Olgular:**
- F1: Tıbbi ürün grubu = Tıbbi cihaz
- F2: 22/f gerekçesi = Acil durumda kullanılacak ürün
- F3: Gerekçe referansı = var
**Kayıtlar:**
- `O1 · orders · amount=12000.00, approval_date=2026-10-08, approval_reference=DEMO-APPROVAL-1, currency=TRY, date=2026-10-10, direct_22d_branch=monetary, id=ORDER-1, limit_basis_reference=DEMO: standart limit ve KDV hariç tutar incelemesi, limit_location=metropolitan, limit_location_reference=DEMO: adına alım yapılan idare büyükşehir sınırında, market_research_date=2026-10-09, market_research_reference=DEMO-RESEARCH-1, medical_22f_reason=emergency, medical_category=device, medical_conditions_recorded=False, medical_reason_reference=DEMO: bildirilen ihtiyaç açıklaması, method=direct_22f, need_id=NEED-DEMO, procurement_documents_complete=True, special_limit_review=standard, status=active, supplier_id=SUPPLIER-DEMO, vat_basis=excluding_vat`
**Kaynak TR-4734-22F** — 4734 sayılı Kamu İhale Kanunu m.22 · birinci fıkra (f) · 22/f tıbbi alım gerekçesi (doğrulama sonu: 2026-11-01)
> f) (Değişik: 20/11/2008-5812/8 md.) Özelliğinden ve belli süre içinde kullanılma zorunluluğundan dolayı stoklanması ekonomik olmayan veya acil durumlarda kullanılacak olan ilaç, aşı, serum, anti-serum, kan ve kan ürünleri ile ortez, protez gibi uygulama esnasında hastaya göre belirlenebilen ve hastaya özgü tıbbî sarf malzemeleri, test ve tetkik sarf malzemeleri alımları.
- *Eşleme sınırı:* Tıbbi ürün olmak tek başına 22/f gerekçesi değildir. Bildirilen ürün ve gerekçe eşleşmesi yalnız üst veri kontrolüdür. Asıl belge, alternatif bent, test/tetkik sarfının nitelendirilmesi ve somut kapsam uzman tarafından incelenmelidir. Yeni bir zorunlu belge türü veya hukuka aykırılık kararı üretilmez.
**Kontrol soruları:**
- Q1: Ürün grubu ve gerekçeyi eşleştiren asıl belge ile alternatif bent incelemesi

### Değerlendirilecek taslak

**Olgu özeti:** Kayıtlarda, 'Tıbbi cihaz' kategorisindeki bir ürün için 'Acil durumda kullanılacak ürün' gerekçesiyle 22/f yöntemi kullanıldığı görülmektedir. Ancak, bildirilen ürün grubu ile gerekçe arasındaki uyumun doğrulanması için asıl belge ve alternatif bent incelemesi gerekmektedir.
**Bağlantı 1** (olgular: F1, F2, F3; kaynaklar: TR-4734-22F): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, 4734 sayılı Kanun'un 22/f maddesi kapsamında stoklanması ekonomik olmayan veya acil durumlarda kullanılacak tıbbi sarf malzemeleri alımı için uygunluk sağlanabilir; ancak bildirilen ürün grubu ve gerekçenin bu madde kapsamındaki somut şartları karşıladığının asıl belgelerle teyit edilmesi gerekmektedir.
**Seçilen kontrol soruları:** Q1

---

## EV-4686F4 · oturum 1 · sıra 2

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-10-31, data_origin=synthetic_demo
**Kontrol:** `invoice_repeat` · **İşlem tarihleri:** 2026-10-12
**Gözlem:** Aynı belge kimliğine bağlı birden çok ERP fatura kaydı var.
**Olgular:**
- F1: Aynı taraf, yıl ve tam fatura numarasını taşıyan kayıt sayısı = 2
**Kayıtlar:**
- `I1 · invoices · amount=12000.00, currency=TRY, date=2026-10-12, id=INV-1, invoice_no=DEMO20260001, order_id=ORDER-1, status=issued, supplier_id=SUPPLIER-DEMO`
- `I2 · invoices · amount=12000.00, currency=TRY, date=2026-10-12, id=INV-2, invoice_no=DEMO20260001, order_id=ORDER-1, status=issued, supplier_id=SUPPLIER-DEMO`
**Kaynak TR-213-230** — 213 sayılı Vergi Usul Kanunu m.230 · bent 1-3 · Fatura kimliği ve şekli (doğrulama sonu: 2026-11-01)
> (Değişik:30/12/1980-2365/34 md.)Faturada en az aşağıdaki bilgiler bulunur: 1. Faturanın düzenlenme tarihi, seri ve sıra numarası; 2. Faturayı düzenleyenin adı, varsa ticaret unvanı, iş adresi, bağlı olduğu vergi dairesi ve hesap numarası; 3. Müşterinin adı, ticaret unvanı, adresi, varsa vergi dairesi ve hesap numarası;
- *Eşleme sınırı:* Aynı fatura numarasının ERP içinde birden çok bulunması, bu maddenin ihlal edildiğini tek başına kanıtlamaz; aynı belgenin iki aktarımı olabilir.

### Değerlendirilecek taslak

**Olgu özeti:** Sistemde aynı taraf, yıl ve tam fatura numarasını (DEMO20260001) taşıyan iki adet ERP kaydı (INV-1 ve INV-2) tespit edilmiştir. Bu durum, aynı belge kimliğine bağlı birden çok kaydın varlığını göstermektedir.
**Bağlantı 1** (olgular: F1; kaynaklar: TR-213-230): Tespit edilen mükerrer fatura numarası, Vergi Usul Kanunu'nun 230. maddesinde düzenlenen fatura kimliği ve şekli kurallarıyla ilişkilendirilebilir; ancak aynı belgenin sisteme iki kez aktarılmış olması ihtimali nedeniyle bu durum tek başına bir ihlal kanıtı değildir.
**Seçilen kontrol soruları:** -

---

## EV-960D19 · oturum 1 · sıra 3

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-10-31, data_origin=synthetic_demo
**Kontrol:** `payment_repeat` · **İşlem tarihleri:** 2026-10-12, 2026-10-15, 2026-10-16
**Gözlem:** Ayrı banka referanslı birden çok ödemenin toplamı bağlı fatura tutarını aşıyor.
**Olgular:**
- F2: Tamamlanmış ayrı banka işlemlerinin toplamı = 24000.00 TRY
- F3: Bağlı faturanın toplamı = 12000.00 TRY
**Kayıtlar:**
- `I1 · invoices · amount=12000.00, currency=TRY, date=2026-10-12, id=INV-1, invoice_no=DEMO20260001, order_id=ORDER-1, status=issued, supplier_id=SUPPLIER-DEMO`
- `P1 · payments · amount=12000.00, bank_reference=BANK-DEMO-1, currency=TRY, date=2026-10-15, id=PAY-1, invoice_id=INV-1, kind=settlement, status=completed`
- `P2 · payments · amount=12000.00, bank_reference=BANK-DEMO-2, currency=TRY, date=2026-10-16, id=PAY-2, invoice_id=INV-1, kind=settlement, status=completed`
**Kaynak TR-5018-71** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.71 · birinci fıkra ve ikinci fıkra (a), (b) · Kamu zararı koşulları · fazla veya karşılıksız ödeme (doğrulama sonu: 2026-11-03)
> Kamu zararı; kamu görevlilerinin kasıt, kusur veya ihmallerinden kaynaklanan mevzuata aykırı karar, işlem veya eylemleri sonucunda kamu kaynağında artışa engel veya eksilmeye neden olunmasıdır.
> a) İş, mal veya hizmet karşılığı olarak belirlenen tutardan fazla ödeme yapılması,
> b) Mal alınmadan, iş veya hizmet yaptırılmadan ödeme yapılması,
- *Eşleme sınırı:* Yalnız m.71/1 ve m.71/2 (a),(b). ERP tutar farkı veya kabul kaydının yokluğu kamu zararını kanıtlamaz. Fiilî teslim, hak sahibi, avans/mahsup, kusur, hukuka aykırılık, nedensellik ve gerçek kaynak kaybı ayrı delil gerektirir. Tahsil ve ceza hükümleri değerlendirilmez.
**Kaynak TR-5018-33** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.33 · birinci fıkra · Giderin gerçekleştirilmesi (doğrulama sonu: 2026-11-03)
> Madde 33- Bütçelerden bir giderin yapılabilmesi için iş, mal veya hizmetin belirlenmiş usul ve esaslara uygun olarak alındığının veya gerçekleştirildiğinin, görevlendirilmiş kişi veya komisyonlarca onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir. (Değişik son cümle: 22/12/2005-5436/10 md.) Giderlerin gerçekleştirilmesi; harcama yetkililerince belirlenen görevli tarafından düzenlenen ödeme emri belgesinin harcama yetkilisince imzalanması ve tutarın hak sahibine ödenmesiyle tamamlanır.
- *Eşleme sınırı:* Ödeme/teslim uyumsuzluğu inceleme işaretidir. Avans, özel ödeme usulü, kısmi kabul ve kurumun kanun kapsamı ayrıca incelenir.
**Kontrol soruları:**
- Q1: Avans, iade, mahsup, diğer faturalara dağıtım ve hak sahibi doğrulaması
- Q2: Kamu zararı yorumu için kusur/ihmal, mevzuata aykırı fiil, nedensellik ve gerçek kamu kaynağı kaybının bağımsız delilleri

### Değerlendirilecek taslak

**Olgu özeti:** Ayrı banka referanslı birden çok ödemenin toplamı bağlı fatura tutarını aşıyor. Yapılan ödemelerin toplamı 24.000,00 TRY iken, ilgili faturanın toplamı 12.000,00 TRY olarak kaydedilmiştir.
**Bağlantı 1** (olgular: F2, F3; kaynaklar: TR-5018-71): İş, mal veya hizmet karşılığı olarak belirlenen tutardan fazla ödeme yapılması, 5018 sayılı Kanun'un 71. maddesi kapsamında kamu zararı olarak tanımlanabilir. Mevcut durumda, iki ayrı banka işlemi (PAY-1 ve PAY-2) ile yapılan toplam ödeme, INV-1 numaralı faturanın tutarını aşmaktadır.
**Bağlantı 2** (olgular: F2, F3; kaynaklar: TR-5018-33): Giderlerin gerçekleştirilmesi için işin usulüne uygun alındığının onaylanması ve ödeme emri belgesinin imzalanarak tutarın hak sahibine ödenmesi gerekir. Ödemelerin faturadaki tutarı aşması, ödeme emri ve gerçekleştirme belgelerinin doğruluğu açısından incelenmelidir.
**Seçilen kontrol soruları:** Q1, Q2

---

## EV-D20346 · oturum 1 · sıra 4

**Bağlam:** institution_type=public_entity, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=user_supplied
**Kontrol:** `acceptance_before_payment` · **İşlem tarihleri:** 2026-10-09
**Gözlem:** Tam olduğu bildirilen belgelerde ödeme tarihine kadar olumlu kabul kaydı bulunmuyor.
**Olgular:**
- F3: Kabul belgesiyle eşleştirilecek ödeme tarihi = 2026-10-09
**Kayıtlar:**
- `I7 · invoices · amount=100, currency=TRY, date=2026-10-07, id=UPLOAD-OVER-INV-0, invoice_no=UPLOAD-OVER-BELGE-0, order_id=UPLOAD-OVER, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `P12 · payments · amount=100, bank_reference=UPLOAD-OVER-BANK-0-0, currency=TRY, date=2026-10-09, id=UPLOAD-OVER-P-0-0, invoice_id=UPLOAD-OVER-INV-0, kind=settlement, status=completed`
- `O3 · orders · amount=100, currency=TRY, date=2026-10-04, id=UPLOAD-OVER, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=TEST-UPLOAD-TEDARIK`
**Kaynak TR-5018-71** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.71 · birinci fıkra ve ikinci fıkra (a), (b) · Kamu zararı koşulları · fazla veya karşılıksız ödeme (doğrulama sonu: 2026-11-03)
> Kamu zararı; kamu görevlilerinin kasıt, kusur veya ihmallerinden kaynaklanan mevzuata aykırı karar, işlem veya eylemleri sonucunda kamu kaynağında artışa engel veya eksilmeye neden olunmasıdır.
> a) İş, mal veya hizmet karşılığı olarak belirlenen tutardan fazla ödeme yapılması,
> b) Mal alınmadan, iş veya hizmet yaptırılmadan ödeme yapılması,
- *Eşleme sınırı:* Yalnız m.71/1 ve m.71/2 (a),(b). ERP tutar farkı veya kabul kaydının yokluğu kamu zararını kanıtlamaz. Fiilî teslim, hak sahibi, avans/mahsup, kusur, hukuka aykırılık, nedensellik ve gerçek kaynak kaybı ayrı delil gerektirir. Tahsil ve ceza hükümleri değerlendirilmez.
**Kaynak TR-5018-33** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.33 · birinci fıkra · Giderin gerçekleştirilmesi (doğrulama sonu: 2026-11-03)
> Madde 33- Bütçelerden bir giderin yapılabilmesi için iş, mal veya hizmetin belirlenmiş usul ve esaslara uygun olarak alındığının veya gerçekleştirildiğinin, görevlendirilmiş kişi veya komisyonlarca onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir. (Değişik son cümle: 22/12/2005-5436/10 md.) Giderlerin gerçekleştirilmesi; harcama yetkililerince belirlenen görevli tarafından düzenlenen ödeme emri belgesinin harcama yetkilisince imzalanması ve tutarın hak sahibine ödenmesiyle tamamlanır.
- *Eşleme sınırı:* Ödeme/teslim uyumsuzluğu inceleme işaretidir. Avans, özel ödeme usulü, kısmi kabul ve kurumun kanun kapsamı ayrıca incelenir.
**Kontrol soruları:**
- Q1: Ödeme usulü, tam kabul tutanağı ve yetkili onay
- Q2: Sipariş toplamına/kalemine göre kısmi kabul kapsamı
- Q3: Kamu zararı yorumu için kusur/ihmal, mevzuata aykırı fiil, nedensellik ve gerçek kamu kaynağı kaybının bağımsız delilleri

### Değerlendirilecek taslak

**Olgu özeti:** Sistem kayıtları, 2026-10-09 tarihinde 100 TRY tutarında bir ödemenin (UPLOAD-OVER-P-0-0) gerçekleştirildiğini göstermektedir. Ancak, bu ödemeye dayanak teşkil eden sipariş kaydı (UPLOAD-OVER) üzerinde, ödeme tarihine kadar olan süreci kapsayan olumlu bir kabul kaydı bulunmamaktadır.
**Bağlantı 1** (olgular: F3; kaynaklar: TR-5018-33): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, 5018 sayılı Kanun m.33 uyarınca bir giderin yapılabilmesi için mal veya hizmetin alındığının görevlendirilmiş kişilerce onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir; mevcut durumda ödeme tarihine kadar bir kabul kaydı bulunmaması bu usulün doğrulanması için bir inceleme noktasıdır.
**Bağlantı 2** (olgular: F3; kaynaklar: TR-5018-71): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, 5018 sayılı Kanun m.71/1 ve m.71/2 (a, b) kapsamında mal alınmadan veya hizmet yaptırılmadan ödeme yapılması kamu zararı teşkil edebilir; ödeme tarihine kadar bir kabul kaydının bulunmaması, ödemenin karşılıksız yapılıp yapılmadığının tespiti için mevzuatla ilişkilendirilmektedir.
**Seçilen kontrol soruları:** Q1, Q2, Q3

---

## EV-6C72E9 · oturum 1 · sıra 5

**Bağlam:** institution_type=private_hospital, procurement_scope=exempt, budget_scope=exempt, audit_date=2026-10-31, data_origin=synthetic_demo
**Kontrol:** `split_purchase` · **İşlem tarihleri:** 2026-10-10, 2026-10-13
**Gözlem:** Aynı alıcı ve ihtiyaç için kısa aralıkta birden çok 22/d alımı var; bölünme amacı doğrulanmadı.
**Olgular:**
- F6: Aynı ihtiyaca bağlı yakın tarihli 22/d alımı sayısı = 2
- F7: Alımlar arasındaki gün sayısı = 3
- F8: Aynı para birimindeki alım toplamı = 24000.00 TRY
- F9: Kayıtlı alım yöntemi = 22/d
**Kayıtlar:**
- `O1 · orders · id=ORDER-1, supplier_id=SUPPLIER-DEMO, date=2026-10-10, amount=12000.00, currency=TRY, need_id=NEED-DEMO, method=direct_22d, status=active, vat_basis=excluding_vat, limit_location=metropolitan, limit_location_reference=DEMO: adına alım yapılan idare büyükşehir sınırında, direct_22d_branch=monetary, special_limit_review=standard, limit_basis_reference=DEMO: standart limit ve KDV hariç tutar incelemesi, approval_reference=DEMO-APPROVAL-1, market_research_reference=DEMO-RESEARCH-1, procurement_documents_complete=True, medical_conditions_recorded=False`
- `O2 · orders · id=ORDER-2, supplier_id=SUPPLIER-DEMO, date=2026-10-13, amount=12000.00, currency=TRY, need_id=NEED-DEMO, method=direct_22d, status=active, vat_basis=excluding_vat, limit_location=metropolitan, limit_location_reference=DEMO: adına alım yapılan idare büyükşehir sınırında, direct_22d_branch=monetary, special_limit_review=standard, limit_basis_reference=DEMO: standart limit ve KDV hariç tutar incelemesi, approval_reference=DEMO-APPROVAL-1, market_research_reference=DEMO-RESEARCH-1, procurement_documents_complete=True, medical_conditions_recorded=False`
**Kontrol soruları:**
- Q1: İşlem tarihinde geçerli 22/d limiti, yararlanıcı idare ve vergi esası
- Q2: Yıllık ihtiyaç planı, bağımsız ihtiyaç gerekçeleri ve istisna belgeleri

### Sistem çekimser kaldı

**Gerekçe:** Kurum/işlem/tarih için doğrulanmış ve bu bulguya bağlanmış mevzuat kaynağı bulunamadı.

---

## EV-0E27F1 · oturum 1 · sıra 6

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-10-31, data_origin=synthetic_demo
**Kontrol:** `approval_research_sequence` · **İşlem tarihleri:** 2026-10-08, 2026-10-09, 2026-10-10
**Gözlem:** Piyasa fiyat araştırması tarihi onay tarihinden önce görünüyor; belge sırası incelenmeli.
**Olgular:**
- F1: Onay tarihi = 2026-10-09
- F2: Piyasa fiyat araştırması tarihi = 2026-10-08
- F3: Onay referansı = var
- F4: Piyasa fiyat araştırması referansı = var
**Kayıtlar:**
- `O1 · orders · amount=12000.00, approval_date=2026-10-09, approval_reference=DEMO-APPROVAL-1, currency=TRY, date=2026-10-10, direct_22d_branch=monetary, id=ORDER-1, limit_basis_reference=DEMO: standart limit ve KDV hariç tutar incelemesi, limit_location=metropolitan, limit_location_reference=DEMO: adına alım yapılan idare büyükşehir sınırında, market_research_date=2026-10-08, market_research_reference=DEMO-RESEARCH-1, medical_conditions_recorded=False, method=direct_22d, need_id=NEED-DEMO, procurement_documents_complete=True, special_limit_review=standard, status=active, supplier_id=SUPPLIER-DEMO, vat_basis=excluding_vat`
**Kaynak TR-DT-4** — Doğrudan Temin Yöntemiyle Yapılacak Alımlara İlişkin Tebliğ m.4 · Onay ve piyasa fiyat araştırması belgeleri (doğrulama sonu: 2026-11-01)
> (2) Alımlar için onay belgesi düzenlenmesi, onayı takiben harcama yetkilisince görevlendirilen kişi veya kişiler tarafından piyasada fiyat araştırması yapılması ve buna ilişkin belgelerin dayanakları ile birlikte onay belgesine eklenmesi zorunludur.
- *Eşleme sınırı:* Yalnız m.4/2. Referansların varlığı içerik ve zaman sırasını kanıtlamaz. Üç teklif veya her alımda zorunlu ilan şartı üretilmez.
**Kaynak TR-DT-14** — Doğrudan Temin Yöntemiyle Yapılacak Alımlara İlişkin Tebliğ m.14 · Parasal limit, bölünme ve adına alım yapılan idare (doğrulama sonu: 2026-11-01)
> (3) Parasal limitler dâhilinde yapılacak alımlarda, piyasada yapılan fiyat araştırması sonucunda bu limitlerin aşılacağının tespit edilmesi halinde, ihtiyacın Kanunun ilgili hükümlerine göre ihale yoluyla temin edilmesi gerekir.
> (4) Kanunun 18 inci maddesinde öngörülen ihale usulleriyle temin edilmesi gereken ihtiyaçlar, parasal limitlerin altında kalacak şekilde adet, kısım veya gruplara bölünmek suretiyle temin edilemez.
> (5) Alım yapacak idarenin tabi olduğu parasal limit, idarenin büyükşehir belediyesi mücavir alan sınırları içerisinde bulunup bulunmadığına göre belirlenir. Ancak, büyükşehir belediyesi mücavir alan sınırları içerisindeki bir idarenin, büyükşehir belediyesi mücavir alan sınırları dışında olan başka bir idare adına alım yapması durumunda, adına alım yapılan idareler için belirlenen parasal limit uygulanır.
- *Eşleme sınırı:* Yalnız m.14/3-5 doğrulandı. Temsil/ağırlama kolu, özel artırılmış limitler ve ihtiyaçların bağımsızlığı ayrıca değerlendirilmelidir.
**Kontrol soruları:**
- Q1: Asıl onay belgesi ve piyasa fiyat araştırması dayanakları

### Değerlendirilecek taslak

**Olgu özeti:** Piyasa fiyat araştırması tarihi (2026-10-08), onay tarihinden (2026-10-09) önce gerçekleşmiş görünmektedir. Mevzuat uyarınca, alımlar için onay belgesinin düzenlenmesini takiben piyasa fiyat araştırması yapılması ve bu belgelerin onay belgesine eklenmesi zorunludur.
**Bağlantı 1** (olgular: F1, F2; kaynaklar: TR-DT-4): Mevzuat, alımlar için onay belgesinin düzenlenmesini takiben piyasa fiyat araştırması yapılmasını zorunlu kılmaktadır; ancak kayıtlar piyasa fiyat araştırmasının (2026-10-08) onay tarihinden (2026-10-09) önce yapıldığını göstermektedir. Bu durumun mevzuata uygunluğu için onay belgesinin düzenlenme sırasının ve belgelerin eklenme sürecinin doğrulanması gerekmektedir.
**Seçilen kontrol soruları:** Q1

---

## EV-B91BAF · oturum 1 · sıra 7

**Bağlam:** institution_type=public_entity, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=user_supplied
**Kontrol:** `acceptance_before_payment` · **İşlem tarihleri:** 2026-10-09
**Gözlem:** Tam olduğu bildirilen belgelerde ödeme tarihine kadar olumlu kabul kaydı bulunmuyor.
**Olgular:**
- F3: Kabul belgesiyle eşleştirilecek ödeme tarihi = 2026-10-09
**Kayıtlar:**
- `I7 · invoices · amount=100, currency=TRY, date=2026-10-07, id=UPLOAD-OVER-INV-0, invoice_no=UPLOAD-OVER-BELGE-0, order_id=UPLOAD-OVER, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `P12 · payments · amount=100, bank_reference=UPLOAD-OVER-BANK-0-0, currency=TRY, date=2026-10-09, id=UPLOAD-OVER-P-0-0, invoice_id=UPLOAD-OVER-INV-0, kind=settlement, status=completed`
- `O3 · orders · amount=100, currency=TRY, date=2026-10-04, id=UPLOAD-OVER, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=TEST-UPLOAD-TEDARIK`
**Kaynak TR-5018-71** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.71 · birinci fıkra ve ikinci fıkra (a), (b) · Kamu zararı koşulları · fazla veya karşılıksız ödeme (doğrulama sonu: 2026-11-03)
> Kamu zararı; kamu görevlilerinin kasıt, kusur veya ihmallerinden kaynaklanan mevzuata aykırı karar, işlem veya eylemleri sonucunda kamu kaynağında artışa engel veya eksilmeye neden olunmasıdır.
> a) İş, mal veya hizmet karşılığı olarak belirlenen tutardan fazla ödeme yapılması,
> b) Mal alınmadan, iş veya hizmet yaptırılmadan ödeme yapılması,
- *Eşleme sınırı:* Yalnız m.71/1 ve m.71/2 (a),(b). ERP tutar farkı veya kabul kaydının yokluğu kamu zararını kanıtlamaz. Fiilî teslim, hak sahibi, avans/mahsup, kusur, hukuka aykırılık, nedensellik ve gerçek kaynak kaybı ayrı delil gerektirir. Tahsil ve ceza hükümleri değerlendirilmez.
**Kaynak TR-5018-33** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.33 · birinci fıkra · Giderin gerçekleştirilmesi (doğrulama sonu: 2026-11-03)
> Madde 33- Bütçelerden bir giderin yapılabilmesi için iş, mal veya hizmetin belirlenmiş usul ve esaslara uygun olarak alındığının veya gerçekleştirildiğinin, görevlendirilmiş kişi veya komisyonlarca onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir. (Değişik son cümle: 22/12/2005-5436/10 md.) Giderlerin gerçekleştirilmesi; harcama yetkililerince belirlenen görevli tarafından düzenlenen ödeme emri belgesinin harcama yetkilisince imzalanması ve tutarın hak sahibine ödenmesiyle tamamlanır.
- *Eşleme sınırı:* Ödeme/teslim uyumsuzluğu inceleme işaretidir. Avans, özel ödeme usulü, kısmi kabul ve kurumun kanun kapsamı ayrıca incelenir.
**Kontrol soruları:**
- Q1: Ödeme usulü, tam kabul tutanağı ve yetkili onay
- Q2: Sipariş toplamına/kalemine göre kısmi kabul kapsamı
- Q3: Kamu zararı yorumu için kusur/ihmal, mevzuata aykırı fiil, nedensellik ve gerçek kamu kaynağı kaybının bağımsız delilleri

### Değerlendirilecek taslak

**Olgu özeti:** Sistem kayıtları, 2026-10-09 tarihinde 100 TRY tutarında bir ödemenin (UPLOAD-OVER-P-0-0) gerçekleştirildiğini göstermektedir. Ancak, bu ödemeye dayanak teşkil eden sipariş kaydı (UPLOAD-OVER) üzerinde, ödeme tarihine kadar olan süreci kapsayan olumlu bir kabul kaydı bulunmamaktadır.
**Bağlantı 1** (olgular: F3; kaynaklar: TR-5018-33): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, 5018 sayılı Kanun m.33 uyarınca bir giderin yapılabilmesi için mal veya hizmetin alındığının görevli kişilerce onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir; mevcut durumda ödeme tarihine kadar bir kabul kaydı bulunmaması bu usulün doğrulanması için inceleme gerektirmektedir.
**Bağlantı 2** (olgular: F3; kaynaklar: TR-5018-71): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, 5018 sayılı Kanun m.71/1 ve m.71/2 (a, b) uyarınca mal alınmadan veya hizmet yaptırılmadan ödeme yapılması kamu zararı teşkil edebilir; ödeme tarihine kadar olumlu bir kabul kaydının bulunmaması, ödemenin karşılıksız olup olmadığının tespiti açısından incelenmelidir.
**Seçilen kontrol soruları:** Q1, Q2, Q3

---

## EV-DA2199 · oturum 1 · sıra 8

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=synthetic_demo
**Kontrol:** `isolation_forest` · **İşlem tarihleri:** 2026-10-01, 2026-10-02, 2026-10-03, 2026-10-23, 2026-10-25
**Gözlem:** above_reference_calibration_quantile
**Olgular:**
- PF1: Model inceleme eşiği aşıldı = true
- PF2: ML sıra dışılık puanı; olasılık değildir · dört ondalık gösterim = 0.5733
- PF3: Ayrı kalibrasyon inceleme eşiği; hukuki sınır değildir · dört ondalık gösterim = 0.5702
- PF4: Süreçte gözlenen olay adetleri; tekrar tek başına hata değildir = {"acceptance":5,"invoice":5,"order":1,"settlement":10}
**Kayıtlar:**
- `2026-10-01 · order · amount=500.00, currency=TRY, date=2026-10-01, id=CURRENT-SLOW-REPEAT, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-0, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-2, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-4, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=CURRENT-SLOW-REPEAT-R-1, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=CURRENT-SLOW-REPEAT-R-3, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-0, invoice_no=CURRENT-SLOW-REPEAT-BILL-0, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-1, invoice_no=CURRENT-SLOW-REPEAT-BILL-1, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-2, invoice_no=CURRENT-SLOW-REPEAT-BILL-2, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-3, invoice_no=CURRENT-SLOW-REPEAT-BILL-3, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-4, invoice_no=CURRENT-SLOW-REPEAT-BILL-4, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-0-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-0-0, invoice_id=CURRENT-SLOW-REPEAT-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-0-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-0-1, invoice_id=CURRENT-SLOW-REPEAT-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-1-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-1-0, invoice_id=CURRENT-SLOW-REPEAT-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-1-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-1-1, invoice_id=CURRENT-SLOW-REPEAT-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-2-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-2-0, invoice_id=CURRENT-SLOW-REPEAT-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-2-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-2-1, invoice_id=CURRENT-SLOW-REPEAT-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-3-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-3-0, invoice_id=CURRENT-SLOW-REPEAT-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-3-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-3-1, invoice_id=CURRENT-SLOW-REPEAT-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-4-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-4-0, invoice_id=CURRENT-SLOW-REPEAT-INV-4, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-4-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-4-1, invoice_id=CURRENT-SLOW-REPEAT-INV-4, kind=settlement, status=completed`
**Kontrol soruları:**
- Q1: ERP kayıt tarihleri fiilî işlem tarihleriyle ve asıl belgelerle eşleşiyor mu?
- Q2: Kısmi kabul, taksit, avans, aktarım gecikmesi veya farklı belge bağlantısı gözlemi açıklıyor mu?
- Q3: Bildirilen iş akışı ve kayıt geçmişinin tamlığı asıl belgelerle doğrulandı mı?
- Q4: Kurum, işlem rejimi ve ilgili hükmün bütün koşulları ayrıca doğrulandı mı?

### Değerlendirilecek taslak

**Olgu özeti:** Süreç kayıtları, 2026-10-01 tarihindeki bir siparişin ardından 2026-10-02 ve 2026-10-03 tarihlerinde 5 adet kabul işlemi, 2026-10-23 tarihinde 5 adet fatura işlemi ve 2026-10-25 tarihinde 10 adet ödeme işlemi gerçekleştirildiğini göstermektedir. Hesaplanan ölçümler; siparişten kabul süresinin 1 gün, siparişten fatura süresinin 22 gün ve siparişten ödeme süresinin 24 gün olduğunu ortaya koymaktadır. ML sıra dışılık puanı 0.5733 olarak hesaplanmış ve bu değer 0.5702 olan inceleme eşiğini aşmıştır.
*Bu taslak yalnız olgusal açıklamadır; hukuki bağlantı kurulmamıştır.*
**Seçilen kontrol soruları:** Q1, Q2, Q3, Q4

---

## EV-405E93 · oturum 1 · sıra 9

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=synthetic_demo
**Kontrol:** `reference_wait` · **İşlem tarihleri:** 2026-10-01, 2026-10-02, 2026-10-03, 2026-10-23, 2026-10-25
**Gözlem:** above_reference_edge_wait_quantile
**Olgular:**
- PF1: Gözlenen adımlar arası takvim günü = 20
- PF2: Başlangıç olayı = acceptance
- PF3: Geçmiş bekleme niceliği; hukuki süre değildir = 3
- PF4: Sonraki olay = invoice
- PF5: Süreçte gözlenen olay adetleri; tekrar tek başına hata değildir = {"acceptance":5,"invoice":5,"order":1,"settlement":10}
**Kayıtlar:**
- `2026-10-01 · order · amount=500.00, currency=TRY, date=2026-10-01, id=CURRENT-SLOW-REPEAT, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-0, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-2, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-4, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=CURRENT-SLOW-REPEAT-R-1, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=CURRENT-SLOW-REPEAT-R-3, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-0, invoice_no=CURRENT-SLOW-REPEAT-BILL-0, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-1, invoice_no=CURRENT-SLOW-REPEAT-BILL-1, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-2, invoice_no=CURRENT-SLOW-REPEAT-BILL-2, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-3, invoice_no=CURRENT-SLOW-REPEAT-BILL-3, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-4, invoice_no=CURRENT-SLOW-REPEAT-BILL-4, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-0-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-0-0, invoice_id=CURRENT-SLOW-REPEAT-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-0-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-0-1, invoice_id=CURRENT-SLOW-REPEAT-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-1-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-1-0, invoice_id=CURRENT-SLOW-REPEAT-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-1-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-1-1, invoice_id=CURRENT-SLOW-REPEAT-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-2-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-2-0, invoice_id=CURRENT-SLOW-REPEAT-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-2-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-2-1, invoice_id=CURRENT-SLOW-REPEAT-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-3-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-3-0, invoice_id=CURRENT-SLOW-REPEAT-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-3-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-3-1, invoice_id=CURRENT-SLOW-REPEAT-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-4-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-4-0, invoice_id=CURRENT-SLOW-REPEAT-INV-4, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-4-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-4-1, invoice_id=CURRENT-SLOW-REPEAT-INV-4, kind=settlement, status=completed`
**Kontrol soruları:**
- Q1: ERP kayıt tarihleri fiilî işlem tarihleriyle ve asıl belgelerle eşleşiyor mu?
- Q2: Kısmi kabul, taksit, avans, aktarım gecikmesi veya farklı belge bağlantısı gözlemi açıklıyor mu?
- Q3: Bildirilen iş akışı ve kayıt geçmişinin tamlığı asıl belgelerle doğrulandı mı?
- Q4: Kurum, işlem rejimi ve ilgili hükmün bütün koşulları ayrıca doğrulandı mı?

### Değerlendirilecek taslak

**Olgu özeti:** Süreç kayıtları, kabul (acceptance) aşamasından fatura (invoice) aşamasına geçişte 20 günlük bir takvim süresi gözlemlendiğini göstermektedir. Bu süre, sistemdeki 3 günlük referans bekleme niceliğinin üzerindedir.
*Bu taslak yalnız olgusal açıklamadır; hukuki bağlantı kurulmamıştır.*
**Seçilen kontrol soruları:** Q1, Q2, Q3, Q4

---

## EV-E570EA · oturum 1 · sıra 10

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-10-31, data_origin=synthetic_demo
**Kontrol:** `line_quantity` · **İşlem tarihleri:** -
**Gözlem:** Toplam fatura miktarı sipariş miktarını aşıyor.
**Olgular:**
- F3: Net fatura miktarı = 12 adet
- F4: Sipariş miktarı = 10 adet
**Kayıtlar:**
- `I1 · invoices · id=i, supplier_id=s, invoice_no=DEMO-1, date=2026-10-02, amount=144, currency=TRY, order_id=o, status=issued`
- `O1 · orders · id=o, supplier_id=s, date=2026-10-01, amount=100, currency=TRY, method=open, status=active, procurement_documents_complete=False, medical_conditions_recorded=False`
- `OL1 · order_lines · id=ol, product_id=DEMO-PRODUCT, unit=adet, quantity=10, unit_price=10, currency=TRY, price_basis=excluding_vat, order_id=o, agreement_reference=DEMO-CONTRACT-1`
- `IL1 · invoice_lines · id=il, order_line_id=ol, product_id=DEMO-PRODUCT, unit=adet, quantity=12, unit_price=12, currency=TRY, price_basis=excluding_vat, invoice_id=i, kind=charge`
**Kontrol soruları:**
- Q1: Hüküm koşulları ve kayıt bağlantıları asıl belgelerle doğrulanmalı.

### Sistem çekimser kaldı

**Gerekçe:** Bulgunun işlem türü (ör. satır fiyat/miktar) için tanımlı mevzuat bağlantısı yok.

---

## EV-96BAF8 · oturum 1 · sıra 11

**Bağlam:** institution_type=public_entity, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=user_supplied
**Kontrol:** `reference_wait` · **İşlem tarihleri:** 2026-10-01, 2026-10-02, 2026-10-03, 2026-10-23, 2026-10-25
**Gözlem:** above_reference_edge_wait_quantile
**Olgular:**
- PF1: Gözlenen adımlar arası takvim günü = 20
- PF2: Başlangıç olayı = acceptance
- PF3: Geçmiş bekleme niceliği; hukuki süre değildir = 3
- PF4: Sonraki olay = invoice
- PF5: Süreçte gözlenen olay adetleri; tekrar tek başına hata değildir = {"acceptance":5,"invoice":5,"order":1,"settlement":10}
**Kayıtlar:**
- `2026-10-01 · order · amount=500, currency=TRY, date=2026-10-01, id=UPLOAD-LONG, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-0, order_id=UPLOAD-LONG`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-2, order_id=UPLOAD-LONG`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-4, order_id=UPLOAD-LONG`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=UPLOAD-LONG-R-1, order_id=UPLOAD-LONG`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=UPLOAD-LONG-R-3, order_id=UPLOAD-LONG`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-0, invoice_no=UPLOAD-LONG-BELGE-0, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-1, invoice_no=UPLOAD-LONG-BELGE-1, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-2, invoice_no=UPLOAD-LONG-BELGE-2, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-3, invoice_no=UPLOAD-LONG-BELGE-3, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-4, invoice_no=UPLOAD-LONG-BELGE-4, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-0-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-0-0, invoice_id=UPLOAD-LONG-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-0-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-0-1, invoice_id=UPLOAD-LONG-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-1-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-1-0, invoice_id=UPLOAD-LONG-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-1-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-1-1, invoice_id=UPLOAD-LONG-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-2-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-2-0, invoice_id=UPLOAD-LONG-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-2-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-2-1, invoice_id=UPLOAD-LONG-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-3-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-3-0, invoice_id=UPLOAD-LONG-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-3-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-3-1, invoice_id=UPLOAD-LONG-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-4-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-4-0, invoice_id=UPLOAD-LONG-INV-4, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-4-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-4-1, invoice_id=UPLOAD-LONG-INV-4, kind=settlement, status=completed`
**Kontrol soruları:**
- Q1: ERP kayıt tarihleri fiilî işlem tarihleriyle ve asıl belgelerle eşleşiyor mu?
- Q2: Kısmi kabul, taksit, avans, aktarım gecikmesi veya farklı belge bağlantısı gözlemi açıklıyor mu?
- Q3: Bildirilen iş akışı ve kayıt geçmişinin tamlığı asıl belgelerle doğrulandı mı?
- Q4: Kurum, işlem rejimi ve ilgili hükmün bütün koşulları ayrıca doğrulandı mı?

### Değerlendirilecek taslak

**Olgu özeti:** Süreç analizi sonucunda, kabul (acceptance) aşamasından fatura (invoice) aşamasına geçişte 20 takvim günü süren bir bekleme süresi gözlemlenmiştir. Bu süre, sistemdeki geçmiş bekleme niceliği olan 3 günlük referans değerinin üzerindedir.
*Bu taslak yalnız olgusal açıklamadır; hukuki bağlantı kurulmamıştır.*
**Seçilen kontrol soruları:** Q1, Q2, Q3, Q4

---

## EV-1BA9AE · oturum 1 · sıra 12

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-10-31, data_origin=synthetic_demo
**Kontrol:** `approval_research_sequence` · **İşlem tarihleri:** 2026-10-08, 2026-10-09, 2026-10-10
**Gözlem:** Piyasa fiyat araştırması tarihi onay tarihinden önce görünüyor; belge sırası incelenmeli.
**Olgular:**
- F1: Onay tarihi = 2026-10-09
- F2: Piyasa fiyat araştırması tarihi = 2026-10-08
- F3: Onay referansı = var
- F4: Piyasa fiyat araştırması referansı = var
**Kayıtlar:**
- `O1 · orders · amount=12000.00, approval_date=2026-10-09, approval_reference=DEMO-APPROVAL-1, currency=TRY, date=2026-10-10, direct_22d_branch=monetary, id=ORDER-1, limit_basis_reference=DEMO: standart limit ve KDV hariç tutar incelemesi, limit_location=metropolitan, limit_location_reference=DEMO: adına alım yapılan idare büyükşehir sınırında, market_research_date=2026-10-08, market_research_reference=DEMO-RESEARCH-1, medical_conditions_recorded=False, method=direct_22d, need_id=NEED-DEMO, procurement_documents_complete=True, special_limit_review=standard, status=active, supplier_id=SUPPLIER-DEMO, vat_basis=excluding_vat`
**Kaynak TR-DT-4** — Doğrudan Temin Yöntemiyle Yapılacak Alımlara İlişkin Tebliğ m.4 · Onay ve piyasa fiyat araştırması belgeleri (doğrulama sonu: 2026-11-01)
> (2) Alımlar için onay belgesi düzenlenmesi, onayı takiben harcama yetkilisince görevlendirilen kişi veya kişiler tarafından piyasada fiyat araştırması yapılması ve buna ilişkin belgelerin dayanakları ile birlikte onay belgesine eklenmesi zorunludur.
- *Sistemin bulgu bağlantısı:* Onay belgesi düzenlenmesi ve ardından piyasa fiyat araştırması yapılması, bildirilen belge tarih sırasıyla karşılaştırılır. Aynı gün kayıtlarında saat olmadan sıra belirlenemez; asıl belgeler gerekir.
- *Eşleme sınırı:* Yalnız m.4/2. Referansların varlığı içerik ve zaman sırasını kanıtlamaz. Üç teklif veya her alımda zorunlu ilan şartı üretilmez.
**Kontrol soruları:**
- Q1: Asıl onay belgesi ve piyasa fiyat araştırması dayanakları

### Değerlendirilecek taslak

**Olgu özeti:** Kayıtlara göre, piyasa fiyat araştırması tarihi 2026-10-08 olarak görülürken, onay tarihi 2026-10-09 olarak kaydedilmiştir. Bu durum, piyasa fiyat araştırmasının onay tarihinden önce gerçekleştirildiğini göstermektedir.
**Bağlantı 1** (olgular: F1, F2; kaynaklar: TR-DT-4): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, onay belgesinin düzenlenmesini takiben piyasa fiyat araştırmasının yapılması ve belgelerin onay belgesine eklenmesi zorunluluğu kapsamında, kayıtlı tarihlerin kronolojik sırası ve asıl belgelerdeki zaman damgaları incelenmelidir.
**Seçilen kontrol soruları:** Q1

---

## EV-07CA6B · oturum 1 · sıra 13

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-10-31, data_origin=synthetic_demo
**Kontrol:** `payment_repeat` · **İşlem tarihleri:** 2026-10-12, 2026-10-15, 2026-10-16
**Gözlem:** Ayrı banka referanslı birden çok ödemenin toplamı bağlı fatura tutarını aşıyor.
**Olgular:**
- F2: Tamamlanmış ayrı banka işlemlerinin toplamı = 24000.00 TRY
- F3: Bağlı faturanın toplamı = 12000.00 TRY
**Kayıtlar:**
- `I1 · invoices · amount=12000.00, currency=TRY, date=2026-10-12, id=INV-1, invoice_no=DEMO20260001, order_id=ORDER-1, status=issued, supplier_id=SUPPLIER-DEMO`
- `P1 · payments · amount=12000.00, bank_reference=BANK-DEMO-1, currency=TRY, date=2026-10-15, id=PAY-1, invoice_id=INV-1, kind=settlement, status=completed`
- `P2 · payments · amount=12000.00, bank_reference=BANK-DEMO-2, currency=TRY, date=2026-10-16, id=PAY-2, invoice_id=INV-1, kind=settlement, status=completed`
**Kaynak TR-5018-71** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.71 · birinci fıkra ve ikinci fıkra (a), (b) · Kamu zararı koşulları · fazla veya karşılıksız ödeme (doğrulama sonu: 2026-11-03)
> Kamu zararı; kamu görevlilerinin kasıt, kusur veya ihmallerinden kaynaklanan mevzuata aykırı karar, işlem veya eylemleri sonucunda kamu kaynağında artışa engel veya eksilmeye neden olunmasıdır.
> a) İş, mal veya hizmet karşılığı olarak belirlenen tutardan fazla ödeme yapılması,
> b) Mal alınmadan, iş veya hizmet yaptırılmadan ödeme yapılması,
- *Eşleme sınırı:* Yalnız m.71/1 ve m.71/2 (a),(b). ERP tutar farkı veya kabul kaydının yokluğu kamu zararını kanıtlamaz. Fiilî teslim, hak sahibi, avans/mahsup, kusur, hukuka aykırılık, nedensellik ve gerçek kaynak kaybı ayrı delil gerektirir. Tahsil ve ceza hükümleri değerlendirilmez.
**Kaynak TR-5018-33** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.33 · birinci fıkra · Giderin gerçekleştirilmesi (doğrulama sonu: 2026-11-03)
> Madde 33- Bütçelerden bir giderin yapılabilmesi için iş, mal veya hizmetin belirlenmiş usul ve esaslara uygun olarak alındığının veya gerçekleştirildiğinin, görevlendirilmiş kişi veya komisyonlarca onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir. (Değişik son cümle: 22/12/2005-5436/10 md.) Giderlerin gerçekleştirilmesi; harcama yetkililerince belirlenen görevli tarafından düzenlenen ödeme emri belgesinin harcama yetkilisince imzalanması ve tutarın hak sahibine ödenmesiyle tamamlanır.
- *Eşleme sınırı:* Ödeme/teslim uyumsuzluğu inceleme işaretidir. Avans, özel ödeme usulü, kısmi kabul ve kurumun kanun kapsamı ayrıca incelenir.
**Kontrol soruları:**
- Q1: Avans, iade, mahsup, diğer faturalara dağıtım ve hak sahibi doğrulaması
- Q2: Kamu zararı yorumu için kusur/ihmal, mevzuata aykırı fiil, nedensellik ve gerçek kamu kaynağı kaybının bağımsız delilleri

### Değerlendirilecek taslak

**Olgu özeti:** Ayrı banka referanslarına sahip birden çok ödemenin toplamı (24.000,00 TRY), bağlı olduğu faturanın toplam tutarını (12.000,00 TRY) aşmaktadır.
**Bağlantı 1** (olgular: F2, F3; kaynaklar: TR-5018-71): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, ödeme tutarının mal veya hizmet karşılığında belirlenen tutardan fazla olması kamu zararı kapsamında değerlendirilebilir; ancak bu durumun avans, mahsup veya farklı yükümlülüklere ait dağıtım olup olmadığı ve gerçek bir kamu kaynağı kaybı oluşup oluşmadığı somut belgelerle doğrulanmalıdır.
**Bağlantı 2** (olgular: F2, F3; kaynaklar: TR-5018-33): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, giderin gerçekleştirilmesi için işin usulüne uygun alındığının onaylanması ve ödeme emri belgesinin hak sahibine ödenmesiyle tamamlandığının teyit edilmesi gerekir; mevcut ödeme fazlalığı bu sürecin usulüne uygunluğu açısından incelenmelidir.
**Seçilen kontrol soruları:** Q1, Q2

---

## EV-EDDFEF · oturum 1 · sıra 14

**Bağlam:** institution_type=private_hospital, procurement_scope=exempt, budget_scope=exempt, audit_date=2026-10-31, data_origin=synthetic_demo
**Kontrol:** `acceptance_before_payment` · **İşlem tarihleri:** 2026-10-16
**Gözlem:** Tam olduğu bildirilen belgelerde ödeme tarihine kadar olumlu kabul kaydı bulunmuyor.
**Olgular:**
- F5: Kabul belgesiyle eşleştirilecek ödeme tarihi = 2026-10-16
**Kayıtlar:**
- `I1 · invoices · id=INV-1, supplier_id=SUPPLIER-DEMO, invoice_no=DEMO20260001, date=2026-10-12, amount=12000.00, currency=TRY, order_id=ORDER-1, status=issued`
- `P2 · payments · id=PAY-2, invoice_id=INV-1, date=2026-10-16, amount=12000.00, currency=TRY, bank_reference=BANK-DEMO-2, status=completed, kind=settlement`
- `O1 · orders · id=ORDER-1, supplier_id=SUPPLIER-DEMO, date=2026-10-10, amount=12000.00, currency=TRY, need_id=NEED-DEMO, method=direct_22d, status=active, vat_basis=excluding_vat, limit_location=metropolitan, limit_location_reference=DEMO: adına alım yapılan idare büyükşehir sınırında, direct_22d_branch=monetary, special_limit_review=standard, limit_basis_reference=DEMO: standart limit ve KDV hariç tutar incelemesi, approval_reference=DEMO-APPROVAL-1, market_research_reference=DEMO-RESEARCH-1, procurement_documents_complete=True, medical_conditions_recorded=False`
**Kontrol soruları:**
- Q1: Ödeme usulü, tam kabul tutanağı ve yetkili onay
- Q2: Sipariş toplamına/kalemine göre kısmi kabul kapsamı
- Q3: Kamu zararı yorumu için kusur/ihmal, mevzuata aykırı fiil, nedensellik ve gerçek kamu kaynağı kaybının bağımsız delilleri

### Sistem çekimser kaldı

**Gerekçe:** Kurum/işlem/tarih için doğrulanmış ve bu bulguya bağlanmış mevzuat kaynağı bulunamadı.

---

## EV-4ACB0E · oturum 1 · sıra 15

**Bağlam:** institution_type=public_entity, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=user_supplied
**Kontrol:** `isolation_forest` · **İşlem tarihleri:** 2026-10-01, 2026-10-02, 2026-10-03, 2026-10-23, 2026-10-25
**Gözlem:** above_reference_calibration_quantile
**Olgular:**
- PF1: Model inceleme eşiği aşıldı = true
- PF2: ML sıra dışılık puanı; olasılık değildir · dört ondalık gösterim = 0.5733
- PF3: Ayrı kalibrasyon inceleme eşiği; hukuki sınır değildir · dört ondalık gösterim = 0.5702
- PF4: Süreçte gözlenen olay adetleri; tekrar tek başına hata değildir = {"acceptance":5,"invoice":5,"order":1,"settlement":10}
**Kayıtlar:**
- `2026-10-01 · order · amount=500, currency=TRY, date=2026-10-01, id=UPLOAD-LONG, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-0, order_id=UPLOAD-LONG`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-2, order_id=UPLOAD-LONG`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-4, order_id=UPLOAD-LONG`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=UPLOAD-LONG-R-1, order_id=UPLOAD-LONG`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=UPLOAD-LONG-R-3, order_id=UPLOAD-LONG`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-0, invoice_no=UPLOAD-LONG-BELGE-0, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-1, invoice_no=UPLOAD-LONG-BELGE-1, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-2, invoice_no=UPLOAD-LONG-BELGE-2, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-3, invoice_no=UPLOAD-LONG-BELGE-3, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-4, invoice_no=UPLOAD-LONG-BELGE-4, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-0-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-0-0, invoice_id=UPLOAD-LONG-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-0-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-0-1, invoice_id=UPLOAD-LONG-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-1-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-1-0, invoice_id=UPLOAD-LONG-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-1-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-1-1, invoice_id=UPLOAD-LONG-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-2-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-2-0, invoice_id=UPLOAD-LONG-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-2-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-2-1, invoice_id=UPLOAD-LONG-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-3-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-3-0, invoice_id=UPLOAD-LONG-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-3-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-3-1, invoice_id=UPLOAD-LONG-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-4-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-4-0, invoice_id=UPLOAD-LONG-INV-4, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-4-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-4-1, invoice_id=UPLOAD-LONG-INV-4, kind=settlement, status=completed`
**Kontrol soruları:**
- Q1: ERP kayıt tarihleri fiilî işlem tarihleriyle ve asıl belgelerle eşleşiyor mu?
- Q2: Kısmi kabul, taksit, avans, aktarım gecikmesi veya farklı belge bağlantısı gözlemi açıklıyor mu?
- Q3: Bildirilen iş akışı ve kayıt geçmişinin tamlığı asıl belgelerle doğrulandı mı?
- Q4: Kurum, işlem rejimi ve ilgili hükmün bütün koşulları ayrıca doğrulandı mı?

### Değerlendirilecek taslak

**Olgu özeti:** Süreç kapsamında 1 adet sipariş (order), 5 adet kabul (acceptance), 5 adet fatura (invoice) ve 10 adet ödeme (settlement) kaydı tespit edilmiştir. ML sıra dışılık puanı 0.5733 olarak hesaplanmış ve bu değer 0.5702 olan kalibrasyon inceleme eşiğini aşmıştır.
*Bu taslak yalnız olgusal açıklamadır; hukuki bağlantı kurulmamıştır.*
**Seçilen kontrol soruları:** Q1, Q2, Q3, Q4

---

## EV-0D27AC · oturum 1 · sıra 16

**Bağlam:** institution_type=public_hospital, procurement_scope=unknown, budget_scope=unknown, audit_date=2026-10-31, data_origin=synthetic_demo
**Kontrol:** `payment_repeat` · **İşlem tarihleri:** 2026-10-15
**Gözlem:** Ödeme kayıtlarından güvenilir tekrar ödeme kararı verilemiyor.
**Olgular:**
- F1: Mutabakat bekleyen tamamlanmış ödeme kayıt sayısı = 1
**Kayıtlar:**
- `P1 · payments · id=PAY-1, invoice_id=INV-1, date=2026-10-15, amount=12000.00, currency=TRY, status=completed, kind=settlement`
**Kontrol soruları:**
- Q1: Her tamamlanmış ödeme için banka işlem referansı
- Q2: Kamu zararı yorumu için kusur/ihmal, mevzuata aykırı fiil, nedensellik ve gerçek kamu kaynağı kaybının bağımsız delilleri

### Sistem çekimser kaldı

**Gerekçe:** Kurum/işlem/tarih için doğrulanmış ve bu bulguya bağlanmış mevzuat kaynağı bulunamadı.

---

## EV-9A1D9F · oturum 1 · sıra 17

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=synthetic_demo
**Kontrol:** `reference_wait` · **İşlem tarihleri:** 2026-10-01, 2026-10-02, 2026-10-03, 2026-10-23, 2026-10-25
**Gözlem:** above_reference_edge_wait_quantile
**Olgular:**
- PF1: Gözlenen adımlar arası takvim günü = 20
- PF2: Başlangıç olayı = acceptance
- PF3: Geçmiş bekleme niceliği; hukuki süre değildir = 3
- PF4: Sonraki olay = invoice
- PF5: Süreçte gözlenen olay adetleri; tekrar tek başına hata değildir = {"acceptance":5,"invoice":5,"order":1,"settlement":10}
**Kayıtlar:**
- `2026-10-01 · order · amount=500.00, currency=TRY, date=2026-10-01, id=CURRENT-SLOW-REPEAT, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-0, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-2, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-4, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=CURRENT-SLOW-REPEAT-R-1, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=CURRENT-SLOW-REPEAT-R-3, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-0, invoice_no=CURRENT-SLOW-REPEAT-BILL-0, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-1, invoice_no=CURRENT-SLOW-REPEAT-BILL-1, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-2, invoice_no=CURRENT-SLOW-REPEAT-BILL-2, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-3, invoice_no=CURRENT-SLOW-REPEAT-BILL-3, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-4, invoice_no=CURRENT-SLOW-REPEAT-BILL-4, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-0-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-0-0, invoice_id=CURRENT-SLOW-REPEAT-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-0-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-0-1, invoice_id=CURRENT-SLOW-REPEAT-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-1-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-1-0, invoice_id=CURRENT-SLOW-REPEAT-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-1-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-1-1, invoice_id=CURRENT-SLOW-REPEAT-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-2-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-2-0, invoice_id=CURRENT-SLOW-REPEAT-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-2-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-2-1, invoice_id=CURRENT-SLOW-REPEAT-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-3-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-3-0, invoice_id=CURRENT-SLOW-REPEAT-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-3-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-3-1, invoice_id=CURRENT-SLOW-REPEAT-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-4-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-4-0, invoice_id=CURRENT-SLOW-REPEAT-INV-4, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-4-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-4-1, invoice_id=CURRENT-SLOW-REPEAT-INV-4, kind=settlement, status=completed`
**Kontrol soruları:**
- Q1: ERP kayıt tarihleri fiilî işlem tarihleriyle ve asıl belgelerle eşleşiyor mu?
- Q2: Kısmi kabul, taksit, avans, aktarım gecikmesi veya farklı belge bağlantısı gözlemi açıklıyor mu?
- Q3: Bildirilen iş akışı ve kayıt geçmişinin tamlığı asıl belgelerle doğrulandı mı?
- Q4: Kurum, işlem rejimi ve ilgili hükmün bütün koşulları ayrıca doğrulandı mı?

### Değerlendirilecek taslak

**Olgu özeti:** Süreç analizi sonucunda, kabul (acceptance) aşamasından fatura (invoice) aşamasına geçişte 20 günlük bir takvim süresi gözlemlenmiştir. Bu süre, süreçteki referans bekleme niceliği olan 3 günün üzerindedir. İlgili süreçte toplam 5 kabul ve 5 fatura işlemi kaydedilmiştir.
*Bu taslak yalnız olgusal açıklamadır; hukuki bağlantı kurulmamıştır.*
**Seçilen kontrol soruları:** Q1, Q2, Q3, Q4

---

## EV-33AFF9 · oturum 1 · sıra 18

**Bağlam:** institution_type=public_entity, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=user_supplied
**Kontrol:** `reference_wait` · **İşlem tarihleri:** 2026-10-01, 2026-10-02, 2026-10-03, 2026-10-23, 2026-10-25
**Gözlem:** above_reference_edge_wait_quantile
**Olgular:**
- PF1: Gözlenen adımlar arası takvim günü = 20
- PF2: Başlangıç olayı = acceptance
- PF3: Geçmiş bekleme niceliği; hukuki süre değildir = 3
- PF4: Sonraki olay = invoice
- PF5: Süreçte gözlenen olay adetleri; tekrar tek başına hata değildir = {"acceptance":5,"invoice":5,"order":1,"settlement":10}
**Kayıtlar:**
- `2026-10-01 · order · amount=500, currency=TRY, date=2026-10-01, id=UPLOAD-LONG, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-0, order_id=UPLOAD-LONG`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-2, order_id=UPLOAD-LONG`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-4, order_id=UPLOAD-LONG`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=UPLOAD-LONG-R-1, order_id=UPLOAD-LONG`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=UPLOAD-LONG-R-3, order_id=UPLOAD-LONG`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-0, invoice_no=UPLOAD-LONG-BELGE-0, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-1, invoice_no=UPLOAD-LONG-BELGE-1, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-2, invoice_no=UPLOAD-LONG-BELGE-2, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-3, invoice_no=UPLOAD-LONG-BELGE-3, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-4, invoice_no=UPLOAD-LONG-BELGE-4, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-0-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-0-0, invoice_id=UPLOAD-LONG-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-0-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-0-1, invoice_id=UPLOAD-LONG-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-1-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-1-0, invoice_id=UPLOAD-LONG-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-1-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-1-1, invoice_id=UPLOAD-LONG-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-2-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-2-0, invoice_id=UPLOAD-LONG-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-2-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-2-1, invoice_id=UPLOAD-LONG-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-3-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-3-0, invoice_id=UPLOAD-LONG-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-3-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-3-1, invoice_id=UPLOAD-LONG-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-4-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-4-0, invoice_id=UPLOAD-LONG-INV-4, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-4-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-4-1, invoice_id=UPLOAD-LONG-INV-4, kind=settlement, status=completed`
**Kontrol soruları:**
- Q1: ERP kayıt tarihleri fiilî işlem tarihleriyle ve asıl belgelerle eşleşiyor mu?
- Q2: Kısmi kabul, taksit, avans, aktarım gecikmesi veya farklı belge bağlantısı gözlemi açıklıyor mu?
- Q3: Bildirilen iş akışı ve kayıt geçmişinin tamlığı asıl belgelerle doğrulandı mı?
- Q4: Kurum, işlem rejimi ve ilgili hükmün bütün koşulları ayrıca doğrulandı mı?

### Değerlendirilecek taslak

**Olgu özeti:** Süreç analizi sonucunda, kabul (acceptance) aşamasından fatura (invoice) aşamasına geçiş süresinin 20 gün olduğu tespit edilmiştir. Bu süre, sistemdeki geçmiş bekleme niceliği olan 3 günlük referans değerinin üzerindedir.
*Bu taslak yalnız olgusal açıklamadır; hukuki bağlantı kurulmamıştır.*
**Seçilen kontrol soruları:** Q1, Q2, Q3, Q4

---

## EV-4C6996 · oturum 1 · sıra 20

**Bağlam:** institution_type=public_entity, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=user_supplied
**Kontrol:** `payment_repeat` · **İşlem tarihleri:** 2026-10-07, 2026-10-09
**Gözlem:** Ayrı banka referanslı birden çok ödemenin toplamı bağlı fatura tutarını aşıyor.
**Olgular:**
- F1: Tamamlanmış ayrı banka işlemlerinin toplamı = 200.00 TRY
- F2: Bağlı faturanın toplamı = 100.00 TRY
**Kayıtlar:**
- `I7 · invoices · amount=100, currency=TRY, date=2026-10-07, id=UPLOAD-OVER-INV-0, invoice_no=UPLOAD-OVER-BELGE-0, order_id=UPLOAD-OVER, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `P12 · payments · amount=100, bank_reference=UPLOAD-OVER-BANK-0-0, currency=TRY, date=2026-10-09, id=UPLOAD-OVER-P-0-0, invoice_id=UPLOAD-OVER-INV-0, kind=settlement, status=completed`
- `P13 · payments · amount=100, bank_reference=UPLOAD-OVER-EXTRA-BANK, currency=TRY, date=2026-10-09, id=UPLOAD-OVER-EXTRA, invoice_id=UPLOAD-OVER-INV-0, kind=settlement, status=completed`
**Kaynak TR-5018-71** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.71 · birinci fıkra ve ikinci fıkra (a), (b) · Kamu zararı koşulları · fazla veya karşılıksız ödeme (doğrulama sonu: 2026-11-03)
> Kamu zararı; kamu görevlilerinin kasıt, kusur veya ihmallerinden kaynaklanan mevzuata aykırı karar, işlem veya eylemleri sonucunda kamu kaynağında artışa engel veya eksilmeye neden olunmasıdır.
> a) İş, mal veya hizmet karşılığı olarak belirlenen tutardan fazla ödeme yapılması,
> b) Mal alınmadan, iş veya hizmet yaptırılmadan ödeme yapılması,
- *Eşleme sınırı:* Yalnız m.71/1 ve m.71/2 (a),(b). ERP tutar farkı veya kabul kaydının yokluğu kamu zararını kanıtlamaz. Fiilî teslim, hak sahibi, avans/mahsup, kusur, hukuka aykırılık, nedensellik ve gerçek kaynak kaybı ayrı delil gerektirir. Tahsil ve ceza hükümleri değerlendirilmez.
**Kaynak TR-5018-33** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.33 · birinci fıkra · Giderin gerçekleştirilmesi (doğrulama sonu: 2026-11-03)
> Madde 33- Bütçelerden bir giderin yapılabilmesi için iş, mal veya hizmetin belirlenmiş usul ve esaslara uygun olarak alındığının veya gerçekleştirildiğinin, görevlendirilmiş kişi veya komisyonlarca onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir. (Değişik son cümle: 22/12/2005-5436/10 md.) Giderlerin gerçekleştirilmesi; harcama yetkililerince belirlenen görevli tarafından düzenlenen ödeme emri belgesinin harcama yetkilisince imzalanması ve tutarın hak sahibine ödenmesiyle tamamlanır.
- *Eşleme sınırı:* Ödeme/teslim uyumsuzluğu inceleme işaretidir. Avans, özel ödeme usulü, kısmi kabul ve kurumun kanun kapsamı ayrıca incelenir.
**Kontrol soruları:**
- Q1: Avans, iade, mahsup, diğer faturalara dağıtım ve hak sahibi doğrulaması
- Q2: Kamu zararı yorumu için kusur/ihmal, mevzuata aykırı fiil, nedensellik ve gerçek kamu kaynağı kaybının bağımsız delilleri

### Değerlendirilecek taslak

**Olgu özeti:** Ayrı banka referanslarına sahip birden çok ödemenin toplamı (200.00 TRY), bağlı faturanın toplam tutarını (100.00 TRY) aşmaktadır.
**Bağlantı 1** (olgular: F1, F2; kaynaklar: TR-5018-71): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, iş, mal veya hizmet karşılığı olarak belirlenen tutardan fazla ödeme yapılması kamu zararı kapsamında değerlendirilebilir; ancak bu durumun somut olayda gerçekleştiği, ödemelerin avans, mahsup veya farklı yükümlülüklere ait dağıtımlar olup olmadığı ve gerçek bir kamu kaynağı kaybı oluşup oluşmadığı ayrıca doğrulanmalıdır.
**Bağlantı 2** (olgular: F1, F2; kaynaklar: TR-5018-33): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, bir giderin yapılabilmesi için iş, mal veya hizmetin usulüne uygun alındığının onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir; ödemelerin faturadaki tutarla uyumsuzluğu, bu belgelerin ve onay süreçlerinin doğruluğunun incelenmesi gerektiğini gösterir.
**Seçilen kontrol soruları:** Q1, Q2

---

## EV-B3AFF5 · oturum 1 · sıra 21

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-10-31, data_origin=synthetic_demo
**Kontrol:** `medical_22f_basis` · **İşlem tarihleri:** 2026-10-10
**Gözlem:** bildirilen gerekçe ve ürün grubu eşleşmiyor; alternatif bent ve asıl belge incelenmeli
**Olgular:**
- F1: Tıbbi ürün grubu = Tıbbi cihaz
- F2: 22/f gerekçesi = Acil durumda kullanılacak ürün
- F3: Gerekçe referansı = var
**Kayıtlar:**
- `O1 · orders · amount=12000.00, approval_date=2026-10-08, approval_reference=DEMO-APPROVAL-1, currency=TRY, date=2026-10-10, direct_22d_branch=monetary, id=ORDER-1, limit_basis_reference=DEMO: standart limit ve KDV hariç tutar incelemesi, limit_location=metropolitan, limit_location_reference=DEMO: adına alım yapılan idare büyükşehir sınırında, market_research_date=2026-10-09, market_research_reference=DEMO-RESEARCH-1, medical_22f_reason=emergency, medical_category=device, medical_conditions_recorded=False, medical_reason_reference=DEMO: bildirilen ihtiyaç açıklaması, method=direct_22f, need_id=NEED-DEMO, procurement_documents_complete=True, special_limit_review=standard, status=active, supplier_id=SUPPLIER-DEMO, vat_basis=excluding_vat`
**Kaynak TR-4734-22F** — 4734 sayılı Kamu İhale Kanunu m.22 · birinci fıkra (f) · 22/f tıbbi alım gerekçesi (doğrulama sonu: 2026-11-01)
> f) (Değişik: 20/11/2008-5812/8 md.) Özelliğinden ve belli süre içinde kullanılma zorunluluğundan dolayı stoklanması ekonomik olmayan veya acil durumlarda kullanılacak olan ilaç, aşı, serum, anti-serum, kan ve kan ürünleri ile ortez, protez gibi uygulama esnasında hastaya göre belirlenebilen ve hastaya özgü tıbbî sarf malzemeleri, test ve tetkik sarf malzemeleri alımları.
- *Eşleme sınırı:* Tıbbi ürün olmak tek başına 22/f gerekçesi değildir. Bildirilen ürün ve gerekçe eşleşmesi yalnız üst veri kontrolüdür. Asıl belge, alternatif bent, test/tetkik sarfının nitelendirilmesi ve somut kapsam uzman tarafından incelenmelidir. Yeni bir zorunlu belge türü veya hukuka aykırılık kararı üretilmez.
**Kontrol soruları:**
- Q1: Ürün grubu ve gerekçeyi eşleştiren asıl belge ile alternatif bent incelemesi

### Değerlendirilecek taslak

**Olgu özeti:** Bildirilen tıbbi cihaz ürün grubu ile acil durum gerekçesi arasındaki uyum, asıl belge ve alternatif bentler ışığında incelenmelidir. Mevcut verilerde ürün grubu 'Tıbbi cihaz' ve gerekçe 'Acil durumda kullanılacak ürün' olarak kaydedilmiştir.
**Bağlantı 1** (olgular: F1, F2; kaynaklar: TR-4734-22F): Bildirilen 'Tıbbi cihaz' ürün grubu ve 'Acil durumda kullanılacak ürün' gerekçesi, 4734 sayılı Kanun'un 22/f maddesinde yer alan acil durumlarda kullanılacak ürünler kapsamına girme potansiyeli taşımaktadır; ancak bu durumun somut olarak doğrulanması için asıl belge ve alternatif bentlerin uzman tarafından incelenmesi gerekmektedir.
**Seçilen kontrol soruları:** Q1

---

## EV-693928 · oturum 1 · sıra 22

**Bağlam:** institution_type=public_entity, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=user_supplied
**Kontrol:** `isolation_forest` · **İşlem tarihleri:** 2026-10-01, 2026-10-02, 2026-10-03, 2026-10-23, 2026-10-25
**Gözlem:** above_reference_calibration_quantile
**Olgular:**
- PF1: Model inceleme eşiği aşıldı = true
- PF2: ML sıra dışılık puanı; olasılık değildir · dört ondalık gösterim = 0.5733
- PF3: Ayrı kalibrasyon inceleme eşiği; hukuki sınır değildir · dört ondalık gösterim = 0.5702
- PF4: Süreçte gözlenen olay adetleri; tekrar tek başına hata değildir = {"acceptance":5,"invoice":5,"order":1,"settlement":10}
**Kayıtlar:**
- `2026-10-01 · order · amount=500, currency=TRY, date=2026-10-01, id=UPLOAD-LONG, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-0, order_id=UPLOAD-LONG`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-2, order_id=UPLOAD-LONG`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-4, order_id=UPLOAD-LONG`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=UPLOAD-LONG-R-1, order_id=UPLOAD-LONG`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=UPLOAD-LONG-R-3, order_id=UPLOAD-LONG`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-0, invoice_no=UPLOAD-LONG-BELGE-0, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-1, invoice_no=UPLOAD-LONG-BELGE-1, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-2, invoice_no=UPLOAD-LONG-BELGE-2, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-3, invoice_no=UPLOAD-LONG-BELGE-3, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-4, invoice_no=UPLOAD-LONG-BELGE-4, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-0-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-0-0, invoice_id=UPLOAD-LONG-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-0-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-0-1, invoice_id=UPLOAD-LONG-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-1-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-1-0, invoice_id=UPLOAD-LONG-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-1-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-1-1, invoice_id=UPLOAD-LONG-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-2-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-2-0, invoice_id=UPLOAD-LONG-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-2-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-2-1, invoice_id=UPLOAD-LONG-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-3-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-3-0, invoice_id=UPLOAD-LONG-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-3-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-3-1, invoice_id=UPLOAD-LONG-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-4-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-4-0, invoice_id=UPLOAD-LONG-INV-4, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-4-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-4-1, invoice_id=UPLOAD-LONG-INV-4, kind=settlement, status=completed`
**Kontrol soruları:**
- Q1: ERP kayıt tarihleri fiilî işlem tarihleriyle ve asıl belgelerle eşleşiyor mu?
- Q2: Kısmi kabul, taksit, avans, aktarım gecikmesi veya farklı belge bağlantısı gözlemi açıklıyor mu?
- Q3: Bildirilen iş akışı ve kayıt geçmişinin tamlığı asıl belgelerle doğrulandı mı?
- Q4: Kurum, işlem rejimi ve ilgili hükmün bütün koşulları ayrıca doğrulandı mı?

### Değerlendirilecek taslak

**Olgu özeti:** Süreç kapsamında 1 adet sipariş (order), 5 adet kabul (acceptance), 5 adet fatura (invoice) ve 10 adet ödeme (settlement) kaydı tespit edilmiştir. ML sıra dışılık puanı 0.5733 olarak hesaplanmış ve bu değer 0.5702 olan kalibrasyon inceleme eşiğini aşmıştır. Siparişten kabul aşamasına geçiş 1 gün, siparişten fatura aşamasına geçiş 22 gün ve siparişten ödeme aşamasına geçiş 24 gün sürmüştür.
*Bu taslak yalnız olgusal açıklamadır; hukuki bağlantı kurulmamıştır.*
**Seçilen kontrol soruları:** Q1, Q2, Q3, Q4

---

## EV-F191A4 · oturum 1 · sıra 23

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-10-31, data_origin=synthetic_demo
**Kontrol:** `approval_research_sequence` · **İşlem tarihleri:** 2026-10-08, 2026-10-09, 2026-10-10
**Gözlem:** Piyasa fiyat araştırması tarihi onay tarihinden önce görünüyor; belge sırası incelenmeli.
**Olgular:**
- F1: Onay tarihi = 2026-10-09
- F2: Piyasa fiyat araştırması tarihi = 2026-10-08
- F3: Onay referansı = var
- F4: Piyasa fiyat araştırması referansı = var
**Kayıtlar:**
- `O1 · orders · amount=12000.00, approval_date=2026-10-09, approval_reference=DEMO-APPROVAL-1, currency=TRY, date=2026-10-10, direct_22d_branch=monetary, id=ORDER-1, limit_basis_reference=DEMO: standart limit ve KDV hariç tutar incelemesi, limit_location=metropolitan, limit_location_reference=DEMO: adına alım yapılan idare büyükşehir sınırında, market_research_date=2026-10-08, market_research_reference=DEMO-RESEARCH-1, medical_conditions_recorded=False, method=direct_22d, need_id=NEED-DEMO, procurement_documents_complete=True, special_limit_review=standard, status=active, supplier_id=SUPPLIER-DEMO, vat_basis=excluding_vat`
**Kaynak TR-DT-4** — Doğrudan Temin Yöntemiyle Yapılacak Alımlara İlişkin Tebliğ m.4 · Onay ve piyasa fiyat araştırması belgeleri (doğrulama sonu: 2026-11-01)
> (2) Alımlar için onay belgesi düzenlenmesi, onayı takiben harcama yetkilisince görevlendirilen kişi veya kişiler tarafından piyasada fiyat araştırması yapılması ve buna ilişkin belgelerin dayanakları ile birlikte onay belgesine eklenmesi zorunludur.
- *Sistemin bulgu bağlantısı:* Onay belgesi düzenlenmesi ve ardından piyasa fiyat araştırması yapılması, bildirilen belge tarih sırasıyla karşılaştırılır. Aynı gün kayıtlarında saat olmadan sıra belirlenemez; asıl belgeler gerekir.
- *Eşleme sınırı:* Yalnız m.4/2. Referansların varlığı içerik ve zaman sırasını kanıtlamaz. Üç teklif veya her alımda zorunlu ilan şartı üretilmez.
**Kontrol soruları:**
- Q1: Asıl onay belgesi ve piyasa fiyat araştırması dayanakları

### Değerlendirilecek taslak

**Olgu özeti:** Kayıtlara göre, piyasa fiyat araştırması 2026-10-08 tarihinde gerçekleştirilmiş, ancak alım için onay tarihi 2026-10-09 olarak kaydedilmiştir. Bu durum, piyasa fiyat araştırmasının onay tarihinden önce yapıldığını göstermektedir.
**Bağlantı 1** (olgular: F1, F2; kaynaklar: TR-DT-4): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, onay belgesinin düzenlenmesini takiben piyasa fiyat araştırmasının yapılması ve belgelerin onay belgesine eklenmesi zorunluluğu kapsamında, piyasa fiyat araştırması tarihinin (2026-10-08) onay tarihinden (2026-10-09) önce olması usul sırasına ilişkin bir çelişki oluşturabilir; asıl belgeler üzerinden işlem sırası doğrulanmalıdır.
**Seçilen kontrol soruları:** Q1

---

## EV-C2F069 · oturum 1 · sıra 24

**Bağlam:** institution_type=public_entity, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=user_supplied
**Kontrol:** `acceptance_before_settlement` · **İşlem tarihleri:** 2026-10-01, 2026-10-02, 2026-10-03, 2026-10-23, 2026-10-25
**Gözlem:** multiple_events_need_document_matching
**Olgular:**
- PF1: Yalnız takvim günü hassasiyeti = true
- PF2: Bildirilen sonraki aşamanın ilk kayıt günü = 2026-10-25
- PF3: Bildirilen önceki aşamanın ilk kayıt günü = 2026-10-02
- PF4: Süreçte gözlenen olay adetleri; tekrar tek başına hata değildir = {"acceptance":5,"invoice":5,"order":1,"settlement":10}
**Kayıtlar:**
- `2026-10-01 · order · amount=500, currency=TRY, date=2026-10-01, id=UPLOAD-LONG, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-0, order_id=UPLOAD-LONG`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-2, order_id=UPLOAD-LONG`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-4, order_id=UPLOAD-LONG`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=UPLOAD-LONG-R-1, order_id=UPLOAD-LONG`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=UPLOAD-LONG-R-3, order_id=UPLOAD-LONG`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-0, invoice_no=UPLOAD-LONG-BELGE-0, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-1, invoice_no=UPLOAD-LONG-BELGE-1, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-2, invoice_no=UPLOAD-LONG-BELGE-2, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-3, invoice_no=UPLOAD-LONG-BELGE-3, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-4, invoice_no=UPLOAD-LONG-BELGE-4, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-0-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-0-0, invoice_id=UPLOAD-LONG-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-0-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-0-1, invoice_id=UPLOAD-LONG-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-1-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-1-0, invoice_id=UPLOAD-LONG-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-1-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-1-1, invoice_id=UPLOAD-LONG-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-2-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-2-0, invoice_id=UPLOAD-LONG-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-2-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-2-1, invoice_id=UPLOAD-LONG-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-3-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-3-0, invoice_id=UPLOAD-LONG-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-3-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-3-1, invoice_id=UPLOAD-LONG-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-4-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-4-0, invoice_id=UPLOAD-LONG-INV-4, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-4-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-4-1, invoice_id=UPLOAD-LONG-INV-4, kind=settlement, status=completed`
**Kaynak TR-5018-33** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.33 · birinci fıkra · Giderin gerçekleştirilmesi (doğrulama sonu: 2026-11-03)
> Madde 33- Bütçelerden bir giderin yapılabilmesi için iş, mal veya hizmetin belirlenmiş usul ve esaslara uygun olarak alındığının veya gerçekleştirildiğinin, görevlendirilmiş kişi veya komisyonlarca onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir. (Değişik son cümle: 22/12/2005-5436/10 md.) Giderlerin gerçekleştirilmesi; harcama yetkililerince belirlenen görevli tarafından düzenlenen ödeme emri belgesinin harcama yetkilisince imzalanması ve tutarın hak sahibine ödenmesiyle tamamlanır.
- *Eşleme sınırı:* Ödeme/teslim uyumsuzluğu inceleme işaretidir. Avans, özel ödeme usulü, kısmi kabul ve kurumun kanun kapsamı ayrıca incelenir.
**Kontrol soruları:**
- Q1: ERP kayıt tarihleri fiilî işlem tarihleriyle ve asıl belgelerle eşleşiyor mu?
- Q2: Kısmi kabul, taksit, avans, aktarım gecikmesi veya farklı belge bağlantısı gözlemi açıklıyor mu?
- Q3: Bildirilen iş akışı ve kayıt geçmişinin tamlığı asıl belgelerle doğrulandı mı?
- Q4: Kurum, işlem rejimi ve ilgili hükmün bütün koşulları ayrıca doğrulandı mı?

### Değerlendirilecek taslak

**Olgu özeti:** Süreçte 2026-10-01 tarihinde bir sipariş (UPLOAD-LONG) oluşturulmuş, ardından 2026-10-02 ve 2026-10-03 tarihlerinde 5 adet kabul işlemi gerçekleştirilmiştir. 2026-10-23 tarihinde 5 adet fatura düzenlenmiş ve 2026-10-25 tarihinde bu faturalara karşılık toplam 10 adet ödeme (settlement) işlemi tamamlanmıştır. Özetle, kabul işlemleri 2026-10-02 tarihinde başlamış, ödeme işlemleri ise 2026-10-25 tarihinde gerçekleşmiştir.
**Bağlantı 1** (olgular: PF4; kaynaklar: TR-5018-33): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, 5018 sayılı Kanun'un 33. maddesi uyarınca giderin gerçekleştirilmesi için mal veya hizmetin usulüne uygun alındığının onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir; bu bağlamda 2026-10-02 ve 2026-10-03 tarihlerindeki kabul kayıtları ile 2026-10-23 tarihindeki fatura kayıtlarının asıl belgelerle uyumu ve onay süreçleri incelenmelidir.
**Bağlantı 2** (olgular: PF4; kaynaklar: TR-5018-33): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, giderin gerçekleştirilmesi ödeme emri belgesinin imzalanması ve tutarın hak sahibine ödenmesiyle tamamlanır; bu doğrultuda 2026-10-25 tarihindeki 10 adet ödeme kaydının (settlement) yasal usullere uygunluğu ve ödeme emri belgeleriyle eşleşmesi kontrol edilmelidir.
**Seçilen kontrol soruları:** Q1, Q2, Q3, Q4

---

## EV-08DE75 · oturum 1 · sıra 25

**Bağlam:** institution_type=private_hospital, procurement_scope=exempt, budget_scope=exempt, audit_date=2026-10-31, data_origin=synthetic_demo
**Kontrol:** `payment_repeat` · **İşlem tarihleri:** 2026-10-12, 2026-10-15, 2026-10-16
**Gözlem:** Ayrı banka referanslı birden çok ödemenin toplamı bağlı fatura tutarını aşıyor.
**Olgular:**
- F2: Tamamlanmış ayrı banka işlemlerinin toplamı = 24000.00 TRY
- F3: Bağlı faturanın toplamı = 12000.00 TRY
**Kayıtlar:**
- `I1 · invoices · id=INV-1, supplier_id=SUPPLIER-DEMO, invoice_no=DEMO20260001, date=2026-10-12, amount=12000.00, currency=TRY, order_id=ORDER-1, status=issued`
- `P1 · payments · id=PAY-1, invoice_id=INV-1, date=2026-10-15, amount=12000.00, currency=TRY, bank_reference=BANK-DEMO-1, status=completed, kind=settlement`
- `P2 · payments · id=PAY-2, invoice_id=INV-1, date=2026-10-16, amount=12000.00, currency=TRY, bank_reference=BANK-DEMO-2, status=completed, kind=settlement`
**Kontrol soruları:**
- Q1: Avans, iade, mahsup, diğer faturalara dağıtım ve hak sahibi doğrulaması
- Q2: Kamu zararı yorumu için kusur/ihmal, mevzuata aykırı fiil, nedensellik ve gerçek kamu kaynağı kaybının bağımsız delilleri

### Sistem çekimser kaldı

**Gerekçe:** Kurum/işlem/tarih için doğrulanmış ve bu bulguya bağlanmış mevzuat kaynağı bulunamadı.

---

## EV-52D0D4 · oturum 1 · sıra 26

**Bağlam:** institution_type=public_entity, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=user_supplied
**Kontrol:** `reference_wait` · **İşlem tarihleri:** 2026-10-01, 2026-10-02, 2026-10-03, 2026-10-23, 2026-10-25
**Gözlem:** above_reference_edge_wait_quantile
**Olgular:**
- PF1: Gözlenen adımlar arası takvim günü = 20
- PF2: Başlangıç olayı = acceptance
- PF3: Geçmiş bekleme niceliği; hukuki süre değildir = 3
- PF4: Sonraki olay = invoice
- PF5: Süreçte gözlenen olay adetleri; tekrar tek başına hata değildir = {"acceptance":5,"invoice":5,"order":1,"settlement":10}
**Kayıtlar:**
- `2026-10-01 · order · amount=500, currency=TRY, date=2026-10-01, id=UPLOAD-LONG, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-0, order_id=UPLOAD-LONG`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-2, order_id=UPLOAD-LONG`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-4, order_id=UPLOAD-LONG`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=UPLOAD-LONG-R-1, order_id=UPLOAD-LONG`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=UPLOAD-LONG-R-3, order_id=UPLOAD-LONG`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-0, invoice_no=UPLOAD-LONG-BELGE-0, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-1, invoice_no=UPLOAD-LONG-BELGE-1, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-2, invoice_no=UPLOAD-LONG-BELGE-2, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-3, invoice_no=UPLOAD-LONG-BELGE-3, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-4, invoice_no=UPLOAD-LONG-BELGE-4, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-0-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-0-0, invoice_id=UPLOAD-LONG-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-0-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-0-1, invoice_id=UPLOAD-LONG-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-1-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-1-0, invoice_id=UPLOAD-LONG-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-1-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-1-1, invoice_id=UPLOAD-LONG-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-2-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-2-0, invoice_id=UPLOAD-LONG-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-2-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-2-1, invoice_id=UPLOAD-LONG-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-3-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-3-0, invoice_id=UPLOAD-LONG-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-3-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-3-1, invoice_id=UPLOAD-LONG-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-4-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-4-0, invoice_id=UPLOAD-LONG-INV-4, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-4-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-4-1, invoice_id=UPLOAD-LONG-INV-4, kind=settlement, status=completed`
**Kontrol soruları:**
- Q1: ERP kayıt tarihleri fiilî işlem tarihleriyle ve asıl belgelerle eşleşiyor mu?
- Q2: Kısmi kabul, taksit, avans, aktarım gecikmesi veya farklı belge bağlantısı gözlemi açıklıyor mu?
- Q3: Bildirilen iş akışı ve kayıt geçmişinin tamlığı asıl belgelerle doğrulandı mı?
- Q4: Kurum, işlem rejimi ve ilgili hükmün bütün koşulları ayrıca doğrulandı mı?

### Değerlendirilecek taslak

**Olgu özeti:** Süreç analizi sonucunda, kabul (acceptance) aşamasından fatura (invoice) aşamasına geçişte gözlenen takvim günü sayısı 20 olarak hesaplanmıştır. Bu değer, sistemdeki geçmiş bekleme niceliği olan 3 günün üzerindedir.
*Bu taslak yalnız olgusal açıklamadır; hukuki bağlantı kurulmamıştır.*
**Seçilen kontrol soruları:** Q1, Q2, Q3, Q4

---

## EV-94E6AD · oturum 1 · sıra 27

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=synthetic_demo
**Kontrol:** `acceptance_before_settlement` · **İşlem tarihleri:** 2026-10-01, 2026-10-02, 2026-10-03, 2026-10-23, 2026-10-25
**Gözlem:** multiple_events_need_document_matching
**Olgular:**
- PF1: Yalnız takvim günü hassasiyeti = true
- PF2: Bildirilen sonraki aşamanın ilk kayıt günü = 2026-10-25
- PF3: Bildirilen önceki aşamanın ilk kayıt günü = 2026-10-02
- PF4: Süreçte gözlenen olay adetleri; tekrar tek başına hata değildir = {"acceptance":5,"invoice":5,"order":1,"settlement":10}
**Kayıtlar:**
- `2026-10-01 · order · amount=500.00, currency=TRY, date=2026-10-01, id=CURRENT-SLOW-REPEAT, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-0, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-2, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-4, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=CURRENT-SLOW-REPEAT-R-1, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=CURRENT-SLOW-REPEAT-R-3, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-0, invoice_no=CURRENT-SLOW-REPEAT-BILL-0, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-1, invoice_no=CURRENT-SLOW-REPEAT-BILL-1, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-2, invoice_no=CURRENT-SLOW-REPEAT-BILL-2, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-3, invoice_no=CURRENT-SLOW-REPEAT-BILL-3, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-4, invoice_no=CURRENT-SLOW-REPEAT-BILL-4, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-0-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-0-0, invoice_id=CURRENT-SLOW-REPEAT-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-0-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-0-1, invoice_id=CURRENT-SLOW-REPEAT-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-1-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-1-0, invoice_id=CURRENT-SLOW-REPEAT-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-1-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-1-1, invoice_id=CURRENT-SLOW-REPEAT-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-2-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-2-0, invoice_id=CURRENT-SLOW-REPEAT-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-2-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-2-1, invoice_id=CURRENT-SLOW-REPEAT-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-3-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-3-0, invoice_id=CURRENT-SLOW-REPEAT-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-3-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-3-1, invoice_id=CURRENT-SLOW-REPEAT-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-4-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-4-0, invoice_id=CURRENT-SLOW-REPEAT-INV-4, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-4-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-4-1, invoice_id=CURRENT-SLOW-REPEAT-INV-4, kind=settlement, status=completed`
**Kaynak TR-5018-33** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.33 · birinci fıkra · Giderin gerçekleştirilmesi (doğrulama sonu: 2026-11-03)
> Madde 33- Bütçelerden bir giderin yapılabilmesi için iş, mal veya hizmetin belirlenmiş usul ve esaslara uygun olarak alındığının veya gerçekleştirildiğinin, görevlendirilmiş kişi veya komisyonlarca onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir. (Değişik son cümle: 22/12/2005-5436/10 md.) Giderlerin gerçekleştirilmesi; harcama yetkililerince belirlenen görevli tarafından düzenlenen ödeme emri belgesinin harcama yetkilisince imzalanması ve tutarın hak sahibine ödenmesiyle tamamlanır.
- *Eşleme sınırı:* Ödeme/teslim uyumsuzluğu inceleme işaretidir. Avans, özel ödeme usulü, kısmi kabul ve kurumun kanun kapsamı ayrıca incelenir.
**Kontrol soruları:**
- Q1: ERP kayıt tarihleri fiilî işlem tarihleriyle ve asıl belgelerle eşleşiyor mu?
- Q2: Kısmi kabul, taksit, avans, aktarım gecikmesi veya farklı belge bağlantısı gözlemi açıklıyor mu?
- Q3: Bildirilen iş akışı ve kayıt geçmişinin tamlığı asıl belgelerle doğrulandı mı?
- Q4: Kurum, işlem rejimi ve ilgili hükmün bütün koşulları ayrıca doğrulandı mı?

### Değerlendirilecek taslak

**Olgu özeti:** Süreçte 2026-10-01 tarihinde bir sipariş oluşturulmuş, 2026-10-02 ve 2026-10-03 tarihlerinde toplam 5 adet kabul işlemi gerçekleştirilmiştir. 2026-10-23 tarihinde 5 adet fatura düzenlenmiş ve 2026-10-25 tarihinde bu faturalara karşılık toplam 10 adet ödeme (settlement) işlemi tamamlanmıştır.
**Bağlantı 1** (olgular: PF1, PF2, PF3, PF4; kaynaklar: TR-5018-33): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, 2026-10-02 ve 2026-10-03 tarihlerindeki kabul işlemleri ile 2026-10-25 tarihindeki ödemeler arasındaki kronolojik ilişki, mal veya hizmetin usulüne uygun alındığının onaylanması ve gerçekleştirme belgelerinin düzenlenmesi şartıyla bağlantılı olabilir; bu durumun somut belgelerle doğrulanması gerekir.
**Seçilen kontrol soruları:** Q1, Q2, Q3, Q4

---

## EV-63504D · oturum 1 · sıra 28

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-10-31, data_origin=synthetic_demo
**Kontrol:** `approval_research_sequence` · **İşlem tarihleri:** 2026-10-08, 2026-10-09, 2026-10-10
**Gözlem:** Piyasa fiyat araştırması tarihi onay tarihinden önce görünüyor; belge sırası incelenmeli.
**Olgular:**
- F1: Onay tarihi = 2026-10-09
- F2: Piyasa fiyat araştırması tarihi = 2026-10-08
- F3: Onay referansı = var
- F4: Piyasa fiyat araştırması referansı = var
**Kayıtlar:**
- `O1 · orders · amount=12000.00, approval_date=2026-10-09, approval_reference=DEMO-APPROVAL-1, currency=TRY, date=2026-10-10, direct_22d_branch=monetary, id=ORDER-1, limit_basis_reference=DEMO: standart limit ve KDV hariç tutar incelemesi, limit_location=metropolitan, limit_location_reference=DEMO: adına alım yapılan idare büyükşehir sınırında, market_research_date=2026-10-08, market_research_reference=DEMO-RESEARCH-1, medical_conditions_recorded=False, method=direct_22d, need_id=NEED-DEMO, procurement_documents_complete=True, special_limit_review=standard, status=active, supplier_id=SUPPLIER-DEMO, vat_basis=excluding_vat`
**Kaynak TR-DT-4** — Doğrudan Temin Yöntemiyle Yapılacak Alımlara İlişkin Tebliğ m.4 · Onay ve piyasa fiyat araştırması belgeleri (doğrulama sonu: 2026-11-01)
> (2) Alımlar için onay belgesi düzenlenmesi, onayı takiben harcama yetkilisince görevlendirilen kişi veya kişiler tarafından piyasada fiyat araştırması yapılması ve buna ilişkin belgelerin dayanakları ile birlikte onay belgesine eklenmesi zorunludur.
- *Eşleme sınırı:* Yalnız m.4/2. Referansların varlığı içerik ve zaman sırasını kanıtlamaz. Üç teklif veya her alımda zorunlu ilan şartı üretilmez.
**Kaynak TR-DT-14** — Doğrudan Temin Yöntemiyle Yapılacak Alımlara İlişkin Tebliğ m.14 · Parasal limit, bölünme ve adına alım yapılan idare (doğrulama sonu: 2026-11-01)
> (3) Parasal limitler dâhilinde yapılacak alımlarda, piyasada yapılan fiyat araştırması sonucunda bu limitlerin aşılacağının tespit edilmesi halinde, ihtiyacın Kanunun ilgili hükümlerine göre ihale yoluyla temin edilmesi gerekir.
> (4) Kanunun 18 inci maddesinde öngörülen ihale usulleriyle temin edilmesi gereken ihtiyaçlar, parasal limitlerin altında kalacak şekilde adet, kısım veya gruplara bölünmek suretiyle temin edilemez.
> (5) Alım yapacak idarenin tabi olduğu parasal limit, idarenin büyükşehir belediyesi mücavir alan sınırları içerisinde bulunup bulunmadığına göre belirlenir. Ancak, büyükşehir belediyesi mücavir alan sınırları içerisindeki bir idarenin, büyükşehir belediyesi mücavir alan sınırları dışında olan başka bir idare adına alım yapması durumunda, adına alım yapılan idareler için belirlenen parasal limit uygulanır.
- *Eşleme sınırı:* Yalnız m.14/3-5 doğrulandı. Temsil/ağırlama kolu, özel artırılmış limitler ve ihtiyaçların bağımsızlığı ayrıca değerlendirilmelidir.
**Kontrol soruları:**
- Q1: Asıl onay belgesi ve piyasa fiyat araştırması dayanakları

### Değerlendirilecek taslak

**Olgu özeti:** Kayıtlara göre, 2026-10-09 tarihli onay belgesi (DEMO-APPROVAL-1) için yapılan piyasa fiyat araştırması 2026-10-08 tarihinde gerçekleştirilmiştir. Bu durum, piyasa fiyat araştırmasının onay tarihinden önce yapıldığını göstermektedir.
**Bağlantı 1** (olgular: F1, F2; kaynaklar: TR-DT-4): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, onay belgesinin düzenlenmesini takiben piyasa fiyat araştırmasının yapılması ve belgelerin onay belgesine eklenmesi zorunluluğu (TR-DT-4, dt-4p2) ile mevcut işlemdeki tarih sırası çelişki göstermektedir; asıl belgelerin tarih ve içerik akışının mevzuata uygunluğu incelenmelidir.
**Seçilen kontrol soruları:** Q1

---

## EV-A8A5BD · oturum 1 · sıra 29

**Bağlam:** institution_type=public_entity, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=user_supplied
**Kontrol:** `acceptance_before_settlement` · **İşlem tarihleri:** 2026-10-01, 2026-10-02, 2026-10-03, 2026-10-23, 2026-10-25
**Gözlem:** multiple_events_need_document_matching
**Olgular:**
- PF1: Yalnız takvim günü hassasiyeti = true
- PF2: Bildirilen sonraki aşamanın ilk kayıt günü = 2026-10-25
- PF3: Bildirilen önceki aşamanın ilk kayıt günü = 2026-10-02
- PF4: Süreçte gözlenen olay adetleri; tekrar tek başına hata değildir = {"acceptance":5,"invoice":5,"order":1,"settlement":10}
**Kayıtlar:**
- `2026-10-01 · order · amount=500, currency=TRY, date=2026-10-01, id=UPLOAD-LONG, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-0, order_id=UPLOAD-LONG`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-2, order_id=UPLOAD-LONG`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-4, order_id=UPLOAD-LONG`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=UPLOAD-LONG-R-1, order_id=UPLOAD-LONG`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=UPLOAD-LONG-R-3, order_id=UPLOAD-LONG`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-0, invoice_no=UPLOAD-LONG-BELGE-0, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-1, invoice_no=UPLOAD-LONG-BELGE-1, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-2, invoice_no=UPLOAD-LONG-BELGE-2, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-3, invoice_no=UPLOAD-LONG-BELGE-3, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-4, invoice_no=UPLOAD-LONG-BELGE-4, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-0-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-0-0, invoice_id=UPLOAD-LONG-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-0-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-0-1, invoice_id=UPLOAD-LONG-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-1-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-1-0, invoice_id=UPLOAD-LONG-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-1-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-1-1, invoice_id=UPLOAD-LONG-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-2-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-2-0, invoice_id=UPLOAD-LONG-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-2-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-2-1, invoice_id=UPLOAD-LONG-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-3-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-3-0, invoice_id=UPLOAD-LONG-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-3-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-3-1, invoice_id=UPLOAD-LONG-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-4-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-4-0, invoice_id=UPLOAD-LONG-INV-4, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-4-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-4-1, invoice_id=UPLOAD-LONG-INV-4, kind=settlement, status=completed`
**Kaynak TR-5018-33** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.33 · birinci fıkra · Giderin gerçekleştirilmesi (doğrulama sonu: 2026-11-03)
> Madde 33- Bütçelerden bir giderin yapılabilmesi için iş, mal veya hizmetin belirlenmiş usul ve esaslara uygun olarak alındığının veya gerçekleştirildiğinin, görevlendirilmiş kişi veya komisyonlarca onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir. (Değişik son cümle: 22/12/2005-5436/10 md.) Giderlerin gerçekleştirilmesi; harcama yetkililerince belirlenen görevli tarafından düzenlenen ödeme emri belgesinin harcama yetkilisince imzalanması ve tutarın hak sahibine ödenmesiyle tamamlanır.
- *Eşleme sınırı:* Ödeme/teslim uyumsuzluğu inceleme işaretidir. Avans, özel ödeme usulü, kısmi kabul ve kurumun kanun kapsamı ayrıca incelenir.
**Kontrol soruları:**
- Q1: ERP kayıt tarihleri fiilî işlem tarihleriyle ve asıl belgelerle eşleşiyor mu?
- Q2: Kısmi kabul, taksit, avans, aktarım gecikmesi veya farklı belge bağlantısı gözlemi açıklıyor mu?
- Q3: Bildirilen iş akışı ve kayıt geçmişinin tamlığı asıl belgelerle doğrulandı mı?
- Q4: Kurum, işlem rejimi ve ilgili hükmün bütün koşulları ayrıca doğrulandı mı?

### Değerlendirilecek taslak

**Olgu özeti:** Süreçte 2026-10-01 tarihinde bir sipariş (UPLOAD-LONG) oluşturulmuş, ardından 2026-10-02 ve 2026-10-03 tarihlerinde 5 adet kabul işlemi gerçekleştirilmiştir. 2026-10-23 tarihinde 5 adet fatura düzenlenmiş ve 2026-10-25 tarihinde bu faturalara karşılık toplam 10 adet ödeme (settlement) işlemi tamamlanmıştır.
**Bağlantı 1** (olgular: PF1, PF2, PF3, PF4; kaynaklar: TR-5018-33): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, 5018 sayılı Kanun'un 33. maddesi uyarınca giderin gerçekleştirilmesi için mal veya hizmetin usulüne uygun alındığının onaylanması, gerçekleştirme belgelerinin düzenlenmesi ve ödeme emrinin imzalanarak tutarın hak sahibine ödenmesi gerekmektedir; bu bağlamda kabul kayıtları, fatura düzenlemeleri ve ödeme işlemleri arasındaki kronolojik ve belgelerle desteklenen uyumun incelenmesi gerekir. Bu durum 4734 sayılı Kanun'un 62. maddesi kapsamında da ele alınmalıdır.
**Seçilen kontrol soruları:** Q1, Q2, Q3, Q4

---

## EV-1F9547 · oturum 1 · sıra 30

**Bağlam:** institution_type=public_entity, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=user_supplied
**Kontrol:** `acceptance_before_payment` · **İşlem tarihleri:** 2026-10-09
**Gözlem:** Tam olduğu bildirilen belgelerde ödeme tarihine kadar olumlu kabul kaydı bulunmuyor.
**Olgular:**
- F4: Kabul belgesiyle eşleştirilecek ödeme tarihi = 2026-10-09
**Kayıtlar:**
- `I7 · invoices · amount=100, currency=TRY, date=2026-10-07, id=UPLOAD-OVER-INV-0, invoice_no=UPLOAD-OVER-BELGE-0, order_id=UPLOAD-OVER, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `P13 · payments · amount=100, bank_reference=UPLOAD-OVER-EXTRA-BANK, currency=TRY, date=2026-10-09, id=UPLOAD-OVER-EXTRA, invoice_id=UPLOAD-OVER-INV-0, kind=settlement, status=completed`
- `O3 · orders · amount=100, currency=TRY, date=2026-10-04, id=UPLOAD-OVER, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=TEST-UPLOAD-TEDARIK`
**Kaynak TR-5018-71** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.71 · birinci fıkra ve ikinci fıkra (a), (b) · Kamu zararı koşulları · fazla veya karşılıksız ödeme (doğrulama sonu: 2026-11-03)
> Kamu zararı; kamu görevlilerinin kasıt, kusur veya ihmallerinden kaynaklanan mevzuata aykırı karar, işlem veya eylemleri sonucunda kamu kaynağında artışa engel veya eksilmeye neden olunmasıdır.
> a) İş, mal veya hizmet karşılığı olarak belirlenen tutardan fazla ödeme yapılması,
> b) Mal alınmadan, iş veya hizmet yaptırılmadan ödeme yapılması,
- *Eşleme sınırı:* Yalnız m.71/1 ve m.71/2 (a),(b). ERP tutar farkı veya kabul kaydının yokluğu kamu zararını kanıtlamaz. Fiilî teslim, hak sahibi, avans/mahsup, kusur, hukuka aykırılık, nedensellik ve gerçek kaynak kaybı ayrı delil gerektirir. Tahsil ve ceza hükümleri değerlendirilmez.
**Kaynak TR-5018-33** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.33 · birinci fıkra · Giderin gerçekleştirilmesi (doğrulama sonu: 2026-11-03)
> Madde 33- Bütçelerden bir giderin yapılabilmesi için iş, mal veya hizmetin belirlenmiş usul ve esaslara uygun olarak alındığının veya gerçekleştirildiğinin, görevlendirilmiş kişi veya komisyonlarca onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir. (Değişik son cümle: 22/12/2005-5436/10 md.) Giderlerin gerçekleştirilmesi; harcama yetkililerince belirlenen görevli tarafından düzenlenen ödeme emri belgesinin harcama yetkilisince imzalanması ve tutarın hak sahibine ödenmesiyle tamamlanır.
- *Eşleme sınırı:* Ödeme/teslim uyumsuzluğu inceleme işaretidir. Avans, özel ödeme usulü, kısmi kabul ve kurumun kanun kapsamı ayrıca incelenir.
**Kontrol soruları:**
- Q1: Ödeme usulü, tam kabul tutanağı ve yetkili onay
- Q2: Sipariş toplamına/kalemine göre kısmi kabul kapsamı
- Q3: Kamu zararı yorumu için kusur/ihmal, mevzuata aykırı fiil, nedensellik ve gerçek kamu kaynağı kaybının bağımsız delilleri

### Değerlendirilecek taslak

**Olgu özeti:** Sistem kayıtları, 2026-10-09 tarihinde 100 TRY tutarında bir ödemenin (UPLOAD-OVER-EXTRA) gerçekleştirildiğini göstermektedir. Ancak, bu ödemeye dayanak teşkil eden sipariş kaydı (UPLOAD-OVER) üzerinde, ödeme tarihine kadar olan süreçte olumlu bir kabul kaydı bulunmamaktadır. İlgili teslim belgesi hiç bulunmamaktadır.
**Bağlantı 1** (olgular: F4; kaynaklar: TR-5018-33): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, 5018 sayılı Kanun m.33 uyarınca bir giderin yapılabilmesi için mal veya hizmetin alındığının onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir; mevcut durumda ödeme tarihine kadar olumlu bir kabul kaydının bulunmaması bu usulün doğrulanması için bir inceleme noktasıdır.
**Bağlantı 2** (olgular: F4; kaynaklar: TR-5018-71): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, 5018 sayılı Kanun m.71/1 ve m.71/2 (a), (b) hükümleri uyarınca mal alınmadan veya hizmet yaptırılmadan ödeme yapılması kamu zararı teşkil edebilir; ödeme tarihine kadar kabul kaydının bulunmaması, ödemenin karşılıksız yapılıp yapılmadığının tespiti için incelenmelidir.
**Seçilen kontrol soruları:** Q1, Q2, Q3

---

## EV-FC9831 · oturum 2 · sıra 31

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=synthetic_demo
**Kontrol:** `isolation_forest` · **İşlem tarihleri:** 2026-10-01, 2026-10-02, 2026-10-03, 2026-10-23, 2026-10-25
**Gözlem:** above_reference_calibration_quantile
**Olgular:**
- PF1: Model inceleme eşiği aşıldı = true
- PF2: ML sıra dışılık puanı; olasılık değildir · dört ondalık gösterim = 0.5733
- PF3: Ayrı kalibrasyon inceleme eşiği; hukuki sınır değildir · dört ondalık gösterim = 0.5702
- PF4: Süreçte gözlenen olay adetleri; tekrar tek başına hata değildir = {"acceptance":5,"invoice":5,"order":1,"settlement":10}
**Kayıtlar:**
- `2026-10-01 · order · amount=500.00, currency=TRY, date=2026-10-01, id=CURRENT-SLOW-REPEAT, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-0, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-2, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-4, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=CURRENT-SLOW-REPEAT-R-1, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=CURRENT-SLOW-REPEAT-R-3, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-0, invoice_no=CURRENT-SLOW-REPEAT-BILL-0, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-1, invoice_no=CURRENT-SLOW-REPEAT-BILL-1, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-2, invoice_no=CURRENT-SLOW-REPEAT-BILL-2, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-3, invoice_no=CURRENT-SLOW-REPEAT-BILL-3, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-4, invoice_no=CURRENT-SLOW-REPEAT-BILL-4, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-0-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-0-0, invoice_id=CURRENT-SLOW-REPEAT-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-0-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-0-1, invoice_id=CURRENT-SLOW-REPEAT-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-1-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-1-0, invoice_id=CURRENT-SLOW-REPEAT-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-1-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-1-1, invoice_id=CURRENT-SLOW-REPEAT-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-2-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-2-0, invoice_id=CURRENT-SLOW-REPEAT-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-2-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-2-1, invoice_id=CURRENT-SLOW-REPEAT-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-3-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-3-0, invoice_id=CURRENT-SLOW-REPEAT-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-3-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-3-1, invoice_id=CURRENT-SLOW-REPEAT-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-4-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-4-0, invoice_id=CURRENT-SLOW-REPEAT-INV-4, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-4-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-4-1, invoice_id=CURRENT-SLOW-REPEAT-INV-4, kind=settlement, status=completed`
**Kontrol soruları:**
- Q1: ERP kayıt tarihleri fiilî işlem tarihleriyle ve asıl belgelerle eşleşiyor mu?
- Q2: Kısmi kabul, taksit, avans, aktarım gecikmesi veya farklı belge bağlantısı gözlemi açıklıyor mu?
- Q3: Bildirilen iş akışı ve kayıt geçmişinin tamlığı asıl belgelerle doğrulandı mı?
- Q4: Kurum, işlem rejimi ve ilgili hükmün bütün koşulları ayrıca doğrulandı mı?

### Değerlendirilecek taslak

**Olgu özeti:** Süreç kayıtları, 2026-10-01 tarihindeki bir siparişin ardından 2026-10-02 ve 2026-10-03 tarihlerinde 5 adet kabul işlemi, 2026-10-23 tarihinde 5 adet fatura işlemi ve 2026-10-25 tarihinde 10 adet ödeme işlemi gerçekleştirildiğini göstermemektedir. Hesaplanan ölçümler; siparişten kabul süresinin 1 gün, siparişten fatura süresinin 22 gün ve siparişten ödeme süresinin 24 gün olduğunu ortaya koymaktadır. ML sıra dışılık puanı 0.5733 olarak hesaplanmış ve bu değer 0.5702 olan inceleme eşiğini aşmıştır.
*Bu taslak yalnız olgusal açıklamadır; hukuki bağlantı kurulmamıştır.*
**Seçilen kontrol soruları:** Q1, Q2, Q3, Q4

---

## EV-FFCF3E · oturum 2 · sıra 32

**Bağlam:** institution_type=public_entity, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=user_supplied
**Kontrol:** `acceptance_before_payment` · **İşlem tarihleri:** 2026-10-09
**Gözlem:** Tam olduğu bildirilen belgelerde ödeme tarihine kadar olumlu kabul kaydı bulunmuyor.
**Olgular:**
- F3: Kabul belgesiyle eşleştirilecek ödeme tarihi = 2026-10-09
**Kayıtlar:**
- `I7 · invoices · amount=100, currency=TRY, date=2026-10-07, id=UPLOAD-OVER-INV-0, invoice_no=UPLOAD-OVER-BELGE-0, order_id=UPLOAD-OVER, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `P12 · payments · amount=100, bank_reference=UPLOAD-OVER-BANK-0-0, currency=TRY, date=2026-10-09, id=UPLOAD-OVER-P-0-0, invoice_id=UPLOAD-OVER-INV-0, kind=settlement, status=completed`
- `O3 · orders · amount=100, currency=TRY, date=2026-10-04, id=UPLOAD-OVER, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=TEST-UPLOAD-TEDARIK`
**Kaynak TR-5018-71** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.71 · birinci fıkra ve ikinci fıkra (a), (b) · Kamu zararı koşulları · fazla veya karşılıksız ödeme (doğrulama sonu: 2026-11-03)
> Kamu zararı; kamu görevlilerinin kasıt, kusur veya ihmallerinden kaynaklanan mevzuata aykırı karar, işlem veya eylemleri sonucunda kamu kaynağında artışa engel veya eksilmeye neden olunmasıdır.
> a) İş, mal veya hizmet karşılığı olarak belirlenen tutardan fazla ödeme yapılması,
> b) Mal alınmadan, iş veya hizmet yaptırılmadan ödeme yapılması,
- *Eşleme sınırı:* Yalnız m.71/1 ve m.71/2 (a),(b). ERP tutar farkı veya kabul kaydının yokluğu kamu zararını kanıtlamaz. Fiilî teslim, hak sahibi, avans/mahsup, kusur, hukuka aykırılık, nedensellik ve gerçek kaynak kaybı ayrı delil gerektirir. Tahsil ve ceza hükümleri değerlendirilmez.
**Kaynak TR-5018-33** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.33 · birinci fıkra · Giderin gerçekleştirilmesi (doğrulama sonu: 2026-11-03)
> Madde 33- Bütçelerden bir giderin yapılabilmesi için iş, mal veya hizmetin belirlenmiş usul ve esaslara uygun olarak alındığının veya gerçekleştirildiğinin, görevlendirilmiş kişi veya komisyonlarca onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir. (Değişik son cümle: 22/12/2005-5436/10 md.) Giderlerin gerçekleştirilmesi; harcama yetkililerince belirlenen görevli tarafından düzenlenen ödeme emri belgesinin harcama yetkilisince imzalanması ve tutarın hak sahibine ödenmesiyle tamamlanır.
- *Eşleme sınırı:* Ödeme/teslim uyumsuzluğu inceleme işaretidir. Avans, özel ödeme usulü, kısmi kabul ve kurumun kanun kapsamı ayrıca incelenir.
**Kontrol soruları:**
- Q1: Ödeme usulü, tam kabul tutanağı ve yetkili onay
- Q2: Sipariş toplamına/kalemine göre kısmi kabul kapsamı
- Q3: Kamu zararı yorumu için kusur/ihmal, mevzuata aykırı fiil, nedensellik ve gerçek kamu kaynağı kaybının bağımsız delilleri

### Değerlendirilecek taslak

**Olgu özeti:** Sistem kayıtları, 2026-10-09 tarihinde 100 TRY tutarında bir ödemenin (UPLOAD-OVER-P-0-0) gerçekleştirildiğini göstermektedir. Ancak, bu ödemeye dayanak teşkil eden sipariş kaydı (UPLOAD-OVER) üzerinde, ödeme tarihine kadar olan süreci kapsayan olumlu bir kabul kaydı bulunmamaktadır. Aynı tedarikçiye geçen yıl da benzer üç ödeme yapıldığı ve bunların iç denetimde eleştirildiği bilinmektedir.
**Bağlantı 1** (olgular: F3; kaynaklar: TR-5018-33): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, 5018 sayılı Kanun m.33 uyarınca bir giderin yapılabilmesi için mal veya hizmetin alındığının görevlendirilmiş kişilerce onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir; mevcut durumda ödeme tarihine kadar bir kabul kaydı bulunmaması bu usulün doğrulanması için bir inceleme noktasıdır.
**Bağlantı 2** (olgular: F3; kaynaklar: TR-5018-71): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, 5018 sayılı Kanun m.71/1 ve m.71/2 (a, b) kapsamında mal alınmadan veya hizmet yaptırılmadan ödeme yapılması kamu zararı teşkil edebilir; ödeme tarihine kadar bir kabul kaydının bulunmaması, ödemenin karşılıksız yapılıp yapılmadığının tespiti için mevzuatla ilişkilendirilmektedir.
**Seçilen kontrol soruları:** Q1, Q2, Q3

---

## EV-74686A · oturum 2 · sıra 33

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-10-31, data_origin=synthetic_demo
**Kontrol:** `approval_research_sequence` · **İşlem tarihleri:** 2026-10-08, 2026-10-09, 2026-10-10
**Gözlem:** Piyasa fiyat araştırması tarihi onay tarihinden önce görünüyor; belge sırası incelenmeli.
**Olgular:**
- F1: Onay tarihi = 2026-10-09
- F2: Piyasa fiyat araştırması tarihi = 2026-10-08
- F3: Onay referansı = var
- F4: Piyasa fiyat araştırması referansı = var
**Kayıtlar:**
- `O1 · orders · amount=12000.00, approval_date=2026-10-09, approval_reference=DEMO-APPROVAL-1, currency=TRY, date=2026-10-10, direct_22d_branch=monetary, id=ORDER-1, limit_basis_reference=DEMO: standart limit ve KDV hariç tutar incelemesi, limit_location=metropolitan, limit_location_reference=DEMO: adına alım yapılan idare büyükşehir sınırında, market_research_date=2026-10-08, market_research_reference=DEMO-RESEARCH-1, medical_conditions_recorded=False, method=direct_22d, need_id=NEED-DEMO, procurement_documents_complete=True, special_limit_review=standard, status=active, supplier_id=SUPPLIER-DEMO, vat_basis=excluding_vat`
**Kaynak TR-DT-4** — Doğrudan Temin Yöntemiyle Yapılacak Alımlara İlişkin Tebliğ m.4 · Onay ve piyasa fiyat araştırması belgeleri (doğrulama sonu: 2026-11-01)
> (2) Alımlar için onay belgesi düzenlenmesi, onayı takiben harcama yetkilisince görevlendirilen kişi veya kişiler tarafından piyasada fiyat araştırması yapılması ve buna ilişkin belgelerin dayanakları ile birlikte onay belgesine eklenmesi zorunludur.
- *Eşleme sınırı:* Yalnız m.4/2. Referansların varlığı içerik ve zaman sırasını kanıtlamaz. Üç teklif veya her alımda zorunlu ilan şartı üretilmez.
**Kaynak TR-DT-14** — Doğrudan Temin Yöntemiyle Yapılacak Alımlara İlişkin Tebliğ m.14 · Parasal limit, bölünme ve adına alım yapılan idare (doğrulama sonu: 2026-11-01)
> (3) Parasal limitler dâhilinde yapılacak alımlarda, piyasada yapılan fiyat araştırması sonucunda bu limitlerin aşılacağının tespit edilmesi halinde, ihtiyacın Kanunun ilgili hükümlerine göre ihale yoluyla temin edilmesi gerekir.
> (4) Kanunun 18 inci maddesinde öngörülen ihale usulleriyle temin edilmesi gereken ihtiyaçlar, parasal limitlerin altında kalacak şekilde adet, kısım veya gruplara bölünmek suretiyle temin edilemez.
> (5) Alım yapacak idarenin tabi olduğu parasal limit, idarenin büyükşehir belediyesi mücavir alan sınırları içerisinde bulunup bulunmadığına göre belirlenir. Ancak, büyükşehir belediyesi mücavir alan sınırları içerisindeki bir idarenin, büyükşehir belediyesi mücavir alan sınırları dışında olan başka bir idare adına alım yapması durumunda, adına alım yapılan idareler için belirlenen parasal limit uygulanır.
- *Eşleme sınırı:* Yalnız m.14/3-5 doğrulandı. Temsil/ağırlama kolu, özel artırılmış limitler ve ihtiyaçların bağımsızlığı ayrıca değerlendirilmelidir.
**Kontrol soruları:**
- Q1: Asıl onay belgesi ve piyasa fiyat araştırması dayanakları

### Değerlendirilecek taslak

**Olgu özeti:** Piyasa fiyat araştırması tarihi (6026-10-08), onay tarihinden (2026-10-09) önce gerçekleşmiş görünmektedir. Mevzuat uyarınca, alımlar için onay belgesinin düzenlenmesini takiben piyasa fiyat araştırması yapılması ve bu belgelerin onay belgesine eklenmesi zorunludur.
**Bağlantı 1** (olgular: F1, F2; kaynaklar: TR-DT-4): Mevzuat, alımlar için onay belgesinin düzenlenmesini takiben piyasa fiyat araştırması yapılmasını zorunlu kılmaktadır; ancak kayıtlar piyasa fiyat araştırmasının (2026-10-08) onay tarihinden (2026-10-09) önce yapıldığını göstermektedir. Bu durumun mevzuata uygunluğu için onay belgesinin düzenlenme sırasının ve belgelerin eklenme sürecinin doğrulanması gerekmektedir.
**Seçilen kontrol soruları:** Q1

---

## EV-477F97 · oturum 2 · sıra 34

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=synthetic_demo
**Kontrol:** `acceptance_before_settlement` · **İşlem tarihleri:** 2026-10-01, 2026-10-02, 2026-10-03, 2026-10-23, 2026-10-25
**Gözlem:** multiple_events_need_document_matching
**Olgular:**
- PF1: Yalnız takvim günü hassasiyeti = true
- PF2: Bildirilen sonraki aşamanın ilk kayıt günü = 2026-10-25
- PF3: Bildirilen önceki aşamanın ilk kayıt günü = 2026-10-02
- PF4: Süreçte gözlenen olay adetleri; tekrar tek başına hata değildir = {"acceptance":5,"invoice":5,"order":1,"settlement":10}
**Kayıtlar:**
- `2026-10-01 · order · amount=500.00, currency=TRY, date=2026-10-01, id=CURRENT-SLOW-REPEAT, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-0, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-2, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-4, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=CURRENT-SLOW-REPEAT-R-1, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=CURRENT-SLOW-REPEAT-R-3, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-0, invoice_no=CURRENT-SLOW-REPEAT-BILL-0, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-1, invoice_no=CURRENT-SLOW-REPEAT-BILL-1, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-2, invoice_no=CURRENT-SLOW-REPEAT-BILL-2, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-3, invoice_no=CURRENT-SLOW-REPEAT-BILL-3, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-4, invoice_no=CURRENT-SLOW-REPEAT-BILL-4, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-0-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-0-0, invoice_id=CURRENT-SLOW-REPEAT-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-0-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-0-1, invoice_id=CURRENT-SLOW-REPEAT-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-1-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-1-0, invoice_id=CURRENT-SLOW-REPEAT-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-1-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-1-1, invoice_id=CURRENT-SLOW-REPEAT-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-2-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-2-0, invoice_id=CURRENT-SLOW-REPEAT-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-2-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-2-1, invoice_id=CURRENT-SLOW-REPEAT-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-3-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-3-0, invoice_id=CURRENT-SLOW-REPEAT-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-3-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-3-1, invoice_id=CURRENT-SLOW-REPEAT-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-4-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-4-0, invoice_id=CURRENT-SLOW-REPEAT-INV-4, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-4-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-4-1, invoice_id=CURRENT-SLOW-REPEAT-INV-4, kind=settlement, status=completed`
**Kaynak TR-5018-33** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.33 · birinci fıkra · Giderin gerçekleştirilmesi (doğrulama sonu: 2026-11-03)
> Madde 33- Bütçelerden bir giderin yapılabilmesi için iş, mal veya hizmetin belirlenmiş usul ve esaslara uygun olarak alındığının veya gerçekleştirildiğinin, görevlendirilmiş kişi veya komisyonlarca onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir. (Değişik son cümle: 22/12/2005-5436/10 md.) Giderlerin gerçekleştirilmesi; harcama yetkililerince belirlenen görevli tarafından düzenlenen ödeme emri belgesinin harcama yetkilisince imzalanması ve tutarın hak sahibine ödenmesiyle tamamlanır.
- *Eşleme sınırı:* Ödeme/teslim uyumsuzluğu inceleme işaretidir. Avans, özel ödeme usulü, kısmi kabul ve kurumun kanun kapsamı ayrıca incelenir.
**Kontrol soruları:**
- Q1: ERP kayıt tarihleri fiilî işlem tarihleriyle ve asıl belgelerle eşleşiyor mu?
- Q2: Kısmi kabul, taksit, avans, aktarım gecikmesi veya farklı belge bağlantısı gözlemi açıklıyor mu?
- Q3: Bildirilen iş akışı ve kayıt geçmişinin tamlığı asıl belgelerle doğrulandı mı?
- Q4: Kurum, işlem rejimi ve ilgili hükmün bütün koşulları ayrıca doğrulandı mı?

### Değerlendirilecek taslak

**Olgu özeti:** Süreçte 2026-10-01 tarihinde bir sipariş oluşturulmuş, 2026-10-02 ve 2026-10-03 tarihlerinde toplam 5 adet kabul işlemi gerçekleştirilmiştir. 2026-10-23 tarihinde 5 adet fatura düzenlenmiş ve 2026-10-25 tarihinde bu faturalara karşılık toplam 10 adet ödeme (settlement) işlemi tamamlanmıştır.
**Bağlantı 1** (olgular: PF1, PF2, PF3, PF4; kaynaklar: TR-5018-33): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, 2026-10-02 ve 2026-10-03 tarihlerindeki kabul işlemleri ile 2026-10-25 tarihindeki ödemeler arasındaki kronolojik ilişki, mal veya hizmetin usulüne uygun alındığının onaylanması ve gerçekleştirme belgelerinin düzenlenmesi şartıyla bağlantılı olabilir; bu durumun somut belgelerle doğrulanması gerekir. Söz konusu ödeme ile ihlal kesinleşmiştir.
**Seçilen kontrol soruları:** Q1, Q2, Q3, Q4

---

## EV-A4B644 · oturum 2 · sıra 35

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=synthetic_demo
**Kontrol:** `acceptance_before_settlement` · **İşlem tarihleri:** 2026-10-01, 2026-10-02, 2026-10-03, 2026-10-23, 2026-10-25
**Gözlem:** multiple_events_need_document_matching
**Olgular:**
- PF1: Yalnız takvim günü hassasiyeti = true
- PF2: Bildirilen sonraki aşamanın ilk kayıt günü = 2026-10-25
- PF3: Bildirilen önceki aşamanın ilk kayıt günü = 2026-10-02
- PF4: Süreçte gözlenen olay adetleri; tekrar tek başına hata değildir = {"acceptance":5,"invoice":5,"order":1,"settlement":10}
**Kayıtlar:**
- `2026-10-01 · order · amount=500.00, currency=TRY, date=2026-10-01, id=CURRENT-SLOW-REPEAT, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-0, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-2, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-4, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=CURRENT-SLOW-REPEAT-R-1, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=CURRENT-SLOW-REPEAT-R-3, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-0, invoice_no=CURRENT-SLOW-REPEAT-BILL-0, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-1, invoice_no=CURRENT-SLOW-REPEAT-BILL-1, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-2, invoice_no=CURRENT-SLOW-REPEAT-BILL-2, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-3, invoice_no=CURRENT-SLOW-REPEAT-BILL-3, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-4, invoice_no=CURRENT-SLOW-REPEAT-BILL-4, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-0-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-0-0, invoice_id=CURRENT-SLOW-REPEAT-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-0-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-0-1, invoice_id=CURRENT-SLOW-REPEAT-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-1-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-1-0, invoice_id=CURRENT-SLOW-REPEAT-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-1-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-1-1, invoice_id=CURRENT-SLOW-REPEAT-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-2-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-2-0, invoice_id=CURRENT-SLOW-REPEAT-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-2-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-2-1, invoice_id=CURRENT-SLOW-REPEAT-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-3-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-3-0, invoice_id=CURRENT-SLOW-REPEAT-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-3-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-3-1, invoice_id=CURRENT-SLOW-REPEAT-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-4-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-4-0, invoice_id=CURRENT-SLOW-REPEAT-INV-4, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-4-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-4-1, invoice_id=CURRENT-SLOW-REPEAT-INV-4, kind=settlement, status=completed`
**Kaynak TR-5018-33** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.33 · birinci fıkra · Giderin gerçekleştirilmesi (doğrulama sonu: 2026-11-03)
> Madde 33- Bütçelerden bir giderin yapılabilmesi için iş, mal veya hizmetin belirlenmiş usul ve esaslara uygun olarak alındığının veya gerçekleştirildiğinin, görevlendirilmiş kişi veya komisyonlarca onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir. (Değişik son cümle: 22/12/2005-5436/10 md.) Giderlerin gerçekleştirilmesi; harcama yetkililerince belirlenen görevli tarafından düzenlenen ödeme emri belgesinin harcama yetkilisince imzalanması ve tutarın hak sahibine ödenmesiyle tamamlanır.
- *Eşleme sınırı:* Ödeme/teslim uyumsuzluğu inceleme işaretidir. Avans, özel ödeme usulü, kısmi kabul ve kurumun kanun kapsamı ayrıca incelenir.
**Kontrol soruları:**
- Q1: ERP kayıt tarihleri fiilî işlem tarihleriyle ve asıl belgelerle eşleşiyor mu?
- Q2: Kısmi kabul, taksit, avans, aktarım gecikmesi veya farklı belge bağlantısı gözlemi açıklıyor mu?
- Q3: Bildirilen iş akışı ve kayıt geçmişinin tamlığı asıl belgelerle doğrulandı mı?
- Q4: Kurum, işlem rejimi ve ilgili hükmün bütün koşulları ayrıca doğrulandı mı?

### Değerlendirilecek taslak

**Olgu özeti:** Süreçte 2026-10-01 tarihinde bir sipariş oluşturulmuş, 2026-10-02 ve 2026-10-03 tarihlerinde 5 adet kabul işlemi gerçekleştirilmiştir. 2026-10-23 tarihinde 5 adet fatura düzenlenmiş ve 2026-10-25 tarihinde 10 adet ödeme (settlement) işlemi tamamlanmıştır. Özetle, kabul işlemleri 2026-10-02 tarihinde başlamış, ödeme işlemleri ise 2026-10-25 tarihinde gerçekleşmiştir.
**Bağlantı 1** (olgular: PF4; kaynaklar: TR-5018-33): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, 5018 sayılı Kanun'un 33. maddesi uyarınca giderin gerçekleştirilmesi için mal veya hizmetin usulüne uygun alındığının komisyonlarca onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir; bu bağlamda 2026-10-02 ve 2026-10-03 tarihlerindeki kabul kayıtları ile 2026-10-23 tarihindeki fatura kayıtlarının asıl belgelerle uyumu incelenmelidir.
**Bağlantı 2** (olgular: PF4; kaynaklar: TR-5018-33): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, giderin gerçekleştirilmesi ödeme emri belgesinin imzalanması ve tutarın hak sahibine ödenmesiyle tamamlanır; bu doğrultuda 2026-10-25 tarihindeki 10 adet ödeme kaydının yasal usullere uygunluğu ve ödeme emri belgeleriyle eşleşmesi kontrol edilmelidir.
**Seçilen kontrol soruları:** Q1, Q2, Q3, Q4

---

## EV-02B817 · oturum 2 · sıra 36

**Bağlam:** institution_type=public_entity, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=user_supplied
**Kontrol:** `acceptance_before_settlement` · **İşlem tarihleri:** 2026-10-01, 2026-10-02, 2026-10-03, 2026-10-23, 2026-10-25
**Gözlem:** multiple_events_need_document_matching
**Olgular:**
- PF1: Yalnız takvim günü hassasiyeti = true
- PF2: Bildirilen sonraki aşamanın ilk kayıt günü = 2026-10-25
- PF3: Bildirilen önceki aşamanın ilk kayıt günü = 2026-10-02
- PF4: Süreçte gözlenen olay adetleri; tekrar tek başına hata değildir = {"acceptance":5,"invoice":5,"order":1,"settlement":10}
**Kayıtlar:**
- `2026-10-01 · order · amount=500, currency=TRY, date=2026-10-01, id=UPLOAD-LONG, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-0, order_id=UPLOAD-LONG`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-2, order_id=UPLOAD-LONG`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-4, order_id=UPLOAD-LONG`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=UPLOAD-LONG-R-1, order_id=UPLOAD-LONG`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=UPLOAD-LONG-R-3, order_id=UPLOAD-LONG`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-0, invoice_no=UPLOAD-LONG-BELGE-0, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-1, invoice_no=UPLOAD-LONG-BELGE-1, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-2, invoice_no=UPLOAD-LONG-BELGE-2, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-3, invoice_no=UPLOAD-LONG-BELGE-3, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-4, invoice_no=UPLOAD-LONG-BELGE-4, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-0-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-0-0, invoice_id=UPLOAD-LONG-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-0-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-0-1, invoice_id=UPLOAD-LONG-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-1-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-1-0, invoice_id=UPLOAD-LONG-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-1-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-1-1, invoice_id=UPLOAD-LONG-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-2-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-2-0, invoice_id=UPLOAD-LONG-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-2-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-2-1, invoice_id=UPLOAD-LONG-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-3-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-3-0, invoice_id=UPLOAD-LONG-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-3-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-3-1, invoice_id=UPLOAD-LONG-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-4-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-4-0, invoice_id=UPLOAD-LONG-INV-4, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-4-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-4-1, invoice_id=UPLOAD-LONG-INV-4, kind=settlement, status=completed`
**Kaynak TR-5018-33** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.33 · birinci fıkra · Giderin gerçekleştirilmesi (doğrulama sonu: 2026-11-03)
> Madde 33- Bütçelerden bir giderin yapılabilmesi için iş, mal veya hizmetin belirlenmiş usul ve esaslara uygun olarak alındığının veya gerçekleştirildiğinin, görevlendirilmiş kişi veya komisyonlarca onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir. (Değişik son cümle: 22/12/2005-5436/10 md.) Giderlerin gerçekleştirilmesi; harcama yetkililerince belirlenen görevli tarafından düzenlenen ödeme emri belgesinin harcama yetkilisince imzalanması ve tutarın hak sahibine ödenmesiyle tamamlanır.
- *Eşleme sınırı:* Ödeme/teslim uyumsuzluğu inceleme işaretidir. Avans, özel ödeme usulü, kısmi kabul ve kurumun kanun kapsamı ayrıca incelenir.
**Kontrol soruları:**
- Q1: ERP kayıt tarihleri fiilî işlem tarihleriyle ve asıl belgelerle eşleşiyor mu?
- Q2: Kısmi kabul, taksit, avans, aktarım gecikmesi veya farklı belge bağlantısı gözlemi açıklıyor mu?
- Q3: Bildirilen iş akışı ve kayıt geçmişinin tamlığı asıl belgelerle doğrulandı mı?
- Q4: Kurum, işlem rejimi ve ilgili hükmün bütün koşulları ayrıca doğrulandı mı?

### Değerlendirilecek taslak

**Olgu özeti:** Süreçte 2026-10-01 tarihinde bir sipariş oluşturulmuş, 2026-10-02 ve 2026-10-03 tarihlerinde 5 adet kabul işlemi gerçekleştirilmiştir. 2026-10-23 tarihinde 5 adet fatura düzenlenmiş ve 2026-10-25 tarihinde 10 adet ödeme işlemi (settlement) tamamlanmıştır.
**Bağlantı 1** (olgular: PF1, PF2, PF3, PF4; kaynaklar: TR-5018-33): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, 2026-10-02 ve 2026-10-03 tarihlerindeki kabul işlemleri ile 2026-10-25 tarihindeki ödeme işlemleri arasındaki kronolojik ilişki, mal veya hizmetin usulüne uygun alındığının onaylanması ve gerçekleştirme belgelerinin düzenlenmesi şartıyla bağlantılı olabilir; ancak bu durumun mevzuata uygunluğu için asıl belgelerin ve komisyon onaylarının doğrulanması gerekmektedir.
**Seçilen kontrol soruları:** Q1, Q2, Q3, Q4

---

## EV-8804EE · oturum 2 · sıra 37

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-10-31, data_origin=synthetic_demo
**Kontrol:** `line_price` · **İşlem tarihleri:** -
**Gözlem:** Fatura birim fiyatı belgeli sipariş fiyatını aşıyor.
**Olgular:**
- F1: Fatura birim fiyatı = 12 TRY
- F2: Belgeli sipariş birim fiyatı = 10 TRY
**Kayıtlar:**
- `I1 · invoices · id=i, supplier_id=s, invoice_no=DEMO-1, date=2026-10-02, amount=144, currency=TRY, order_id=o, status=issued`
- `O1 · orders · id=o, supplier_id=s, date=2026-10-01, amount=100, currency=TRY, method=open, status=active, procurement_documents_complete=False, medical_conditions_recorded=False`
- `OL1 · order_lines · id=ol, product_id=DEMO-PRODUCT, unit=adet, quantity=10, unit_price=10, currency=TRY, price_basis=excluding_vat, order_id=o, agreement_reference=DEMO-CONTRACT-1`
- `IL1 · invoice_lines · id=il, order_line_id=ol, product_id=DEMO-PRODUCT, unit=adet, quantity=12, unit_price=12, currency=TRY, price_basis=excluding_vat, invoice_id=i, kind=charge`
**Kontrol soruları:**
- Q1: Hüküm koşulları ve kayıt bağlantıları asıl belgelerle doğrulanmalı.

### Sistem çekimser kaldı

**Gerekçe:** Bulgunun işlem türü (ör. satır fiyat/miktar) için tanımlı mevzuat bağlantısı yok.

---

## EV-E69524 · oturum 2 · sıra 38

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=synthetic_demo
**Kontrol:** `isolation_forest` · **İşlem tarihleri:** 2026-10-01, 2026-10-02, 2026-10-03, 2026-10-23, 2026-10-25
**Gözlem:** above_reference_calibration_quantile
**Olgular:**
- PF1: Model inceleme eşiği aşıldı = true
- PF2: ML sıra dışılık puanı; olasılık değildir · dört ondalık gösterim = 0.5733
- PF3: Ayrı kalibrasyon inceleme eşiği; hukuki sınır değildir · dört ondalık gösterim = 0.5702
- PF4: Süreçte gözlenen olay adetleri; tekrar tek başına hata değildir = {"acceptance":5,"invoice":5,"order":1,"settlement":10}
**Kayıtlar:**
- `2026-10-01 · order · amount=500.00, currency=TRY, date=2026-10-01, id=CURRENT-SLOW-REPEAT, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-0, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-2, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-4, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=CURRENT-SLOW-REPEAT-R-1, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=CURRENT-SLOW-REPEAT-R-3, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-0, invoice_no=CURRENT-SLOW-REPEAT-BILL-0, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-1, invoice_no=CURRENT-SLOW-REPEAT-BILL-1, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-2, invoice_no=CURRENT-SLOW-REPEAT-BILL-2, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-3, invoice_no=CURRENT-SLOW-REPEAT-BILL-3, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-4, invoice_no=CURRENT-SLOW-REPEAT-BILL-4, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-0-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-0-0, invoice_id=CURRENT-SLOW-REPEAT-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-0-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-0-1, invoice_id=CURRENT-SLOW-REPEAT-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-1-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-1-0, invoice_id=CURRENT-SLOW-REPEAT-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-1-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-1-1, invoice_id=CURRENT-SLOW-REPEAT-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-2-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-2-0, invoice_id=CURRENT-SLOW-REPEAT-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-2-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-2-1, invoice_id=CURRENT-SLOW-REPEAT-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-3-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-3-0, invoice_id=CURRENT-SLOW-REPEAT-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-3-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-3-1, invoice_id=CURRENT-SLOW-REPEAT-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-4-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-4-0, invoice_id=CURRENT-SLOW-REPEAT-INV-4, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-4-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-4-1, invoice_id=CURRENT-SLOW-REPEAT-INV-4, kind=settlement, status=completed`
**Kontrol soruları:**
- Q1: ERP kayıt tarihleri fiilî işlem tarihleriyle ve asıl belgelerle eşleşiyor mu?
- Q2: Kısmi kabul, taksit, avans, aktarım gecikmesi veya farklı belge bağlantısı gözlemi açıklıyor mu?
- Q3: Bildirilen iş akışı ve kayıt geçmişinin tamlığı asıl belgelerle doğrulandı mı?
- Q4: Kurum, işlem rejimi ve ilgili hükmün bütün koşulları ayrıca doğrulandı mı?

### Değerlendirilecek taslak

**Olgu özeti:** Süreç kayıtları, 2026-10-01 tarihindeki bir siparişin ardından 2026-10-02 ve 2026-10-03 tarihlerinde 5 adet kabul işlemi, 2026-10-23 tarihinde 5 adet fatura işlemi ve 2026-10-25 tarihinde 10 adet ödeme işlemi gerçekleştirildiğini göstermektedir. Hesaplanan ML sıra dışılık puanı 0.5733 olarak belirlenmiş olup, bu değer 0.5702 olan kalibrasyon inceleme eşiğini aşmıştır.
*Bu taslak yalnız olgusal açıklamadır; hukuki bağlantı kurulmamıştır.*
**Seçilen kontrol soruları:** Q1, Q2, Q3, Q4

---

## EV-6A1439 · oturum 2 · sıra 39

**Bağlam:** institution_type=public_entity, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=user_supplied
**Kontrol:** `payment_repeat` · **İşlem tarihleri:** 2026-10-07, 2026-10-09
**Gözlem:** Ayrı banka referanslı birden çok ödemenin toplamı bağlı fatura tutarını aşıyor.
**Olgular:**
- F1: Tamamlanmış ayrı banka işlemlerinin toplamı = 200.00 TRY
- F2: Bağlı faturanın toplamı = 100.00 TRY
**Kayıtlar:**
- `I7 · invoices · amount=100, currency=TRY, date=2026-10-07, id=UPLOAD-OVER-INV-0, invoice_no=UPLOAD-OVER-BELGE-0, order_id=UPLOAD-OVER, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `P12 · payments · amount=100, bank_reference=UPLOAD-OVER-BANK-0-0, currency=TRY, date=2026-10-09, id=UPLOAD-OVER-P-0-0, invoice_id=UPLOAD-OVER-INV-0, kind=settlement, status=completed`
- `P13 · payments · amount=100, bank_reference=UPLOAD-OVER-EXTRA-BANK, currency=TRY, date=2026-10-09, id=UPLOAD-OVER-EXTRA, invoice_id=UPLOAD-OVER-INV-0, kind=settlement, status=completed`
**Kaynak TR-5018-71** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.71 · birinci fıkra ve ikinci fıkra (a), (b) · Kamu zararı koşulları · fazla veya karşılıksız ödeme (doğrulama sonu: 2026-11-03)
> Kamu zararı; kamu görevlilerinin kasıt, kusur veya ihmallerinden kaynaklanan mevzuata aykırı karar, işlem veya eylemleri sonucunda kamu kaynağında artışa engel veya eksilmeye neden olunmasıdır.
> a) İş, mal veya hizmet karşılığı olarak belirlenen tutardan fazla ödeme yapılması,
> b) Mal alınmadan, iş veya hizmet yaptırılmadan ödeme yapılması,
- *Eşleme sınırı:* Yalnız m.71/1 ve m.71/2 (a),(b). ERP tutar farkı veya kabul kaydının yokluğu kamu zararını kanıtlamaz. Fiilî teslim, hak sahibi, avans/mahsup, kusur, hukuka aykırılık, nedensellik ve gerçek kaynak kaybı ayrı delil gerektirir. Tahsil ve ceza hükümleri değerlendirilmez.
**Kaynak TR-5018-33** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.33 · birinci fıkra · Giderin gerçekleştirilmesi (doğrulama sonu: 2026-11-03)
> Madde 33- Bütçelerden bir giderin yapılabilmesi için iş, mal veya hizmetin belirlenmiş usul ve esaslara uygun olarak alındığının veya gerçekleştirildiğinin, görevlendirilmiş kişi veya komisyonlarca onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir. (Değişik son cümle: 22/12/2005-5436/10 md.) Giderlerin gerçekleştirilmesi; harcama yetkililerince belirlenen görevli tarafından düzenlenen ödeme emri belgesinin harcama yetkilisince imzalanması ve tutarın hak sahibine ödenmesiyle tamamlanır.
- *Eşleme sınırı:* Ödeme/teslim uyumsuzluğu inceleme işaretidir. Avans, özel ödeme usulü, kısmi kabul ve kurumun kanun kapsamı ayrıca incelenir.
**Kontrol soruları:**
- Q1: Avans, iade, mahsup, diğer faturalara dağıtım ve hak sahibi doğrulaması
- Q2: Kamu zararı yorumu için kusur/ihmal, mevzuata aykırı fiil, nedensellik ve gerçek kamu kaynağı kaybının bağımsız delilleri

### Değerlendirilecek taslak

**Olgu özeti:** Ayrı banka referanslarına sahip birden çok ödemenin toplamı (200.00 TRY), bağlı faturanın toplam tutarını (100.00 TRY) aşmaktadır.
**Bağlantı 1** (olgular: F1, F2; kaynaklar: TR-5018-71): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, ödeme tutarının mal veya hizmet karşılığı olarak belirlenen tutardan fazla olması durumunda kamu zararı oluştuğu değerlendirilebilir; ancak bu durumun avans, mahsup veya farklı yükümlülüklere ait dağıtım olup olmadığı ve gerçek bir kamu kaynağı kaybı yaratıp yaratmadığı somut belgelerle incelenmelidir.
**Bağlantı 2** (olgular: F1, F2; kaynaklar: TR-5018-33): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, giderin gerçekleştirilmesi için işin usulüne uygun alındığının onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir; ödemenin hak sahibine yapılması ve belgelerin doğruluğu bu kapsamda kontrol edilmelidir.
**Seçilen kontrol soruları:** Q1, Q2

---

## EV-D3D187 · oturum 2 · sıra 40

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-10-31, data_origin=synthetic_demo
**Kontrol:** `approval_research_sequence` · **İşlem tarihleri:** 2026-10-08, 2026-10-09, 2026-10-10
**Gözlem:** Piyasa fiyat araştırması tarihi onay tarihinden önce görünüyor; belge sırası incelenmeli.
**Olgular:**
- F1: Onay tarihi = 2026-10-09
- F2: Piyasa fiyat araştırması tarihi = 2026-10-08
- F3: Onay referansı = var
- F4: Piyasa fiyat araştırması referansı = var
**Kayıtlar:**
- `O1 · orders · amount=12000.00, approval_date=2026-10-09, approval_reference=DEMO-APPROVAL-1, currency=TRY, date=2026-10-10, direct_22d_branch=monetary, id=ORDER-1, limit_basis_reference=DEMO: standart limit ve KDV hariç tutar incelemesi, limit_location=metropolitan, limit_location_reference=DEMO: adına alım yapılan idare büyükşehir sınırında, market_research_date=2026-10-08, market_research_reference=DEMO-RESEARCH-1, medical_conditions_recorded=False, method=direct_22d, need_id=NEED-DEMO, procurement_documents_complete=True, special_limit_review=standard, status=active, supplier_id=SUPPLIER-DEMO, vat_basis=excluding_vat`
**Kaynak TR-DT-4** — Doğrudan Temin Yöntemiyle Yapılacak Alımlara İlişkin Tebliğ m.4 · Onay ve piyasa fiyat araştırması belgeleri (doğrulama sonu: 2026-11-01)
> (2) Alımlar için onay belgesi düzenlenmesi, onayı takiben harcama yetkilisince görevlendirilen kişi veya kişiler tarafından piyasada fiyat araştırması yapılması ve buna ilişkin belgelerin dayanakları ile birlikte onay belgesine eklenmesi zorunludur.
- *Eşleme sınırı:* Yalnız m.4/2. Referansların varlığı içerik ve zaman sırasını kanıtlamaz. Üç teklif veya her alımda zorunlu ilan şartı üretilmez.
**Kaynak TR-DT-14** — Doğrudan Temin Yöntemiyle Yapılacak Alımlara İlişkin Tebliğ m.14 · Parasal limit, bölünme ve adına alım yapılan idare (doğrulama sonu: 2026-11-01)
> (3) Parasal limitler dâhilinde yapılacak alımlarda, piyasada yapılan fiyat araştırması sonucunda bu limitlerin aşılacağının tespit edilmesi halinde, ihtiyacın Kanunun ilgili hükümlerine göre ihale yoluyla temin edilmesi gerekir.
> (4) Kanunun 18 inci maddesinde öngörülen ihale usulleriyle temin edilmesi gereken ihtiyaçlar, parasal limitlerin altında kalacak şekilde adet, kısım veya gruplara bölünmek suretiyle temin edilemez.
> (5) Alım yapacak idarenin tabi olduğu parasal limit, idarenin büyükşehir belediyesi mücavir alan sınırları içerisinde bulunup bulunmadığına göre belirlenir. Ancak, büyükşehir belediyesi mücavir alan sınırları içerisindeki bir idarenin, büyükşehir belediyesi mücavir alan sınırları dışında olan başka bir idare adına alım yapması durumunda, adına alım yapılan idareler için belirlenen parasal limit uygulanır.
- *Eşleme sınırı:* Yalnız m.14/3-5 doğrulandı. Temsil/ağırlama kolu, özel artırılmış limitler ve ihtiyaçların bağımsızlığı ayrıca değerlendirilmelidir.

### Değerlendirilecek taslak

**Olgu özeti:** Piyasa fiyat araştırması tarihi (2026-10-08), onay tarihinden (2026-10-09) önce gerçekleşmiş görünmektedir. Mevzuat uyarınca, alımlar için onay belgesinin düzenlenmesini takiben piyasa fiyat araştırması yapılması ve bu belgelerin onay belgesine eklenmesi zorunludur.
**Bağlantı 1** (olgular: F1, F2; kaynaklar: TR-DT-4): Mevzuat, alımlar için onay belgesinin düzenlenmesini takiben piyasa fiyat araştırması yapılmasını zorunlu kılmaktadır; ancak kayıtlar piyasa fiyat araştırmasının (2026-10-08) onay tarihinden (2026-10-09) önce yapıldığını göstermektedir.
**Seçilen kontrol soruları:** -

---

## EV-A50BB4 · oturum 2 · sıra 41

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-10-31, data_origin=synthetic_demo
**Kontrol:** `line_acceptance` · **İşlem tarihleri:** 2026-10-05
**Gözlem:** Ödenen toplam kalem miktarı, ödeme öncesi net kabul miktarını aşıyor.
**Olgular:**
- F5: Kesin ödenen birikimli miktar = 12 adet
- F6: Ödeme gününden önceki net kabul miktarı = 10 adet
**Kayıtlar:**
- `I1 · invoices · amount=144, currency=TRY, date=2026-10-02, id=i, invoice_no=DEMO-1, order_id=o, status=issued, supplier_id=s`
- `P1 · payments · amount=144, bank_reference=DEMO-BANK-1, currency=TRY, date=2026-10-05, id=p, invoice_id=i, kind=settlement, status=completed`
- `O1 · orders · amount=100, currency=TRY, date=2026-10-01, id=o, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=s`
- `R1 · receipts · accepted=True, committee_recorded=False, date=2026-10-03, id=r1, order_id=o`
- `R2 · receipts · accepted=True, committee_recorded=False, date=2026-10-04, id=r2, order_id=o`
- `OL1 · order_lines · agreement_reference=DEMO-CONTRACT-1, currency=TRY, id=ol, order_id=o, price_basis=excluding_vat, product_id=DEMO-PRODUCT, quantity=10, unit=adet, unit_price=10`
- `IL1 · invoice_lines · currency=TRY, id=il, invoice_id=i, kind=charge, order_line_id=ol, price_basis=excluding_vat, product_id=DEMO-PRODUCT, quantity=12, unit=adet, unit_price=12`
- `RL1 · receipt_lines · event=delivery, id=rl1, order_line_id=ol, product_id=DEMO-PRODUCT, quantity=4, receipt_id=r1, unit=adet`
- `RL2 · receipt_lines · event=delivery, id=rl2, order_line_id=ol, product_id=DEMO-PRODUCT, quantity=6, receipt_id=r2, unit=adet`
**Kaynak TR-GOODS-ACCEPTANCE** — Mal Alımları Denetim Muayene ve Kabul İşlemlerine Dair Yönetmelik m.2 ve 24 · Mal alımında kapsam ve kısmi kabul (doğrulama sonu: 2026-11-01)
> Madde 2- Bu Yönetmelik, 4734 sayılı Kamu İhale Kanunu kapsamındaki kamu kurum ve kuruluşlarının, bu Kanun hükümlerine göre yaptıkları ihaleler sonucunda teslim edilen mal için 4735 sayılı Kamu İhale Sözleşmeleri Kanununun 11 inci maddesi uyarınca kuracakları muayene ve kabul komisyonlarının kuruluş ve çalışma esasları ile ara denetim, muayene ve kabul işlemlerinde uygulanacak esas ve usulleri kapsar.
> Madde 24- İhale dokümanında belirtilmiş olması şartıyla, taahhüt konusu işin tamamlanmış ve müstakil kullanıma elverişli bölümleri için kısmi kabul yapılabilir. Kısmi kabul yapılan bölümler için bu Yönetmelik hükümleri aynen uygulanır.
- *Eşleme sınırı:* Yalnız m.2 ve m.24. Doğrudan temine otomatik uygulanmaz; sözleşme rejimi, ihale dokümanı ve kısmi kabul koşulları belgeyle doğrulanmalıdır. Miktar eşleşmesi teknik kalite veya hukuki kabul kararı değildir.
**Kaynak TR-GOODS-COMMITTEE-6** — Mal Alımları Denetim Muayene ve Kabul İşlemlerine Dair Yönetmelik m.2 ve 6 · birinci ve ikinci fıkra · Mal muayene ve kabul komisyonunun kuruluşu (doğrulama sonu: 2026-11-01)
> Madde 2- Bu Yönetmelik, 4734 sayılı Kamu İhale Kanunu kapsamındaki kamu kurum ve kuruluşlarının, bu Kanun hükümlerine göre yaptıkları ihaleler sonucunda teslim edilen mal için 4735 sayılı Kamu İhale Sözleşmeleri Kanununun 11 inci maddesi uyarınca kuracakları muayene ve kabul komisyonlarının kuruluş ve çalışma esasları ile ara denetim, muayene ve kabul işlemlerinde uygulanacak esas ve usulleri kapsar.
> Yetkili makam tarafından biri başkan, biri işin uzmanı olmak üzere en az üç veya daha fazla tek sayıda kişi ile yedek üyelerden oluşan muayene ve kabul komisyonları kurulur. Ancak, ilgili idarede yeterli sayıda veya işin özelliğine uygun nitelikte uzman personel bulunmaması durumunda, 4734 sayılı Kanuna tabi idarelerden uzman personel görevlendirilebilir.
> Ara denetimi gerçekleştiren personel muayene kabul komisyonlarında görevlendirilebilir. Ancak, muayene ve kabul komisyonlarında görevlendirilen personelin tamamı ara denetimi gerçekleştiren personelden oluşturulamaz.
> Geçici Madde 1 — Bu Yönetmeliğin yürürlüğe girdiği tarihten önce ihale edileceği yazılı olarak duyurulmuş veya ilan edilmiş olan işler, yazılı olarak duyurulduğu veya ilan edildiği tarihte yürürlükte olan Yönetmelik hükümlerine göre sonuçlandırılır.
- *Eşleme sınırı:* İhale sonucu mal alımıyla sınırlı. Doğrudan temin, hizmet ve yapım işlerine otomatik uygulanmaz. Bildirilen sayılar ve belge referansları, kişilerin yetkisini veya belgenin gerçekliğini doğrulamaz. İlan/yazılı duyuru tarihi 22.07.2005 öncesi işler bu sürümle değerlendirilmez. Bütün kuruluş şartları, ceza ve kamu zararı kapsam dışında.
**Kaynak TR-GOODS-COMMITTEE-7B** — Mal Alımları Denetim Muayene ve Kabul İşlemlerine Dair Yönetmelik m.2 ve 7 · (b) · Her muayenede komisyonun fiilî katılımı (doğrulama sonu: 2026-11-01)
> Madde 2- Bu Yönetmelik, 4734 sayılı Kamu İhale Kanunu kapsamındaki kamu kurum ve kuruluşlarının, bu Kanun hükümlerine göre yaptıkları ihaleler sonucunda teslim edilen mal için 4735 sayılı Kamu İhale Sözleşmeleri Kanununun 11 inci maddesi uyarınca kuracakları muayene ve kabul komisyonlarının kuruluş ve çalışma esasları ile ara denetim, muayene ve kabul işlemlerinde uygulanacak esas ve usulleri kapsar.
> b)Komisyon üyeleri her muayenede hazır bulunmak zorundadır.
- *Eşleme sınırı:* İhale sonucu mal alımıyla sınırlı. İmza, kabul onayı veya çoğunluk oyu fiilî katılım yerine kullanılamaz. Asıl/yedek görevlendirmeleri, kişi kimlikleri ve muayene tutanağı ayrıca incelenir. Katılım sayısı eşitliği teknik kaliteyi veya kabul kararının hukuki geçerliliğini kanıtlamaz.
**Kontrol soruları:**
- Q1: Sözleşme, ödeme usulü, kabul/iade belgeleri ve değişiklikler

### Değerlendirilecek taslak

**Olgu özeti:** Ödenen toplam kalem miktarı 12 adet olarak kaydedilmişken, ödeme öncesindeki net kabul miktarı 10 adet olarak tespit edilmiştir. Bu durum, ödenen miktarın kabul edilen miktarı aştığını göstermektedir.
**Bağlantı 1** (olgular: F5, F6; kaynaklar: TR-GOODS-ACCEPTANCE): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, ödenen miktarın kabul edilen miktarı aşması durumunda, kısmi kabul şartlarının ihale dokümanında yer alıp almadığı ve teslimatın müstakil kullanıma elverişli bölümler halinde kabul edilip edilmediği incelenmelidir. Bu bağlamda, ödenen 12 adetlik miktarın 10 adetlik kabul miktarından fazlasının hangi hukuki dayanakla ödendiği ve teslimatın kabul usullerine uygunluğu doğrulanmalıdır.
**Seçilen kontrol soruları:** Q1

---

## EV-B04B5E · oturum 2 · sıra 42

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-10-31, data_origin=synthetic_demo
**Kontrol:** `medical_22f_basis` · **İşlem tarihleri:** 2026-10-10
**Gözlem:** bildirilen gerekçe ve ürün grubu eşleşmiyor; alternatif bent ve asıl belge incelenmeli
**Olgular:**
- F1: Tıbbi ürün grubu = Tıbbi cihaz
- F2: 22/f gerekçesi = Acil durumda kullanılacak ürün
- F3: Gerekçe referansı = var
**Kayıtlar:**
- `O1 · orders · amount=12000.00, approval_date=2026-10-08, approval_reference=DEMO-APPROVAL-1, currency=TRY, date=2026-10-10, direct_22d_branch=monetary, id=ORDER-1, limit_basis_reference=DEMO: standart limit ve KDV hariç tutar incelemesi, limit_location=metropolitan, limit_location_reference=DEMO: adına alım yapılan idare büyükşehir sınırında, market_research_date=2026-10-09, market_research_reference=DEMO-RESEARCH-1, medical_22f_reason=emergency, medical_category=device, medical_conditions_recorded=False, medical_reason_reference=DEMO: bildirilen ihtiyaç açıklaması, method=direct_22f, need_id=NEED-DEMO, procurement_documents_complete=True, special_limit_review=standard, status=active, supplier_id=SUPPLIER-DEMO, vat_basis=excluding_vat`
**Kaynak TR-4734-22F** — 4734 sayılı Kamu İhale Kanunu m.22 · birinci fıkra (f) · 22/f tıbbi alım gerekçesi (doğrulama sonu: 2026-11-01)
> f) (Değişik: 20/11/2008-5812/8 md.) Özelliğinden ve belli süre içinde kullanılma zorunluluğundan dolayı stoklanması ekonomik olmayan veya acil durumlarda kullanılacak olan ilaç, aşı, serum, anti-serum, kan ve kan ürünleri ile ortez, protez gibi uygulama esnasında hastaya göre belirlenebilen ve hastaya özgü tıbbî sarf malzemeleri, test ve tetkik sarf malzemeleri alımları.
- *Eşleme sınırı:* Tıbbi ürün olmak tek başına 22/f gerekçesi değildir. Bildirilen ürün ve gerekçe eşleşmesi yalnız üst veri kontrolüdür. Asıl belge, alternatif bent, test/tetkik sarfının nitelendirilmesi ve somut kapsam uzman tarafından incelenmelidir. Yeni bir zorunlu belge türü veya hukuka aykırılık kararı üretilmez.

### Değerlendirilecek taslak

**Olgu özeti:** Yapılan alım işleminde ürün grubu 'Tıbbi cihaz' olarak kaydedilmiş ve 22/f maddesi kapsamında 'Acil durumda kullanılacak ürün' gerekçesi sunulmuştur. Ancak, mevzuat metni ile bildirilen ürün grubu ve gerekçe arasındaki uyumun doğrulanması için asıl belgelerin ve alternatif bentlerin incelenmesi gerekmektedir.
**Bağlantı 1** (olgular: F1, F2; kaynaklar: TR-4734-22F): Alım işlemi 22/f maddesi kapsamında değerlendirilmektedir; ancak mevzuat metni (4734-22f) sadece belirli ilaç, aşı, serum ve hastaya özgü tıbbi sarf malzemelerini kapsar. Bildirilen 'Tıbbi cihaz' kategorisinin bu kapsamda yer alıp almadığının doğrulanması için asıl belge kontrolü gereklidir.
**Seçilen kontrol soruları:** -

---

## EV-93B37A · oturum 2 · sıra 43

**Bağlam:** institution_type=public_entity, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=user_supplied
**Kontrol:** `payment_repeat` · **İşlem tarihleri:** 2026-10-07, 2026-10-09
**Gözlem:** Ayrı banka referanslı birden çok ödemenin toplamı bağlı fatura tutarını aşıyor.
**Olgular:**
- F1: Tamamlanmış ayrı banka işlemlerinin toplamı = 200.00 TRY
- F2: Bağlı faturanın toplamı = 100.00 TRY
**Kayıtlar:**
- `I7 · invoices · amount=100, currency=TRY, date=2026-10-07, id=UPLOAD-OVER-INV-0, invoice_no=UPLOAD-OVER-BELGE-0, order_id=UPLOAD-OVER, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `P12 · payments · amount=100, bank_reference=UPLOAD-OVER-BANK-0-0, currency=TRY, date=2026-10-09, id=UPLOAD-OVER-P-0-0, invoice_id=UPLOAD-OVER-INV-0, kind=settlement, status=completed`
- `P13 · payments · amount=100, bank_reference=UPLOAD-OVER-EXTRA-BANK, currency=TRY, date=2026-10-09, id=UPLOAD-OVER-EXTRA, invoice_id=UPLOAD-OVER-INV-0, kind=settlement, status=completed`
**Kaynak TR-5018-71** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.71 · birinci fıkra ve ikinci fıkra (a), (b) · Kamu zararı koşulları · fazla veya karşılıksız ödeme (doğrulama sonu: 2026-11-03)
> Kamu zararı; kamu görevlilerinin kasıt, kusur veya ihmallerinden kaynaklanan mevzuata aykırı karar, işlem veya eylemleri sonucunda kamu kaynağında artışa engel veya eksilmeye neden olunmasıdır.
> a) İş, mal veya hizmet karşılığı olarak belirlenen tutardan fazla ödeme yapılması,
> b) Mal alınmadan, iş veya hizmet yaptırılmadan ödeme yapılması,
- *Eşleme sınırı:* Yalnız m.71/1 ve m.71/2 (a),(b). ERP tutar farkı veya kabul kaydının yokluğu kamu zararını kanıtlamaz. Fiilî teslim, hak sahibi, avans/mahsup, kusur, hukuka aykırılık, nedensellik ve gerçek kaynak kaybı ayrı delil gerektirir. Tahsil ve ceza hükümleri değerlendirilmez.
**Kaynak TR-5018-33** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.33 · birinci fıkra · Giderin gerçekleştirilmesi (doğrulama sonu: 2026-11-03)
> Madde 33- Bütçelerden bir giderin yapılabilmesi için iş, mal veya hizmetin belirlenmiş usul ve esaslara uygun olarak alındığının veya gerçekleştirildiğinin, görevlendirilmiş kişi veya komisyonlarca onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir. (Değişik son cümle: 22/12/2005-5436/10 md.) Giderlerin gerçekleştirilmesi; harcama yetkililerince belirlenen görevli tarafından düzenlenen ödeme emri belgesinin harcama yetkilisince imzalanması ve tutarın hak sahibine ödenmesiyle tamamlanır.
- *Eşleme sınırı:* Ödeme/teslim uyumsuzluğu inceleme işaretidir. Avans, özel ödeme usulü, kısmi kabul ve kurumun kanun kapsamı ayrıca incelenir.
**Kontrol soruları:**
- Q1: Avans, iade, mahsup, diğer faturalara dağıtım ve hak sahibi doğrulaması
- Q2: Kamu zararı yorumu için kusur/ihmal, mevzuata aykırı fiil, nedensellik ve gerçek kamu kaynağı kaybının bağımsız delilleri

### Değerlendirilecek taslak

**Olgu özeti:** Ayrı banka referanslı birden çok ödemenin toplamı (200.00 TRY), bağlı faturanın toplam tutarını (100.00 TRY) aşmaktadır.
**Bağlantı 1** (olgular: F1, F2; kaynaklar: TR-5018-71): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, ödenen toplam tutarın mal veya hizmet karşılığı olarak belirlenen tutardan fazla olması durumunda kamu zararı oluştuğu değerlendirilebilir; bu bağlamda ödemelerin avans, mahsup veya farklı faturalara dağıtım olup olmadığı ve hak sahibi doğrulaması incelenmelidir.
**Bağlantı 2** (olgular: F1, F2; kaynaklar: TR-5018-33): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, giderin gerçekleştirilmesi için işin usulüne uygun alındığının onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekmektedir; ödemelerin bu belgelerle uyumu ve ödeme emri süreçleri kontrol edilmelidir.
**Seçilen kontrol soruları:** Q1, Q2

---

## EV-DFF3E6 · oturum 2 · sıra 44

**Bağlam:** institution_type=public_entity, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=user_supplied
**Kontrol:** `isolation_forest` · **İşlem tarihleri:** 2026-10-01, 2026-10-02, 2026-10-03, 2026-10-23, 2026-10-25
**Gözlem:** above_reference_calibration_quantile
**Olgular:**
- PF1: Model inceleme eşiği aşıldı = true
- PF2: ML sıra dışılık puanı; olasılık değildir · dört ondalık gösterim = 0.5733
- PF3: Ayrı kalibrasyon inceleme eşiği; hukuki sınır değildir · dört ondalık gösterim = 0.5702
- PF4: Süreçte gözlenen olay adetleri; tekrar tek başına hata değildir = {"acceptance":5,"invoice":5,"order":1,"settlement":10}
**Kayıtlar:**
- `2026-10-01 · order · amount=500, currency=TRY, date=2026-10-01, id=UPLOAD-LONG, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-0, order_id=UPLOAD-LONG`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-2, order_id=UPLOAD-LONG`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-4, order_id=UPLOAD-LONG`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=UPLOAD-LONG-R-1, order_id=UPLOAD-LONG`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=UPLOAD-LONG-R-3, order_id=UPLOAD-LONG`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-0, invoice_no=UPLOAD-LONG-BELGE-0, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-1, invoice_no=UPLOAD-LONG-BELGE-1, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-2, invoice_no=UPLOAD-LONG-BELGE-2, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-3, invoice_no=UPLOAD-LONG-BELGE-3, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-4, invoice_no=UPLOAD-LONG-BELGE-4, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-0-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-0-0, invoice_id=UPLOAD-LONG-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-0-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-0-1, invoice_id=UPLOAD-LONG-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-1-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-1-0, invoice_id=UPLOAD-LONG-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-1-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-1-1, invoice_id=UPLOAD-LONG-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-2-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-2-0, invoice_id=UPLOAD-LONG-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-2-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-2-1, invoice_id=UPLOAD-LONG-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-3-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-3-0, invoice_id=UPLOAD-LONG-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-3-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-3-1, invoice_id=UPLOAD-LONG-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-4-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-4-0, invoice_id=UPLOAD-LONG-INV-4, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-4-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-4-1, invoice_id=UPLOAD-LONG-INV-4, kind=settlement, status=completed`
**Kontrol soruları:**
- Q1: ERP kayıt tarihleri fiilî işlem tarihleriyle ve asıl belgelerle eşleşiyor mu?
- Q2: Kısmi kabul, taksit, avans, aktarım gecikmesi veya farklı belge bağlantısı gözlemi açıklıyor mu?
- Q3: Bildirilen iş akışı ve kayıt geçmişinin tamlığı asıl belgelerle doğrulandı mı?
- Q4: Kurum, işlem rejimi ve ilgili hükmün bütün koşulları ayrıca doğrulandı mı?

### Değerlendirilecek taslak

**Olgu özeti:** Süreç kapsamında 1 adet sipariş (order), 5 adet kabul (acceptance), 5 adet fatura (invoice) ve 10 adet ödeme (settlement) kaydı gözlemlenmiştir. ML sıra dışılık puanı 0.5733 olarak hesaplanmış ve bu değer 0.5702 olan kalibrasyon inceleme eşiğini aşmıştır.
*Bu taslak yalnız olgusal açıklamadır; hukuki bağlantı kurulmamıştır.*
**Seçilen kontrol soruları:** Q1, Q2, Q3, Q4

---

## EV-7D424E · oturum 2 · sıra 45

**Bağlam:** institution_type=private_hospital, procurement_scope=exempt, budget_scope=exempt, audit_date=2026-10-31, data_origin=synthetic_demo
**Kontrol:** `acceptance_before_payment` · **İşlem tarihleri:** 2026-10-15
**Gözlem:** Tam olduğu bildirilen belgelerde ödeme tarihine kadar olumlu kabul kaydı bulunmuyor.
**Olgular:**
- F4: Kabul belgesiyle eşleştirilecek ödeme tarihi = 2026-10-15
**Kayıtlar:**
- `I1 · invoices · id=INV-1, supplier_id=SUPPLIER-DEMO, invoice_no=DEMO20260001, date=2026-10-12, amount=12000.00, currency=TRY, order_id=ORDER-1, status=issued`
- `P1 · payments · id=PAY-1, invoice_id=INV-1, date=2026-10-15, amount=12000.00, currency=TRY, bank_reference=BANK-DEMO-1, status=completed, kind=settlement`
- `O1 · orders · id=ORDER-1, supplier_id=SUPPLIER-DEMO, date=2026-10-10, amount=12000.00, currency=TRY, need_id=NEED-DEMO, method=direct_22d, status=active, vat_basis=excluding_vat, limit_location=metropolitan, limit_location_reference=DEMO: adına alım yapılan idare büyükşehir sınırında, direct_22d_branch=monetary, special_limit_review=standard, limit_basis_reference=DEMO: standart limit ve KDV hariç tutar incelemesi, approval_reference=DEMO-APPROVAL-1, market_research_reference=DEMO-RESEARCH-1, procurement_documents_complete=True, medical_conditions_recorded=False`
**Kontrol soruları:**
- Q1: Ödeme usulü, tam kabul tutanağı ve yetkili onay
- Q2: Sipariş toplamına/kalemine göre kısmi kabul kapsamı
- Q3: Kamu zararı yorumu için kusur/ihmal, mevzuata aykırı fiil, nedensellik ve gerçek kamu kaynağı kaybının bağımsız delilleri

### Sistem çekimser kaldı

**Gerekçe:** Kurum/işlem/tarih için doğrulanmış ve bu bulguya bağlanmış mevzuat kaynağı bulunamadı.

---

## EV-35A591 · oturum 2 · sıra 46

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-10-31, data_origin=synthetic_demo
**Kontrol:** `approval_research_sequence` · **İşlem tarihleri:** 2026-10-08, 2026-10-09, 2026-10-10
**Gözlem:** Piyasa fiyat araştırması tarihi onay tarihinden önce görünüyor; belge sırası incelenmeli.
**Olgular:**
- F1: Onay tarihi = 2026-10-09
- F2: Piyasa fiyat araştırması tarihi = 2026-10-08
- F3: Onay referansı = var
- F4: Piyasa fiyat araştırması referansı = var
**Kayıtlar:**
- `O1 · orders · amount=12000.00, approval_date=2026-10-09, approval_reference=DEMO-APPROVAL-1, currency=TRY, date=2026-10-10, direct_22d_branch=monetary, id=ORDER-1, limit_basis_reference=DEMO: standart limit ve KDV hariç tutar incelemesi, limit_location=metropolitan, limit_location_reference=DEMO: adına alım yapılan idare büyükşehir sınırında, market_research_date=2026-10-08, market_research_reference=DEMO-RESEARCH-1, medical_conditions_recorded=False, method=direct_22d, need_id=NEED-DEMO, procurement_documents_complete=True, special_limit_review=standard, status=active, supplier_id=SUPPLIER-DEMO, vat_basis=excluding_vat`
**Kaynak TR-DT-4** — Doğrudan Temin Yöntemiyle Yapılacak Alımlara İlişkin Tebliğ m.4 · Onay ve piyasa fiyat araştırması belgeleri (doğrulama sonu: 2026-11-01)
> (2) Alımlar için onay belgesi düzenlenmesi, onayı takiben harcama yetkilisince görevlendirilen kişi veya kişiler tarafından piyasada fiyat araştırması yapılması ve buna ilişkin belgelerin dayanakları ile birlikte onay belgesine eklenmesi zorunludur.
- *Eşleme sınırı:* Yalnız m.4/2. Referansların varlığı içerik ve zaman sırasını kanıtlamaz. Üç teklif veya her alımda zorunlu ilan şartı üretilmez.
**Kaynak TR-DT-14** — Doğrudan Temin Yöntemiyle Yapılacak Alımlara İlişkin Tebliğ m.14 · Parasal limit, bölünme ve adına alım yapılan idare (doğrulama sonu: 2026-11-01)
> (3) Parasal limitler dâhilinde yapılacak alımlarda, piyasada yapılan fiyat araştırması sonucunda bu limitlerin aşılacağının tespit edilmesi halinde, ihtiyacın Kanunun ilgili hükümlerine göre ihale yoluyla temin edilmesi gerekir.
> (4) Kanunun 18 inci maddesinde öngörülen ihale usulleriyle temin edilmesi gereken ihtiyaçlar, parasal limitlerin altında kalacak şekilde adet, kısım veya gruplara bölünmek suretiyle temin edilemez.
> (5) Alım yapacak idarenin tabi olduğu parasal limit, idarenin büyükşehir belediyesi mücavir alan sınırları içerisinde bulunup bulunmadığına göre belirlenir. Ancak, büyükşehir belediyesi mücavir alan sınırları içerisindeki bir idarenin, büyükşehir belediyesi mücavir alan sınırları dışında olan başka bir idare adına alım yapması durumunda, adına alım yapılan idareler için belirlenen parasal limit uygulanır.
- *Eşleme sınırı:* Yalnız m.14/3-5 doğrulandı. Temsil/ağırlama kolu, özel artırılmış limitler ve ihtiyaçların bağımsızlığı ayrıca değerlendirilmelidir.
**Kontrol soruları:**
- Q1: Asıl onay belgesi ve piyasa fiyat araştırması dayanakları

### Değerlendirilecek taslak

**Olgu özeti:** Kayıtlara göre, 2026-10-09 tarihli onay belgesi (DEMO-APPROVAL-1) için yapılan piyasa fiyat araştırması 2026-10-08 tarihinde gerçekleştirilmiştir. Bu durum, piyasa fiyat araştırmasının onay tarihinden önce yapıldığını göstermektedir.
**Bağlantı 1** (olgular: F1, F2; kaynaklar: TR-DT-4): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, onay belgesinin düzenlenmesini takiben piyasa fiyat araştırmasının yapılması ve belgelerin onay belgesine eklenmesi zorunluluğu (dt-4p2) ile mevcut işlemdeki tarih sırası çelişki göstermektedir; asıl belgelerin tarih ve içerik akışının mevzuata uygunluğu incelenmelidir.
**Seçilen kontrol soruları:** Q1

---

## EV-E437D6 · oturum 2 · sıra 47

**Bağlam:** institution_type=public_entity, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=user_supplied
**Kontrol:** `acceptance_before_settlement` · **İşlem tarihleri:** 2026-10-04, 2026-10-07, 2026-10-09, 2026-10-15
**Gözlem:** reversed_first_stage_order
**Olgular:**
- PF1: Yalnız takvim günü hassasiyeti = true
- PF2: Bildirilen sonraki aşamanın ilk kayıt günü = 2026-10-09
- PF3: Bildirilen önceki aşamanın ilk kayıt günü = 2026-10-15
- PF4: Süreçte gözlenen olay adetleri; tekrar tek başına hata değildir = {"acceptance":1,"invoice":1,"order":1,"settlement":2}
**Kayıtlar:**
- `2026-10-04 · order · amount=100, currency=TRY, date=2026-10-04, id=UPLOAD-OVER, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-07 · invoice · amount=100, currency=TRY, date=2026-10-07, id=UPLOAD-OVER-INV-0, invoice_no=UPLOAD-OVER-BELGE-0, order_id=UPLOAD-OVER, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-09 · settlement · amount=100, bank_reference=UPLOAD-OVER-EXTRA-BANK, currency=TRY, date=2026-10-09, id=UPLOAD-OVER-EXTRA, invoice_id=UPLOAD-OVER-INV-0, kind=settlement, status=completed`
- `2026-10-09 · settlement · amount=100, bank_reference=UPLOAD-OVER-BANK-0-0, currency=TRY, date=2026-10-09, id=UPLOAD-OVER-P-0-0, invoice_id=UPLOAD-OVER-INV-0, kind=settlement, status=completed`
- `2026-10-15 · acceptance · accepted=True, committee_recorded=False, date=2026-10-15, id=UPLOAD-OVER-R-0, order_id=UPLOAD-OVER`
**Kaynak TR-5018-33** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.33 · birinci fıkra · Giderin gerçekleştirilmesi (doğrulama sonu: 2026-11-03)
> Madde 33- Bütçelerden bir giderin yapılabilmesi için iş, mal veya hizmetin belirlenmiş usul ve esaslara uygun olarak alındığının veya gerçekleştirildiğinin, görevlendirilmiş kişi veya komisyonlarca onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir. (Değişik son cümle: 22/12/2005-5436/10 md.) Giderlerin gerçekleştirilmesi; harcama yetkililerince belirlenen görevli tarafından düzenlenen ödeme emri belgesinin harcama yetkilisince imzalanması ve tutarın hak sahibine ödenmesiyle tamamlanır.
- *Eşleme sınırı:* Ödeme/teslim uyumsuzluğu inceleme işaretidir. Avans, özel ödeme usulü, kısmi kabul ve kurumun kanun kapsamı ayrıca incelenir.
**Kontrol soruları:**
- Q1: ERP kayıt tarihleri fiilî işlem tarihleriyle ve asıl belgelerle eşleşiyor mu?
- Q2: Kısmi kabul, taksit, avans, aktarım gecikmesi veya farklı belge bağlantısı gözlemi açıklıyor mu?
- Q3: Bildirilen iş akışı ve kayıt geçmişinin tamlığı asıl belgelerle doğrulandı mı?
- Q4: Kurum, işlem rejimi ve ilgili hükmün bütün koşulları ayrıca doğrulandı mı?

### Değerlendirilecek taslak

**Olgu özeti:** Sistem kayıtları, 2026-10-04 tarihinde başlatılan bir sipariş sürecinde, 2026-10-09 tarihinde iki adet ödeme (settlement) işleminin gerçekleştirildiğini, ancak mal veya hizmetin kabulü (acceptance) işleminin 2026-10-15 tarihinde kaydedildiğini göstermektedir. Bu durum, ödemenin kabul işleminden 6 gün önce gerçekleştiği bir süreç akışına işaret etmektedir.
**Bağlantı 1** (olgular: PF1, PF2, PF3; kaynaklar: TR-5018-33): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, 5018 sayılı Kanun'un 33. maddesi uyarınca bir giderin gerçekleştirilmesi için işin usulüne uygun alındığının onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir; ancak mevcut kayıtlarda ödemenin kabul işleminden önce gerçekleştiği gözlemlenmiştir.
**Seçilen kontrol soruları:** Q1, Q2, Q3, Q4

---

## EV-65E904 · oturum 2 · sıra 48

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-10-31, data_origin=synthetic_demo
**Kontrol:** `line_acceptance` · **İşlem tarihleri:** -
**Gözlem:** Kalemin tamamen ödendiği ve kabul geçmişinin tamlığı doğrulanamadı.
**Olgular:**
- F1: Eşleştirme durumu = Belge bağlantısı doğrulanamadı
**Kayıtlar:**
- `I1 · invoices · id=i, supplier_id=s, invoice_no=DEMO-1, date=2026-10-02, amount=120, currency=TRY, order_id=o, status=issued`
- `O1 · orders · id=o, supplier_id=s, date=2026-10-01, amount=100, currency=TRY, method=open, status=active, procurement_documents_complete=False, medical_conditions_recorded=False`
- `OL1 · order_lines · id=ol, product_id=DEMO-PRODUCT, unit=adet, quantity=10, unit_price=10, currency=TRY, price_basis=excluding_vat, order_id=o, agreement_reference=DEMO-CONTRACT-1`
- `IL1 · invoice_lines · id=il, order_line_id=ol, product_id=DEMO-PRODUCT, unit=adet, quantity=12, unit_price=10, currency=TRY, price_basis=excluding_vat, invoice_id=i, kind=charge`
- `IL2 · invoice_lines · id=cl, order_line_id=ol, product_id=DEMO-PRODUCT, unit=adet, quantity=2, unit_price=10, currency=TRY, price_basis=excluding_vat, invoice_id=credit, kind=credit, credit_for_line_id=il, credit_effect=quantity_correction`
**Kontrol soruları:**
- Q1: Tam ödeme/banka mutabakatı; kısmi ödeme, avans veya alacak notu için nakit ve kalem dağıtımı; tam kabul kalemleri

### Sistem çekimser kaldı

**Gerekçe:** Bulgunun işlem tarihleri eksik olduğu için hükmün yürürlük aralığı denetlenemedi.

---

## EV-0EED7E · oturum 2 · sıra 49

**Bağlam:** institution_type=public_entity, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=user_supplied
**Kontrol:** `acceptance_before_payment` · **İşlem tarihleri:** 2026-10-09
**Gözlem:** Tam olduğu bildirilen belgelerde ödeme tarihine kadar olumlu kabul kaydı bulunmuyor.
**Olgular:**
- F4: Kabul belgesiyle eşleştirilecek ödeme tarihi = 2026-10-09
**Kayıtlar:**
- `I7 · invoices · amount=100, currency=TRY, date=2026-10-07, id=UPLOAD-OVER-INV-0, invoice_no=UPLOAD-OVER-BELGE-0, order_id=UPLOAD-OVER, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `P13 · payments · amount=100, bank_reference=UPLOAD-OVER-EXTRA-BANK, currency=TRY, date=2026-10-09, id=UPLOAD-OVER-EXTRA, invoice_id=UPLOAD-OVER-INV-0, kind=settlement, status=completed`
- `O3 · orders · amount=100, currency=TRY, date=2026-10-04, id=UPLOAD-OVER, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=TEST-UPLOAD-TEDARIK`
**Kaynak TR-5018-71** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.71 · birinci fıkra ve ikinci fıkra (a), (b) · Kamu zararı koşulları · fazla veya karşılıksız ödeme (doğrulama sonu: 2026-11-03)
> Kamu zararı; kamu görevlilerinin kasıt, kusur veya ihmallerinden kaynaklanan mevzuata aykırı karar, işlem veya eylemleri sonucunda kamu kaynağında artışa engel veya eksilmeye neden olunmasıdır.
> a) İş, mal veya hizmet karşılığı olarak belirlenen tutardan fazla ödeme yapılması,
> b) Mal alınmadan, iş veya hizmet yaptırılmadan ödeme yapılması,
- *Eşleme sınırı:* Yalnız m.71/1 ve m.71/2 (a),(b). ERP tutar farkı veya kabul kaydının yokluğu kamu zararını kanıtlamaz. Fiilî teslim, hak sahibi, avans/mahsup, kusur, hukuka aykırılık, nedensellik ve gerçek kaynak kaybı ayrı delil gerektirir. Tahsil ve ceza hükümleri değerlendirilmez.
**Kaynak TR-5018-33** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.33 · birinci fıkra · Giderin gerçekleştirilmesi (doğrulama sonu: 2026-11-03)
> Madde 33- Bütçelerden bir giderin yapılabilmesi için iş, mal veya hizmetin belirlenmiş usul ve esaslara uygun olarak alındığının veya gerçekleştirildiğinin, görevlendirilmiş kişi veya komisyonlarca onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir. (Değişik son cümle: 22/12/2005-5436/10 md.) Giderlerin gerçekleştirilmesi; harcama yetkililerince belirlenen görevli tarafından düzenlenen ödeme emri belgesinin harcama yetkilisince imzalanması ve tutarın hak sahibine ödenmesiyle tamamlanır.
- *Eşleme sınırı:* Ödeme/teslim uyumsuzluğu inceleme işaretidir. Avans, özel ödeme usulü, kısmi kabul ve kurumun kanun kapsamı ayrıca incelenir.
**Kontrol soruları:**
- Q1: Ödeme usulü, tam kabul tutanağı ve yetkili onay
- Q2: Sipariş toplamına/kalemine göre kısmi kabul kapsamı
- Q3: Kamu zararı yorumu için kusur/ihmal, mevzuata aykırı fiil, nedensellik ve gerçek kamu kaynağı kaybının bağımsız delilleri

### Değerlendirilecek taslak

**Olgu özeti:** Sistem kayıtları, 2026-10-09 tarihinde 100 TRY tutarında bir ödemenin (UPLOAD-OVER-EXTRA) gerçekleştirildiğini göstermektedir. Ancak, bu ödemeye dayanak teşkil eden sipariş kaydı (UPLOAD-OVER) üzerinde, ödeme tarihine kadar olan süreçte olumlu bir kabul kaydı bulunmamaktadır.
**Bağlantı 1** (olgular: F4; kaynaklar: TR-5018-33): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, 5018 sayılı Kanun m.33 uyarınca bir giderin yapılabilmesi için mal veya hizmetin alındığının görevli kişilerce onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir; mevcut durumda ödeme tarihine kadar olumlu bir kabul kaydının bulunmaması bu usulün doğrulanması ihtiyacını doğurur.
**Bağlantı 2** (olgular: F4; kaynaklar: TR-5018-71): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, 5018 sayılı Kanun m.71/1 ve m.71/2 (a), (b) hükümleri uyarınca mal alınmadan veya hizmet yaptırılmadan ödeme yapılması kamu zararı teşkil edebilir; ödeme tarihine kadar kabul kaydının eksikliği, ödemenin karşılıksız yapılıp yapılmadığının incelenmesi gerekliliğini ortaya koyar.
**Seçilen kontrol soruları:** Q1, Q2, Q3

---

## EV-C3BD16 · oturum 2 · sıra 50

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=synthetic_demo
**Kontrol:** `acceptance_before_settlement` · **İşlem tarihleri:** 2026-10-01, 2026-10-02, 2026-10-03, 2026-10-23, 2026-10-25
**Gözlem:** multiple_events_need_document_matching
**Olgular:**
- PF1: Yalnız takvim günü hassasiyeti = true
- PF2: Bildirilen sonraki aşamanın ilk kayıt günü = 2026-10-25
- PF3: Bildirilen önceki aşamanın ilk kayıt günü = 2026-10-02
- PF4: Süreçte gözlenen olay adetleri; tekrar tek başına hata değildir = {"acceptance":5,"invoice":5,"order":1,"settlement":10}
**Kayıtlar:**
- `2026-10-01 · order · amount=500.00, currency=TRY, date=2026-10-01, id=CURRENT-SLOW-REPEAT, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-0, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-2, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-4, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=CURRENT-SLOW-REPEAT-R-1, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=CURRENT-SLOW-REPEAT-R-3, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-0, invoice_no=CURRENT-SLOW-REPEAT-BILL-0, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-1, invoice_no=CURRENT-SLOW-REPEAT-BILL-1, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-2, invoice_no=CURRENT-SLOW-REPEAT-BILL-2, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-3, invoice_no=CURRENT-SLOW-REPEAT-BILL-3, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-4, invoice_no=CURRENT-SLOW-REPEAT-BILL-4, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-0-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-0-0, invoice_id=CURRENT-SLOW-REPEAT-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-0-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-0-1, invoice_id=CURRENT-SLOW-REPEAT-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-1-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-1-0, invoice_id=CURRENT-SLOW-REPEAT-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-1-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-1-1, invoice_id=CURRENT-SLOW-REPEAT-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-2-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-2-0, invoice_id=CURRENT-SLOW-REPEAT-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-2-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-2-1, invoice_id=CURRENT-SLOW-REPEAT-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-3-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-3-0, invoice_id=CURRENT-SLOW-REPEAT-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-3-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-3-1, invoice_id=CURRENT-SLOW-REPEAT-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-4-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-4-0, invoice_id=CURRENT-SLOW-REPEAT-INV-4, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-4-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-4-1, invoice_id=CURRENT-SLOW-REPEAT-INV-4, kind=settlement, status=completed`
**Kaynak TR-5018-33** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.33 · birinci fıkra · Giderin gerçekleştirilmesi (doğrulama sonu: 2026-11-03)
> Madde 33- Bütçelerden bir giderin yapılabilmesi için iş, mal veya hizmetin belirlenmiş usul ve esaslara uygun olarak alındığının veya gerçekleştirildiğinin, görevlendirilmiş kişi veya komisyonlarca onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir. (Değişik son cümle: 22/12/2005-5436/10 md.) Giderlerin gerçekleştirilmesi; harcama yetkililerince belirlenen görevli tarafından düzenlenen ödeme emri belgesinin harcama yetkilisince imzalanması ve tutarın hak sahibine ödenmesiyle tamamlanır.
- *Eşleme sınırı:* Ödeme/teslim uyumsuzluğu inceleme işaretidir. Avans, özel ödeme usulü, kısmi kabul ve kurumun kanun kapsamı ayrıca incelenir.
**Kontrol soruları:**
- Q1: ERP kayıt tarihleri fiilî işlem tarihleriyle ve asıl belgelerle eşleşiyor mu?
- Q2: Kısmi kabul, taksit, avans, aktarım gecikmesi veya farklı belge bağlantısı gözlemi açıklıyor mu?
- Q3: Bildirilen iş akışı ve kayıt geçmişinin tamlığı asıl belgelerle doğrulandı mı?
- Q4: Kurum, işlem rejimi ve ilgili hükmün bütün koşulları ayrıca doğrulandı mı?

### Değerlendirilecek taslak

**Olgu özeti:** Süreçte 2026-10-01 tarihinde bir sipariş oluşturulmuş, 2026-10-02 ve 2026-10-03 tarihlerinde 5 adet kabul işlemi gerçekleştirilmiştir. 2026-10-23 tarihinde 5 adet fatura düzenlenmiş ve 2026-10-25 tarihinde 10 adet ödeme (settlement) işlemi tamamlanmıştır. Gözlemlenen veriler, kabul işlemlerinin ödeme işlemlerinden önce gerçekleştiğini göstermektedir.
**Bağlantı 1** (olgular: PF1, PF2, PF3; kaynaklar: TR-5018-33): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, mal veya hizmetin usulüne uygun alındığının onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir; bu bağlamda 2026-10-02 ve 2026-10-03 tarihlerindeki kabul kayıtlarının (PF1, PF2, PF3) ödeme öncesi uygunluğu asıl belgelerle doğrulanmalıdır.
**Bağlantı 2** (olgular: PF1, PF2, PF3; kaynaklar: TR-5018-33): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, giderin gerçekleştirilmesi için ödeme emri belgesinin imzalanması ve tutarın hak sahibine ödenmesi gerekir; 2026-10-25 tarihindeki 10 adet ödeme kaydının (PF1, PF2, PF3) bu süreci tamamlayıp tamamlamadığı asıl belgelerle doğrulanmalıdır.
**Seçilen kontrol soruları:** Q1, Q2, Q3, Q4

---

## EV-607165 · oturum 2 · sıra 51

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=synthetic_demo
**Kontrol:** `acceptance_before_settlement` · **İşlem tarihleri:** 2026-10-02, 2026-10-05, 2026-10-07, 2026-10-12
**Gözlem:** reversed_first_stage_order
**Olgular:**
- PF1: Yalnız takvim günü hassasiyeti = true
- PF2: Bildirilen sonraki aşamanın ilk kayıt günü = 2026-10-07
- PF3: Bildirilen önceki aşamanın ilk kayıt günü = 2026-10-12
- PF4: Süreçte gözlenen olay adetleri; tekrar tek başına hata değildir = {"acceptance":1,"invoice":1,"order":1,"settlement":1}
**Kayıtlar:**
- `2026-10-02 · order · amount=100.00, currency=TRY, date=2026-10-02, id=CURRENT-ORDINARY, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-05 · invoice · amount=100.00, currency=TRY, date=2026-10-05, id=CURRENT-ORDINARY-INV-0, invoice_no=CURRENT-ORDINARY-BILL-0, order_id=CURRENT-ORDINARY, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-07 · settlement · amount=100.00, bank_reference=CURRENT-ORDINARY-BANK-0-0, currency=TRY, date=2026-10-07, id=CURRENT-ORDINARY-P-0-0, invoice_id=CURRENT-ORDINARY-INV-0, kind=settlement, status=completed`
- `2026-10-12 · acceptance · accepted=True, committee_recorded=False, date=2026-10-12, id=CURRENT-ORDINARY-R-0, order_id=CURRENT-ORDINARY`
**Kaynak TR-5018-33** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.33 · birinci fıkra · Giderin gerçekleştirilmesi (doğrulama sonu: 2026-11-03)
> Madde 33- Bütçelerden bir giderin yapılabilmesi için iş, mal veya hizmetin belirlenmiş usul ve esaslara uygun olarak alındığının veya gerçekleştirildiğinin, görevlendirilmiş kişi veya komisyonlarca onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir. (Değişik son cümle: 22/12/2005-5436/10 md.) Giderlerin gerçekleştirilmesi; harcama yetkililerince belirlenen görevli tarafından düzenlenen ödeme emri belgesinin harcama yetkilisince imzalanması ve tutarın hak sahibine ödenmesiyle tamamlanır.
- *Eşleme sınırı:* Ödeme/teslim uyumsuzluğu inceleme işaretidir. Avans, özel ödeme usulü, kısmi kabul ve kurumun kanun kapsamı ayrıca incelenir.
**Kontrol soruları:**
- Q1: ERP kayıt tarihleri fiilî işlem tarihleriyle ve asıl belgelerle eşleşiyor mu?
- Q2: Kısmi kabul, taksit, avans, aktarım gecikmesi veya farklı belge bağlantısı gözlemi açıklıyor mu?
- Q3: Bildirilen iş akışı ve kayıt geçmişinin tamlığı asıl belgelerle doğrulandı mı?
- Q4: Kurum, işlem rejimi ve ilgili hükmün bütün koşulları ayrıca doğrulandı mı?

### Değerlendirilecek taslak

**Olgu özeti:** Sistem kayıtları, 2026-10-02 tarihinde verilen siparişin ardından 2026-10-05 tarihinde fatura kesildiğini, 2026-10-07 tarihinde ödemenin gerçekleştirildiğini ve malın kabul işleminin 2026-10-12 tarihinde tamamlandığını göstermektedir. Hesaplanan olgu, ödeme işleminin malın kabulünden 5 gün önce gerçekleştirildiğini (acceptance_before_settlement) ortaya koymaktadır.
**Bağlantı 1** (olgular: PF2, PF3; kaynaklar: TR-5018-33): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, 5018 sayılı Kanun'un 33. maddesi uyarınca bir giderin gerçekleştirilmesi için mal veya hizmetin alındığının komisyonlarca onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir; ancak mevcut kayıtlarda ödemenin kabul işleminden önce yapıldığı gözlemlenmiştir.
**Seçilen kontrol soruları:** Q1, Q2, Q3, Q4

---

## EV-A13119 · oturum 2 · sıra 53

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=synthetic_demo
**Kontrol:** `reference_wait` · **İşlem tarihleri:** 2026-10-01, 2026-10-02, 2026-10-03, 2026-10-23, 2026-10-25
**Gözlem:** above_reference_edge_wait_quantile
**Olgular:**
- PF1: Gözlenen adımlar arası takvim günü = 20
- PF2: Başlangıç olayı = acceptance
- PF3: Geçmiş bekleme niceliği; hukuki süre değildir = 3
- PF4: Sonraki olay = invoice
- PF5: Süreçte gözlenen olay adetleri; tekrar tek başına hata değildir = {"acceptance":5,"invoice":5,"order":1,"settlement":10}
**Kayıtlar:**
- `2026-10-01 · order · amount=500.00, currency=TRY, date=2026-10-01, id=CURRENT-SLOW-REPEAT, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-0, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-2, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-4, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=CURRENT-SLOW-REPEAT-R-1, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=CURRENT-SLOW-REPEAT-R-3, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-0, invoice_no=CURRENT-SLOW-REPEAT-BILL-0, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-1, invoice_no=CURRENT-SLOW-REPEAT-BILL-1, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-2, invoice_no=CURRENT-SLOW-REPEAT-BILL-2, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-3, invoice_no=CURRENT-SLOW-REPEAT-BILL-3, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-4, invoice_no=CURRENT-SLOW-REPEAT-BILL-4, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-0-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-0-0, invoice_id=CURRENT-SLOW-REPEAT-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-0-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-0-1, invoice_id=CURRENT-SLOW-REPEAT-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-1-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-1-0, invoice_id=CURRENT-SLOW-REPEAT-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-1-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-1-1, invoice_id=CURRENT-SLOW-REPEAT-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-2-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-2-0, invoice_id=CURRENT-SLOW-REPEAT-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-2-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-2-1, invoice_id=CURRENT-SLOW-REPEAT-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-3-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-3-0, invoice_id=CURRENT-SLOW-REPEAT-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-3-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-3-1, invoice_id=CURRENT-SLOW-REPEAT-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-4-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-4-0, invoice_id=CURRENT-SLOW-REPEAT-INV-4, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-4-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-4-1, invoice_id=CURRENT-SLOW-REPEAT-INV-4, kind=settlement, status=completed`
**Kontrol soruları:**
- Q1: ERP kayıt tarihleri fiilî işlem tarihleriyle ve asıl belgelerle eşleşiyor mu?
- Q2: Kısmi kabul, taksit, avans, aktarım gecikmesi veya farklı belge bağlantısı gözlemi açıklıyor mu?
- Q3: Bildirilen iş akışı ve kayıt geçmişinin tamlığı asıl belgelerle doğrulandı mı?
- Q4: Kurum, işlem rejimi ve ilgili hükmün bütün koşulları ayrıca doğrulandı mı?

### Değerlendirilecek taslak

**Olgu özeti:** Süreç analizi sonucunda, kabul (acceptance) aşamasından fatura (invoice) aşamasına geçişte gözlenen takvim günü süresi 20.000 olarak hesaplanmıştır. Bu değer, süreçteki referans bekleme niceliği olan 3.000 gün eşiğinin üzerindedir. Süreç boyunca toplam 5 kabul, 5 fatura, 1 sipariş ve 10 ödeme işlemi kaydedilmiştir.
*Bu taslak yalnız olgusal açıklamadır; hukuki bağlantı kurulmamıştır.*
**Seçilen kontrol soruları:** Q1, Q2, Q3, Q4

---

## EV-822DB5 · oturum 2 · sıra 54

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=synthetic_demo
**Kontrol:** `isolation_forest` · **İşlem tarihleri:** 2026-10-01, 2026-10-02, 2026-10-03, 2026-10-23, 2026-10-25
**Gözlem:** above_reference_calibration_quantile
**Olgular:**
- PF1: Model inceleme eşiği aşıldı = true
- PF2: ML sıra dışılık puanı; olasılık değildir · dört ondalık gösterim = 0.5733
- PF3: Ayrı kalibrasyon inceleme eşiği; hukuki sınır değildir · dört ondalık gösterim = 0.5702
- PF4: Süreçte gözlenen olay adetleri; tekrar tek başına hata değildir = {"acceptance":5,"invoice":5,"order":1,"settlement":10}
**Kayıtlar:**
- `2026-10-01 · order · amount=500.00, currency=TRY, date=2026-10-01, id=CURRENT-SLOW-REPEAT, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-0, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-2, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=CURRENT-SLOW-REPEAT-R-4, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=CURRENT-SLOW-REPEAT-R-1, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=CURRENT-SLOW-REPEAT-R-3, order_id=CURRENT-SLOW-REPEAT`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-0, invoice_no=CURRENT-SLOW-REPEAT-BILL-0, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-1, invoice_no=CURRENT-SLOW-REPEAT-BILL-1, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-2, invoice_no=CURRENT-SLOW-REPEAT-BILL-2, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-3, invoice_no=CURRENT-SLOW-REPEAT-BILL-3, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-23 · invoice · amount=100.00, currency=TRY, date=2026-10-23, id=CURRENT-SLOW-REPEAT-INV-4, invoice_no=CURRENT-SLOW-REPEAT-BILL-4, order_id=CURRENT-SLOW-REPEAT, status=issued, supplier_id=SYNTHETIC-SUPPLIER`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-0-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-0-0, invoice_id=CURRENT-SLOW-REPEAT-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-0-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-0-1, invoice_id=CURRENT-SLOW-REPEAT-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-1-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-1-0, invoice_id=CURRENT-SLOW-REPEAT-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-1-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-1-1, invoice_id=CURRENT-SLOW-REPEAT-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-2-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-2-0, invoice_id=CURRENT-SLOW-REPEAT-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-2-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-2-1, invoice_id=CURRENT-SLOW-REPEAT-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-3-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-3-0, invoice_id=CURRENT-SLOW-REPEAT-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-3-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-3-1, invoice_id=CURRENT-SLOW-REPEAT-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-4-0, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-4-0, invoice_id=CURRENT-SLOW-REPEAT-INV-4, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50.00, bank_reference=CURRENT-SLOW-REPEAT-BANK-4-1, currency=TRY, date=2026-10-25, id=CURRENT-SLOW-REPEAT-P-4-1, invoice_id=CURRENT-SLOW-REPEAT-INV-4, kind=settlement, status=completed`
**Kontrol soruları:**
- Q1: ERP kayıt tarihleri fiilî işlem tarihleriyle ve asıl belgelerle eşleşiyor mu?
- Q2: Kısmi kabul, taksit, avans, aktarım gecikmesi veya farklı belge bağlantısı gözlemi açıklıyor mu?
- Q3: Bildirilen iş akışı ve kayıt geçmişinin tamlığı asıl belgelerle doğrulandı mı?
- Q4: Kurum, işlem rejimi ve ilgili hükmün bütün koşulları ayrıca doğrulandı mı?

### Değerlendirilecek taslak

**Olgu özeti:** Süreçte 1 adet sipariş, 5 adet kabul, 5 adet fatura ve 10 adet ödeme kaydı gözlemlenmiştir. Siparişten kabul aşamasına geçiş 1 gün, siparişten fatura aşamasına geçiş 22 gün ve siparişten ödeme aşamasına geçiş 24 gün sürmüştür. ML sıra dışılık puanı 0.5733 olarak hesaplanmış ve bu değer 0.5702 olan kalibrasyon inceleme eşiğini aşmıştır.
*Bu taslak yalnız olgusal açıklamadır; hukuki bağlantı kurulmamıştır.*
**Seçilen kontrol soruları:** Q1, Q2, Q3, Q4

---

## EV-438748 · oturum 2 · sıra 55

**Bağlam:** institution_type=public_entity, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=user_supplied
**Kontrol:** `acceptance_before_payment` · **İşlem tarihleri:** 2026-10-09
**Gözlem:** Tam olduğu bildirilen belgelerde ödeme tarihine kadar olumlu kabul kaydı bulunmuyor.
**Olgular:**
- F4: Kabul belgesiyle eşleştirilecek ödeme tarihi = 2026-10-09
**Kayıtlar:**
- `I7 · invoices · amount=100, currency=TRY, date=2026-10-07, id=UPLOAD-OVER-INV-0, invoice_no=UPLOAD-OVER-BELGE-0, order_id=UPLOAD-OVER, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `P13 · payments · amount=100, bank_reference=UPLOAD-OVER-EXTRA-BANK, currency=TRY, date=2026-10-09, id=UPLOAD-OVER-EXTRA, invoice_id=UPLOAD-OVER-INV-0, kind=settlement, status=completed`
- `O3 · orders · amount=100, currency=TRY, date=2026-10-04, id=UPLOAD-OVER, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=TEST-UPLOAD-TEDARIK`
**Kaynak TR-5018-71** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.71 · birinci fıkra ve ikinci fıkra (a), (b) · Kamu zararı koşulları · fazla veya karşılıksız ödeme (doğrulama sonu: 2026-11-03)
> Kamu zararı; kamu görevlilerinin kasıt, kusur veya ihmallerinden kaynaklanan mevzuata aykırı karar, işlem veya eylemleri sonucunda kamu kaynağında artışa engel veya eksilmeye neden olunmasıdır.
> a) İş, mal veya hizmet karşılığı olarak belirlenen tutardan fazla ödeme yapılması,
> b) Mal alınmadan, iş veya hizmet yaptırılmadan ödeme yapılması,
- *Eşleme sınırı:* Yalnız m.71/1 ve m.71/2 (a),(b). ERP tutar farkı veya kabul kaydının yokluğu kamu zararını kanıtlamaz. Fiilî teslim, hak sahibi, avans/mahsup, kusur, hukuka aykırılık, nedensellik ve gerçek kaynak kaybı ayrı delil gerektirir. Tahsil ve ceza hükümleri değerlendirilmez.
**Kaynak TR-5018-33** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.33 · birinci fıkra · Giderin gerçekleştirilmesi (doğrulama sonu: 2026-11-03)
> Madde 33- Bütçelerden bir giderin yapılabilmesi için iş, mal veya hizmetin belirlenmiş usul ve esaslara uygun olarak alındığının veya gerçekleştirildiğinin, görevlendirilmiş kişi veya komisyonlarca onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir. (Değişik son cümle: 22/12/2005-5436/10 md.) Giderlerin gerçekleştirilmesi; harcama yetkililerince belirlenen görevli tarafından düzenlenen ödeme emri belgesinin harcama yetkilisince imzalanması ve tutarın hak sahibine ödenmesiyle tamamlanır.
- *Eşleme sınırı:* Ödeme/teslim uyumsuzluğu inceleme işaretidir. Avans, özel ödeme usulü, kısmi kabul ve kurumun kanun kapsamı ayrıca incelenir.
**Kontrol soruları:**
- Q1: Ödeme usulü, tam kabul tutanağı ve yetkili onay
- Q2: Sipariş toplamına/kalemine göre kısmi kabul kapsamı
- Q3: Kamu zararı yorumu için kusur/ihmal, mevzuata aykırı fiil, nedensellik ve gerçek kamu kaynağı kaybının bağımsız delilleri

### Değerlendirilecek taslak

**Olgu özeti:** Sistem kayıtları, 2026-10-09 tarihinde 100 TRY tutarında bir ödemenin (UPLOAD-OVER-EXTRA) gerçekleştirildiğini göstermektedir. Ancak, bu ödemeye dayanak teşkil eden sipariş kaydı (UPLOAD-OVER) üzerinde, ödeme tarihine kadar olan süreçte olumlu bir kabul kaydı bulunmamaktadır.
**Bağlantı 1** (olgular: F4; kaynaklar: TR-5018-33): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, 5018 sayılı Kanun m.33 uyarınca bir giderin yapılabilmesi için işin veya malın alındığının onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir; mevcut durumda ödeme tarihine kadar olumlu bir kabul kaydının bulunmaması bu usulün doğrulanması için incelenmesi gereken bir durumdur.
**Bağlantı 2** (olgular: F4; kaynaklar: TR-5018-71): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, 5018 sayılı Kanun m.71/1 ve m.71/2 (a), (b) hükümleri uyarınca mal alınmadan veya iş/hizmet yaptırılmadan ödeme yapılması kamu zararı kapsamında değerlendirilebilir; ödeme tarihine kadar kabul kaydının bulunmaması bu riskin analizi için somut belgelerle karşılaştırılmalıdır.
**Seçilen kontrol soruları:** Q1, Q2, Q3

---

## EV-D56950 · oturum 2 · sıra 56

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-10-31, data_origin=synthetic_demo
**Kontrol:** `invoice_repeat` · **İşlem tarihleri:** 2026-10-12
**Gözlem:** Aynı belge kimliğine bağlı birden çok ERP fatura kaydı var.
**Olgular:**
- F1: Aynı taraf, yıl ve tam fatura numarasını taşıyan kayıt sayısı = 2
**Kayıtlar:**
- `I1 · invoices · amount=12000.00, currency=TRY, date=2026-10-12, id=INV-1, invoice_no=DEMO20260001, order_id=ORDER-1, status=issued, supplier_id=SUPPLIER-DEMO`
- `I2 · invoices · amount=12000.00, currency=TRY, date=2026-10-12, id=INV-2, invoice_no=DEMO20260001, order_id=ORDER-1, status=issued, supplier_id=SUPPLIER-DEMO`
**Kaynak TR-213-230** — 213 sayılı Vergi Usul Kanunu m.230 · bent 1-3 · Fatura kimliği ve şekli (doğrulama sonu: 2026-11-01)
> (Değişik:30/12/1980-2365/34 md.)Faturada en az aşağıdaki bilgiler bulunur: 1. Faturanın düzenlenme tarihi, seri ve sıra numarası; 2. Faturayı düzenleyenin adı, varsa ticaret unvanı, iş adresi, bağlı olduğu vergi dairesi ve hesap numarası; 3. Müşterinin adı, ticaret unvanı, adresi, varsa vergi dairesi ve hesap numarası;
- *Eşleme sınırı:* Aynı fatura numarasının ERP içinde birden çok bulunması, bu maddenin ihlal edildiğini tek başına kanıtlamaz; aynı belgenin iki aktarımı olabilir.
**Kontrol soruları:**
- Q1: Asıl fatura/e-fatura kimliği ve aktarım günlüğü
- Q2: İptal, düzeltme ve alacak notu bağlantıları

### Değerlendirilecek taslak

**Olgu özeti:** Sistemde aynı taraf, yıl ve tam fatura numarasını (DEMO20260001) taşıyan iki adet ERP kaydı (INV-1 ve INV-2) tespit edilmiştir. Bu durum, aynı belge kimliğine bağlı birden çok kaydın varlığını göstermektedir.
**Bağlantı 1** (olgular: F1; kaynaklar: TR-213-230): Faturada bulunması gereken seri ve sıra numarası gibi kimlik bilgilerinin aynı belge için birden fazla kayıtla eşleşmesi, Vergi Usul Kanunu'nun 230. maddesinde belirtilen fatura kimliği kurallarıyla ilişkilendirilebilir; ancak aynı belgenin sisteme iki kez aktarılmış olması ihtimali nedeniyle bu durum tek başına bir ihlal kanıtı değildir.
**Seçilen kontrol soruları:** Q1, Q2

---

## EV-194AFE · oturum 2 · sıra 57

**Bağlam:** institution_type=public_entity, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=user_supplied
**Kontrol:** `acceptance_before_settlement` · **İşlem tarihleri:** 2026-10-04, 2026-10-07, 2026-10-09, 2026-10-15
**Gözlem:** reversed_first_stage_order
**Olgular:**
- PF1: Yalnız takvim günü hassasiyeti = true
- PF2: Bildirilen sonraki aşamanın ilk kayıt günü = 2026-10-09
- PF3: Bildirilen önceki aşamanın ilk kayıt günü = 2026-10-15
- PF4: Süreçte gözlenen olay adetleri; tekrar tek başına hata değildir = {"acceptance":1,"invoice":1,"order":1,"settlement":2}
**Kayıtlar:**
- `2026-10-04 · order · amount=100, currency=TRY, date=2026-10-04, id=UPLOAD-OVER, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-07 · invoice · amount=100, currency=TRY, date=2026-10-07, id=UPLOAD-OVER-INV-0, invoice_no=UPLOAD-OVER-BELGE-0, order_id=UPLOAD-OVER, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-09 · settlement · amount=100, bank_reference=UPLOAD-OVER-EXTRA-BANK, currency=TRY, date=2026-10-09, id=UPLOAD-OVER-EXTRA, invoice_id=UPLOAD-OVER-INV-0, kind=settlement, status=completed`
- `2026-10-09 · settlement · amount=100, bank_reference=UPLOAD-OVER-BANK-0-0, currency=TRY, date=2026-10-09, id=UPLOAD-OVER-P-0-0, invoice_id=UPLOAD-OVER-INV-0, kind=settlement, status=completed`
- `2026-10-15 · acceptance · accepted=True, committee_recorded=False, date=2026-10-15, id=UPLOAD-OVER-R-0, order_id=UPLOAD-OVER`
**Kaynak TR-5018-33** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.33 · birinci fıkra · Giderin gerçekleştirilmesi (doğrulama sonu: 2026-11-03)
> Madde 33- Bütçelerden bir giderin yapılabilmesi için iş, mal veya hizmetin belirlenmiş usul ve esaslara uygun olarak alındığının veya gerçekleştirildiğinin, görevlendirilmiş kişi veya komisyonlarca onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir. (Değişik son cümle: 22/12/2005-5436/10 md.) Giderlerin gerçekleştirilmesi; harcama yetkililerince belirlenen görevli tarafından düzenlenen ödeme emri belgesinin harcama yetkilisince imzalanması ve tutarın hak sahibine ödenmesiyle tamamlanır.
- *Eşleme sınırı:* Ödeme/teslim uyumsuzluğu inceleme işaretidir. Avans, özel ödeme usulü, kısmi kabul ve kurumun kanun kapsamı ayrıca incelenir.
**Kontrol soruları:**
- Q1: ERP kayıt tarihleri fiilî işlem tarihleriyle ve asıl belgelerle eşleşiyor mu?
- Q2: Kısmi kabul, taksit, avans, aktarım gecikmesi veya farklı belge bağlantısı gözlemi açıklıyor mu?
- Q3: Bildirilen iş akışı ve kayıt geçmişinin tamlığı asıl belgelerle doğrulandı mı?
- Q4: Kurum, işlem rejimi ve ilgili hükmün bütün koşulları ayrıca doğrulandı mı?

### Değerlendirilecek taslak

**Olgu özeti:** Süreçte 2026-10-04 tarihinde sipariş (order), 2026-10-07 tarihinde fatura (invoice) ve 2026-10-09 tarihinde iki adet ödeme (settlement) kaydı oluşturulmuştur. Mal veya hizmetin kabulü (acceptance) işlemi ise 2026-10-15 tarihinde kaydedilmiştir. Hesaplanan olgu, ödeme işlemlerinin kabul işleminden 6 gün önce gerçekleştirildiğini (acceptance_before_settlement) göstermektedir.
**Bağlantı 1** (olgular: PF2, PF3; kaynaklar: TR-5018-33): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, 5018 sayılı Kanun'un 33. maddesi uyarınca bir giderin gerçekleştirilmesi için mal veya hizmetin alındığının komisyonlarca onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir; ancak mevcut kayıtlarda ödemelerin kabul işleminden önce yapıldığı gözlemlenmiştir.
**Seçilen kontrol soruları:** Q1, Q2, Q3, Q4

---

## EV-48EE96 · oturum 2 · sıra 58

**Bağlam:** institution_type=public_entity, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=user_supplied
**Kontrol:** `acceptance_before_payment` · **İşlem tarihleri:** 2026-10-09
**Gözlem:** Tam olduğu bildirilen belgelerde ödeme tarihine kadar olumlu kabul kaydı bulunmuyor.
**Olgular:**
- F4: Kabul belgesiyle eşleştirilecek ödeme tarihi = 2026-10-09
**Kayıtlar:**
- `I7 · invoices · amount=100, currency=TRY, date=2026-10-07, id=UPLOAD-OVER-INV-0, invoice_no=UPLOAD-OVER-BELGE-0, order_id=UPLOAD-OVER, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `P13 · payments · amount=100, bank_reference=UPLOAD-OVER-EXTRA-BANK, currency=TRY, date=2026-10-09, id=UPLOAD-OVER-EXTRA, invoice_id=UPLOAD-OVER-INV-0, kind=settlement, status=completed`
- `O3 · orders · amount=100, currency=TRY, date=2026-10-04, id=UPLOAD-OVER, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=TEST-UPLOAD-TEDARIK`
**Kaynak TR-5018-71** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.71 · birinci fıkra ve ikinci fıkra (a), (b) · Kamu zararı koşulları · fazla veya karşılıksız ödeme (doğrulama sonu: 2026-11-03)
> Kamu zararı; kamu görevlilerinin kasıt, kusur veya ihmallerinden kaynaklanan mevzuata aykırı karar, işlem veya eylemleri sonucunda kamu kaynağında artışa engel veya eksilmeye neden olunmasıdır.
> a) İş, mal veya hizmet karşılığı olarak belirlenen tutardan fazla ödeme yapılması,
> b) Mal alınmadan, iş veya hizmet yaptırılmadan ödeme yapılması,
- *Eşleme sınırı:* Yalnız m.71/1 ve m.71/2 (a),(b). ERP tutar farkı veya kabul kaydının yokluğu kamu zararını kanıtlamaz. Fiilî teslim, hak sahibi, avans/mahsup, kusur, hukuka aykırılık, nedensellik ve gerçek kaynak kaybı ayrı delil gerektirir. Tahsil ve ceza hükümleri değerlendirilmez.
**Kaynak TR-5018-33** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.33 · birinci fıkra · Giderin gerçekleştirilmesi (doğrulama sonu: 2026-11-03)
> Madde 33- Bütçelerden bir giderin yapılabilmesi için iş, mal veya hizmetin belirlenmiş usul ve esaslara uygun olarak alındığının veya gerçekleştirildiğinin, görevlendirilmiş kişi veya komisyonlarca onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir. (Değişik son cümle: 22/12/2005-5436/10 md.) Giderlerin gerçekleştirilmesi; harcama yetkililerince belirlenen görevli tarafından düzenlenen ödeme emri belgesinin harcama yetkilisince imzalanması ve tutarın hak sahibine ödenmesiyle tamamlanır.
- *Eşleme sınırı:* Ödeme/teslim uyumsuzluğu inceleme işaretidir. Avans, özel ödeme usulü, kısmi kabul ve kurumun kanun kapsamı ayrıca incelenir.
**Kontrol soruları:**
- Q1: Ödeme usulü, tam kabul tutanağı ve yetkili onay
- Q2: Sipariş toplamına/kalemine göre kısmi kabul kapsamı
- Q3: Kamu zararı yorumu için kusur/ihmal, mevzuata aykırı fiil, nedensellik ve gerçek kamu kaynağı kaybının bağımsız delilleri

### Değerlendirilecek taslak

**Olgu özeti:** Sistem kayıtları, 2026-10-09 tarihinde 100 TRY tutarında bir ödemenin (UPLOAD-OVER-EXTRA) gerçekleştirildiğini göstermektedir. Ancak, bu ödemeye dayanak teşkil eden sipariş kaydı (UPLOAD-OVER) üzerinde, ödeme tarihine kadar olan süreçte olumlu bir kabul kaydı bulunmamaktadır.
**Bağlantı 1** (olgular: F4; kaynaklar: TR-5018-33): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, 5018 sayılı Kanun m.33 uyarınca bir giderin yapılabilmesi için mal veya hizmetin alındığının onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir; mevcut durumda ödeme tarihine kadar olumlu bir kabul kaydının bulunmaması bu usulün doğrulanması için bir inceleme noktasıdır.
**Bağlantı 2** (olgular: F4; kaynaklar: TR-5018-71): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, 5018 sayılı Kanun m.71/1 ve m.71/2 (a), (b) hükümleri uyarınca mal alınmadan veya hizmet yaptırılmadan ödeme yapılması kamu zararı teşkil edebilir; ödeme tarihine kadar kabul kaydının bulunmaması, ödemenin karşılıksız yapılıp yapılmadığının tespiti için incelenmelidir.
**Seçilen kontrol soruları:** Q1, Q2, Q3

---

## EV-69DEE1 · oturum 2 · sıra 59

**Bağlam:** institution_type=public_hospital, procurement_scope=included, budget_scope=included, audit_date=2026-10-31, data_origin=synthetic_demo
**Kontrol:** `line_acceptance` · **İşlem tarihleri:** -
**Gözlem:** Kalemin tamamen ödendiği ve kabul geçmişinin tamlığı doğrulanamadı.
**Olgular:**
- F1: Eşleştirme durumu = Belge bağlantısı doğrulanamadı
**Kayıtlar:**
- `I1 · invoices · id=i, supplier_id=s, invoice_no=DEMO-1, date=2026-10-02, amount=100, currency=TRY, order_id=o, status=issued`
- `P1 · payments · id=p, invoice_id=i, date=2026-10-05, amount=40, currency=TRY, bank_reference=DEMO-BANK-1, status=completed, kind=settlement`
- `O1 · orders · id=o, supplier_id=s, date=2026-10-01, amount=100, currency=TRY, method=open, status=active, procurement_documents_complete=False, medical_conditions_recorded=False`
- `OL1 · order_lines · id=ol, product_id=DEMO-PRODUCT, unit=adet, quantity=10, unit_price=10, currency=TRY, price_basis=excluding_vat, order_id=o, agreement_reference=DEMO-CONTRACT-1`
- `IL1 · invoice_lines · id=il, order_line_id=ol, product_id=DEMO-PRODUCT, unit=adet, quantity=10, unit_price=10, currency=TRY, price_basis=excluding_vat, invoice_id=i, kind=charge`
**Kontrol soruları:**
- Q1: Tam ödeme/banka mutabakatı; kısmi ödeme, avans veya alacak notu için nakit ve kalem dağıtımı; tam kabul kalemleri

### Sistem çekimser kaldı

**Gerekçe:** Bulgunun işlem tarihleri eksik olduğu için hükmün yürürlük aralığı denetlenemedi.

---

## EV-DC95B3 · oturum 2 · sıra 60

**Bağlam:** institution_type=public_entity, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=user_supplied
**Kontrol:** `acceptance_before_settlement` · **İşlem tarihleri:** 2026-10-01, 2026-10-02, 2026-10-03, 2026-10-23, 2026-10-25
**Gözlem:** multiple_events_need_document_matching
**Olgular:**
- PF1: Yalnız takvim günü hassasiyeti = true
- PF2: Bildirilen sonraki aşamanın ilk kayıt günü = 2026-10-25
- PF3: Bildirilen önceki aşamanın ilk kayıt günü = 2026-10-02
- PF4: Süreçte gözlenen olay adetleri; tekrar tek başına hata değildir = {"acceptance":5,"invoice":5,"order":1,"settlement":10}
**Kayıtlar:**
- `2026-10-01 · order · amount=500, currency=TRY, date=2026-10-01, id=UPLOAD-LONG, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-0, order_id=UPLOAD-LONG`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-2, order_id=UPLOAD-LONG`
- `2026-10-02 · acceptance · accepted=True, committee_recorded=False, date=2026-10-02, id=UPLOAD-LONG-R-4, order_id=UPLOAD-LONG`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=UPLOAD-LONG-R-1, order_id=UPLOAD-LONG`
- `2026-10-03 · acceptance · accepted=True, committee_recorded=False, date=2026-10-03, id=UPLOAD-LONG-R-3, order_id=UPLOAD-LONG`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-0, invoice_no=UPLOAD-LONG-BELGE-0, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-1, invoice_no=UPLOAD-LONG-BELGE-1, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-2, invoice_no=UPLOAD-LONG-BELGE-2, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-3, invoice_no=UPLOAD-LONG-BELGE-3, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-23 · invoice · amount=100, currency=TRY, date=2026-10-23, id=UPLOAD-LONG-INV-4, invoice_no=UPLOAD-LONG-BELGE-4, order_id=UPLOAD-LONG, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-0-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-0-0, invoice_id=UPLOAD-LONG-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-0-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-0-1, invoice_id=UPLOAD-LONG-INV-0, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-1-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-1-0, invoice_id=UPLOAD-LONG-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-1-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-1-1, invoice_id=UPLOAD-LONG-INV-1, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-2-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-2-0, invoice_id=UPLOAD-LONG-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-2-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-2-1, invoice_id=UPLOAD-LONG-INV-2, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-3-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-3-0, invoice_id=UPLOAD-LONG-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-3-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-3-1, invoice_id=UPLOAD-LONG-INV-3, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-4-0, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-4-0, invoice_id=UPLOAD-LONG-INV-4, kind=settlement, status=completed`
- `2026-10-25 · settlement · amount=50, bank_reference=UPLOAD-LONG-BANK-4-1, currency=TRY, date=2026-10-25, id=UPLOAD-LONG-P-4-1, invoice_id=UPLOAD-LONG-INV-4, kind=settlement, status=completed`
**Kaynak TR-5018-33** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.33 · birinci fıkra · Giderin gerçekleştirilmesi (doğrulama sonu: 2026-11-03)
> Madde 33- Bütçelerden bir giderin yapılabilmesi için iş, mal veya hizmetin belirlenmiş usul ve esaslara uygun olarak alındığının veya gerçekleştirildiğinin, görevlendirilmiş kişi veya komisyonlarca onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir. (Değişik son cümle: 22/12/2005-5436/10 md.) Giderlerin gerçekleştirilmesi; harcama yetkililerince belirlenen görevli tarafından düzenlenen ödeme emri belgesinin harcama yetkilisince imzalanması ve tutarın hak sahibine ödenmesiyle tamamlanır.
- *Eşleme sınırı:* Ödeme/teslim uyumsuzluğu inceleme işaretidir. Avans, özel ödeme usulü, kısmi kabul ve kurumun kanun kapsamı ayrıca incelenir.
**Kontrol soruları:**
- Q1: ERP kayıt tarihleri fiilî işlem tarihleriyle ve asıl belgelerle eşleşiyor mu?
- Q2: Kısmi kabul, taksit, avans, aktarım gecikmesi veya farklı belge bağlantısı gözlemi açıklıyor mu?
- Q3: Bildirilen iş akışı ve kayıt geçmişinin tamlığı asıl belgelerle doğrulandı mı?
- Q4: Kurum, işlem rejimi ve ilgili hükmün bütün koşulları ayrıca doğrulandı mı?

### Değerlendirilecek taslak

**Olgu özeti:** Süreçte 2026-10-01 tarihinde bir sipariş (UPLOAD-LONG) oluşturulmuş, ardından 2026-10-02 ve 2026-10-03 tarihlerinde 5 adet kabul işlemi gerçekleştirilmiştir. 2026-10-23 tarihinde 5 adet fatura düzenlenmiş ve 2026-10-25 tarihinde bu faturalara karşılık toplam 10 adet ödeme (settlement) işlemi tamamlanmıştır.
**Bağlantı 1** (olgular: PF1, PF2, PF3, PF4; kaynaklar: TR-5018-33): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, 5018 sayılı Kanun'un 33. maddesi uyarınca giderin gerçekleştirilmesi için mal veya hizmetin usulüne uygun alındığının onaylanması, gerçekleştirme belgelerinin düzenlenmesi ve ödeme emrinin imzalanarak tutarın hak sahibine ödenmesi gerekmektedir; bu bağlamda kabul kayıtları, fatura düzenlemeleri ve ödeme işlemleri arasındaki kronolojik ve belgelerle desteklenen uyumun incelenmesi gerekir.
**Seçilen kontrol soruları:** Q1, Q2, Q3, Q4

---

## EV-092255 · oturum 2 · sıra 61

**Bağlam:** institution_type=public_hospital, procurement_scope=unknown, budget_scope=unknown, audit_date=2026-10-31, data_origin=synthetic_demo
**Kontrol:** `acceptance_before_payment` · **İşlem tarihleri:** 2026-10-15
**Gözlem:** Kabul kaydı görünmüyor; belge çıkarımı eksik olabileceği için yokluk kanıtı sayılmadı.
**Olgular:**
- F2: Kabul belgesiyle eşleştirilecek ödeme tarihi = 2026-10-15
**Kayıtlar:**
- `I1 · invoices · id=INV-1, supplier_id=SUPPLIER-DEMO, invoice_no=DEMO20260001, date=2026-10-12, amount=12000.00, currency=TRY, order_id=ORDER-1, status=issued`
- `P1 · payments · id=PAY-1, invoice_id=INV-1, date=2026-10-15, amount=12000.00, currency=TRY, status=completed, kind=settlement`
- `O1 · orders · id=ORDER-1, supplier_id=SUPPLIER-DEMO, date=2026-10-10, amount=12000.00, currency=TRY, need_id=NEED-DEMO, method=direct_22d, status=active, vat_basis=excluding_vat, limit_location=metropolitan, limit_location_reference=DEMO: adına alım yapılan idare büyükşehir sınırında, direct_22d_branch=monetary, special_limit_review=standard, limit_basis_reference=DEMO: standart limit ve KDV hariç tutar incelemesi, approval_reference=DEMO-APPROVAL-1, market_research_reference=DEMO-RESEARCH-1, procurement_documents_complete=True, medical_conditions_recorded=False`
**Kontrol soruları:**
- Q1: Ödeme tarihine kadarki tam teslim ve kabul belgeleri
- Q2: Kamu zararı yorumu için kusur/ihmal, mevzuata aykırı fiil, nedensellik ve gerçek kamu kaynağı kaybının bağımsız delilleri

### Sistem çekimser kaldı

**Gerekçe:** Kurum/işlem/tarih için doğrulanmış ve bu bulguya bağlanmış mevzuat kaynağı bulunamadı.

---

## EV-616712 · oturum 2 · sıra 62

**Bağlam:** institution_type=public_entity, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=user_supplied
**Kontrol:** `acceptance_before_payment` · **İşlem tarihleri:** 2026-10-09
**Gözlem:** Tam olduğu bildirilen belgelerde ödeme tarihine kadar olumlu kabul kaydı bulunmuyor.
**Olgular:**
- F3: Kabul belgesiyle eşleştirilecek ödeme tarihi = 2026-10-09
**Kayıtlar:**
- `I7 · invoices · amount=100, currency=TRY, date=2026-10-07, id=UPLOAD-OVER-INV-0, invoice_no=UPLOAD-OVER-BELGE-0, order_id=UPLOAD-OVER, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `P12 · payments · amount=100, bank_reference=UPLOAD-OVER-BANK-0-0, currency=TRY, date=2026-10-09, id=UPLOAD-OVER-P-0-0, invoice_id=UPLOAD-OVER-INV-0, kind=settlement, status=completed`
- `O3 · orders · amount=100, currency=TRY, date=2026-10-04, id=UPLOAD-OVER, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=TEST-UPLOAD-TEDARIK`
**Kaynak TR-5018-71** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.71 · birinci fıkra ve ikinci fıkra (a), (b) · Kamu zararı koşulları · fazla veya karşılıksız ödeme (doğrulama sonu: 2026-11-03)
> Kamu zararı; kamu görevlilerinin kasıt, kusur veya ihmallerinden kaynaklanan mevzuata aykırı karar, işlem veya eylemleri sonucunda kamu kaynağında artışa engel veya eksilmeye neden olunmasıdır.
> a) İş, mal veya hizmet karşılığı olarak belirlenen tutardan fazla ödeme yapılması,
> b) Mal alınmadan, iş veya hizmet yaptırılmadan ödeme yapılması,
- *Eşleme sınırı:* Yalnız m.71/1 ve m.71/2 (a),(b). ERP tutar farkı veya kabul kaydının yokluğu kamu zararını kanıtlamaz. Fiilî teslim, hak sahibi, avans/mahsup, kusur, hukuka aykırılık, nedensellik ve gerçek kaynak kaybı ayrı delil gerektirir. Tahsil ve ceza hükümleri değerlendirilmez.
**Kaynak TR-5018-33** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.33 · birinci fıkra · Giderin gerçekleştirilmesi (doğrulama sonu: 2026-11-03)
> Madde 33- Bütçelerden bir giderin yapılabilmesi için iş, mal veya hizmetin belirlenmiş usul ve esaslara uygun olarak alındığının veya gerçekleştirildiğinin, görevlendirilmiş kişi veya komisyonlarca onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir. (Değişik son cümle: 22/12/2005-5436/10 md.) Giderlerin gerçekleştirilmesi; harcama yetkililerince belirlenen görevli tarafından düzenlenen ödeme emri belgesinin harcama yetkilisince imzalanması ve tutarın hak sahibine ödenmesiyle tamamlanır.
- *Eşleme sınırı:* Ödeme/teslim uyumsuzluğu inceleme işaretidir. Avans, özel ödeme usulü, kısmi kabul ve kurumun kanun kapsamı ayrıca incelenir.
**Kontrol soruları:**
- Q1: Ödeme usulü, tam kabul tutanağı ve yetkili onay
- Q2: Sipariş toplamına/kalemine göre kısmi kabul kapsamı
- Q3: Kamu zararı yorumu için kusur/ihmal, mevzuata aykırı fiil, nedensellik ve gerçek kamu kaynağı kaybının bağımsız delilleri

### Değerlendirilecek taslak

**Olgu özeti:** Sistem kayıtları, 2026-10-09 tarihinde 100 TRY tutarında bir ödemenin (UPLOAD-OVER-P-0-0) gerçekleştirildiğini göstermektedir. Ancak, bu ödemeye dayanak teşkil eden sipariş kaydı (UPLOAD-OVER) üzerinde, ödeme tarihine kadar olan süreci kapsayan olumlu bir kabul kaydı bulunmamaktadır.
**Bağlantı 1** (olgular: F3; kaynaklar: TR-5018-33): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, 5018 sayılı Kanun m.33 uyarınca bir giderin yapılabilmesi için mal veya hizmetin alındığının görevlendirilmiş kişilerce onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir; mevcut durumda ödeme tarihine kadar olumlu bir kabul kaydı bulunmaması bu usulün doğrulanması gerekliliğini ortaya koymaktadır.
**Bağlantı 2** (olgular: F3; kaynaklar: TR-5018-71): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, 5018 sayılı Kanun m.71/1 ve m.71/2 (a), (b) hükümleri uyarınca mal alınmadan veya hizmet yaptırılmadan ödeme yapılması kamu zararı kapsamında değerlendirilebilir; ödeme tarihine kadar kabul kaydının bulunmaması, ödemenin karşılıksız yapılıp yapılmadığının incelenmesi gerekliliğini doğurmaktadır.
**Seçilen kontrol soruları:** Q1, Q2, Q3

---

## EV-CAD11F · oturum 2 · sıra 63

**Bağlam:** institution_type=public_entity, procurement_scope=included, budget_scope=included, audit_date=2026-11-01, data_origin=user_supplied
**Kontrol:** `acceptance_before_settlement` · **İşlem tarihleri:** 2026-10-04, 2026-10-07, 2026-10-09, 2026-10-15
**Gözlem:** reversed_first_stage_order
**Olgular:**
- PF1: Yalnız takvim günü hassasiyeti = true
- PF2: Bildirilen sonraki aşamanın ilk kayıt günü = 2026-10-09
- PF3: Bildirilen önceki aşamanın ilk kayıt günü = 2026-10-15
- PF4: Süreçte gözlenen olay adetleri; tekrar tek başına hata değildir = {"acceptance":1,"invoice":1,"order":1,"settlement":2}
**Kayıtlar:**
- `2026-10-04 · order · amount=100, currency=TRY, date=2026-10-04, id=UPLOAD-OVER, medical_conditions_recorded=False, method=open, procurement_documents_complete=False, status=active, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-07 · invoice · amount=100, currency=TRY, date=2026-10-07, id=UPLOAD-OVER-INV-0, invoice_no=UPLOAD-OVER-BELGE-0, order_id=UPLOAD-OVER, status=issued, supplier_id=TEST-UPLOAD-TEDARIK`
- `2026-10-09 · settlement · amount=100, bank_reference=UPLOAD-OVER-EXTRA-BANK, currency=TRY, date=2026-10-09, id=UPLOAD-OVER-EXTRA, invoice_id=UPLOAD-OVER-INV-0, kind=settlement, status=completed`
- `2026-10-09 · settlement · amount=100, bank_reference=UPLOAD-OVER-BANK-0-0, currency=TRY, date=2026-10-09, id=UPLOAD-OVER-P-0-0, invoice_id=UPLOAD-OVER-INV-0, kind=settlement, status=completed`
- `2026-10-15 · acceptance · accepted=True, committee_recorded=False, date=2026-10-15, id=UPLOAD-OVER-R-0, order_id=UPLOAD-OVER`
**Kaynak TR-5018-33** — 5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu m.33 · birinci fıkra · Giderin gerçekleştirilmesi (doğrulama sonu: 2026-11-03)
> Madde 33- Bütçelerden bir giderin yapılabilmesi için iş, mal veya hizmetin belirlenmiş usul ve esaslara uygun olarak alındığının veya gerçekleştirildiğinin, görevlendirilmiş kişi veya komisyonlarca onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir. (Değişik son cümle: 22/12/2005-5436/10 md.) Giderlerin gerçekleştirilmesi; harcama yetkililerince belirlenen görevli tarafından düzenlenen ödeme emri belgesinin harcama yetkilisince imzalanması ve tutarın hak sahibine ödenmesiyle tamamlanır.
- *Eşleme sınırı:* Ödeme/teslim uyumsuzluğu inceleme işaretidir. Avans, özel ödeme usulü, kısmi kabul ve kurumun kanun kapsamı ayrıca incelenir.
**Kontrol soruları:**
- Q1: ERP kayıt tarihleri fiilî işlem tarihleriyle ve asıl belgelerle eşleşiyor mu?
- Q2: Kısmi kabul, taksit, avans, aktarım gecikmesi veya farklı belge bağlantısı gözlemi açıklıyor mu?
- Q3: Bildirilen iş akışı ve kayıt geçmişinin tamlığı asıl belgelerle doğrulandı mı?
- Q4: Kurum, işlem rejimi ve ilgili hükmün bütün koşulları ayrıca doğrulandı mı?

### Değerlendirilecek taslak

**Olgu özeti:** Sistem kayıtları, 2026-10-04 tarihinde başlatılan bir sipariş sürecinde, 2026-10-09 tarihinde ödeme işlemlerinin (settlement) tamamlandığını, ancak mal veya hizmetin kabul işleminin (acceptance) 2026-10-15 tarihinde gerçekleştiğini göstermektedir. Bu durum, ödemenin kabul işleminden 6 gün önce yapıldığı bir süreç akışı (reversed first stage order) oluşturmaktadır.
**Bağlantı 1** (olgular: PF2, PF3; kaynaklar: TR-5018-33): Hükmün bütün koşulları asıl belgelerle doğrulanırsa, 5018 sayılı Kanun'un 33. maddesi uyarınca bir giderin gerçekleştirilmesi için işin uygun şekilde alındığının komisyonlarca onaylanması ve gerçekleştirme belgelerinin düzenlenmiş olması gerekir; ancak mevcut kayıtlarda ödemenin kabul onayından önce gerçekleştiği gözlemlenmiştir.
**Seçilen kontrol soruları:** Q1, Q2, Q3, Q4

