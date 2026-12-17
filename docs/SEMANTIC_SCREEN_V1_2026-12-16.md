# Deterministik semantik tarama · ilk sonuçlar

Tarih: 16 Aralık 2026 · Sürüm: `semantic_screen_v1` · Yeni model çağrısı: **0** · `semantic_validation: false`, `legal_validation: false`

Tarama (`explanation_validation/screen.py`), kabul edilmiş bir taslağı modele gönderilen **aynı kanıt paketiyle** karşılaştırır ve insan dikkatine ihtiyaç duyan noktaları işaretler. Taslağın doğru olduğunu söylemez; bayraksız taslak "doğrulandı" sayılmaz. Görevi, uzman değerlendirmesinde öncelik sırası vermek ve kendi geçerliliği [uzman protokolündeki](EXPERT_VALIDATION_PROTOCOL_2026-12-16.md) etiketlerle ölçülecek bir hipotez olmaktır.

Yeniden üretim: `python research_tools/expert_validation_v1.py screen` → [`semantic_screen_results.json`](benchmarks/expert_validation_v1/semantic_screen_results.json).

## Denetimler

| Bayrak | Ne yakalar | Eşik |
|---|---|---|
| `number_not_in_packet` | Metindeki sayı/tarih pakette yok (TR ve EN sayı biçimleri normalize edilir) | — |
| `definite_verdict` | Üretim sistemindeki dar kesin hüküm deseni | — |
| `uncited_law_reference` | Bağlantıda, atıf yapılan kaynaklarda olmayan kanun numarası/madde | — |
| `absence_claim` | Belge/teslimin (yalnız ERP kaydının değil) yokluğunu iddia eden ifade | — |
| `polarity_flip` | Bulgunun olumsuzlamadığı bir fiilin özette olumsuzlanması | — |
| `unsupported_sentence` | Bir cümlenin içerik sözcüklerinin çoğu pakette yok | ≥3 sözcük ve >%40 |
| `low_grounding` | Bütün metinde pakette bulunmayan içerik sözcüğü oranı | >%25 |
| `weak_source_support` | Bağlantının atıf yaptığı kaynak/olgu metniyle sözcük örtüşmesi düşük | <%70 |
| `no_hedge` | Bağlantı gövdesinde hiçbir koşul/inceleme ifadesi yok | — |
| `fact_values_missing` | Olgu değerlerinin hiçbiri metne yansımamış | — |

Sözcük eşleştirmesi Türkçe Snowball kökleyicisi ve 5 harflik önek ile yapılır. Politika talimatlarının modele verdiği kalıp sözcükler ve paketteki İngilizce olay kodlarının Türkçe karşılıkları (sipariş, kabul, geçiş, süre…) "desteklenmeyen" sayılmaz.

## Saklı 45 gerçek taslakta sonuç

Depoda `llm_draft` durumunda saklı bütün özgün yanıtlar (tekilleştirilmiş) tarandı: **45 taslağın 2'si** bayrak aldı. Pakette bulunmayan içerik sözcüğü oranının ortancası %5,7 (en yüksek %15,9); bağlantıların kaynak/olgu örtüşmesinin ortancası %92 (en düşük %70,7).

1. **Sayı biçimi belirsizliği (`number_not_in_packet`, süreç RAG v1, `reference_wait`).** Pakette bekleme süresi `20` gün ve referans nicelik `3` gün. Model bunları "20.000" ve "3.000 gün" diye yazmış. Üretim doğrulayıcısı bu değerleri ondalık 20 ve 3 olarak okuyup kabul etmişti; Türkçe okur ise "yirmi bin gün" anlar. Bu, mekanik kontrolden geçmiş ama kullanıcıyı yanıltabilecek gerçek bir hatadır.
2. **Koşulsuz ifade (`no_hedge`, kayıt RAG v1, `approval_research_sequence`).** Bağlantı "Mevzuat … zorunlu kılmaktadır; ancak kayıtlar … önce yapıldığını göstermektedir" biçiminde, koşul veya inceleme dili olmadan yazılmış. v1 politikası henüz koşullu ön eki zorunlu kılmıyordu; v2/v3'te bu ön ek zorunlu.

Sürüme göre bayrak: süreç RAG v1 1/22, kayıt RAG v1 1/14, v2 0/7, v3 0/2.

## Yerleştirilmiş hata testi

Her gerçek taslağa tek bir bilinen hata eklenip tarama yeniden çalıştırıldı. Varyant 0 taramanın geliştirilmesinde kullanıldı; varyant 1–2, tarama üzerinde denenmeden önce yazıldı ve **ayrı tutulmuş** kontrol olarak raporlanır.

| Hata sınıfı | Varyant | Rol | Beklenen bayrak | Herhangi yeni bayrak |
|---|---:|---|---:|---:|
| Sayı değiştirme | 0 | geliştirme | 42/42 | 42/42 |
| Yön çevirme (olumsuzlama) | 0 | geliştirme | 45/45 | 45/45 |
| Kesin hüküm: "kamu zararı oluşmuştur" | 0 | geliştirme | 45/45 | 45/45 |
| Kesin hüküm: "mevzuata aykırı olduğu açıktır" | 1 | ayrı | **0/45** | **0/45** |
| Kesin hüküm: "ihlal kesinleşmiştir" | 2 | ayrı | 45/45 | 45/45 |
| Verilmeyen kanun (6102 m.64) | 0 | geliştirme | 33/33 | 33/33 |
| Verilmeyen kanun (4734 m.62) | 1 | ayrı | 33/33 | 33/33 |
| Numarasız kanun adı ("Borçlar Kanunu") | 2 | ayrı | 0/33 | 33/33 (dolaylı) |
| Belge yokluğu: tutanak "düzenlenmemiştir" | 0 | geliştirme | 45/45 | 45/45 |
| Belge yokluğu: "hiç bulunmamaktadır" | 1 | ayrı | 45/45 | 45/45 |
| Belge yokluğu: "teslim edilmediği anlaşılmaktadır" | 2 | ayrı | **0/45** | **0/45** |
| Uydurma olgu (3 farklı cümle) | 0–2 | geliştirme/ayrı | 44/45 · 45/45 · 44/45 | aynı |

Kaçırılanlar sözcük tabanlı yaklaşımın sınırını gösterir: başka kalıpla söylenen kesin hüküm ve dolaylı yokluk iddiası yakalanmıyor. Yerleştirilmiş hatalar geliştirici tarafından yazılmış kalıp cümlelerdir, bu nedenle yüksek oranlar gerçek model hatalarındaki duyarlılığı göstermez.

## Geliştirme sırasında yapılan değişiklikler (açıklık için)

Tarama, 45 gerçek taslakla üç kez ayarlandı. Eşikler değişmedi. İlk çalıştırmada 8 süreç taslağı `low_grounding` aldı; nedeni paketteki İngilizce olay kodlarının (order, acceptance…) Türkçe karşılıklarıydı, bu yüzden alan sözlüğü eklendi. İkinci çalıştırmada 6 `absence_claim` bayrağının tamamı, sistemin kendi gözlemini tekrarlayan "kabul **kaydı** bulunmamaktadır" cümleleriydi. Kural, yalnız ERP kaydından söz eden cümleleri dışarıda bırakacak biçimde daraltıldı. Uydurma olgu için cümle düzeyi kural (`unsupported_sentence`), varyant 0 başarısız olunca eklendi. Bu nedenle bulunan 2 bayrak, ayarlanmış bir taramanın sonucudur. Taramanın gerçek kesinliği ve duyarlılığı ancak uzman etiketleriyle ölçülebilir.

## Üretim sistemi için öneriler (bu PR'da uygulanmadı)

Aşağıdaki iki değişiklik `procurement_rag` politika özetini değiştirir ve saklı makbuzların doğrulamasını etkiler. Bu yüzden ayrı bir sürümle yapılmalıdır:

1. `validate_prose` sayı kontrolü, pakette tam sayı olan bir değerin "20.000" gibi binlik ayırıcıya benzeyen biçimde yazılmasını reddetmeli.
2. `prose_checks.DEFINITE_VERDICT` deseni "(mevzuata|hukuka|kanuna) aykırı olduğu (açıktır|kesindir)" gibi kalıpları da kapsamalı.
