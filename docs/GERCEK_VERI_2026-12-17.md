# Gerçek veride ölçüm · 17 Aralık 2026 (iş A ve C)

**Kısa sonuç.** Bağımsız etiketli, gerçek bir satın alma kaynağı bulundu ve ön kayıtlı protokolle tek koşuda ölçüldü:
Ukrayna Devlet Denetim Servisi'nin (DASU) Prozorro denetim kararları. **Sonuç zayıf:** sistemin "limit/yöntem
kaçırma" kavramı bu etiketlerde yüksek doğruluk vermedi (test F1 %4,7 kural, %10,6 öğrenen model). Gerçek SAP logu
(BPI 2019) sistemi çökertmeden tarandı (bir içe aktarma hatası bulundu ve düzeltildi); rastgele 100 uyarının 84'ü
eşleme varsayımından doğan yanlış alarmdı. Bu iki sonuç tezdeki "sentetik veride yüksek, gerçek veride kanıtlanmadı"
tespitini **değiştirmiyor, kanıtlıyor**. Etiketli ölçüm (§2) ile etiketsiz uyarı oranı (§3) ayrı tablolardadır.

## 1. Kaynak karşılaştırması

Önceki araştırmalar (`DATASET_RESEARCH*.md`) tekrar yapılmadı; aşağıdaki adaylar bu oturumda erişim açısından denendi.
Bulut konteynerinin ağı bu alan adlarının hepsini reddetti (`agent-proxy` 403); denemeler kullanıcının masaüstü
tarayıcı bölmesinden yapıldı.

| Kaynak | URL | Lisans | Alınma | Erişim sonucu | Satır | Etiketi kim/nasıl üretti | Türk mevzuatına uygunluk |
|---|---|---|---|---|---:|---|---|
| **Prozorro DASU denetimleri** (seçildi) | `audit-api.prozorro.gov.ua/api/2.5/monitorings` + `public-api.prozorro.gov.ua/api/2.5/tenders` | Ukrayna açık veri (Kanun 922-VIII m.10); ayrı lisans dosyası yok | 17.12.2026 | **Başarılı** (tarayıcı bölmesi; bulutta 403) | 85.754 denetim (listede); 21.491 örneklem | Devlet Denetim Servisi denetçisi, resmî karar (`violationOccurred`, `violationType`): **bağımsız gerçek etiket** | Ukrayna mevzuatı; Türk 22/d hükmü uygulanmaz. Kavram eşlemesi: "yanlış alım yöntemi" ↔ 22/d limit / bölünmüş alım |
| BPI Challenge 2019 | doi:10.4121/uuid:d06aff4b-… | CC BY 4.0 | 2026-10 (yerel kopya), 17.12 buluta | **Başarılı** (kullanıcının bilgisayarındaki normalize kopya); figshare bulutta 403 | 251.734 kalem, 1.595.923 olay | **Etiket yok** | Hollanda şirketi; `country: foreign`, Türk paketi kurulmaz |
| BPI Challenge 2018 | doi:10.4121/uuid:3301445f-… (`data.4tu.nl/articles/_/12688355/1`) | CC0 | 17.12.2026 | Sayfa açıldı; dosya indirilmedi | 43.809 başvuru, 2.514.266 olay (yayıncı) | Ceza (penalty) alanları: idarenin gerçek sonuç kararı | Tarım desteği başvurusu; satın alma/fatura değil. Ölçülmedi: alan uyumsuz |
| SECOP I Multas y Sanciones | `datos.gov.co/resource/4n4q-k399` | CC BY-SA 4.0 | 17.12.2026 | **Başarılı** (API) | 1.720 | İdarenin yüklenici yaptırım kararı | Sözleşme ifası cezası; bizim anomali türlerine karşılık yok. Pozitif-etiketsiz; ölçülmedi |
| Opentender / DIGIWHIST | `opentender.eu/download` | CC BY-NC-SA (önceki araştırma) | 17.12.2026 | **Başarısız**: Cloudflare bot doğrulaması (403); aşılmadı | — | Kırmızı bayraklar kural çıktısıdır: **vekil etiket** | — |
| TED | `ted.europa.eu`, `data.europa.eu` | — | 17.12.2026 | Bulutta 403; tarayıcıdan denenmedi (Opentender ile aynı vekil-etiket sorunu) | — | Etiket yok | — |
| Meksika CompraNet yaptırımları | `github.com/mmedina-hdez/detecting_corruption_mexico` (Google Drive `data.zip`) | Doğrulanmadı (19 Ekim notu) | — | Bu tur denenmedi | 2,3 M sözleşme (yayıncı) | Tedarikçi yaptırımı: pozitif-etiketsiz | Tedarikçi düzeyi; fatura türlerimize karşılık yok |

Ham Prozorro satırlarının SHA-256'sı (id sırasına göre JSON satırları): `7cb00f4f…c9d978` (`result_v1.json`).
BPI 2019 normalize dosyaları: `cases.parquet` `a6dedcab…1cbe5d`, `events.parquet` `152d7c61…1eb1fb`; ham XES yayıncı MD5'i eşleşmişti (`manifest.json`).

## 2. Etiketli ölçüm: Prozorro DASU (önceden kayıtlı, tek koşu)

- Protokol: `docs/benchmarks/prozorro_dasu_v1/protocol.md`, commit `dbc8e7e` (etiketler indirilmeden önce).
  Ek 1, commit `b2d95be` (test metriği hesaplanmadan önce): dosyayı buluta taşımak kullanıcının diskine indirme
  gerektirdiği için engellendi; analiz tarayıcı sayfasında `research_tools/prozorro_dasu_v1.js` ile yapıldı ve LightGBM
  yerine L2'li lojistik regresyon kullanıldı. Ham satırlar sayfadan çıkmadı; yalnız toplu sonuç alındı.
- Örneklem: kimliği `0–3` ile başlayan, sonuçlanmış 21.491 denetim. Zaman ayrımı denetim tarihine göre:
  eğitim < 2023 (10.494), doğrulama 2023 (3.034), **test ≥ 2024 (7.963)**.
- **Seçilim yanlılığı:** yalnız DASU'nun denetlemeyi seçtiği alımlar. Sonuç, nüfustaki ihlal oranı değildir.

**T1: yanlış alım yöntemi (`corruptionProcurementMethodType`)**; sistemin 22/d limit / bölünmüş alım kavramına karşılık.
Test pozitif oranı %0,39 (31/7.963).

| Dedektör | Eşik (yalnız eğitimden) | TP | FP | FN | İsabet | Yakalama | F1 | AP |
|---|---|---:|---:|---:|---|---|---|---|
| R1 kural: rekabetsiz yöntem ve tutar ≥ c | c = 44.574 UAH | 23 | 925 | 8 | %2,4 [1,5–3,4] | %74,2 [58,3–89,2] | %4,7 [2,9–6,6] | %1,6 |
| Lojistik regresyon | 0,228 | 13 | 201 | 18 | %6,1 [3,1–9,3] | %41,9 [24,1–60,0] | %10,6 [5,6–16,0] | %6,1 |
| Hepsini işaretle | — | 31 | 7.932 | 0 | %0,4 | %100 | %0,8 | — |

Köşeli parantez: 1.000 tekrarlı bootstrap %95 aralığı (tohum 961). R1'in kaçırdığı 8 pozitifin 7'si eşik altı
(`belowThreshold`) yöntemde, 1'i açık ihalede; R1 rekabetsiz alımların neredeyse hepsini işaretliyor (930'un 928'i).

**T2: herhangi bir ihlal (`violationOccurred`).** Test pozitif oranı %62.

| Dedektör | TP | FP | FN | İsabet | Yakalama | F1 | AP |
|---|---:|---:|---:|---|---|---|---|
| Lojistik regresyon | 4.812 | 2.885 | 125 | %62,5 [61,5–63,5] | %97,5 [97,0–97,9] | %76,2 [75,3–76,9] | %68,1 |
| Hepsini işaretle | 4.937 | 3.026 | 0 | %62,0 | %100 | %76,5 | — |

Model "hepsini işaretle"den iyi değil: ihale üst verisi, denetlenmiş alımlar arasında ihlali ayırt etmiyor.

**Yorum.** Bağımsız gerçek etiketle ölçülen bu ilk sonuç, sistemin kural kavramının bu kaynağa **aktarılmadığını**
gösteriyor. Nedenler kanıtlıdır, tahmin değildir: (1) T1 oranı eğitimde %5,4, testte %0,39 (güçlü etiket kayması);
(2) koşudan sonra bakılan yıl kırılımı: `corruptionProcurementMethodType` 2025 ve 2026'da hiç kullanılmamış (0/5.272),
yerine `useProceduresNotByLaw`, `contractsWithoutProcurement`, `servicesWithoutProcurementProcedure` gibi yeni kodlar
görünüyor (DASU sınıflaması değişmiş); (3) bölünmüş alım için alıcının diğer alımları gerekiyor, bu örneklemde yok.
Bu gözlemler ölçümü değiştirmez; v2 önerisinin gerekçesidir (§4).

## 3. Etiketsiz gerçek veri: BPI 2019 üzerinde dayanıklılık

Bu bölümdeki sayılar **uyarı oranıdır, isabet değildir.**

**Çökme.** İlk tam koşu `LedgerError: receipts: … en fazla 80000 kayıt` ile durdu: içe aktarıcı parçaları yalnız fatura
sayısına göre bölüyordu, oysa 60.000 faturalık parça 80.000'den fazla mal girişi taşıyordu. Önce başarısız test
yazıldı (`test_chunks_respect_every_upload_row_limit`), sonra `ingest_bpi.convert` her tablonun yükleme sınırına
göre bölecek biçimde düzeltildi. Dondurulmuş dosyalara dokunulmadı.

**Tam koşu (düzeltmeden sonra).** 6 parça, 235.349 sipariş, 228.645 fatura, 460.417 kabul, 191.344 ödeme. Tarama
süresi 15,7 sn (dönüştürme dahil toplam 3 dk 30 sn, tek çekirdek). 2.400 aday, 2.393 motor teyitli uyarı
(1.000 faturada 10,5): fazla ödeme 2.183, kabulden önce ödeme 210; mükerrer fatura 0 (BPI'da fatura numarası yok),
22/d türleri 0 (alım yöntemi yok). Türk mevzuatı paketi kurulmadı (`legal_ready` 0). Çıktı:
`docs/benchmarks/erp_audit_v1/bpi2019_unlabelled.json`.

**Sentetik ↔ gerçek dağılım** (`bpi2019_vs_synth.json`; sentetikte yalnız geliştirme tohumları 501–502):

| Ölçüt | BPI 2019 (gerçek, EUR) | Sentetik 501–502 (TRY) |
|---|---:|---:|
| Fatura / tedarikçi | 228.645 / 1.864 | 4.568 / 138 |
| Tutar medyanı (p1–p99) | 652 (17–405.009) | 41.227 (2.629–3.627.004) |
| Tedarikçi başına fatura (medyan) | 9 | 33 |
| İlk 10 tedarikçinin fatura payı | %31,5 | %10,0 |
| Fatura numarası olmayan | %100 | %0 |
| Birden çok ödenen fatura | %1,2 | %8,6 |
| Kabul kaydı olan sipariş | %93,4 | %99,7 |
| Alım yöntemi bilinen sipariş | %0 | %100 |

Gerçek veri çok daha yoğunlaşmış, küçük tutarlı ve kimlik/yöntem alanları eksik; sentetik defter bu eksiklikleri taklit
etmiyor. Para birimleri farklı olduğu için tutarlar yalnız şekil olarak karşılaştırılabilir.

**100 uyarılık rastgele örnek** (tohum 961; `bpi2019_alert_sample.json`, sınıflama `bpi2019_alert_review.json`).
Gözden geçiren: Claude, her uyarının olay izini yazılı ölçüte göre okudu (`research_tools/bpi2019_alert_review.py`);
**insan denetçi değildir.**

| Sınıf | Fazla ödeme (96) | Kabulden önce ödeme (4) | Toplam |
|---|---:|---:|---:|
| Meşru süreç (iptal/dekont denkleştirmesi eşleme tarafından ödeme sayılmış) | 84 | 0 | 84 |
| Belirsiz (iptal/dekont yok, fatura sayısından fazla denkleştirme; çift ödeme olabilir, tutar yok) | 12 | 0 | 12 |
| Belge eksikliği (3 yollu eşleme kalemi ödenmiş, logda mal girişi yok) | 0 | 2 | 2 |
| Gerçek anomali (ödeme mal girişinden önce / mal girişi iptalinden sonra; kontrol sapması, hile kanıtı değil) | 0 | 2 | 2 |

Yanlış alarmın ana kaynağı dedektör değil, **eşleme varsayımı**: BPI'da ödeme tutarı yok, "Clear Invoice" faturanın
tutarıyla ödeme sayılıyor; SAP'ta iptal belgesi veya borç dekontu da denkleştirildiği için fazladan "ödeme" doğuyor.
Belirsiz 12 uyarının 11'inde tedarikçi en az iki kez "Vendor creates invoice" göndermiş ve kaydedilen fatura sayısından fazla
denkleştirme var: gerçek çift ödeme adayı olabilir, ama kaynakta tutar ve belge numarası olmadan karar verilemez.

## 4. Öneriler (bu oturumda uygulanmadı) ve bağlı kör testler

1. **BPI eşlemesi:** iptal edilen faturanın ve borç dekontunun denkleştirmesini ödeme sayma; ödeme tutarı olmayan
   kaynaklarda fazla ödeme türünü "inceleme işareti"ne düşür. Ölçüt: yeni tohumla (ör. 962) çekilen 100 uyarılık ikinci
   örnekte meşru süreç payı ≤ %20 ve mevcut 4 kabulden-önce-ödeme deseninin korunması. Değişiklik içe aktarıcıdadır;
   `detect.py` dokunulmaz. Sentetik regresyon kontrolü yeni kör set **961–966** ile (eski türlerin sonucu birebir aynı).
2. **Prozorro v2 (yeni protokol, ayrık örneklem):** kimliği `4–7` ile başlayan denetimler; T1 etiketi DASU'nun
   yeni kodlarını da kapsar (`corruptionProcurementMethodType` ∪ `useProceduresNotByLaw` ∪ `contractsWithoutProcurement`
   ∪ `servicesWithoutProcurementProcedure`); alıcının 90 günlük rekabetsiz alım geçmişi (bölünmüş alım kavramı) özellik
   olarak eklenir. Koşudan önce commit'lenir; v1 test seti tekrar kullanılmaz.
3. **Veri aktarımı:** kullanıcı onay verirse Prozorro ham dosyası tarayıcıdan indirilip buluta aktarılabilir; böylece
   ön kayıttaki LightGBM ile de koşulur (v1'in yerine değil, ek sürüm olarak).

## 5. Ölçülemeyenler

- BPI 2018 ceza etiketi: erişilebilir (CC0), ama satın alma/fatura değil; ölçülmedi.
- Opentender: bot doğrulaması aşılmadı. TED: denenmedi. CompraNet: bu tur denenmedi.
- Prozorro'da LightGBM: veri aktarımı engellendiği için koşulmadı (Ek 1).
- İnsan denetçi değerlendirmesi: 100 uyarılık sınıflama Claude'undur; uzman değerlendirmesi değildir.
