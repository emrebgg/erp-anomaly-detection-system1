# Bulut oturumu istemi · gerçek veride ERP/satın alma anomali doğrulaması ve mevzuat gerekçesi

Bu dosyanın "İstem" bölümünün tamamını Claude Projects / Claude Code on the web oturumuna ilk mesaj olarak yapıştırın.
Depo: `https://github.com/emrebgg/erp-anomaly-detection-system1` · dal: `main`.
Önceki devam istemi (`docs/NEXT_SESSION_PROMPT.md`) mimari ve değişmez kuralların ayrıntısını verir; bu istem onu **öncelik sırasıyla** tamamlar ve değiştirmez.

---

## İstem

Bir yüksek lisans tezinin yazılımı üzerinde çalışıyorsun. Hedef iki parçalı ve ikisi de **gerçek veriyle** kanıtlanmalı:

1. ERP / satın alma kayıtlarında anomalileri **yüksek doğrulukla** bulmak (isabet ve yakalama; sentetik veri dışında).
2. Her uyarı için **mevzuata uygun, tarihli, kaynağı gösterilmiş** LLM gerekçesi üretmek ve bunun doğruluğunu **bağımsız** bir kaynakla ölçmek.

Kullanıcı Türkçe konuşur: ekran metni, belge ve özetler Türkçe. Kod ve commit mesajları İngilizce olabilir.

### 0. Çalışma ilkeleri (zorunlu)

Oturumda `Skill` aracı varsa şu becerileri çağır; yoksa aşağıdaki ilkeleri doğrudan uygula.

- **karpathy-guidelines**
  - Kodlamadan önce varsayımını yaz; belirsizse en basit okumayı seç ve belirt.
  - En az kod; istenmeyen özellik yok; tek kullanımlık soyutlama yok.
  - Cerrahi değişiklik: yalnız gereken satırlara dokun, komşu kodu "iyileştirme".
  - Her iş için doğrulanabilir ölçüt yaz ("bitti" = çalışan test/komut çıktısı) ve ölçüt tutana kadar döngüye gir.
- **caveman** (yalnız iç not, ara ilerleme, commit gövdesi ve dosya-içi geçici notlar için; kullanıcıya giden Türkçe özet ve belgeler tam cümleyle yazılır). Amaç belirteç tasarrufu; teknik doğruluk kısalmaz.
- **systematic-debugging**: hata/test kırığında önce nedeni kanıtla, sonra düzelt. **test-driven-development**: yeni davranış için önce başarısız test.
- **verification-before-completion**: "geçti" demeden önce komutu çalıştır, çıktıyı oku. Çalıştırılamayanı "doğrulanmadı" diye yaz.
- **requesting-code-review / caveman-review**: her büyük PR'dan önce kendi diff'ini incele. **brainstorming** yalnız gerçek bir tasarım ikilemi varsa.
- Bağımsız işleri paralel alt oturumlara/alt ajanlara böl; aynı dosyaya iki yazıcı gönderme. Çıktılarını kanıt say, doğrula.

### 1. Önce oku (sırayla)

1. `docs/NEXT_SESSION_PROMPT.md` (mimari, **değişmez kurallar**, bulut notları).
2. `docs/ERP_AUDIT_2026-12-16.md` (protokol, tüm sonuçlar, §9 ve sonrası açık sınırlar).
3. `docs/DEGERLENDIRME_2026-12-17.md` (bu istemi doğuran eksik listesi).
4. Bellek notları gibi davranan kayıtlar: `docs/benchmarks/erp_audit_v1/*protocol*.md` (önceden kayıtlı kurallar).

### 2. Değişmez kurallar (kısa; ayrıntı NEXT_SESSION_PROMPT'ta)

- Dokunma: `procurement_legal/engine.py`, `legal_connections.py`, `corpus.py`, `corpus_v7/**`, `procurement_rag/rationales_v3.py` ve V3 doğrulayıcı. Yeni kaynak yalnız `erp_audit/corpus_supplement` desenindeki **ayrı, özet-sabitli** ekle.
- **Mevzuat uydurma yok.** Her hüküm resmî kaynaktan (Resmî Gazete, kik.gov.tr, mevzuat.gov.tr, sayistay.gov.tr, gib.gov.tr) gelir; URL, alınma tarihi, SHA-256 kaydedilir. Alınamıyorsa dur ve yaz.
- **Kilitli/kör test:** kullanılmış tohumlara (101–108, 501–502, 901–906, 911–916, 921–926, 931–936, 941–948, 951–954) bakıp ayar yapma. Her değişiklik yeni, **koşudan önce commit'lenmiş** protokol + yeni tohum (ör. 961–966 tespit için, 971–974 LLM için). Eski sonuçlar silinmez.
- **Gerçek veride etiket yoksa isabet iddiası yok.** Etiketli ölçüm ile etiketsiz uyarı oranı asla aynı tabloda karıştırılmaz.
- Dürüstlük bayrakları kalır: `legal_validation: false`, `semantic_validation: false` (uzman değerlendirmesi yapılana kadar), "inceleme adayıdır, hukuki karar değildir".
- Commit/push, kullanıcı bu istemde yetki verdiği için yeni dal + PR olarak yapılabilir; **main'e doğrudan push yok**, PR'ı merge etme. Gizli bilgi ve kullanıcının kişisel verisi dış servise gitmez.

### 3. Bulut kısıtları

Ollama yok → LLM üretimi ve `erp_audit.llm_eval` bulutta koşmaz; kodu ve protokolü hazırla, yerelde çalıştırılacak tek komutu yaz. `resmigazete.gov.tr` tarayıcı dışı istemciyi reddeder; figshare erişilemeyebilir (BPI 2019 için 4TU aynasını dene: `data.4tu.nl`). Her erişim denemesinin sonucunu (başarı/hata) `docs/` altında kayda geçir; erişilemeyen kaynağı varsayımla doldurma.

### 4. İş listesi (öncelik sırasıyla; her birinin "bitti" ölçütü var)

**A. Gerçek etiketli veri kaynağı bul ve ölç (en yüksek öncelik).** Bugüne kadar yüksek isabet yalnız geliştiricinin yazdığı etiketli sentetik defterde ölçüldü. Önce `docs/DATASET_RESEARCH*.md` dosyalarını oku (tekrar araştırma yapma), sonra aşağıdaki adayları erişilebilirlik, lisans ve **bağımsız etiket** açısından değerlendir ve en uygun 1–2 tanesinde ölç:

- Satın alma/ihale açık verisi ve bağımsız denetim sonuçları: Prozorro (Ukrayna; denetim izleme ihlalleri), Opentender/DIGIWHIST ve TED (kırmızı bayrak göstergeleri; **bunlar vekil etikettir**, açıkça öyle yaz), Kolombiya SECOP II ve Meksika CompraNet yaptırım/ihlal kayıtları.
- Gerçek ERP olay günlükleri: BPI 2019 (etiketsiz; yalnız uyarı oranı + elle denetlenen örnek), BPI 2018 (tarım ödemeleri, ceza = gerçek sonuç etiketi) varsa.
- Her aday için tablo: kaynak URL, lisans, alınma tarihi, SHA-256, satır sayısı, etiketin kim tarafından/nasıl üretildiği, Türk mevzuatına uygunluğu.
- Etiketli kaynak bulunursa: `docs/benchmarks/<ad>_v1/` altında **koşudan önce** protokol commit'i, zaman-sıralı ayrım, eşik yalnız eğitim kısmından, **tek** test koşusu, P/R/F1 ve güven aralığı (bootstrap). Bulunamazsa bunu kanıtlarıyla yaz; uydurma etiket üretme.
- Bitti: kaynak karşılaştırma tablosu + seçilen kaynakta ya ölçüm ya da "etiketli gerçek kaynak yoktur" kanıtı.

**B. Mevzuat gerekçesi için bağımsız ölçüt: gerçek denetim bulguları.** LLM gerekçesinin hukuki doğruluğu hiç uzman tarafından değerlendirilmedi. Sayıştay (özellikle 8. Daire hastane/üniversite doğrudan temin, parçalı alım, fazla ödeme bulguları) ve Kamu İhale Kurulu kararları gerçek, kurum tarafından yazılmış "olay → ihlal edilen hüküm" çiftleridir.

- En az 40 resmî bulguyu seç (URL + tarih + özet kaydı). Her biri için olay özetini yapılandırılmış girdiye çevir, **sistemin bağladığı hüküm kümesini** çalıştır (LLM'siz: motor + V3 paketi), ve resmî bulgunun atıf yaptığı maddeyle karşılaştır: hüküm isabeti (precision/recall), eksik ve fazla atıf.
- Hangi türlerde (mükerrer fatura, fazla ödeme, 22/d, bölünmüş alım…) sistemin atfı resmî gerekçeyle örtüşüyor, hangilerinde örtüşmüyor: tablo.
- LLM adımı bulutta koşmaz; yerelde koşturulacak hazır komutu ve yargıçsız ölçütleri (`prose_audit`, `prose_lint`, atıf denetimi) hazırla.
- `docs/EXPERT_VALIDATION_PROTOCOL_2026-12-16.md` ve `explanation_validation/` altyapısını kullan; uzman bulunana kadar `expert_evaluation_performed: false` kalır.
- Bitti: karşılaştırma tablosu, kaçırılan/fazla atıfların listesi, `docs/` bölümü, testler.

**C. Gerçek dağılıma dayanıklılık (sentetik → gerçek kayması).** Gerçek veride (A'dan) yalnız etiketsiz çalışsa bile şunları ölç: uyarı oranı, tedarikçi/tutar dağılımı sentetik defterle karşılaştırması, çöküp çökmediği, ölçek/zaman. Yanlış alarm kaynaklarını elle denetlenen **en az 100 uyarılık rastgele örnekle** sınıflandır (gerçek anomali / belge eksikliği / meşru süreç / belirsiz) ve eşik veya kural önerilerini **yeni kör teste** bağla (uygulama bu oturumda yapılmaz, öneri yazılır).

**D. Kalan teknik borç (küçük; A–C bittikten sonra).**
- `erp_audit/prose_lint.py` ve `erp_audit/prose_audit.py` iki ayrı metin denetçisi; çakışmaları belgele, birleştirme önerisini yaz, V3'e dokunma.
- Eşleştirici eşiği: 0,30 (arg-max) ile 0,72 (isabet ≥ %97) arasındaki karar; yeni ön kayıtlı kör testi tasarla (koşma).
- Karşılaştırma 4 (`llm_prompt_protocol_4.md`, 955–958) yerelde Ollama ile koşulacak; kodun eşleştirme hatası yoksa dokunma.
- Windows/CI: tam paket Linux'ta geçiyor mu? Başarısızlıkları listele; D:\tez_data gerektirenleri atlanmış say.

### 5. Çıktı biçimi

- Her iş için ayrı dal ve PR; PR gövdesi: ne ölçüldü, hangi protokol commit'i, sayılar (kaçırılanlar dahil), doğrulanmayanlar, kullanıcının yerelde yapacakları.
- Başarısız test, düşen sayı, erişilemeyen kaynak olduğu gibi raporlanır. "Yüksek doğruluk" ancak ön kayıtlı, gerçek veri ve bağımsız etiketle söylenir.
- Oturum sonunda: bitenler, ölçülemeyenler (neden), kullanıcının yerel komutları (Ollama ile LLM koşusu, `Baslat.cmd`), tek paragraf Türkçe özet.
