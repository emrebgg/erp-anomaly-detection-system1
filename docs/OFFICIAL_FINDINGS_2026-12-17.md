# Resmî denetim bulgularıyla mevzuat atfı karşılaştırması (v1) · 17 Aralık 2026

> Bu bir **betimsel ölçümdür, hukuki doğrulama değildir.** `legal_validation: false`,
> `semantic_validation: false`, `expert_evaluation_performed: false`. Sistem çıktısı inceleme adayıdır,
> hukuki karar değildir. LLM bu ölçümde **kullanılmadı** (bulutta Ollama yok).

## Özet

44 Sayıştay daire kararında, sistemin (motor + V3 paketi, LLM'siz) olaya bağladığı hükümleri kararın kendi
dayandığı hükümlerle madde düzeyinde karşılaştırdık. Birincil koşuda (gerçek olay tarihleriyle) sistem 16 atıf
yaptı, bunların 2'si resmî gerekçeyle örtüştü (**kesinlik %12,5**, %95 GA 0–31,2). Resmî kararlardaki 142
atıftan 2'sini kapsadı (**duyarlılık %1,4**). Sistemin korpusunda bulunan hükümlerle sınırlandığında bile
duyarlılık %4,3. Ana nedenler: (1) korpusun 22/d limiti ve Doğrudan Temin Tebliği hükümleri yalnız 2024-02
sonrası için geçerli, 44 olayın tamamı ise 2012–2023 arasında; (2) Sayıştay en sık 4734 m.22 (23 karar),
5018 m.71 (12), 5018 m.61 (7) ve Mahalli İdareler Harcama Belgeleri Yönetmeliği m.49'a (7) dayanıyor, sistem
ise en çok 5018 m.33'ü atfediyor ve bunu hiçbir karar anmıyor; (3) 44 olayın 6'sı defter düzeyinde temsil
edilemiyor, kabulden önce ödeme olaylarının çoğunda defterde (sahte de olsa) kabul kaydı bulunduğundan motor
uyarı üretmiyor. Bu sonuçlar sistemin hukuki atfının **resmî gerekçenin yerine geçemeyeceğini** gösteriyor.

## Ne ölçüldü

- **Protokol:** [`docs/benchmarks/official_findings_v1/protocol.md`](benchmarks/official_findings_v1/protocol.md),
  commit `f8a6f14` (bulgular toplanmadan ve sistem koşturulmadan önce).
- **Veri (koşudan önce donduruldu):** [`findings.json`](benchmarks/official_findings_v1/findings.json), commit
  `1f8081b`. Her kararın URL'si, daire, karar tarihi/no, ilam/madde no, idare türü, hesap yılı, alınma zamanı,
  karar metninin SHA-256'sı, olay özeti, altın atıf kümesi, okuma notları ve yapılandırılmış olay kodlaması.
- **Sonuç:** [`results.json`](benchmarks/official_findings_v1/results.json). Yeniden üretmek için:
  `python -m erp_audit.official_findings run` (bulutta ~20 sn, ağ gerekmez).
- **Kod:** `erp_audit/official_findings.py`. Motor, `legal_connections.py`, korpus, `rationales_v3.py` ve V3
  doğrulayıcıya **dokunulmadı**; korpusa yeni kaynak eklenmedi.
- **Erişim kaydı:** [`access_log.md`](benchmarks/official_findings_v1/access_log.md).

Sistem kümesi iki biçimde ölçüldü: `all_keys` = motorun vakadaki bütün bulgularına bağlı hükümler (birincil);
`packet_keys` = V3 paketinin modele gerçekten gönderdiği hükümler (yalnız `candidate` + `verified` kaynaklar).
K2 koşusu aynı girdiyi tarihleri 2025'e kaydırarak tekrar eder; **karşı-olgusaldır, birincil sonuç değildir**,
yalnız korpusun tarih kapsamının etkisini ayırmak içindir.

## Örneklem

Sayıştay Daire Kararları veritabanında 14 içerik sorgusu (vuruşlar `findings.json`'da), katman havuzları
(tekilleştirilmiş): S1 199, S2 32, S3 156, S4 301, S5 71, S6 13. Havuzlar yeniden eskiye sıralanıp sırayla
okundu; **244 karar incelendi, 44'ü dahil edildi** (S1 8, S2 4, S3 8, S4 8, S5 8, S6 8). S2 havuzunda ölçüte
uyan yalnız 4 karar vardı (eksik sayı protokol gereği raporlanıyor). Kararların sonucu: 23 "kamu zararı yok",
11 "tahsil edildi", 9 "tazmin", 1 belirsiz. Altın atıf kümesi 5 kararda boş (yalnız sözleşme/şartname maddesi
anılıyor veya hiç normatif atıf yok); 38 karar defter düzeyinde temsil edilebilir.

Not: "kamu zararı yok" kararları da atıf ölçümü için geçerlidir; kararın dayandığı hükümler ihlalin olup
olmadığını tartışırken anılıyor. Ancak bu, sistemin uyarısının "doğru" olduğu anlamına gelmez; burada yalnız
**hangi hükme dayanıldığı** karşılaştırılıyor, tespit isabeti değil.

## Sonuçlar

### K1 · gerçek tarihler · bütün bulgular (birincil)

| Tür | Karar | TP | FP | FN | Kesinlik % | Duyarlılık % | hit@1 % | Kapsanabilir duyarlılık % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| S1 Mükerrer fatura/ödeme | 8 | 1 | 3 | 19 | 25.0 | 5.0 | 12.5 | 50.0 (2) |
| S2 Fazla ödeme | 4 | 0 | 4 | 2 | 0.0 | 0.0 | 0.0 | 0.0 (2) |
| S3 Kabulden önce ödeme | 8 | 1 | 3 | 19 | 25.0 | 5.0 | 12.5 | 11.1 (7) |
| S4 Bölünmüş alım | 8 | 0 | 2 | 40 | 0.0 | 0.0 | 0.0 | 0.0 (7) |
| S5 22/d limit aşımı | 8 | 0 | 2 | 17 | 0.0 | 0.0 | 0.0 | 0.0 (8) |
| S6 22/d belgeleri (onay/piyasa araştırması) | 8 | 0 | 0 | 43 | – | 0.0 | 0.0 | 0.0 (7) |
| **Toplam** | 44 | 2 | 14 | 140 | 12.5 | 1.4 | 4.5 | 4.3 (33) |

%95 GA (bootstrap): precision 0.0–31.2, recall 0.0–3.6, f1 0.0–6.3, hit_at_1 0.0–11.4

### K1 · gerçek tarihler · V3 paketi (modele gidecek kaynaklar)

| Tür | Karar | TP | FP | FN | Kesinlik % | Duyarlılık % | hit@1 % | Kapsanabilir duyarlılık % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| S1 Mükerrer fatura/ödeme | 8 | 1 | 3 | 19 | 25.0 | 5.0 | 12.5 | 50.0 (2) |
| S2 Fazla ödeme | 4 | 0 | 0 | 2 | – | 0.0 | 0.0 | 0.0 (2) |
| S3 Kabulden önce ödeme | 8 | 1 | 1 | 19 | 50.0 | 5.0 | 12.5 | 11.1 (7) |
| S4 Bölünmüş alım | 8 | 0 | 1 | 40 | 0.0 | 0.0 | 0.0 | 0.0 (7) |
| S5 22/d limit aşımı | 8 | 0 | 1 | 17 | 0.0 | 0.0 | 0.0 | 0.0 (8) |
| S6 22/d belgeleri (onay/piyasa araştırması) | 8 | 0 | 0 | 43 | – | 0.0 | 0.0 | 0.0 (7) |
| **Toplam** | 44 | 2 | 6 | 140 | 25.0 | 1.4 | 4.5 | 4.3 (33) |

%95 GA (bootstrap): precision 0.0–50.0, recall 0.0–3.6, f1 0.0–6.6, hit_at_1 0.0–11.4

### K2 · tarihler 2025'e kaydırılmış · bütün bulgular (karşı-olgusal, birincil değil)

| Tür | Karar | TP | FP | FN | Kesinlik % | Duyarlılık % | hit@1 % | Kapsanabilir duyarlılık % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| S1 Mükerrer fatura/ödeme | 8 | 1 | 3 | 19 | 25.0 | 5.0 | 12.5 | 50.0 (2) |
| S2 Fazla ödeme | 4 | 0 | 4 | 2 | 0.0 | 0.0 | 0.0 | 0.0 (2) |
| S3 Kabulden önce ödeme | 8 | 1 | 3 | 19 | 25.0 | 5.0 | 12.5 | 11.1 (7) |
| S4 Bölünmüş alım | 8 | 0 | 3 | 40 | 0.0 | 0.0 | 0.0 | 0.0 (7) |
| S5 22/d limit aşımı | 8 | 2 | 3 | 15 | 40.0 | 11.8 | 25.0 | 18.2 (8) |
| S6 22/d belgeleri (onay/piyasa araştırması) | 8 | 0 | 7 | 43 | 0.0 | 0.0 | 0.0 | 0.0 (7) |
| **Toplam** | 44 | 4 | 23 | 138 | 14.8 | 2.8 | 9.1 | 8.7 (33) |

%95 GA (bootstrap): precision 3.6–26.9, recall 0.6–6.1, f1 1.0–9.6, hit_at_1 2.3–18.2

### K2 · V3 paketi

| Tür | Karar | TP | FP | FN | Kesinlik % | Duyarlılık % | hit@1 % | Kapsanabilir duyarlılık % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| S1 Mükerrer fatura/ödeme | 8 | 1 | 3 | 19 | 25.0 | 5.0 | 12.5 | 50.0 (2) |
| S2 Fazla ödeme | 4 | 0 | 0 | 2 | – | 0.0 | 0.0 | 0.0 (2) |
| S3 Kabulden önce ödeme | 8 | 1 | 1 | 19 | 50.0 | 5.0 | 12.5 | 11.1 (7) |
| S4 Bölünmüş alım | 8 | 0 | 3 | 40 | 0.0 | 0.0 | 0.0 | 0.0 (7) |
| S5 22/d limit aşımı | 8 | 2 | 3 | 15 | 40.0 | 11.8 | 25.0 | 18.2 (8) |
| S6 22/d belgeleri (onay/piyasa araştırması) | 8 | 0 | 7 | 43 | 0.0 | 0.0 | 0.0 | 0.0 (7) |
| **Toplam** | 44 | 4 | 17 | 138 | 19.0 | 2.8 | 9.1 | 8.7 (33) |

%95 GA (bootstrap): precision 4.8–32.1, recall 0.6–6.1, f1 1.1–10.0, hit_at_1 2.3–18.2

"Kapsanabilir duyarlılık": altın küme yalnız sistemin korpusunda karşılığı olan anahtarlarla (`4734:5`,
`4734:22`, `5018:33`, `5018:71`, `213:230`, `DTT:4`, `DTT:14`, `MDMK:*`) sınırlandığında duyarlılık; parantez
içi bu tür altını olan karar sayısı.

## Hangi türlerde örtüşüyor, hangilerinde örtüşmüyor

| Tür | Sistemin atfı | Resmî gerekçenin dayanağı (bu örneklemde) | Örtüşme |
|---|---|---|---|
| S1 Mükerrer fatura/ödeme | `payment_repeat` → 5018 m.33 + m.71 | 5018 m.71/m.61/m.32; belediyelerde 5393 m.15/38, temsil-ağırlama yönetmeliği; Mahalli İdareler Harcama Belgeleri Yönetmeliği m.37 | **Kısmi**: 5018 m.71 tek kararda örtüştü (38059). 5018 m.33 hiç anılmadı. 8 olayın 6'sı hakediş kalemi / iki ayrı sözleşme düzeyinde, defterde temsil edilemedi. |
| S2 Fazla ödeme | `line_acceptance` → 5018 m.33 + Muayene Kabul Yönetmeliği | 4734 m.22 (22/d alımında), 5018 m.71; iki kararda yalnız sözleşme maddesi | **Örtüşmüyor** (0 örtüşen, 4 fazla atıf). V3 paketi bu bulgularda `unsupported_operation` ile çekimser. |
| S3 Kabulden önce ödeme | `acceptance_before_payment` → 5018 m.33 + m.71 | 5018 m.71 (8 kararın 7'si), Muayene Kabul Yönetmeliği m.7, Yapım İşleri Genel Şartnamesi | **Zayıf**: dayanak hükmü aynı (5018 m.71), ama `acceptance_before_payment` yalnız 1 olayda aday üretti (36893; 37983'te satır kabul uyarısı); diğerlerinde defterde, gerçeğe aykırı da olsa, kabul/hakediş kaydı var. |
| S4 Bölünmüş alım | `split_purchase` → 4734 m.5 + DT Tebliği m.14 (+ 22/d limiti) | 4734 m.22 ve KİGT m.22, Mahalli İdareler Harcama Belgeleri Yönetmeliği m.49, Damga Vergisi Kanunu (488), 4734 m.5 iki kararda | **Örtüşmüyor** (0/40). Kararlarda parça sayısı/tarih yazmadığı için kodlamada 30 gün aralık kullanıldı (sistem lehine tahmin yok), motorun 7 günlük penceresi çoğunlukla tetiklenmedi. Tetiklendiği tek olayda (31679) resmî gerekçe 5018 m.71'di. |
| S5 22/d limit aşımı | `direct_22d_limit` → 22/d limiti (4734 m.22) + DT Tebliği m.14 | 4734 m.22 (8 kararın 7'si), 4734 m.5, KİGT m.84, 4734 m.48 | **Gerçek tarihlerde örtüşmüyor** (0/17): korpusta 2024-02 öncesi 22/d limiti yok, motor limit karşılaştıramıyor. K2'de (2025) 4734 m.22 iki kararda örtüştü (kesinlik %40). |
| S6 22/d belgeleri | `direct_documents` → DT Tebliği m.4 | 4734 m.22, Mahalli İdareler / Merkezi Yönetim Harcama Belgeleri Yönetmeliği m.49/m.5/m.6/m.63, 5018 m.61/71 | **Örtüşmüyor** (0/43). Gerçek tarihlerde DT Tebliği yürürlükte değil, sistem hiç atıf yapmıyor. K2'de 7 kez DT Tebliği m.4 atfediyor; eski kararlar aynı yükümlülük için Harcama Belgeleri Yönetmeliği'ne dayanıyor (işlevsel eşdeğerlik var, madde eşleşmesi yok). |

## Kaçırılan ve fazla atıflar (K1, bütün bulgular)

### Kaçırılan (resmî kararda var, sistemde yok)

Kısaltmalar: `MIHBY` Mahalli İdareler Harcama Belgeleri Yönetmeliği, `HBY` Merkezi Yönetim Harcama Belgeleri
Yönetmeliği, `KIGT` Kamu İhale Genel Tebliği, `MDMK` Mal Alımları Denetim Muayene ve Kabul İşlemlerine Dair
Yönetmelik, `YIGS` Yapım İşleri Genel Şartnamesi, `BTATY`/`BTATYON` belediye temsil-ağırlama-tören giderleri
yönetmeliği/yönergesi, `PCDH-UE` Personel Çalıştırılmasına Dayalı Hizmet Alımları Usul ve Esasları, `BIKY`
Bayındırlık İşleri Kontrol Yönetmeliği, `MAIUY` Mal Alımı İhaleleri Uygulama Yönetmeliği, `SGBY` Strateji
Geliştirme Birimleri Yönetmeliği, `488` Damga Vergisi Kanunu, `2560` İSKİ Kanunu, `375` 375 sayılı KHK. Tam
lejant `findings.json` → `gold_key_legend`.

| Hüküm | Sayı | Kararlar |
|---|---:|---|
| 4734:22 | 23 | 38384, 35661, 36945, 39586, 38549, 38548, 31175, 31172, 26689, 39544, 26553, 15634, 15633, 11864, 11863, 11555, 39548, 29720, 29777, 18201, 18197, 19545, 14430 |
| 5018:71 | 12 | 26857, 38955, 38757, 38177, 37983, 36945, 35606, 31679, 39544, 39548, 18201, 18197 |
| 5018:61 | 7 | 38059, 36893, 38549, 38548, 18201, 18197, 14430 |
| MIHBY:49 | 7 | 39586, 38549, 38548, 39548, 18201, 18197, 14430 |
| 4734:5 | 6 | 31172, 26689, 39544, 11555, 15663, 14430 |
| MIHBY:37 | 5 | 38059, 38549, 38548, 18201, 18197 |
| 5018:32 | 4 | 38059, 36893, 38549, 38548 |
| MIHBY:5 | 4 | 39548, 18201, 18197, 14430 |
| 5393:15 | 3 | 39628, 18201, 14430 |
| 4734:62 | 3 | 38384, 36945, 25201 |
| BTATYON:5 | 3 | 38059, 18201, 18197 |
| 488:8 | 3 | 39586, 31175, 31172 |
| 488:1 | 3 | 39586, 31175, 31172 |
| KIGT:22 | 3 | 39586, 31175, 31172 |
| 4734:48 | 3 | 25201, 11864, 11863 |
| MIHBY:36 | 3 | 18201, 18197, 14430 |
| 5393:38 | 2 | 39628, 38059 |
| YIGS:39 | 2 | 39391, 38757 |
| KIGT:78 | 2 | 38384, 37655 |
| 375:EK20 | 2 | 38384, 36945 |
| PCDH-UE:5 | 2 | 38384, 37655 |
| 213:230 | 2 | 38549, 38548 |
| 213:19 | 2 | 31175, 31172 |
| 488:2 | 2 | 31175, 31172 |
| 4734:18 | 2 | 31172, 14430 |
| KIGT:84 | 2 | 11864, 11863 |
| 4734:21 | 2 | 11864, 11863 |
| 5393:14 | 2 | 18201, 14430 |
| BTATYON:4 | 2 | 18201, 18197 |
| BTATYON:9 | 2 | 18201, 18197 |
| BTATY:5 | 1 | 39628 |
| BTATY:3 | 1 | 39628 |
| ICK-UE:10 | 1 | 38059 |
| 5393:60 | 1 | 38059 |
| MDMK:* | 1 | 38955 |
| 4734:19 | 1 | 38309 |
| YIGS:? | 1 | 38177 |
| BIKY:10 | 1 | 37983 |
| 2560:5 | 1 | 36945 |
| 2560:7 | 1 | 36945 |
| 2560:4 | 1 | 36945 |
| SGBY:* | 1 | 25201 |
| 5393:48 | 1 | 25201 |
| 5018:9 | 1 | 25201 |
| 5018:41 | 1 | 25201 |
| HBY:6 | 1 | 29777 |
| HBY:63 | 1 | 29777 |
| MAIUY:8 | 1 | 23917 |
| 4734:2 | 1 | 14430 |
| 5018:8 | 1 | 14430 |

### Fazla (sistemde var, resmî kararda yok)

| Hüküm | Sayı | Kararlar |
|---|---:|---|
| 5018:33 | 6 | 39628, 38059, 35661, 25973, 37983, 36893 |
| MDMK:* | 3 | 35661, 25973, 37983 |
| DTT:14 | 2 | 31679, 15633 |
| 4734:5 | 2 | 31679, 15633 |
| 5018:71 | 1 | 39628 |

K2'de bunlara ek olarak: `DTT:4` 7 kez (S6'nın 7 kararı), `DTT:14` bir kez daha (26553), `4734:22` bir kez (31679).
Tam K2 listeleri `results.json` → `runs.K2_dates_shifted_to_2025.citations`.

## Gözlemler (keşif niteliğinde; ölçüm sonrası, önceden kayıtlı değil)

1. **Tarih kapsamı en büyük etken.** 22/d limiti ve Doğrudan Temin Tebliği 2024-02'den önce korpusta yok; 44
   olayın tamamı 2012–2023 arasında. Gerçek tarihli koşuda S5'te limit karşılaştırması hiç yapılamıyor (tek atıf, bir bölünmüş alım
   uyarısından), S6'da hiç atıf yok. K2
   tarih kaymasıyla kesinlik %12,5'ten %14,8'e, duyarlılık %1,4'ten %2,8'e çıkıyor; yani tarih kapsamı
   çözülse bile örtüşme düşük kalıyor.
2. **Hüküm seçimi farkı.** Sistem ödeme kontrollerinde 5018 m.33'ü (ödeme emri belgesi) birinci dayanak olarak
   atfediyor; 44 kararın hiçbiri m.33'e dayanmıyor. Sayıştay ödeme hatalarında m.71 (kamu zararı), m.61
   (muhasebe yetkilisinin sorumluluğu) ve m.32'ye dayanıyor.
3. **4734 m.22'nin kendisi** (doğrudan temin) 23 kararda var; sistem yalnız tutar limiti karşılaştırıldığında
   (`TR-LIMIT-22D`) bu anahtara düşüyor. Korpusta m.22'den yalnız (f) bendi (`TR-4734-22F`, tıbbi alımlar)
   var; (d) bendinin metni ayrı bir kaynak olarak yok.
4. **İdare türüne özgü düzenlemeler.** Belediye kararlarında Mahalli İdareler Harcama Belgeleri Yönetmeliği
   (m.5/36/37/49) ve 5393 sık. Sistemin korpusu merkezî yönetim ve genel kanunlarla sınırlı.
5. **Temsil edilemeyen olaylar.** Hakediş kalemi düzeyinde mükerrerlik, iki ayrı sözleşmede aynı işin ödenmesi,
   belgelerin gerçeğe aykırılığı (teslim edilmemiş mal için düzenlenmiş kabul) fatura/ödeme/kabul defterinde
   görünmüyor. Bu bir tespit kapsamı sınırıdır, atıf hatası değil.

## Protokolden sapmalar

1. **`audit_date`:** protokol "karar tarihi" diyor; uygulamada `max(karar tarihi, olay tarihi + 400 gün)`
   kullanıldı (kodlamadaki ödeme/kabul tarihlerinin denetim tarihinden sonraya düşmemesi için). Hüküm seçimini
   etkileyen tarih olay tarihidir, denetim tarihi değil.
2. **Personel ödemeleri dışlandı** (S1/S2/S3/S5'te çok sayıda): satın alma ve fatura/ödeme defteri kapsamı
   dışında. Gerekçeler `findings.json` → `excluded`.
3. **S4 mekanik ön eleme:** "bölünerek" sorgusu 301 sonuç verdi, çoğu "Pn katsayısına bölünerek" (fiyat farkı
   formülü). 113 karar, "bölün" geçen yerlerin ±300 karakterinde doğrudan temin/22. madde/eşik/parasal
   limit/ihale usulü/kısımlara/parçalara sözcüklerinden hiçbiri olmadığı için okunmadan dışlandı
   (`excluded_s4_prefilter`). Kalanlar okunarak elendi (`excluded.S4_manual`).
4. **Ek ilam tekilleştirmesi:** 30111 ve 30110, S4'te dahil edilen 38549 ve 38548 ile aynı olay; S6'da sayılmadı.
5. **Atıf okuma düzeltmeleri:** düzenli ifade bazı atıfları yanlış kanuna bağladı (ör. "4734:49" aslında
   MIHBY m.49; sözleşme maddeleri kanun maddesi sanıldı). Her düzeltme `gold_notes` alanında.
6. **Sonuç okuma düzeltmeleri:** otomatik okuma 38059, 37873, 38955, 37983'ü "tazmin" sandı (doğrusu "tahsil
   edildi"), 15663 "kamu zararı yok", 36893 "belirsiz" (ayrışık görüş). Sonuç alanı ölçüme girmiyor.
7. **Bölünmüş alım kodlaması:** kararda alımlar arası süre yazmıyorsa 30 gün kullanıldı (protokoldeki "sistem
   lehine tahmin yok" kuralının uygulaması; kodda `gap_days` varsayılanı).
8. **S2 yalnız 4 karar** (havuz yetmedi). Toplam 44 ≥ 40 hedefi tuttu.

## Doğrulanmayanlar

- KİK Kurul kararları **denenmedi** (bulutta engelli; masaüstünden denenmedi). Örneklem yalnız Sayıştay.
- Altın atıf kümeleri tek kişi (bu oturum) tarafından okundu; ikinci okuyucu/hukukçu kontrolü yok.
- Kararlarda anılan yönetmelik ve tebliğ maddelerinin metinleri mevzuat.gov.tr/Resmî Gazete'den ayrıca
  doğrulanmadı (bulutta erişim yok). Korpusa yeni hüküm eklenmediği için bu, sistem tarafını etkilemiyor.
- LLM gerekçesindeki atıflar ölçülmedi (yerelde koşacak, aşağıda).
- Tutarlar Sayıştay metinlerinde karartıldığı için yer tutucu; yalnız kararın yazdığı ilişki kodlandı.

## Yerelde yapılacaklar (LLM adımı)

Ollama ve `gemma4:12b-it-q4_K_M` açıkken, depo kökünde:

```
git fetch origin claude/project-thread-xozrih
git checkout claude/project-thread-xozrih
python -m erp_audit.official_findings llm
```

K1'de 9 aday bulgu var; 4'ü V3 paketinde `unsupported_operation` ile çekimser kalır, yani en çok 5 model
çağrısı yapılır (birkaç dakika). Çıktı `docs/benchmarks/official_findings_v1/llm_results.json`: her gerekçe
için modelin seçtiği `source_ids`, metinde adı geçen kanun/madde anahtarları (`prose_keys`), bunların resmî
atıfla kesişimi ve farkı, `prose_audit` ve `prose_lint` bulguları (yargıçsız ölçütler). Tohum gerekmez
(defter üretilmez); 971–974 bu ölçümde kullanılmadı. Dosyayı commit'leyip PR'a ekleyebilirsiniz.

## Öneriler (uygulanmadı; yeni önceden kayıtlı protokol gerektirir)

Bu 44 karar artık "kullanılmış" sayılır: aşağıdakilerden herhangi biri yapılırsa etkisi **yeni bir karar
örneklemi** (ör. aynı sorguların 2026 kararları veya KİK + Sayıştay farklı katmanlar) ve yeni protokol
(`official_findings_v2`) ile ölçülmeli.

1. 22/d parasal limitlerinin 2003–2024 geçmişi ve 2024 öncesi doğrudan temin belge yükümlülüğü (Harcama
   Belgeleri Yönetmelikleri m.49/m.63, KİGT m.22) `erp_audit/corpus_supplement` deseninde, resmî kaynaktan
   (URL + tarih + SHA-256) eklenmeli. Bulutta erişilemiyor; masaüstünden alınmalı.
2. Ödeme kontrollerinde 5018 m.71/m.61'in birincil, m.33'ün ikincil olması uzman görüşüyle değerlendirilmeli
   (`legal_connections.py` değişikliği; dokunulmaz listede olduğu için ayrı karar gerekir).
3. 4734 m.22/(d) bendinin metni ayrı, özet-sabitli kaynak olarak eklenip 22/d kontrollerine bağlanabilir.
4. Mahalli idareler için ayrı hüküm kümesi (MIHBY) düşünülebilir.

## Karar bazında tablo

`—` = sistem atıf yok. Bağlantılar karar metnine gider.

| Karar | Tür | Tarih | Temsil edilebilir | Resmî atıf | Sistem (K1) | Sistem (K2) |
|---|---|---|---|---|---|---|
| [39850](https://www.sayistay.gov.tr/KararlarDaire/Detay/39850/) | S1 | 2025-05-06 | hayır |  | — | — |
| [39628](https://www.sayistay.gov.tr/KararlarDaire/Detay/39628/) | S1 | 2025-04-11 | evet | 5393:15, 5393:38, BTATY:3, BTATY:5 | 5018:33, 5018:71 | 5018:33, 5018:71 |
| [39523](https://www.sayistay.gov.tr/KararlarDaire/Detay/39523/) | S1 | 2025-04-11 | hayır |  | — | — |
| [39391](https://www.sayistay.gov.tr/KararlarDaire/Detay/39391/) | S1 | 2025-01-30 | hayır | YIGS:39 | — | — |
| [38384](https://www.sayistay.gov.tr/KararlarDaire/Detay/38384/) | S1 | 2024-04-18 | hayır | 375:EK20, 4734:22, 4734:62, PCDH-UE:5, KIGT:78 | — | — |
| [38059](https://www.sayistay.gov.tr/KararlarDaire/Detay/38059/) | S1 | 2023-12-05 | evet | 5393:60, 5393:38, MIHBY:37, BTATYON:5, 5018:32, 5018:61, 5018:71, ICK-UE:10 | 5018:33, 5018:71 | 5018:33, 5018:71 |
| [37873](https://www.sayistay.gov.tr/KararlarDaire/Detay/37873/) | S1 | 2023-05-25 | hayır |  | — | — |
| [37655](https://www.sayistay.gov.tr/KararlarDaire/Detay/37655/) | S1 | 2023-03-21 | hayır | PCDH-UE:5, KIGT:78 | — | — |
| [35661](https://www.sayistay.gov.tr/KararlarDaire/Detay/35661/) | S2 | 2022-03-29 | evet | 4734:22 | 5018:33, MDMK:* | 5018:33, MDMK:* |
| [26857](https://www.sayistay.gov.tr/KararlarDaire/Detay/26857/) | S2 | 2018-03-15 | evet | 5018:71 | — | — |
| [25973](https://www.sayistay.gov.tr/KararlarDaire/Detay/25973/) | S2 | 2017-12-14 | evet |  | 5018:33, MDMK:* | 5018:33, MDMK:* |
| [18575](https://www.sayistay.gov.tr/KararlarDaire/Detay/18575/) | S2 | 2016-02-25 | evet |  | — | — |
| [38955](https://www.sayistay.gov.tr/KararlarDaire/Detay/38955/) | S3 | 2024-12-10 | evet | MDMK:7, 5018:71 | — | — |
| [38757](https://www.sayistay.gov.tr/KararlarDaire/Detay/38757/) | S3 | 2024-09-24 | evet | YIGS:39, 5018:71 | — | — |
| [38309](https://www.sayistay.gov.tr/KararlarDaire/Detay/38309/) | S3 | 2024-04-04 | evet | 4734:19 | — | — |
| [38177](https://www.sayistay.gov.tr/KararlarDaire/Detay/38177/) | S3 | 2024-01-16 | evet | 5018:71, YIGS:? | — | — |
| [37983](https://www.sayistay.gov.tr/KararlarDaire/Detay/37983/) | S3 | 2023-10-31 | evet | BIKY:10, 5018:71 | 5018:33, MDMK:* | 5018:33, MDMK:* |
| [36945](https://www.sayistay.gov.tr/KararlarDaire/Detay/36945/) | S3 | 2023-03-16 | evet | 375:EK20, 4734:22, 4734:62, 5018:71, 2560:4, 2560:5, 2560:7 | — | — |
| [36893](https://www.sayistay.gov.tr/KararlarDaire/Detay/36893/) | S3 | 2023-03-14 | evet | 5018:61, 5018:32, 5018:71 | 5018:33, 5018:71 | 5018:33, 5018:71 |
| [35606](https://www.sayistay.gov.tr/KararlarDaire/Detay/35606/) | S3 | 2022-04-26 | evet | 5018:71 | — | — |
| [39586](https://www.sayistay.gov.tr/KararlarDaire/Detay/39586/) | S4 | 2025-02-27 | evet | 4734:22, KIGT:22, 488:1, 488:8, MIHBY:49 | — | — |
| [38549](https://www.sayistay.gov.tr/KararlarDaire/Detay/38549/) | S4 | 2024-01-18 | evet | 213:230, MIHBY:37, 4734:22, MIHBY:49, 5018:32, 5018:61 | — | — |
| [38548](https://www.sayistay.gov.tr/KararlarDaire/Detay/38548/) | S4 | 2024-01-18 | evet | 213:230, MIHBY:37, 4734:22, MIHBY:49, 5018:32, 5018:61 | — | — |
| [31679](https://www.sayistay.gov.tr/KararlarDaire/Detay/31679/) | S4 | 2020-03-18 | evet | 5018:71 | 4734:5, DTT:14 | 4734:22, 4734:5, DTT:14 |
| [31175](https://www.sayistay.gov.tr/KararlarDaire/Detay/31175/) | S4 | 2019-12-12 | evet | 213:19, 488:1, 488:2, 488:8, 4734:22, KIGT:22 | — | — |
| [31172](https://www.sayistay.gov.tr/KararlarDaire/Detay/31172/) | S4 | 2019-12-12 | evet | 4734:5, 4734:18, 4734:22, KIGT:22, 213:19, 488:1, 488:2, 488:8 | — | — |
| [26689](https://www.sayistay.gov.tr/KararlarDaire/Detay/26689/) | S4 | 2017-12-26 | evet | 4734:5, 4734:22 | — | — |
| [25201](https://www.sayistay.gov.tr/KararlarDaire/Detay/25201/) | S4 | 2017-09-26 | evet | 5018:9, 5018:41, SGBY:*, 4734:48, 4734:62, 5393:48 | — | — |
| [39544](https://www.sayistay.gov.tr/KararlarDaire/Detay/39544/) | S5 | 2025-02-27 | evet | 4734:22, 4734:5, 5018:71 | — | — |
| [26553](https://www.sayistay.gov.tr/KararlarDaire/Detay/26553/) | S5 | 2018-03-13 | evet | 4734:22 | — | 4734:22, DTT:14 |
| [15634](https://www.sayistay.gov.tr/KararlarDaire/Detay/15634/) | S5 | 2015-11-26 | evet | 4734:22 | — | — |
| [15633](https://www.sayistay.gov.tr/KararlarDaire/Detay/15633/) | S5 | 2015-11-26 | evet | 4734:22 | 4734:5, DTT:14 | 4734:22, 4734:5, DTT:14 |
| [11864](https://www.sayistay.gov.tr/KararlarDaire/Detay/11864/) | S5 | 2015-03-17 | evet | 4734:21, 4734:22, 4734:48, KIGT:84 | — | — |
| [11863](https://www.sayistay.gov.tr/KararlarDaire/Detay/11863/) | S5 | 2015-03-17 | evet | 4734:21, 4734:22, 4734:48, KIGT:84 | — | — |
| [11555](https://www.sayistay.gov.tr/KararlarDaire/Detay/11555/) | S5 | 2015-03-11 | evet | 4734:22, 4734:5 | — | — |
| [15663](https://www.sayistay.gov.tr/KararlarDaire/Detay/15663/) | S5 | 2014-04-08 | evet | 4734:5 | — | — |
| [39548](https://www.sayistay.gov.tr/KararlarDaire/Detay/39548/) | S6 | 2025-02-27 | evet | 4734:22, MIHBY:49, MIHBY:5, 5018:71 | — | DTT:4 |
| [29720](https://www.sayistay.gov.tr/KararlarDaire/Detay/29720/) | S6 | 2019-05-02 | evet | 4734:22 | — | — |
| [29777](https://www.sayistay.gov.tr/KararlarDaire/Detay/29777/) | S6 | 2019-04-11 | evet | 4734:22, HBY:63, HBY:6 | — | DTT:4 |
| [23917](https://www.sayistay.gov.tr/KararlarDaire/Detay/23917/) | S6 | 2017-01-12 | evet | MAIUY:8 | — | DTT:4 |
| [18201](https://www.sayistay.gov.tr/KararlarDaire/Detay/18201/) | S6 | 2016-04-21 | evet | 5393:14, 5393:15, BTATYON:4, BTATYON:5, BTATYON:9, MIHBY:37, MIHBY:5, MIHBY:36, MIHBY:49, 4734:22, 5018:61, 5018:71 | — | DTT:4 |
| [18197](https://www.sayistay.gov.tr/KararlarDaire/Detay/18197/) | S6 | 2016-04-21 | evet | BTATYON:4, BTATYON:5, BTATYON:9, MIHBY:37, MIHBY:5, MIHBY:36, MIHBY:49, 4734:22, 5018:61, 5018:71 | — | DTT:4 |
| [19545](https://www.sayistay.gov.tr/KararlarDaire/Detay/19545/) | S6 | 2014-05-22 | evet | 4734:22 | — | DTT:4 |
| [14430](https://www.sayistay.gov.tr/KararlarDaire/Detay/14430/) | S6 | 2014-05-08 | evet | 5018:8, 4734:2, 4734:5, 4734:18, 4734:22, MIHBY:5, MIHBY:36, MIHBY:49, 5393:14, 5393:15, 5018:61 | — | DTT:4 |
