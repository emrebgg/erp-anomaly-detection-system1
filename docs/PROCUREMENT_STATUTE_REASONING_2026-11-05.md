# Satın Alma Mevzuatı Gerekçelendirme Çalışmaları — 5 Kasım 2026

## 1. İki ayrı deney

Bu raporda iki farklı çalışma birlikte özetlenir; birbirinin yerine geçmez.

| Çalışma | İstek sayısı | Tasarım | Plan SHA-256 |
|---|---:|---|---|
| `official_statute_reasoning_v1` | 20 | 10 yerel + 10 bulut, tek istem/tek vaka | `c9fa3024930adc01e22ff36c8eb60caf2b76c528d4cf39be536e41d3d0733130` |
| `clause_only_pilot_v1` | 12 | 6 vaka × 2 kol (current / clause-only) | `0a4897cb9228fb22fcd423415e635bd6dd0c5522d69766467d607cc6db25b3b1` |

- İlk çalışma 10 vakayı iki model koluna gönderen **20 doğrudan çalışma isteğidir**. Bulut kolunda **0 model yanıtı** alınmıştır.
- İkinci çalışma, aynı 6 sentetik bağlam üzerinde **12 eşleştirilmiş pilot isteğidir**. İlk çalışmayı onarmaz veya değiştirmez; ayrı bir deneydir.

## 2. `official_statute_reasoning_v1`

### 2.1 Vaka kaynağı

- **3 gerçek denetim bulgusu projeksiyonu:** P01 (bulgu 4), P06 (bulgu 1), P09 (bulgu 2).
- **7 sentetik karşı-olgu:** P02, P03, P04, P05, P07, P08, P10.
- Gerçek projeksiyonlar, Tokat Gaziosmanpaşa Üniversitesi resmî sitesinde yayımlanan 2023 Sayıştay denetim raporundaki bulgulardan **geliştirici tarafından** üretilmiştir. Bunlar **ERP işlem kayıtları değildir** ve **mahkeme kararı değildir**; raporun hukuki sonucu model isteğinden çıkarılmış, asıl alım belgeleri de verilmemiştir.
- Rapor kamuya açık olduğu için model eğitim verisinde bulunma olasılığı vardır. Bu nedenle gerçek projeksiyonlarda belirsizlik payı bırakılmıştır.

### 2.2 Yerel kol

Model: `gemma4:12b-it-q4_K_M` (Ollama).

- 10/10 vaka kaydedildi; **9/10 bağlı taslak** üretildi.
- **1 yapısal başarısızlık:** P09. Model yanıtı aynı `source_id` değerini (S04) iki kez tekrarladı; önceden kayıtlı yapısal sözleşme bunu reddetti (`failure_code: statute_source`). Bu, hukuki yanlışlık etiketi değil, sözleşme ihlalidir; P09 kabul edilmiş hukuki yanıt olarak sayılmadı.
- Ana bulgu örnekleri:
  - **P02:** 22/f ilaç vakasında 21/f–22/d bütçe kuralı metne taşınmış; ilaç hükmü 21/f olarak adlandırılmış ve “stoklamanın ekonomik olduğu” öncülü olumsuzlanmıştır. Yani **yanlış bütçe kuralı, ilaç gerekçesine uygulanmıştır**.
  - **P04, P06:** 22/f kapsamına yıllık bütçe onay kuralı eklenmiş; bazı özetler yarım kalmıştır.
  - **P01, P08, P10:** desteklenmeyen ikincil hüküm veya aşırı geniş hukuki uygunluk ifadesi.
  - **P07:** sonuç kapsamı ve yarım özet sorunu. P05’in ana koşul açıklamasında maddi hata saptanmadı; ek bütçe sorusunun ilgisi belirsiz bırakıldı.

### 2.3 Bulut kolu

Model: `evren` / `deepseek-v4.1-flash`.

- 10/10 istek denendi; **0 model yanıtı** alındı, **0 bağlı taslak** üretildi.
- Hatalar: **6 × HTTP 503**, **4 × ReadTimeout**. Bu 10 isteğin tamamı teknik erişim hatasıdır; **model kalitesi veya hukuki başarısızlık olarak yorumlanamaz**.
- Faturalama kullanımı bilinmemektedir (`billing_usage_known: false`).

### 2.4 Doğrulama durumu

- `semantic_validation: false`, `legal_validation: false`, `production_changed: false`, `manual_prose_screen_complete: false`.
- İnceleme **bağımsız hukuk uzmanı altın standardı değildir**:
  - Üst inceleme “parent developer” tarafından yapılmıştır; `independent_legal_expert: false`.
  - Model destekli işçi incelemesi 9 bağlı yanıtı kapsamış, 7 endişe ve 2 “gözlenen endişe yok” sonucu üretmiştir; `not_expert_gold: true`. Ana geliştiricinin taraması P05’i belirsiz sayar: 7 endişe, 1 belirsiz, 1 “hata gözlenmedi”.
  - Üst inceleme, model etiketlerini görmüş olabilir. Bu nedenle ekranlar bağımsız kör hakemlik değildir.

## 3. `clause_only_pilot_v1`

### 3.1 Tasarım

- 6 daha önce görülmüş sentetik bağlam; uygulama motoru uygun hükmü zaten seçmiştir.
- Aynı model (`gemma4:12b-it-q4_K_M`), aynı çıktı dilbilgisi/bütçe/doğrulayıcı; yalnız istem ve girdi projeksiyonu farklıdır.
- Bu bir **tek faktörlü nedensellik deneyi değildir**; sorular ve karşı noktalar geliştirici tarafından sağlanmıştır.

### 3.2 Mekanik sonuç

- `current`: **6/6** bağlı taslak.
- `clause_only`: **5/6** bağlı taslak; `budget` vakası `draft_percentage_prose` nedeniyle reddedildi (yasak yüzde metni). Bu bir biçim hatasıdır, hukuki yanlışlık etiketi değildir.

### 3.3 Kalite sonucu: olumsuz

Mekanik tamamlanma kalite başarısı değildir. Üst inceleme:

- `current`: 3 “hata gözlenmedi” etiketi, 2 endişe, 1 belirsiz.
- `clause_only`: 1 “hata gözlenmedi” etiketi, 4 belirsiz, 1 değerlendirilmedi.

`clause_only_gate_met: false`. Clause-only kolu, current kola göre kalite avantajı göstermemiş; uygulamalar daha genel kalmış ve bazı bağlamlarda zayıf nedensel gerekçe üretmiştir. Bu nedenle pilot **kalite açısından negatiftir**; 5/6 yalnızca biçimsel tamamlanmadır.

## 4. Yeniden üretim

Plan SHA-256 değerleri yukarıdadır. Aşağıdaki rapor komutu bu ortamda çalıştırılarak doğrulanmıştır; aynı plan SHA’sını ve aynı kol özetini üretmiştir:

```powershell
.\.venv\Scripts\python.exe -m research_tools.procurement_official_reasoning_study report "output/official-statute-reasoning-20261105/study" --output "$env:TEMP\official.json"
```

Clause-only pilot, güncel `drafts.py` ile doğrudan raporlanamaz: güncel politika özeti `draft_policy_sha256` ile eşleşmediği için doğrudan rapor komutu `clause_pilot_integrity` hatası verir. Bunun yerine mühürlü 1.12.0 politikasını çevrimdışı açan replay komutu bu ortamda doğrulanmıştır; 12 satırı ve 6/5 bağlı taslak sayılarını yeniden üretmiştir:

```powershell
.\.venv\Scripts\python.exe -m research_tools.replay_clause_only_pilot "output/clause-only-pilot-20261105" --output "$env:TEMP\pilot-replay.json"
```

Bu nedenle pilot için doğrulanan yol **sealed replay**’dir; arşivdeki `pilot-frozen.py`, `drafts-frozen.py`, plan ve kayıtlar korunmuştur.

## 5. Sınırlar ve yapılmayan iddialar

- **Bu iki deney uygulamaya eklenmedi.** `production_changed: false` deneysel yazıcıların devreye alınmadığını belirtir. Sonraki 1.12.1 dar ifade düzeltmesi ayrı değişikliktir; deneyleri geçmişe dönük başarılı yapmaz.
- **“En iyi hukuk modeli” iddiası yoktur.** Bulut kolunda yanıt alınamadığı için modeller arasında hukuki kalite karşılaştırması yapılamaz.
- Anlamsal ve hukuki doğrulama yoktur; bağımsız uzman altın standardı yoktur; örneklem küçüktür ve temsili hukuki doğruluk ölçümü değildir.
- Gerçek bulgu projeksiyonları ERP satırı veya mahkeme kararı değildir; raporun kendi hukuki sonucu da istekte verilmemiştir.
- Pilot, nedensel üstünlük kanıtı değildir; ayrıca clause-only kolu kalite kapısını geçmemiştir.

Tam planlar, istekler ve ham yanıtlar yerel `output` klasörlerindedir; paylaşılabilir özetler `docs/benchmarks/official_statute_reasoning_v1` ve `docs/benchmarks/clause_only_pilot_v1` altındadır.
