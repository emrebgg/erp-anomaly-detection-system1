# Resmî denetim bulgularıyla hüküm isabeti · önceden kayıtlı protokol (v1)

17 Aralık 2026. Bu dosya, bulgular toplanmadan ve sistem koşturulmadan **önce** commit'lenir. Koşudan sonra
bu dosya değişmez; sapmalar sonuç belgesinde "protokolden sapma" başlığıyla yazılır.

## Amaç

Sistemin (değiştirilmemiş `procurement_legal.engine.analyze` + `SupplementedCorpus` + V3 paketi
`procurement_rag.rationales_v3.packet`) bir olaya bağladığı hüküm kümesini, aynı olay için **kurumun kendisinin**
(Sayıştay daireleri) yazdığı kararda atıf yapılan hükümlerle karşılaştırmak. LLM bu ölçümde yoktur.

Bu ölçüm hukuki doğruluk kanıtı değildir: yalnız "sistemin seçtiği madde, resmî kararın dayandığı maddeyle
örtüşüyor mu" sorusunu yanıtlar. `legal_validation: false`, `semantic_validation: false`,
`expert_evaluation_performed: false` kalır.

## Kaynak

- Sayıştay Daire Kararları veritabanı: `https://www.sayistay.gov.tr/KararlarDaire` (liste) ve
  `https://www.sayistay.gov.tr/KararlarDaire/Detay/<Id>/` (karar metni, `div#metin`).
- Erişim: bulut ağı `sayistay.gov.tr`'yi engeller; metinler kullanıcının masaüstü uygulamasındaki tarayıcı
  paneliyle okunur. Her karar için kayıt: `Id`, URL, daire, karar tarihi, karar no, ilam no, madde no, idare türü,
  hesap yılı, alınma tarihi, `div#metin` metninin boşlukları tek boşluğa indirilmiş hâlinin UTF-8 SHA-256'sı.
- KİK kurul kararları: erişim denenir ve sonucu kaydedilir. KİK kararları ihale sürecine itirazdır; ERP kayıt
  düzeyindeki (fatura/ödeme/kabul) olaylarla örtüşmesi beklenmez. Bu sürümde örneklemin tamamı Sayıştay'dandır.

## Katmanlar (sistem türleri) ve arama sorguları

Arama, veritabanının "İçerik" alanıyla (tam ifade), tüm daireler ve tüm konular üzerinde yapılır.

| Katman | Sistem türü (kontrol) | Sorgular | Dahil ölçütü (olay) |
|---|---|---|---|
| S1 | Mükerrer fatura/ödeme (`invoice_repeat`, `payment_repeat`) | "mükerrer ödeme", "aynı fatura", "iki kez ödeme" | Aynı borç/fatura/hizmet için birden çok ödeme yapılması |
| S2 | Fazla ödeme (`payment_repeat`) | "fazladan ödeme" | Ödenen tutarın faturadaki/hak edilen tutarı aşması (birim fiyat, fiyat farkı, hakediş hesabı hataları **dahil değil**; bunlar S2 dışı sayılır) |
| S3 | Kabulden önce ödeme (`acceptance_before_payment`) | "mal alınmadan", "hizmet alınmadan", "teslim edilmeden", "kabul yapılmadan" | Mal/hizmet teslim alınmadan veya muayene-kabul yapılmadan ödeme |
| S4 | Bölünmüş alım (`split_purchase`) | "kısımlara bölün", "bölünerek" | Aynı ihtiyacın doğrudan temin/eşik altında kalmak için bölünmesi |
| S5 | 22/d limit aşımı (`direct_22d_limit`) | "parasal limit", "doğrudan temin limit", "22 nci maddesinin (d)" | 22/d ile, o yılın parasal limitini aşan alım |
| S6 | 22/d belgeleri (`direct_documents`, `approval_research_sequence`) | "piyasa fiyat araştırması yapılmadan" | 22/d alımında onay belgesi veya piyasa fiyat araştırması eksikliği/sırası |

## Seçim kuralı

1. Her sorgunun bütün sonuçları alınır. Katman havuzu = sorgularının birleşimi; havuz karar tarihine göre yeniden
   eskiye, eşitlikte `Id` büyükten küçüğe sıralanır. Bir karar birden çok katmanda çıkarsa tablodaki ilk katmanda kalır.
2. Sırayla her kararın başlığı ve olay paragrafı okunur. Dahil edilir, eğer:
   (a) olay katmanın "dahil ölçütü"nü karşılıyor (arama sözcüğünün metinde başka bir bağlamda geçmesi yetmez);
   (b) karar esasa ilişkin (tazmin, kısmi tazmin, "ilişilecek husus bulunmadığı" veya temyizde onama/bozma
       gerekçesiyle olay ve hüküm tartışılıyor). Yalnız usul (süre aşımı, yetki, ek ilam usulü) içeren kararlar çıkarılır;
   (c) aynı ilam/madde için daha önce dahil edilmiş bir karar yok (ek ilam ve asıl ilam tekrarı tek sayılır).
3. Her katmanda ilk **8** dahil karar alınır; havuz yetmezse hepsi alınır ve eksik sayı raporlanır. Hedef toplam ≥ 40.
4. Dışlanan her kararın `Id`'si ve gerekçesi (`excluded`) kaydedilir.

## Resmî atıf kümesi (altın)

- Kararın metninde atıf yapılan **maddi** normatif hükümler: kanun, yönetmelik, tebliğ maddeleri.
  Madde düzeyinde normalleştirilir: `<kaynak>:<madde>` (ör. `5018:71`, `4734:22`, `4734:5`, `213:230`,
  `KIGT:22` = Kamu İhale Genel Tebliği m.22, `DTT:4` = Doğrudan Temin Tebliği m.4, `HBY:<m>` = Merkezi Yönetim
  Harcama Belgeleri Yönetmeliği, `MDMK:<m>` = Mal Alımları Denetim Muayene ve Kabul Yönetmeliği).
- Dışarıda kalanlar: 6085 sayılı Sayıştay Kanunu ve 832 sayılı eski Sayıştay Kanunu (yargılama usulü), Anayasa,
  sözleşme/şartname maddeleri, Sayıştay iç düzenlemeleri.
- Atıflar metinden düzenli ifadeyle çıkarılır, ardından okunarak doğrulanır; okuma sırasında eklenen/çıkarılan her
  atıf `gold_notes` alanına yazılır.

## Sistem tarafı

Her karar için olay, `procurement_legal.schemas.ReviewRequest` biçiminde yapılandırılmış girdiye çevrilir:

- Bağlam: `country=TR`, `institution_type` idare türünden (`public_hospital` yalnız hastane ise, aksi `public_entity`),
  `procurement_scope=included`, `budget_scope=included`, `audit_date` = karar tarihi.
- Tarihler: kararda geçen olay yılı; gün bilinmiyorsa hesap yılının 30 Haziran'ı. Tutarlar Sayıştay metinlerinde
  karartıldığı ("… TL") için **yer tutucu** tutarlar kullanılır; yalnız kararda yazılı ilişki (ör. "iki kez ödendi",
  "limit aşıldı", "teslimden önce ödendi") korunur. İlişki kararda yoksa girdiye konmaz (sistem lehine tahmin yok).
- Kayıt tablosunda temsil edilemeyen olay (ör. yalnız personel ödemesi) `representable: false` olarak işaretlenir ve
  sistem kümesi boş sayılır.

İki koşu:

- **K1 (birincil, gerçek tarihlerle):** Sistem kümesi = motorun bu vakadaki bütün bulgularının `legal_references`
  `source_id`'leri. Ayrıca V3 paketinin modele gönderdiği (`packet.sources`) kümeler ayrıca raporlanır.
- **K2 (ikincil, karşı-olgusal):** Aynı girdi, tarihler 2025'e (aynı ay/gün) kaydırılarak. Amaç, korpusun tarih
  kapsamı dışında kalmanın etkisini eşleme hatasından ayırmak. K2 hiçbir zaman birincil sonuç olarak sunulmaz.

Sistem kimlikleri → anahtar eşlemesi (sabit):

| source_id | anahtar |
|---|---|
| TR-213-230 | 213:230 |
| TR-5018-33 | 5018:33 |
| TR-5018-71 | 5018:71 |
| TR-4734-5 | 4734:5 |
| TR-4734-22F | 4734:22 |
| TR-LIMIT-22D | 4734:22 (22/d tutarı; 4734 m.67 ile güncellenen limit) |
| TR-DT-14 | DTT:14 |
| TR-DT-4 | DTT:4 |
| TR-GOODS-ACCEPTANCE | MDMK:* (yönetmeliğin herhangi bir maddesi) |
| TR-GOODS-COMMITTEE-6 / -7B | MDMK:* |

## Ölçütler

- Vaka başına: TP = |S ∩ G|, FP = |S \ G| (fazla atıf), FN = |G \ S| (eksik atıf).
- Mikro precision / recall / F1 (bütün vakalar), katman bazında aynı ölçütler.
- `hit@1`: S ile G'nin en az bir ortak anahtarı olan vaka oranı.
- **Kapsanabilir recall:** G yalnız sistemin korpusundaki anahtarlarla (yukarıdaki tablo) sınırlandığında recall.
  Bu, "korpusta olan hükmü doğru seçti mi" sorusudur; birincil recall ise "resmî gerekçenin ne kadarını kapsıyor".
- %95 güven aralığı: vakalar üzerinde 2.000 tekrarlı bootstrap, tohum `20261217`.
- Ayrıca: eksik ve fazla atıfların tam listesi ve tür bazında tablo.

## LLM adımı (bulutta koşmaz)

Ollama bulutta yoktur. Yerelde, K1 paketleri için `erp_audit.rationale.generate` (varsayılan istem) her vakada
bir kez çalıştırılır; çıktıya `prose_audit` ve `prose_lint` uygulanır, metinde adı geçen kanun/madde ile G
karşılaştırılır. Yerel komut sonuç belgesinde verilir. Bu ölçüm için tohum gerekmez (defter üretilmez);
tohum 971–974 bu sürümde kullanılmaz.

## Karar kuralı / dürüstlük

- Önceden konmuş bir başarı eşiği yoktur; ölçüm betimseldir. Sonuç ne çıkarsa çıksın yazılır.
- Bu sonuçlara bakılarak motor, eşleme, korpus veya V3 değiştirilmez. Öneriler ayrı bölümde yazılır ve yeni
  bir protokole bağlanır.
