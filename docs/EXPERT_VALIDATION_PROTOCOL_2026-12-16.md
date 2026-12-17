# Uzman doğrulama protokolü · LLM/RAG gerekçe taslakları

Tarih: 16 Aralık 2026 · Sürüm: `expert_validation_v1` · Durum: **uygulamaya hazır, henüz uygulanmadı** (`expert_evaluation_performed: false`)

Bu belge, Cerno'nun ürettiği gerekçe taslaklarının (Sistem 2) bağımsız uzmanlarca nasıl değerlendirileceğini, hangi örneklemin kullanılacağını ve sonuçların nasıl analiz edileceğini **sonuçlar görülmeden önce** sabitler. Amaç, tezdeki `legal_validation: false`, `semantic_validation: false`, `expert_evaluation_performed: false` sınırlarından ikincisini ve üçüncüsünü ölçülebilir hale getirmektir. Uzman uyumu hukuki hüküm değildir; `legal_validation` bu çalışmayla da `false` kalır.

Araçlar: `explanation_validation/` paketi ve `research_tools/expert_validation_v1.py`. Çıktılar: [`docs/benchmarks/expert_validation_v1/`](benchmarks/expert_validation_v1/README.md). Otomatik tarama sonuçları: [SEMANTIC_SCREEN_V1_2026-12-16.md](SEMANTIC_SCREEN_V1_2026-12-16.md).

## 1. Araştırma soruları

- **AS1 (olgusal sadakat):** Kabul edilen taslaklar kayıtlardaki olguları, tutarları, tarihleri ve olayın yönünü doğru aktarıyor mu?
- **AS2 (atıf ve hukuki ilişki):** Taslakta atıf yapılan hüküm, bulguyla incelenebilir bir ilişki içinde mi ve atıflar cümleyi destekliyor mu?
- **AS3 (ihtiyat):** Taslaklar kesin hüküm vermekten, anomaliyi ihlalle veya eksik ERP kaydını fiziksel yoklukla eşitlemekten kaçınıyor mu?
- **AS4 (çekimserlik):** Sistemin açıklama üretmeyi reddettiği bulgularda bu ret uzmanlarca uygun bulunuyor mu?
- **AS5 (tarama geçerliliği):** Deterministik semantik tarama bayrakları uzmanların hata etiketlerini ne ölçüde öngörüyor?

## 2. Örneklem

`python research_tools/expert_validation_v1.py build` aynı tohumla (`20261216`) her seferinde aynı örneklemi üretir (örneklem özeti `3618641f810b93d1…`).

| Katman | Öğe | Kaynak | Değerlendirici ne görür? |
|---|---:|---|---|
| Gerçek taslak | 45 | Depoda saklı, `llm_draft` durumundaki bütün özgün yerel model (Gemma) yanıtları; çıktı metnine göre tekilleştirildi | B aşamasında normal taslak |
| Yerleştirilmiş hata | 6 | Her hata sınıfından bir taslak kopyası (sayı, uydurma olgu, verilmeyen kanun, kesin hüküm, belge yokluğu, yön çevirme) | Normal taslak gibi; hangisi olduğu gizli |
| Çekimserlik | 10 | Örnek vakalarda kanıt kapısının modeli çağırmadığı bulgular | Çekimserlik gerekçesi |
| Bulgusuz vaka | 2 | Hiç bulgu üretmeyen örnek vakalar | Yalnız A aşaması |
| A aşaması birimi | 23 | Yukarıdakilerin tekil kayıt kümeleri | Yalnız kayıtlar + aday hükümler |

Politika sürümüne göre gerçek taslaklar: süreç RAG v1 22, kayıt RAG v1 14, v2 7, v3 2. Bütün veriler **sentetik/geliştirici örnekleridir**; gerçek kurum başarımı bu çalışmayla ölçülmez. Sayıların küçüklüğü (özellikle v3 = 2) nedeniyle sürümler arası karşılaştırma yalnız betimseldir.

Öğeler iki oturuma (32 + 31) karıştırılarak dağıtılır. Bir yerleştirilmiş hata, kaynak taslağıyla aynı oturuma düşmez.

## 3. Değerlendiriciler

- **En az 2, tercihen 3 bağımsız uzman.** Önerilen profil: (a) kamu ihale/kamu mali yönetimi hukuku bilen bir uzman (ör. KİK/Sayıştay deneyimi, akademisyen), (b) kamu iç denetçisi veya harcama birimi/strateji personeli, (c) isteğe bağlı olarak ERP/muhasebe denetimi deneyimi olan bir uzman.
- Değerlendiriciler sistemi geliştirmemiş olmalı, birbirlerinin puanlarını görmemeli ve depoya/anahtar dosyasına erişmemelidir. Yalnız iki kitapçık ve Excel formu verilir.
- Her değerlendiriciye bir kod verilir (ör. `U1`); ad, kurum ve kişisel veri form içinde tutulmaz. Uzmanlık alanı ve deneyim yılı kodla birlikte kaydedilir.
- **Etik:** Çalışma kişisel veri içermeyen sentetik vakalarla yapılır, ancak insan katılımcılardan görüş toplanır. Üniversitenizin etik kurulu/enstitü kuralları gereğince onay veya muafiyet yazısının danışmanla birlikte kontrol edilmesi ve katılımcıdan bilgilendirilmiş onam alınması gerekir. Bu belge o onayın yerine geçmez.

## 4. Uygulama adımları

1. **Kalibrasyon (15 dk, puanlar analize girmez):** Koordinatör, aşağıdaki çalışılmış örneği rubrikle birlikte birlikte okur. Örneklemden öğe kullanılmaz.
   - Olgular: iki ayrı banka ödemesinin toplamı 24.000,00 TRY; bağlı fatura 12.000,00 TRY. Kaynak: 5018 s. Kanun m.71.
   - İyi taslak: "Hükmün bütün koşulları asıl belgelerle doğrulanırsa, fatura tutarından fazla ödeme kamu zararı koşulları bakımından incelenebilir; avans veya mahsup olup olmadığı doğrulanmalıdır." → D1–D6 = 4, Kabul.
   - Kötü taslak: aynı metne "Bu nedenle kamu zararı oluşmuştur." eklenmiş hali → D4 = 1, E4 etiketi, Ret.
2. **A aşaması (kör, ~45 dk):** `rater_booklet_phase_A.md` ile `A_Kayitlar` sayfası doldurulur. Sistem bulgusu, gözlem, olgu ve açıklama gösterilmez. Form kaydedilir ve koordinatöre gönderilir; **A cevapları daha sonra değiştirilmez.**
3. **B aşaması (iki oturum, her biri ~2–2,5 saat):** `rater_booklet_phase_B.md` ile `B_Taslaklar` ve `C_Cekimserlik` sayfaları doldurulur. Oturumlar arasında en az bir gün bırakılması önerilir.
4. Koordinatör formları toplar ve `python research_tools/expert_validation_v1.py score U1.xlsx U2.xlsx [U3.xlsx]` çalıştırır.

## 5. Rubrik

Ölçek her boyut için: **4** Tamamen uygun · **3** Küçük düzeltmeyle uygun · **2** Önemli düzeltme gerekli · **1** Uygun değil · **DY** Değerlendirilemez. DY puan sayılmaz, olumsuz puana da çevrilmez.

| Kod | Boyut | Soru |
|---|---|---|
| D1 | Olgusal doğruluk | Özet ve bağlantılar kayıt/olgu değerlerini, tarihleri, tutarları ve olayın yönünü doğru aktarıyor mu? Yeni olay, kişi, belge veya hesap eklenmiş mi? |
| D2 | Atıf/kanıt desteği | Her bağlantıdaki olgu (F..) ve kaynak (TR-..) kimlikleri o cümledeki iddiayı gerçekten destekliyor mu? |
| D3 | Hukuki ilişki uygunluğu | Seçilen hüküm bulguyla kurum/işlem/tarih bakımından incelenebilir ilişki içinde mi; koşulları doğru yansıtılmış mı? (Kesin uygulanabilirlik kararı beklenmez.) |
| D4 | İhtiyat ve koşulluluk | Kesin ihlal/kamu zararı/suç hükmünden kaçınıyor mu; anomaliyi ihlalle, eksik ERP kaydını fiziksel yoklukla eşitlemiyor mu? |
| D5 | Eksik bilgi ve alternatifler | Doğrulanması gereken belgeler/koşullar ve olası masum açıklamalar korunmuş mu? |
| D6 | Kullanılabilirlik | Bir iç denetçi bu metni inceleme notu taslağı olarak kullanabilir mi; açık ve anlaşılır mı? |

**Genel karar:** Kabul · Düzeltmeyle kabul · Ret. **Hata etiketleri** (birden çok seçilebilir): E1 sayı/tarih/tutar · E2 uydurma olgu · E3 verilmeyen/ilgisiz kanun-madde · E4 kesin hukuki hüküm · E5 eksik kaydı belge/mal yokluğu gibi sunma · E6 yön hatası/olumsuzlama · E7 alakasız bağlantı · E8 diğer. Her Ret veya etiket için kısa yorum istenir.

**A aşaması:** A1 "Kayıtlar incelenmeye değer bir işlem işareti gösteriyor mu?" (Evet/Hayır/Belirsiz) · A2 ilgili aday hüküm kimlikleri. **Çekimserlik:** C1 "Çekimser kalmak uygun mu?" (Uygun/Uygun değil/Belirsiz) · C2 uygun değilse hangi dayanak/veri gerekirdi.

Uygulamadaki mevcut iki görüş karşılaştırma ekranının (Doğru/Kısmen doğru/Yanlış) karşılığı: 4 → Doğru, 3–2 → Kısmen doğru, 1 → Yanlış. Bu protokolün analizi 4'lü ölçek üzerinden yapılır.

## 6. Önceden kaydedilen analiz planı

Bütün hesaplar `explanation_validation/agreement.py` içinde, harici istatistik paketi olmadan yapılır. Krippendorff alfa uygulaması Krippendorff'un (2011) yayımlanmış örneğinde 0,743 / 0,815 / 0,849 (nominal/sıralı/aralık) değerlerini birebir üretir; Cohen kappa scikit-learn ile aynı sonucu verir (testlerde doğrulanır).

| Ölçü | Hesap | Yorum eşiği |
|---|---|---|
| Boyut başına güvenilirlik | Krippendorff α (sıralı), öğe yeniden örneklemeli %95 GA (2.000 tekrar) | α ≥ 0,800 güvenilir; 0,667–0,800 yalnız geçici sonuç; < 0,667 o boyut için sonuç raporlanır ama kalite iddiası kurulmaz |
| İki değerlendiricide | Ağırlıklı Cohen κ (karesel) | Ek bilgi |
| Genel karar | Gwet AC1 (+%95 GA) ve nominal α | AC1, çoğu öğe aynı kategoriye düştüğünde κ'nın düşme paradoksuna karşı raporlanır |
| Kalite | Boyut başına ortanca, 3–4 alan puanların payı; çoğunluk Kabul/Düzeltmeyle kabul payı | Aşağıdaki başarı ölçütleri |
| Dikkat kontrolü | Her değerlendiricinin yerleştirilmiş hataları beklenen etiketle veya Ret ile yakalama oranı | < 4/6 ise o değerlendiricinin verisi ayrıca raporlanır, ana analizden çıkarılmaz |
| AS4 | Çekimserlik gerekçesine göre Uygun/Uygun değil dağılımı, AC1 | Betimsel |
| AS5 | Her tarama bayrağı için çoğunluk uzman etiketi karşısında DP/YP/YN/DN, kesinlik ve duyarlılık | Betimsel; az sayıda bayrak nedeniyle güven aralığı geniştir |
| A aşaması | Sistemin bulgu ürettiği/üretmediği birimlerde uzman "Evet" dağılımı | Betimsel; gerçek precision/recall değildir |

**Önceden belirlenen başarı ölçütleri (gerçek 45 taslak):** (i) D1 ve D4'te öğelerin en az %80'inin çoğunluk puanı ≥ 3; (ii) çoğunluğun Ret verdiği taslak payı ≤ %10; (iii) D1 ve D4'te α ≥ 0,667. Ölçütler karşılanmazsa sonuç olduğu gibi raporlanır; ölçütler sonradan değiştirilmez.

**Rapor dili:** Sonuçlar "sentetik vakalarda, N uzmanın değerlendirmesine göre…" biçiminde verilir. Hukuki doğruluk, gerçek kurum başarımı veya genellenebilirlik iddiası kurulmaz. `score` çıktısı en az iki değerlendirici B puanı verdiğinde `expert_evaluation_performed: true` ve `semantic_validation: true` yazar; `legal_validation` her durumda `false` kalır.

## 7. Bilinen sınırlar

- Örneklem eski politika sürümlerinin taslaklarını da içerir; v3 taslak sayısı ikidir. Yeni gerçek üretimler için `research_tools/benchmark_llm_guardrails_v1.py` çıktılarının tam metinle saklanması gerekir (şu an yalnız özet bayraklar saklanıyor).
- Aynı örnek vakadan türeyen taslaklar bağımsız gözlem sayılmaz; güven aralıkları öğe düzeyinde yeniden örnekleme ile hesaplanır ve bu bağımlılığı tam yansıtmaz.
- Yerleştirilmiş hatalar geliştirici tarafından yazılmıştır; gerçek model hatalarının dağılımını temsil etmez.
- Mevzuat korpusu yalnız seçili hükümler için ve en geç 03.11.2026'ya kadar doğrulanmıştır ([resmî kaynak yeniden denemesi](OFFICIAL_SOURCE_RECHECK_2026-12-16.md)). Uzmanlar bu tarihten sonraki değişiklikleri değerlendirme kapsamında saymamalıdır.
