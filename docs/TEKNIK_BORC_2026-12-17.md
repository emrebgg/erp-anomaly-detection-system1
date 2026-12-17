# Kalan teknik borç · 17 Aralık 2026 (bulut oturumu, iş D)

Kapsam: `docs/DEGERLENDIRME_2026-12-17.md` §3.6 ve bulut istemindeki iş D. Dört başlık: iki metin denetçisinin
çakışması, eşleştirici eşiği, istem karşılaştırması 4'ün hazırlığı, Linux'ta tam test paketi. Dondurulmuş dosyalara
(`procurement_legal/engine.py`, `legal_connections.py`, `corpus.py`, `corpus_v7/**`, `procurement_rag/rationales_v3.py`,
V3 doğrulayıcı) ve `erp_audit/prose_lint.py`, `prose_audit.py`, `detect.py`, `rationale.py`, `llm_eval.py`'ye
dokunulmadı. Kullanılmış hiçbir tohuma bakılarak ayar yapılmadı.

## 1. `prose_lint` ve `prose_audit`: iki metin denetçisi

### 1.1 Ne yapıyorlar

İkisi de V3 doğrulayıcısının **kabul ettiği** taslağa bakar. Yalnız uyarı ekler; taslağı reddetmez, değiştirmez.

| Aile | `prose_lint.py` (4 kod) | `prose_audit.py` (5 kod) | Çakışma |
|---|---|---|---|
| Taraf rolü | `supplier_called_buyer`, `buyer_called_supplier` | `role` | **Tam çakışma** |
| Çekincesiz ağır ifade | `unhedged_severe_claim` | `verdict`, `unhedged` | **Tam çakışma**, sözcük listeleri farklı |
| Bilinmeyen kayıt kimliği | `unknown_record` | yok | Yalnız `prose_lint` |
| Kaynakta olmayan kanun/madde | yok | `citation` | Yalnız `prose_audit` |
| Binlik ayraçlı sayı | yok | `number` | Yalnız `prose_audit` |

Üç yerde birden çalışıyorlar:

- **`erp_audit/service.py` `explain()`**: ikisi de her kabul edilen taslakta çalışır. `lint` ve `text_audit` ayrı
  alanlarda saklanır.
- **Ekran (`ErpAuditPage.tsx`)**: iki ayrı liste gösterir. Aynı rol hatası iki kez görünür. Listedeki rozet yalnız
  `lint` sayısını gösterir.
- **CSV / rapor**: iki ayrı sütun vardır, "Metin uyarıları" ve "Ek metin denetimi".
- **`llm_eval`**: `lint` alanı istem karşılaştırmalarının **ölçütüdür** (protokol 2–4, `prose_lint` özeti
  `a892adfd…` ile sabitli). `text_warnings` yalnız bilgi amaçlı kaydedilir.

Üçüncü bir kopya da var: `web/src/lib/proseWarnings.ts`. Süreç inceleme ekranı (`ProcessPanel.tsx`) için
`prose_audit`'in `number` + `verdict`/`unhedged` kurallarını TypeScript'te tekrar eder. `suç` sözcüğü ve
"sayı + birim" dışındaki sayı kuralı orada yoktur.

### 1.2 Ölçülen çakışma (kayıtlı bütün kabul edilmiş taslaklar)

`tests/test_erp_audit_prose_overlap.py`. Dokuz `llm_*.json` dosyasındaki **751 kabul edilmiş taslak** kullanıldı.
İki denetçiye aynı taraf kümesi verildi: defterdeki bütün tedarikçi ve alıcı kimlikleri. Kayıt kimliği ve bilinen
sayılar verilmedi, bu yüzden yalnız iki ortak aile karşılaştırıldı.

| Aile | İkisi de | Yalnız `prose_lint` | Yalnız `prose_audit` | Hiçbiri |
|---|---:|---:|---:|---:|
| Taraf rolü | 31 | 0 | 0 | 720 |
| Çekincesiz ağır ifade | 0 | 0 | 2 | 749 |

- **Rol:** gerçek taslaklarda iki denetçi taslak düzeyinde birebir aynı karar verdi.
- **Ağır ifade:** iki fark var. İkisi de `prose_audit`'in **yanlış alarmıdır**: "kamu zararı **oluşup
  oluşmadığının** belirlenmesi" (951 karşılaştırması, `erp_roles_2`, 952 ve 953 / E00040). `HEDGE` listesinde
  `olup olmadığ` var, `oluşup oluşmadığ` yok.
- **Elle yazılmış sınır örneklerinde** ayrışma var. Gerçek taslaklarda bu örnekler hiç görülmedi:

| Örnek | `prose_lint` | `prose_audit` |
|---|---|---|
| "Hastane TED-1 için ödeme yaptı." | rol uyarısı | — (`hastane`, `muhasebe birimi` yok) |
| "Müşteri TED-1 …", "TED-1 kodlu alıcı …", "Düzenleyen HASTANE-9 …" | — | rol uyarısı |
| "Mevzuata aykırı olduğu açıktır." | — (`aykırı` listede yok) | `verdict` |
| "Fatura I901-000123 iki kez ödendi." (uyarıda olmayan kayıt) | `unknown_record` | — |
| "5018 sayılı Kanunun 33. maddesi …" (bağlantı m.71'e dayanıyor) | — | `citation` |
| "Süre 20.000 gün aşıldı." | — | `number` |

**Sonuç:** gerçek taslaklarda ortak iki aile aynı sonucu veriyor. İki modülün ayrı durmasının bugünkü tek kazancı
şu: `prose_lint` istem karşılaştırmalarının ölçütü olarak sabitli. Ekrandaki çift uyarı ise kullanıcıya gürültüdür.

### 1.3 Birleştirme önerisi (uygulanmadı)

Birleştirme, karşılaştırma 4 koşulup karara bağlanana kadar **yapılmamalı**. Protokol `prose_lint.py`'nin özetini
sabitliyor; dosya değişirse 955–958 kararı geçersizleşir.

Karşılaştırma 4'ten sonra:

1. **Tek denetçi `prose_audit` olsun** (`erp-prose-audit-v2`). Şunlar oraya taşınır:
   - `unknown_record` kodu,
   - `hastane` ve `muhasebe birimi` rol sözcükleri,
   - `prose_lint`'in `SEVERE` listesinde olup `RISK`'te olmayan tek sözcük: `kesinlikle`. Bunun risk terimi mi
     yoksa kesinlik işareti mi sayılacağı taşıma sırasında örneklerle karara bağlanmalı.
2. **Yanlış alarmı gider:** `HEDGE`'e `oluşup oluşmadığ` (genel biçimde `\w+up\s+\w+madığ`) eklenir. Taşıma
   testi, yukarıdaki iki taslağın artık uyarı almadığını göstermeli.
3. **`prose_lint.py` dondurulmuş ölçüt olarak kalır.** Karşılaştırma 1–4'ün yeniden üretimi ve `llm_prose_lint.json`
   için gerekir. Yeni çağrı eklenmez. `service.explain` yalnız v2'yi çağırır.
   - Eski kayıtlı çalıştırmalardaki `lint` alanı okunmaya devam eder. Ekran, `text_audit` yoksa `lint`'i gösterir.
4. **Tek liste ve tek sütun:** ekranda bir liste, CSV'de bir sütun ("Metin uyarıları"). Rozet toplam uyarı sayısını gösterir.
5. **TypeScript kopyası:** `proseWarnings.ts` aynı kalıpları elle kopyalıyor. Ortak bir örnek dosyası
   (`tests/fixtures/prose_cases.json`) hem pytest hem vitest tarafından okunur ve iki uygulamanın aynı kararı
   verdiğini denetler.
6. **Kabul ölçütü:**
   - 751 taslakta v2'nin rol ailesi `prose_lint`'in bütün rol uyarılarını kapsamalı (31/31).
   - Ağır ifade ailesi, yukarıdaki 2 yanlış alarm dışında aynı kalmalı.
   - `prose_audit_retro.json` yeniden üretildiğinde yalnız beklenen farklar çıkmalı.
7. **Sonraki istem karşılaştırmaları** ölçüt olarak v2'yi kullanır ve protokolde v2'nin özetini sabitler.

V3 doğrulayıcısı ve kabul/ret kararı bu birleşmeden etkilenmez. Ek denetim hiçbir zaman ret üretmez.

## 2. Eşleştirici eşiği: 0,30 mı 0,72 mi

Ayrıntı: [`threshold_blind_protocol.md`](benchmarks/erp_audit_v1/threshold_blind_protocol.md) (ön kayıt taslağı,
**koşulmadı**), `threshold_stability.json`, `erp_audit/benchmark_threshold.py`.

- **Yeni ölçüm (yalnız eğitim, 101–108):** `python -m erp_audit.calibration --stability --write`. Defter-dışı skorlar
  sabit tutuldu, defterler 2.000 kez yeniden örneklendi.

| Kural | Seçilen | %5–%95 | Std. sapma | Tanımsız |
|---|---:|---:|---:|---:|
| Arg-max F1 (bugünkü) | 0,30 | 0,07–0,79 | 0,282 | 0 |
| İsabet ≥ %97 (öneri) | 0,72 | 0,05–0,79 | 0,311 | %29 |
| Düz bölgenin ortası | 0,56 | 0,30–0,84 | 0,141 | 0 |

- **Bulgu:** §12'deki "isabet tabanı daha kararlı" önerisi bu ölçümle **desteklenmiyor**. En kararlı kural düz
  bölgenin ortası.
- **Ayrışan çiftler:** iki eşiğin kararı eğitimde yalnız 2 çiftte ayrılıyor (1 gerçek mükerrer, 1 benzer-normal).
  Kör bir testte 40 defterde ~10 ayrışan çift beklenir. Bu sayı gerçek bir farkı göstermeye yetmez.
- **Tasarım:**
  - Kollar: 0,30, 0,72 ve bilgi için 0,56. Model ve defterler aynı, tek koşu.
  - Defterler: tohum 1201–1240. 9xx aralığı diğer işlere bırakıldı.
  - Karar kuralı: 0,72'nin yanlış pozitif kazancı kaçırma bedelinden **kesin olarak** büyük olmalı ve mükerrer
    yakalaması ≥ %90 kalmalı. Eşitlik dahil aksi hâlde 0,30 kalır.
  - Ek olarak F1 farkı için defter düzeyinde eşli bootstrap aralığı raporlanır.
- **Öneri:** 0,30'da kalmak. Testi koşmak bu sorunun cevabı için tohum harcamaya değmez. Gerçek veride benzer-normal
  yanlış alarmlarının pahalı olduğu görülürse koşulabilir.

## 3. İstem karşılaştırması 4 (955–958) · hazırlık denetimi

Protokol: `llm_prompt_protocol_4.md`, commit `3c74006`. Ollama bulutta olmadığı için koşu yapılamaz. Yapılan
denetimler LLM'siz:

| Denetim | Sonuç |
|---|---|
| `rationale.py` özeti (protokolde `86d0a469…`) | **Aynı** |
| `prose_lint.py` özeti (protokolde `a892adfd…`) | **Aynı** |
| `llm_eval.py` özeti (protokolde `f2721887…`) | **Farklı:** bugün `1b85aa21…` |
| Fark ne? | `3c74006`'dan sonra yalnız ek alan eklendi: satırlara `text_warnings` (`prose_audit` kodları), gruplara `flagged_by_text_audit`, rapora `text_audit` etiketi. Seçim, deneme, yeniden deneme ve `lint` sayımı değişmedi. |
| Seçilen uyarılar (`pick`, 4 defter × 31 = 124) `3c74006` ile `main` arasında | **Birebir aynı** |
| Modele gidecek istek: 124 uyarı × 2 istem = 248 `request_sha256` ve `packet_sha256` | **Birebir aynı** |
| Diskte depolanmış sonuç dosyası | Depoda yok. `DEGERLENDIRME` §3.2'ye göre yerelde **kısmi** `llm_prompt_roles1_955.json` var. |

**Değerlendirme:** eşleştirme veya ölçüt kodunda hata yok, koda dokunulmadı. `llm_eval.py` özetinin değişmesi bir
protokol sapmasıdır, ama ölçümü etkilemez: istekler ve seçim bayt düzeyinde aynı. Sonuç yazılırken bu sapma
protokolün altına not edilmeli.

**Karar ölçütlerinde dikkat:** protokoldeki "diğer metin uyarıları", sabitli `prose_lint`'in rol dışı kodlarıdır
(`unhedged_severe_claim`, `unknown_record`). Yeni `text_warnings` alanı (`prose_audit`) karara **girmez**; yalnız
ayrıca raporlanır.

**Yerelde çalıştırılacak komutlar** (Windows, depo kökünde, Ollama açık):

```
:: 1) Yarım dosya kullanılamaz (protokol: altyapı maddesi). Silmeden kenara al:
ren docs\benchmarks\erp_audit_v1\llm_prompt_roles1_955.json llm_prompt_roles1_955.partial.json
:: 2) Isınma (ölçüme girmez): modeli belleğe yükler
ollama run gemma4:12b-it-q4_K_M "merhaba"
:: 3) İki koşu, sırayla
python -X utf8 -m erp_audit.llm_eval --seeds 955 956 957 958 --per 4 --prompt erp_roles_1 --out llm_prompt_roles1_955.json
python -X utf8 -m erp_audit.llm_eval --seeds 955 956 957 958 --per 4 --prompt erp_roles_2 --out llm_prompt_roles2_955.json
```

- `llm_eval` çıktı dosyası varsa çalışmayı reddeder. Bu yüzden 1. adım gereklidir.
- Kısmi dosya protokol gereği karara girmez. Kenara alındığı protokolün sonuç bölümüne yazılır.
- Koşu yarıda durursa (`ProviderDown`), o istemin dosyası yine kenara alınır ve koşu baştan yapılır.

## 4. Linux'ta tam Python paketi

**Koşu:** `main` `1c2f621`, Linux (bulut kabı, 4 çekirdek, Python 3.13.18), `requirements-lock.txt` + `pytest-xdist`
ile temiz sanal ortam. Komut:

```
python -X utf8 -m pytest -q -rs -n 4
```

**Sonuç:** **3.643 geçti, 0 başarısız, 0 hata, 220 atlandı.** Süre 11 dk 46 sn.

- Önceki bulut koşularında görülen ~12 başarısız / 11 hata (eksik `output/` PDF'leri, anlık görüntüler) bu sürümde
  yok.
- Bu daldaki yeni testlerle birlikte `tests/test_erp_audit*.py`: 115 geçti.
- **GitHub Actions:** aynı commit'te (`1c2f621`, koşu 50080127845) dört Python parçası ve web işi başarılı. En uzun
  parça 6 dk 40 sn sürdü; 30 dakikalık sınırın çok altında.

**Atlananlar (220, tamamı yerel veri/model gerektiren testler):** her biri depoyla dağıtılmayan bir yayıncı verisi,
eğitilmiş ağırlık ya da dondurulmuş çıktı paketi arar. Bunlar `D:\tez_data` / yerel `data/` ve `output/` gerektiren
testlerdir; atlanmış sayılır, başarısızlık değildir. En büyük gruplar:

| Neden (pytest mesajı) | Test |
|---|---:|
| context v2 artifacts are not complete yet | 38 |
| Released ledger artifacts are not available | 17 |
| source v3 / development / ERPsim kaynak-model paketleri yok | 21 |
| Dondurulmuş V3, fusion v4, learner v5, grouped v6 paketleri yok | 20 |
| IEEE v1/v2, kart ödemesi, fatura v1/v2 dondurulmuş paketleri yok | 23 |
| BPI sekans v2, SAP-IDES, broad v3 gerçek veri çıktıları yok | 13 |
| `anomaly_focus` modeli bu makinede eğitilmedi | 9 |
| Diğer yerel kaynak, FinRCA, literatür, ağırlık paketleri | 78 |
| `web/dist/index.html` derlenmedi (yalnız arayüz paketi testi) | 1 |

Ağ veya Windows'a özgü bir neden yok. Tek ağ istisnası, ayrı indirilen rapor PDF'idir (`test_procurement_report_table.py`).

**Windows tarafı:** bu oturumda Windows'ta koşu yapılamadı. `DEGERLENDIRME` §1'e göre Windows'ta bilinen tek kırık
(`scale.py` içindeki `import resource`) `2a75c09` ile düzeltildi. Windows'ta tam paketin geçtiği **doğrulanmadı**.

**Uyarılar (11):** üçü dikkat ister, hiçbiri test kırmıyor.

- `starlette.testclient` ile `httpx` kullanımı kullanımdan kalkıyor.
- `invoice_benchmark/features.py:179`: pandas 3'te `copy=` anahtarı kaldırılacak.
- `invoice_benchmark/features.py:349`: sayısal taşma (`overflow encountered in scalar divide`).

`invoice_benchmark` dondurulmuş bir çalışmaya ait olabileceği için dokunulmadı.
