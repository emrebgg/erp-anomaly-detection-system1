# Satın alma gerekçesi için yerel model ve EVREN karşılaştırması

**Sonraki uygulama geçişi:** Aşağıdaki karşılaştırma kaydı özgün haliyle korunur. Daha sonra Gemma, [1.12.0 kullanıcı sürümüne alındı](PROCUREMENT_GEMMA_V3_2026-11-05.md); bu yeni sürümün denetimleri ve gerçek çağrıları ayrı değerlendirildi.

5 Kasım 2026. Donanım: Ryzen 9 5900X, 12 çekirdek/24 iş parçacığı, 31,9 GB RAM, RTX 5070 Ti, 16.303 MiB GPU belleği; sürücü 617.14. Bu çalışma mevcut 1.11.1 uygulamasının modelini veya kullanıcının kayıtlarını yükseltmez.

**Karar:** Bu bilgisayarda denenen yapılandırmalar içinde verimli yerel kullanım adayı **`gemma4:12b-it-q4_K_M` + Ollama 0.40.14**. Ağırlık kuruldu; model yüklüyken beş çağrının medyanı **2,391 saniye**, ortak biçim/kaynak denetimi **6/6**. Bu, altı örnekteki çalışma gözlemidir; en iyi Türk hukuk modeli veya hukuki yeterlilik onayı değildir. [Resmî model kaydı](https://ollama.com/library/gemma4:12b-it-q4_K_M), [ölçülmüş aday profili](benchmarks/procurement_model_selection_20261105_profile.json).

| Yapılandırma | Biçim/kaynak denetimi | Süre medyanı |
|---|---:|---:|
| Yerel Qwen 3.5 9B Q8 · 0.31.2 | 5/6 | 3,391 sn |
| Yerel Qwen 3.5 9B Q8 · 0.40.14 | 2/6 | 3,547 sn |
| Yerel Gemma 4 12B Q4 · 0.40.14 | 6/6 | 2,391 sn |
| Yerel Qwen 3.8 27B Q4 · 0.40.14 | 6/6 | 33,919 sn |
| EVREN DeepSeek V4.1 Flash · çevrimdışı ad denetimi | 5/6 | 30,444 sn |
| EVREN GLM 5.3 · çevrimdışı ad denetimi | 2/6 | 24,969 sn |
| EVREN Qwen 3.8 Flash Next · çevrimdışı ad denetimi | 5/6 | 6,814 sn |

Yerel süreler ilk çağrı dışındaki beş denemeyi içerir. İlk çağrılar sırayla 23,261 / 101,857 / 76,941 / 64,423 saniyedir; yükleme ve ilk çalışma maliyeti ayrıca korunur. EVREN süreleri altı denemenin tamamını, GLM'deki 120 saniyelik süre aşımı ve HTTP 503 başarısızlığını da içerir. Bu tablo yanıtların hukuki doğruluk oranı değildir.

Toplam **42 gerçek üretim denemesi / 40 sağlayıcı yanıtı** kaydedildi. Model indirme, kaynak hazırlığı, sahte test yanıtı, belleği boşaltma ve çevrimdışı yeniden denetim bu sayılara eklenmedi. EVREN'in 16 tamamlanmış yanıtında tutulan kredi sıfırdı; iki başarısız denemenin eksik kullanım bilgisi ayrı tutuldu. [Bütünlük denetimli sonuç özeti](benchmarks/procurement_model_selection_20261105.json).

Büyük Qwen bu donanımda yaklaşık 4,9 çıktı tokeni/saniye üretti; Gemma'nın ilk çağrı sonrasındaki medyanı 115,1 idi. İki modelin yanıtları ve üretim mekanizmaları farklıdır; oran saf mimari kıyası olarak sunulmaz. Büyük modelde ana bellek kullanımı ve yaklaşık 15,9 GB toplam GPU doluluğu gözlendi. Gemma örneğinde toplam GPU kullanımı yaklaşık 12,1 GB'dı; bu değerler masaüstü ve diğer süreçleri de içerir. MTP kullanan çalışma ortamının `/api/ps` değeri tek başına toplam model belleği kabul edilmedi.

Mevcut modelin aynı altı isteği ve ağırlık özeti iki çalışma ortamında birebir aynıydı; yanıtlar ve denetim sonuçları değişti. Bu nedenle çalışan uygulama kendiliğinden yeni modele veya yeni Ollama sürümüne geçirilmedi. Deney sunucusu iş bitiminde durduruldu, GPU belleği bırakıldı; iki yeni aday ağırlık kurulu kaldı.

Hibrit araştırma için yerelde Gemma, gerektiğinde EVREN DeepSeek ikinci görüşü değerlendirilebilir. Bu çalışma canlı uygulamaya bulut düğmesi veya otomatik yönlendirme eklemez. Özellikle tıbbi bent ve ödenek ifadeleri için insan denetimi gereksinimi sürer.

## Ölçülen görev

Altı geliştirme örneği kullanıldı: fazla ödeme, hastanede 22/f ürün/gerekçe uyuşmazlığı, ihale bildirim süresi, sözleşme iş artışı, yıllık ödenek sınırı ve yalnız fatura kimliği bağlamı. Gerçek uygulama API'si geçici ayrı klasörde şablon sağlayıcıyla çalıştırıldı. Model çağrılarına yalnız bu sentetik olgu ve kaynak paketleri girdi.

Girdiler resmî hüküm parçaları yanında geliştiricinin koşullu uygulama açıklamasını da içeriyor. Ölçüm **kaynağa bağlı yeniden yazım** denemesidir; ham mevzuattan bağımsız hukuki akıl yürütme veya yeni bir anomali dedektörü ölçümü değildir. Örnekler daha önce görüldü; model seçimi için bağımsız test kümesi değiller.

İstem, bağlam ve çıktı denetimi sabit; sıcaklık sıfır, tohum 2209, yerel bağlam 16.384, çıktı bütçesi 1.200 token. Her yapılandırmada örnek başına tek deneme var. Tekrar, çıktı onarımı veya başarısız yanıtı başarılı örnekle değiştirme yok. Yerelde mevcut JSON dilbilgisi, EVREN'de JSON nesnesi modu kullanıldı. Bu fark nedeniyle sonuç bir çalışma yapılandırması karşılaştırmasıdır.

## Sürüm ve plan değişikliği

İlk aşama kurulu Ollama 0.31.2 ile başladı. Qwen 3.8 indirmesi daha yeni sürüm gerektirdiği için reddedildi. [Resmî Ollama 0.40.14 sürümü](https://github.com/ollama/ollama/releases/tag/v0.40.14) ayrı klasöre indirildi; ZIP'in yayıncı SHA-256 değeri doğrulandı: `65d68cade6cf6375f398b518224f8c8a15e062387f38cf477abfc848de7e7e29`. Deney sunucusu yalnız `127.0.0.1:11436` adresinde açıldı; mevcut `11434` hizmeti değiştirilmedi. Yerel adaylar bu ikinci ortamda yeniden kilitlenen planla çalıştırıldı.

EVREN ilk yanıtlarında sağlayıcı önekli model adı döndürdü. İlk plan bunları eşleşmez saydığı için reddetti. Bu sonuçlar değiştirilmedi. Daha sonra yalnız üç açık eşleme tanımlandı: `deepseek-v4.1-flash → deepseek/deepseek-v4.1-flash`, `glm-5.3 → zai/glm-5.3-fp8`, `qwen3.8-flash-next → qwen/qwen3.8-flash-next`. Hem yanıtın model adı hem kullanım kaydındaki yönlendirme bu eşlemeye uymalı. Bilinmeyen ada geçiş kabul edilmiyor.

EVREN sütunları, saklanan yanıtların bu ad eşlemesiyle **sonradan çevrimdışı yeniden denetlenmesini** ifade eder. Yeni yanıt üretilmedi; özgün başarısızlıklar başarıyla değiştirilmedi. İlk plan tamamlanmış tek ve değişmez bir karşılaştırma olarak sunulmaz; iki aşamanın kilitleri ve bütün ham kayıtları ayrı tutulur.

## Ölçümün yorumu

Biçim/kaynak denetimini geçmek metnin hukuken doğru olduğu anlamına gelmez. Denetim olgu ve kaynak bağını, tamamlanmayı, tek dayanağı ve dar metin kurallarını kontrol eder. Kimlik bağlamındaki doğru bir olumsuz cümle bile yasak sözcük nedeniyle reddedilebildi; bu sonuç hukuki yanlışlık olarak yeniden adlandırılmadı.

Model adları gizlenip sırası sabit tohumla karıştırılan metinler ücretsiz DeepSeek ve Antigravity Gemini işçilerine bölündü. Bu, her metin için bir işçi geçişidir; iki değerlendiricinin aynı metinde uzlaşması veya bağımsız hukukçu görüşü değildir. Ana ajan somut itirazları kaynak paketiyle karşılaştırdı. İlk tarama 22 tamamlanmış metni, ikinci tarama yeni ortamın 12 metnini kapsadı.

Son büyük adayın altı metni de ayrı, model adı gizlenmiş pakette tarandı; toplam 40 tamamlanmış yanıtın her biri bir işçi geçişi aldı. İşçi yorumları otomatik doğru sayılmadı: sözleşme örneği mal alımı olduğu için yapım işlerinin açıklamaya alınmaması başlı başına hata kabul edilmedi. Aynı borcun doğrulandığını varsayma ve doğrulanmamış Kurul görüşünü bulunmayan kayıt gibi anlatma itirazları ayrı değerlendirme notları olarak korundu.

Doğrulanan örnekler arasında eski modelin tıbbi bent koşulunu ters kurması, kaynakta bulunmayan “ortalama ödenek” eklemesi ve yeni çalışma ortamında ihale süresini yanlış anlatması bulunuyor. EVREN Qwen de tıbbi bentte inceleme şüphesini alıma olumlu dayanağa çevirdi. Gemma'daki “ödenek oranının yüzde onluk sınırı” ifadesi ana ajan tarafından ayrıca belirsiz bulundu; ödenek tutarı ile oranı açık ayırmıyor. Bu taramadan hukuki başarı yüzdesi hesaplanmadı.

Qwen 3.8'in sözleşme gerekçesi 600 karakter sınırında “artışın s” diye yarım kaldı; sağlayıcı `done=true` ve `done_reason=stop` bildirdiği için mevcut mekanik denetimi geçti. Tam JSON ile tamamlanmış anlam aynı ölçüt değildir. Bazı modeller rakam yerine yazıyla sayı da üretti; rakam karakteri denetimi bütün isteme uyumu kanıtlamaz.

## Tekrar üretim ve sınırlar

Araçlar: [deney yürütücüsü](../research_tools/procurement_model_selection.py), [bütünlük ve raporlama aracı](../research_tools/report_procurement_model_selection.py), [11 odak test](../tests/test_procurement_model_selection.py). Testler geçti; canlı model yanıtlarını taklit eden kontroller model başarısı sayılmaz. Plan/bağlam/istek özetleri, dondurulan yürütücü ve politika kaynakları, tamamlanma ve model kimliği, her gerçek denemenin yanıtı ve gecikmesi yerel `output/local-model-selection-20261105/` altında saklanır. Raporlayıcı değiştirilmiş planı, kaynak arşivini veya istek özetini reddeder; yapılmayan çağrıyı başarı saymaz.

Anahtar kaynağa, isteğin gövdesine veya yayımlanan özete yazılmadı. Fiyat ve mevcut kullanım onayı her EVREN çağrısından önce kontrol edildi; ücretli veya `auto` modele geçiş yok. Başarısız çağrının eksik kullanım bilgisi sıfır ücret kanıtı sayılmaz. Bulut modelinin kendi ağırlık özeti erişilebilir olmadığı için kesin aynı sunucu sürümüyle gelecekte tekrar üretim garantisi yok.

Bağlı işçi denemelerinin başarısızlıkları da ayrı tutuldu: ilk geniş DeepSeek araştırması adım sınırında kısmi kaldı; ilk Gemini araştırması boş son yanıt verdi; ayrı kod incelemesi süre aşımına uğradı. Bunlar tamamlanmış inceleme sayılmadı. Sonraki dar kapsamlı tasarım ve metin taramaları gerçek tamamlanmış yanıtlarla değerlendirildi; ücretli modele geçilmedi.

Yerel modele ait iki yeni ağırlık bilgisayarda kurulu kalır. Bu küçük karşılaştırma bütün modeller arasındaki en iyi Türk hukuk modelini belirlemez. Gerçek kurum dosyasında tespit başarımı ve bağımsız gerekçe yeterliliği ölçümü halen açık: [hedef gereksinimleri](PROCUREMENT_GOAL_REQUIREMENTS_2026-11-03.md). Genel Excel/JSON tercihi ve önceki gerçek veri/uzman erişimi yokluğu korunur.
