# ERP Satın Alma Süreçlerinde Mevzuat Destekli Anomali Analizi · işlevsel kabul

7 Kasım 2026 · 1.18.0. Kabul, kullanıcının [son genel özetindeki](PROJECT_SCOPE.md) çalışan karar destek uygulamasını kapsar. Gerçek kurum başarımı ve bağımsız hukuki yeterlilik ayrıca ölçülmelidir; bu belge bu ölçümleri yapılmış saymaz.

| İstenen sonuç | Mevcut uygulama ve doğrudan kanıt | Durum |
|---|---|---|
| Proje başlığı | `web/src/lib/thesis.ts` içindeki başlık; proje/araştırma ekranları ve kapsam belgesi | Karşılandı |
| Satın alma kayıtlarının analize hazırlanması | JSON/XLSX aktarımı; tarih, tutar, benzersiz kimlik, açık kayıt durumları ve ilişkilerin doğrulanması. Eksik durum sessizce tamamlanmaz. Yerel uygulama/aktarım testleri ve gerçek tarayıcıdan örnek inceleme | Karşılandı |
| ML ve kurallarla olağan dışı işlemlerin aranması | Mevcut kayıt kuralları; 1.17 yerel Isolation Forest, ayrı geçmiş öğrenme/kalibrasyon; yöntem etiketli ortak bulgu listesi. Sentetik uzun/tekrarlı süreç model eşiğini aşıyor; puan ihlal etiketi veya olasılık yapılmıyor | Karşılandı; gerçek kurum doğruluğu ölçülmedi |
| Süreç sırası, tekrar ve bekleme | Bağlı ERP olaylarının gün grupları, olay sayıları, komşu grup beklemeleri, bildirilen ilk-aşama kuralları. Aynı gün ve çoklu kabul/ödeme belirsizliği korunuyor. Süreç testleri ve gerçek CPU/Edge akışı | Karşılandı |
| Bulguların kayıt ve hesaplarla saklanması | Temel bulgu olguları; süreç olaylarının özgün kayıtları, hesaplar, model parametreleri/matris/ağaç kimlikleri, geçmiş girdi, kaynaklar ve ham LLM makbuzları. Kaydetme, yeniden açma, rapor ve yedek geri yükleme karşılaştırmaları | Karşılandı |
| RAG ile ilgili seçili mevzuat metinlerinin getirilmesi | Sorguya bağlı BM25; özgün resmî metin parçaları, kurum/işlem/tarih kapıları, bütün tarihler için ortak hüküm sürümü. Ana kayıt RAG ve süreçte sınırlı m.33/1 yönlendirmesi; başka dayanağı olmayan sinyale keyfî madde eklenmiyor | Karşılandı; bütün mevzuatı kapsama veya bağımsız getirim başarımı iddiası yok |
| LLM'nin kanıt ve mevzuatla analiz/gerekçe hazırlaması | Gerçek Gemma/Ollama istek ve ham yanıtları. Ana kayıt akışı ile süreçte olgusal ve koşullu kaynaklı açıklamalar; izinli olgu/kaynak atıfları. Son süreç politikasında üç gerçek üretim ve ekranda aynı metnin gösterimi | Karşılandı; metnin anlamı bağımsız hukuk onayı değil |
| Yeterli bilgi yokluğunun açıkça belirtilmesi | Kapsam/tarih/dayanak eksikliğinde hukuki bağlantı üretilmiyor; süreçte yalnız olgusal açıklama durumu açık. Boyut aşımı çağrısız çekimserlik; model yokluğu ve geçersiz yanıt ayrı başarısızlık. Bütün açık sorular görünür | Karşılandı |
| Anomalinin ihlal sayılmaması | `legal_verdict=not_determined`; model/rapor/ekran sınırlamaları, koşullu bağlantı başlangıcı, sayısal ve atıf denetimi. Hukuki dayanağı olmayan süreç taslağında bağlantılar zorunlu boş | Karşılandı |
| Her değişikliğin commitlenmesi | Başlık/kapsam `df72820`; RAG `22b6f6a`, `c37e0fa`, `88c06d0`; süreç/ML `c4b1216`, `dbb6f75`; rapor `66502b4`; süreç LLM/RAG `2d235ba`; bu kabul ve kanıtlar ayrı dokümantasyon commit'inde | Son çalışma ağacı kontrolüyle doğrulanır |

## İncelenen çalışma kanıtları

- [RAG getirim](PROCUREMENT_RAG_RETRIEVAL_2026-11-06.md), [ana kayıt LLM/RAG](PROCUREMENT_RAG_RATIONALES_2026-11-06.md), [süreç ve ML](PROCUREMENT_PROCESS_REVIEW_2026-11-06.md), [süreç LLM/RAG](PROCUREMENT_PROCESS_RAG_2026-11-07.md).
- Son süreç politikasında 19 odak test ve 22 arayüz sözleşmesi geçti. Önceki geniş koşuda 123 ilgili test geçti; son politika için tek bir geniş koşu diye sunulmuyor. Eski model taslaklarının 27 alan/sürüm fikstüründeki 318 kontrolü ayrıca geçti.
- Gerçek Edge akışında ML, bekleme ve süreç kuralı taslakları; indirme, kaydetme/yeniden açma, rapor, tam/kör insan değerlendirmesi ve 390 piksel görünümü doğrulandı. Üç başarılı taslağın ikisi yalnız olgusal, biri koşullu kaynaklıdır.
- [Yedi gerçek çağrının 27 dosyalık kanıtı](benchmarks/procurement_process_rag_v1/README.md), ilk sayısal hatayı da içerir. Çevrimdışı denetim paketleri yeniden kurar; başarısız yanıtı başarıya dönüştürmez. Bu koşular hukuk/kurum doğruluğu oranı değildir.
- [Windows x64 paketi](benchmarks/procurement_process_release_v1/README.md) kendi Python ortamında ve ZIP'ten yeni çıkarılmış kopyada doğrulandı. Model hesabı geliştirme makbuzuyla, yeni yedek ve 1.17 kayıtları özgün içerikle eşleşti. Arşivin manifesti ve SHA-256 değeri kontrol edildi.

## Açık ölçüm ve kullanım sınırları

Gerçek kurumda yanlış alarm/kaçırma oranı, bütün mevzuat kapsaması, bağımsız getirim değerlendirmesi, model anlatısının anlam doğruluğu ve bağımsız hukuk yeterliliği doğrulanmadı. Bunlar başarılı kabul edilmiş sonuçlar olarak raporlanamaz. Kurumun kapsamı, kaydın tamlığı, fiilî işlem ve asıl belge doğrulaması kullanıcı/uzman incelemesi gerektirir. Gözlenen korelasyon veya sıra, gerçek nedenin kanıtı değildir.

Uygulama tek bilgisayar içindir. Desteklenen kayıt boyutu, tarih aralığı, seçili hükümler, model bağımlılığı ve dışa aktarım sınırları korunur. Kaynak yokluğu, mevzuatta hiç hüküm bulunmadığı anlamına gelmez. Windows paketi hazırdır; mevcut kullanıcı kurulumu bu kabul sırasında değiştirilmedi. Gelecekte bu sınırları genişletmek ayrı veri, kaynak ve kabul kanıtı gerektirir.
