# Türkçe RAG araması ve yerel model kabulü · 1.20.1

1.20.1 Windows paketi teknik kabulü geçti. Ollama açıldıktan sonra temiz 1.20.0 dağıtımında yedi gerçek Gemma açıklaması alındı; son makbuz yaması hesaplama ve LLM politikalarını değiştirmedi. **Genel hedef sürüyor: seçili hükümlerin güncel tarih zinciri açık.** Yeni gözlemler, mevcut 1–3 Kasım doğrulama sınırlarını genişletmek için yeterli sayılmadı. Gerçek kurum başarımı ve bağımsız hukuk yeterliliği ölçülmüş değildir.

## Arama değişikliği ve ölçüm

24 Türkçe ifade, ilk puanlama öncesinde 16 geliştirme ve 8 ayrılmış sorgu olarak sabitlendi. Kaynaklardan üretilen hedefler bütün ilgili hükümleri kapsayan bağımsız hukuk etiketleri değildir. Geliştirmede görülen kusur, “doğrudan teminle yapılabilecek mal alımının parasal üst sınırı hangi tutar” sorgusunda limit kaynağının bulunamamasıydı. Yalnız kök adayı bunu gideremediği için seçilmedi. Son aday, geliştirme sonuçlarından sonra ve ayrılmış sonuçlardan önce donduruldu; ayrılmış grup yeni bir kör hukuk değerlendirmesi sayılmaz.

| Ölçüm | Önce | Türkçe alan ağırlıklı arama |
|---|---:|---:|
| Geliştirme hedef hit@3 | 15/16 | 16/16 |
| Geliştirme MRR@3 | 0.875000 | 0.895833 |
| Ayrılmış hedef hit@3 | 8/8 | 8/8 |
| Ayrılmış MRR@3 | 0.937500 | 0.937500 |
| Kapsam/tarih karşı örneği sızıntısı | 0/72 | 0/72 |

[Snowball Türkçe kökleyici](https://snowballstem.org/algorithms/turkish/stemmer.html), sınırlı sınır→limit eşlemesi ve ayrı alan puanları yalnız sıralamayı değiştirir. Başlık 3, özgün hüküm 1, kanun/madde adı 0.3 ağırlıklıdır; standart BM25F iddiası yoktur. Özgün alıntılar, kurum/işlem/tarih kapıları değiştirilmedi. Dondurulmuş kayıt RAG v1 korunurken yeni kayıt açıklamaları ayrı v2 politika ve makbuz taşır; süreç açıklaması v1 olarak kaldı. [Tam sorgu kanıtı ve başarısız aday](benchmarks/procurement_retrieval_challenge_v1/README.md).

## Gerçek model ve paket

Sentetik JSON/XLSX ana kayıtları ve ayrı geçmiş dosyaları gerçek ekrandan yüklendi. 30 öğrenme, 20 ayrı kalibrasyon süreciyle kural, süreç ve ML çıktıları hesaplandı. Görünür yedi inceleme satırına yedi kabul edilmiş model açıklaması yazıldı: beş kaynaklı, iki yalnız olgusal. Yedi satırın hepsi kesin anomali değildir; normal ve eksik kontrol durumları korunur. Modelin sayısal/atıf denetiminden geçmesi, anlam veya hukuk doğruluğunun bağımsız doğrulanması değildir.

Kayıt, yeniden açma, rapor, tam/kör insan dosyası, mobil ve başka depoya yedekten dönüş geçti. Yeniden inceleme geçmiş/kalibrasyonu koruyor, eski taslağı yeni hesaba kopyalamıyor. 2 MiB üzerindeki insan dosyası yedi özgün yanıtı koruyarak açıldı ve indirildi. İki görüş karşılaştırması sentetik puanlarla sınandı; gerçek uzman görüşü diye sunulmadı. [Yedi gerçek istek/yanıt ve tam kanıt](benchmarks/procurement_rag_v2_acceptance_v1/README.md).

Dar ücretsiz kod incelemesinde bağımsız kaynak araması indirmesinin normalleştirici dosya kimliğini taşımadığı görüldü. Kayıt LLM makbuzları bu kimliği zaten politika özetinde taşıyordu. 1.20.1'de bağımsız arama hizmeti de dosya kimliğini makbuza ekler; ekran ve açılış kontrolü beklenen kimliği zorunlu tutar. Eksik/değişmiş kimlik, makbuz yeniden özetlense de reddedilir. Dondurulmuş v2 model paketi değiştirilmedi. [İnceleme, yama ve temiz paket doğrulaması](benchmarks/procurement_rag_normalizer_receipt_v1/README.md).

[Windows 1.20.1 ZIP](../output/local-build/releases/Satinalma-1.20.1-20261107-rag2.zip): 400.471.670 bayt, 7.853 dosya. SHA-256: `10f50c4c98eb04b1a742ca8f50cf3fba3fef80905ba60b0f4db6103d403dd9f5`. Kendi Python 3.14.10 ortamıyla doğrulandı. Önceki yedi açıklamalı dosya ve 1.17 dosyası değişmeden açılıp raporlandı. Hesaplama/RAG politika kaynakları, normalleştirici, korpus ve tarihsel arşivler 1.20.0 ile aynı; Windows komut başlatıcılarının yalnız kurulum zaman alanları ve ilgili RECORD özetleri farklıdır. Bu yamada yeni model üretimi yapılmadı.

## Test kapsamı ve açık iş

Geniş taban koşusunda **1.559 test** geçti. İlk koşunun v7 kapsam bilgisini v6 bekleyen eski testi düzeltilip geniş koşu tekrar tamamlandı. Son bağımsız makbuz/açılış yaması geniş koşu sürerken geldiği için, o yamanın **53 ilgili testi**, ek **üç açılış/kimlik testi**, tarayıcı ve temiz paket kabulü ayrıca kaydedildi. Bu koşular örtüşür; sayıları toplanmaz ve tek nihai tam koşu iddiası yapılmaz. Araştırma/tekrar araçlarının ayrıca dokuz testi geçti. Arayüz derlemesi ve denetimi başarılı; üç mevcut Fast Refresh uyarısı duruyor. [Geniş koşunun özgün kayıtları](benchmarks/procurement_rag_v2_regression_20261107/README.md).

Altı resmî belgenin baytları ve 25 seçili alıntı tekrar eşleşti. 7 Kasım'ın 33423 sayılı ana dizini doğrulanmış HTTPS ile alındı. **2–7 Kasım ana ve varsa mükerrer yayınların tamamı doğrulanmış değildir; özellikle 3–6 Kasım ana dizinleri açıktır.** Aynı baytlar veya tek ana dizin bu boşluğu kapatmaz; korpus v7 ve seçili hüküm tarih sınırları korunur. 7 Kasım işleminde uygun kaynak getirilemediği açıkça belirtilir. [Özgün indirme makbuzları ve eksik zincir](benchmarks/procurement_source_refresh_v1/README.md).

Sonraki aşamada alternatif resmî katalog da denendi. Gerçek sorgu, bilinen bir 4 Kasım yayınına rağmen sıfır kayıt döndürdüğünden boş sonuç süreklilik kanıtı sayılmadı. 5018 madde ağacı açık hukuki yürürlük aralığı vermedi. Hatalı ve başarılı yanıtlar ayrı saklandı; korpus değiştirilmedi. [Erişim sınaması ve çevrimdışı denetimi](benchmarks/procurement_source_continuity_probe_v1/README.md).

Sonraki motor/korpus değişimi için 1.20.1 hesaplama kodu ve Snowballstemmer 3.1.1 saf Python/metadata/lisansı birlikte arşivlendi. Arşiv ve normalleştirici dosya kimlikleri doğrulandı. Uyumsuz yerel sürüm ve dış hızlandırıcı karşı örneğinde bulunan yükleme kusuru giderildi; son 44 ilgili test geçti. Yedi özgün açıklama yeni model çağrısı olmadan kayıt/rapor/yedek akışından aynı çıktı. Yeni tarihsel okuyucu sonraki dağıtım için hazırdır; yukarıdaki 1.20.1 Windows ZIP'i değiştirilmedi. [Arşiv ve tam tekrar kanıtı](benchmarks/procurement_rag_v2_history_v1/README.md).

Gerçek kullanıcı deposu ve kurulu kullanıcı sürümü değiştirilmedi. Deneme sunucuları kapatıldı; kullanıcının Ollama'sı durdurulmadı. [Devam planı](CONTINUATION_PLAN_2026-11-07.md) açık kaynak zincirini ve sonraki temiz paket kabulünü korur. Gerçek kurum veya uzman verisi yeniden istenmez ve uydurulmaz.
