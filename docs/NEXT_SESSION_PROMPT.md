# Devam istemi · ERP denetimi (bulut oturumu için)

Bu dosyanın tamamını bulut oturumuna (Claude Projects / Claude Code on the web) ilk mesaj olarak yapıştırın.
Depo: `https://github.com/emrebgg/erp-anomaly-detection-system1` · dal: `main` (en son commit için `git log -1`).

---

## Rolün ve hedef

Bir yüksek lisans tezinin yazılımı üzerinde çalışıyorsun. Projenin amacı şu: kapsamlı ERP sistemlerinde (satın alma → fatura → kabul → ödeme) anomalileri **yüksek doğrulukla** bulmak ve her uyarı için yerel bir LLM ile **mevzuata uygun, tarihli ve kaynaklı gerekçe** üretmek. Kullanıcı Türkçe konuşur; ekran metinleri, belgeler ve açıklamalar Türkçe olmalı.

Durmadan, kendi muhakemenle geliştir: arayüz, davranış, doğruluk, gerekçe kalitesi. Kullanıcıya ancak gerçekten onun kararı olan bir şey varsa sor.

## Önce oku (sırayla)

1. `docs/ERP_AUDIT_2026-12-16.md`: ERP denetimi mimarisi, protokol, bütün sonuçlar, sınırlar.
2. `README.md`: projenin geri kalanı. Birçok bağımsız çalışma var; bunlara dokunma.
3. `HOCA_TOPLANTI_REHBERI.md`: danışman demosu; en üst bölüm ERP denetimi.
4. Kod: `erp_audit/` (`synth.py`, `duplicates.py`, `detect.py`, `legal_supplement.py`, `service.py`, `api.py`, `benchmark.py`, `llm_eval.py`), `tests/test_erp_audit.py`, `web/src/features/erpAudit/ErpAuditPage.tsx`, `web/src/lib/api/erpAudit.ts`.

## Mimari (kısa)

1. `erp_audit.synth.generate(seed)` sentetik bir TR kamu hastanesi 2025 defteri üretir. Yaklaşık 2.200 fatura, 2.350 ödeme, 1.650 sipariş, 2.150 kabul içerir; etiketler enjekte edilir. Etiketler geliştiricinin yazdığı tanımlardır.
2. `erp_audit.detect.candidates()` adayları bulur:
   - **Mükerrer fatura:** birebir numara kuralı + LightGBM yakın-mükerrer eşleştirici (`erp_audit/model/`).
   - **Kural adayları:** fazla ödeme, kabulden önce ödeme, bölünmüş alım, 22/d limiti.
3. `confirm()` her adayı değiştirilmemiş `procurement_legal.engine.analyze` ile kendi alt vakasında teyit eder. Benzer numaralı mükerrerler motor bulgusu değil, `origin: model_candidate` bulgularıdır.
4. Mevzuat bağı `procurement_rag/rationales_v3.py` ile kurulur: paket, yerel Ollama `gemma4:12b-it-q4_K_M` ve doğrulayıcı. Doğrulayıcı pakette olmayan sayı/kaynak, kesin hüküm ve koşulsuz ifadeyi reddeder.
5. Mevzuat korpusu: `procurement_legal/corpus_v7` (bayt düzeyinde sabit) + `erp_audit/corpus_supplement` (2024 22/d limiti; yalnız ERP denetimi kullanır; `SupplementedCorpus`).
6. Uygulama: FastAPI (`procurement_desktop/app.py`, rota öneki `/api/erp-audit`) + React/Vite/TanStack Query arayüzü (`web/`), ekran **ERP denetimi** (`/erp-denetimi`, kısayol `g e`).

## Güncel sonuçlar (kilitli test, defterler 901–906)

| Sürüm | İsabet | Yakalama | Not |
|---|---:|---:|---|
| İlk koşu | %99,3 | %94,5 | kör |
| v2 | %99,5 | %95,4 | `no_order` üreteç kalıntısı çıkarıldı |
| v3 | %99,1 | %97,9 | 2024 limit eki + tarihli etiketler; eşik 0,30 |
| Taze kör test 911–916 (v3) | %99,5 | %97,0 | önceden kayıtlı (`fresh_blind_protocol.md`, commit `aa1d244`), tek koşu; 911–916 artık kullanıldı |
| v4 kör test 921–926 | %99,4 | %98,7 | altı tür; önceden kayıtlı (`fresh_blind_protocol_v4.md`, commit `d3682b2`), tek koşu; 921–926 artık kullanıldı |
| **v5 kör test 931–936 (ekranda ilk kart)** | **%99,3** | **%98,7** | yedi tür; önceden kayıtlı (`fresh_blind_protocol_v5.md`, commit `225d2a7`), tek koşu; 931–936 artık kullanıldı |

Mükerrer fatura yakalaması: yalnız birebir numara kuralıyla %28,3, eşleştiriciyle %94,1 (v3). Bölünmüş alım ve 22/d limiti v3'te %100 / %100. LLM: 36 gerekçe taslağının 35'i (`llm_rationales.json`), ikinci denemede 903–906'da 108'in 99'u V3 doğrulayıcısından geçti (`llm_rationales_v4.json`); kabul edilen 99 taslağın 10'unda rol karışıklığı uyarısı var, hepsi bölünmüş alım ve hepsi gerçek.

## Değişmez kurallar

- **Dokunma:** `procurement_legal/engine.py`, `procurement_legal/legal_connections.py`, `procurement_legal/corpus.py`, `procurement_legal/corpus_v7/**`, `procurement_rag/rationales_v3.py` ve V3 doğrulayıcı dosyaları. Bunların özetleri mühürlü çalışmalarda sabitlidir (5 test modülü `TRUSTED_REGISTRY_SHA256`'ya bağlı). Yeni mevzuat kaynağı gerekiyorsa yalnız `erp_audit/corpus_supplement` deseniyle, ayrı sabit özetle ekle.
- **Mevzuat uydurma yok.** Her hüküm, limit ve tarih resmî kaynaktan gelir: Resmî Gazete, kik.gov.tr, mevzuat.gov.tr, gib.gov.tr. URL, alınma tarihi ve özet kaydedilir. Kaynak alınamıyorsa dur ve yaz.
- **Kilitli test protokolü:**
  - 901–906'ya bakıp model, eşik veya kural ayarlama.
  - Her yeni test koşusu yeni bir sürüm dosyasıdır (`locked_test_vN.json`) ve `post_test_change` alanında gerekçesiyle kaydedilir. Eski koşular silinmez; ekranda ve belgede yan yana durur.
  - Eğitim 101–108, geliştirme 501–502.
- **Dürüstlük bayrakları kalır:** `legal_validation: false`, `semantic_validation: false`, "inceleme adayıdır, hukuki karar değildir". Sentetik veriden gerçek şirket başarısı veya SOTA iddiası çıkarılmaz.
- Commit/push yalnız kullanıcı isterse yapılır. Gizli bilgi commit edilmez. Kullanıcının e-postası veya kişisel bilgisi dış servise gönderilmez.
- `.gitattributes`: `erp_audit/*.py` LF; `erp_audit/model/**`, `erp_audit/corpus_supplement/**` ve `docs/benchmarks/erp_audit_v1/**` bayt olarak korunur. Rapordaki kod özeti ham baytlardan hesaplanır.

## Bulut ortamı notları

- Ollama bulutta yoktur. LLM gerektiren adımlar (`python -m erp_audit.llm_eval`, ekrandaki "Gerekçe üret") çalışmaz; testler çevrimdışı yolu (`provider_unavailable`) sınar. LLM ölçümünü yeniden yapman gerekirse kodu hazırla, kullanıcıya yerelde çalıştıracağı komutu yaz.
- Windows paketi (`Baslat.cmd` / `Durdur.cmd`, port 8780) bulutta yeniden oluşturulamaz.
- resmigazete.gov.tr tarayıcı dışı istemcileri reddeder (curl ve PowerShell bağlantısı sıfırlanır). kik.gov.tr ve dosyalar.kik.gov.tr curl ile çalışır.

## Doğrulama komutları

```bash
python -X utf8 -m pytest tests/test_erp_audit.py tests/test_procurement_rag_v3.py tests/test_http_boundary.py -q
python -X utf8 -m pytest tests/test_freeze_released_calculation.py tests/test_procurement_history.py tests/test_procurement_history_v5.py tests/test_procurement_rag_process_history.py tests/test_procurement_snapshot_validation.py -q   # ana korpus bozulmadı mı (~3,5 dk)
python -X utf8 -m erp_audit.benchmark dev     # geliştirme defterleri, serbest
cd web && npx tsc --noEmit -p . && npx eslint src/features/erpAudit src/lib/api/erpAudit.ts && npm run build
```

Bu oturumun sonunda bütün bunlar geçiyordu (`test_erp_audit.py` 22 test dahil), `tsc`/`eslint` temiz, build tamam.

## Öncelikli iş listesi (sırayla; her biri için "bitti" ölçütü var)

> **Durum (16 Aralık 2026, bulut oturumu):**
> - 3 (ek metin denetimi), 4 (inceleme durumu, tedarikçi görünümü, tarih/tutar süzgeci, yazdırılabilir rapor),
>   6 (kalibrasyon ve eşik analizi; eşik değişmedi) ve 7 (ölçek; yükleme sınırı 64 MB) yapıldı.
> - 2 (BPI içe aktarıcı) kodlandı ve test edildi; gerçek log yerelde koşulmalı: `python -m erp_audit.ingest_bpi --write`.
> - 5 (yeni anomali türleri): üç tür ayrı modülde inceleme işareti olarak eklendi (`erp_audit/signals.py`). 921–926 ön kayıtlı kör testte yakalama %100; isabet: siparişten önce fatura %66,7, diğer ikisi %100. 921–926 artık kullanıldı; sonraki ölçüm yeni tohumlarla (ör. 931–936).
> - Excel (.xlsx) defter yükleme/indirme ve boş şablon eklendi (§14a).
> - Ek metin denetimine `citation` kodu: bağlantının kaynağında olmayan kanun/madde atfı uyarısı (§9).
> - Doğrudan temin dosya uyarıları önce ayrı modülde yapıldı (931–936 kör 72/0/0); main v4/v5 aynı iki türü dondurulmuş boru hattına ekleyince modül kaldırıldı (§14b).
> - Tedarikçi düzeyi inceleme işaretleri (limit altı yığılma, yoğunlaşma, hayalet tedarikçi) eklendi; 941–946 ön kayıtlı kör koşu 54/0/0 (§14c). 941–946 artık kullanıldı; sonraki ölçüm yeni tohumlarla (ör. 951–956).
> - **Tohum kullanımı:** 921–926 (#23 sinyal testi, 16 Ara; sonra main v4), 931–936 (#26 doğrudan temin testi, sonra main v5), 941–946 (#28 tedarikçi testi; 941–948 sonra LLM denemelerinde) kullanıldı. Sonraki boş set: **961–966**. 1201–1240 eşik karşılaştırması için ayrıldı (`threshold_blind_protocol.md`, koşulmadı).
> - Ayrıntı: `docs/ERP_AUDIT_2026-12-16.md` §9–§14c.
> - Teknik borç (17 Ara): metin denetçilerinin çakışması, eşik kararlılığı, karşılaştırma 4 hazırlığı, Linux paketi: `docs/TEKNIK_BORC_2026-12-17.md`.


1. **Kör testler yapıldı (911–916 v3, 921–926 v4, 931–936 v5).** Bundan sonraki her model, eşik, kural veya üreteç değişikliği yeni bir önceden kayıtlı tohum setiyle (ör. 961–966; 941–948 LLM denemelerinde kullanıldı) ölçülür. `fresh_blind_protocol_v5.md`'yi ve `benchmark.py fresh-v5` komutunu örnek al. Eski türlerin yayımlanmış sonuçları yeni kodda birebir aynı kalmalı: `_same_on_published_types` testleri bunu denetler. Hash kaydı LF baytlarıyla yapılmalı; koşudan önce çalışma kopyasını `git show HEAD:<dosya>` ile karşılaştır.
2. **Gerçek veriyle etiketsiz deneme.** README'deki BPI Challenge 2019 (4TU, CC BY 4.0) satın alma logunu `erp_audit` defter biçimine dönüştüren bir içe aktarıcı yaz (`erp_audit/ingest_bpi.py`).
   - Siparişleri, faturaları, kabulleri ve ödemeleri olaylardan türet.
   - Eşleşmeyen alanlar için varsayımları açıkça yaz.
   - Etiket yok: isabet iddiası yok. Yalnız uyarı oranları, örnek uyarılar ve sistemin gerçek veride çöküp çökmediğini raporla.
   - Bitti: içe aktarma testi, belge bölümü.
3. **LLM gerekçesinde rol karışıklığı. Yapıldı** (`erp_audit/prose_lint.py`, `llm_prose_lint.json`: 35 taslaktan yalnız 901/E00054 işaretli). 903–906'da yeniden ölçüldü (108 deneme): 10 uyarı, 10'u gerçek, desen taramasında kaçırma yok. Kalan: bölünmüş alım taslaklarında model motorun "aynı alıcı" ifadesini tedarikçiye bağlıyor (15 kabulün 10'u). Denendi: `erp_audit/rationale.py` `erp_roles_1` (V3 + rol paragrafı), önceden kayıtlı karşılaştırma 941–944 (`llm_prompt_protocol.md`). Ölçüt tutmadı, ekran `v3`'te kaldı. Ama okuma gösterdi ki yeni istemde gerçek rol hatası 0 (v3'te 12); 38 uyarının hepsi `prose_lint`'in yanlış alarmı ("HASTANE-… idaresi tarafından TED-… tedarikçisine" gibi doğru cümlelerde öndeki rol sözcüğünü alıyor). Ardından `prose_lint` düzeltildi (kimliği adlandıran sözcük) ve `llm_prompt_protocol_2.md` ile 945–948'de tekrarlandı: rol uyarısı v3 8 → erp_roles_1 0 (8'i de gerçek), geçen 99 → 96. Ölçütler tuttu; `DEFAULT_PROMPT = 'erp_roles_1'`. 941–948 LLM denemesinde kullanıldı. Kısa özet istemi `erp_roles_2` 951–954'te denendi (`llm_prompt_protocol_3.md`): sonuçsuz, çünkü tekrar koşusunun başında model yüklenmemişti ve 14 deneme modele ulaşamadı; varsayılan `erp_roles_1` kaldı. Açıklama amaçlı: modele ulaşanlarda %97,3'e karşı %93,5, `prose_text` 5 → 0. `llm_eval` artık altyapı hatasında yeniden dener ya da durur. Sıradaki: aynı istemi yeni bir protokolle (kurala altyapı hatası maddesi ekleyerek) 955–958'de ölç. Not: sıcaklık 0 metin düzeyinde tekrarlanabilir değil (46 uyarıda kabul/ret aynı, metin 14'ünde aynı).
4. **Arayüz.** Her birinin testi ve tarayıcı doğrulaması olsun:
   - ~~uyarı inceleme durumu~~ **yapıldı** (`erp_audit/triage.py`, veri klasöründe `erp_audit/triage.json`; CSV'de iki sütun). Yedeği ayrı: `/api/erp-audit/triage/export` ve `/triage/import` (önizleme, sonra yalnız ekleme; üzerine yazmaz). Genel yedek biçimine bilerek eklenmedi.
   - ~~tedarikçi bazlı risk görünümü~~ **yapıldı** (ilk 8 tedarikçi; tıklayınca süzer; arama kutusu).
   - ~~tarih ve tutar süzgeci~~ **yapıldı** (listede ve yazdırılabilir raporda),
   - ~~yazdırılabilir denetim raporu~~ **yapıldı** (`erp_audit/report.py`, `/runs/{id}/report.html`, süzgeçleri izler).
5. **Yeni anomali türleri.** (v4'te eklendi: eksik 22/d belgesi, `direct_documents`; v5'te: onaydan önce fiyat araştırması, `approval_research_sequence`.) Sıradakiler: Yalnız korpusta resmî dayanağı olanlar ve önce eğitim/geliştirme defterlerinde ölçülenler:
   - siparişten önce tarihli fatura,
   - siparişsiz faturaya ödeme,
   - aynı banka referansıyla iki ödeme,
   - ve benzerleri.

   Kural: hiçbir hükme bağlanamayan tür, mevzuat paketi olmadan "inceleme işareti" olarak gösterilir; hüküm uydurulmaz.
6. **Eşleştirici kalibrasyonu ve kararlılık.**
   - Defter-dışı F1 eğrisi düz; eşik 0,72 → 0,30 kaydı. Eşik seçimini kararlı kıl, ör. düz bölgenin ortası veya isabet tabanlı kural. Bunu yalnız eğitim defterlerinde yap; yeni kural belgeye ve yeni kör teste bağlanır.
   - Olasılıkları kalibre et ve güvenilirlik grafiğini çiz.
7. **Ölçek.** 60.000 faturalık bir defterle süre ve bellek ölçümü (`MAX_PAIRS` sınırı dahil). Bitti: belge tablosu.

## Çalışma biçimi

- Her değişiklikten sonra ilgili testleri ve web derlemesini çalıştır. Arayüz değişikliğini tarayıcıda doğrula.
- Sonuçları olduğu gibi raporla: başarısız test, düşen sayı, kaçırılan durum dahil.
- Belgeyi (`docs/ERP_AUDIT_2026-12-16.md`), README'yi, danışman rehberini ve gerekiyorsa ekran metnini güncel tut.
- Oturum sonunda neyin bittiğini, neyin doğrulanmadığını ve kullanıcının yerelde yapması gerekenleri (Ollama ile LLM ölçümü, `Durdur.cmd` → `Baslat.cmd`) kısa bir Türkçe özetle bildir.
