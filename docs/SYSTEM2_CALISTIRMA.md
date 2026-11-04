# System 2 · yerel ve ücretsiz LLM deneyi

**V2 güncellemesi:** İlişkisel kanıt getirme, yöntem kartı RAG'i, hesaplanmış olgular ve kaynaklı Türkçe açıklama uygulanmıştır. Güncel komutlar ve sınırlar [V2 uygulama belgesinde](system2_v2/UYGULAMA_VE_DOGRULAMA.md). Bu dosyadaki diğer komutlar önceki V1 pilotunu tekrar üretir.

28 Ekim 2026. Yeni `payables_system2` paketi, önceki System 1 deneylerini değiştirmeden çalışır. Fatura ve ödeme sayfasının başında ayrı bir sonuç bölümü vardır. Sayfayı açmak LLM çağrısı başlatmaz.

## Deney düzeni

```mermaid
flowchart LR
  A[Operasyonel kayıtlar] --> B[System 1 · dondurulmuş ML]
  A --> C[Sınırlı kaynak kanıtı]
  C --> D[Yerel veya ücretsiz API LLM]
  D --> E[Şema ve kayıt atfı kontrolü]
  B --> F[Önceden belirlenen seçici birleşim]
  E --> F
  F --> G[Kararları kilitle]
  G --> H[Kaynak bazında precision ve recall]
  T[Ayrı tutulan gerçek etiketler] --> H
```

- Dondurulmuş V3 ML, ortak operasyonel kanıtı kullanan LLM ve seçici ML + LLM aynı örneklemde karşılaştırılır.
- LLM; ML skoru/tahmini, gerçek etiket veya üretici cevabı görmez. Her kaydın aynı kanıt paketi iki modele de verilir.
- İlk pilot 100 kayıt: SynB2B 45, FinRCA 55. Kaynak, ağ ve model skor bölgesine göre etiketten bağımsız örneklenmiştir. Düşük skor ve alarm olmayan kayıtlar da vardır.
- ML karşılaştırması eğitim tohumu 11'in kararlarıdır; V3'ün üç tohum ortalamasıyla karıştırılmaz.
- Örneklem sonuçları doğrudan sayımdır. Ters seçim olasılıklarıyla hesaplanan evren oranları ayrıca **tahmin** olarak gösterilir; tam evrende LLM çalıştırıldığı ileri sürülmez.
- Hata veya çekimserlikte birleşik karar ML'yi korur. Yalnız LLM sütununda bunlar hedef alarmı yok sayılır; kayıtlar değerlendirme paydasından çıkarılmaz.
- Atıf kontrolü kimliğin sağlanan kayıtlarda bulunmasını sınar; anlamsal/hukuki doğruluk veya eksiksiz kanıt getirme doğrulanmış değildir.
- Önceden görülen V3 testleri kullanıldığı için pilot keşifseldir. Yeni doğrulama ayrı plan ve veri gerektirir.

## Çalıştırma

Proje kökünden çalıştırın. Anahtarı komut satırına yazmayın; `--key-file` yalnız mevcut dosyanın yolunu alır. Yerel Ollama servisi gerektiğinde ayrı terminalde `ollama serve` ile başlatılır.

```powershell
# Kurulum/ücretsiz erişim kontrolü:
.\.venv\Scripts\python.exe -m payables_system2.pipeline probe --provider ollama --model 'qwen3.5:9b-q8_0'
.\.venv\Scripts\python.exe -m payables_system2.pipeline probe --provider evren --model deepseek-v4.1-flash --key-file 'C:\Users\EMRE\Desktop\evrenkey.txt'

# Her yeni protokol için benzersiz deney adı:
.\.venv\Scripts\python.exe -m payables_system2.pipeline prepare --run-id yeni-pilot --size 100

# Aynı örneklemde ayrı sağlayıcılar:
.\.venv\Scripts\python.exe -m payables_system2.pipeline run --run-id yeni-pilot --provider ollama --model 'qwen3.5:9b-q8_0'
.\.venv\Scripts\python.exe -m payables_system2.pipeline run --run-id yeni-pilot --provider evren --model deepseek-v4.1-flash --key-file 'C:\Users\EMRE\Desktop\evrenkey.txt'

# Yanıtlar kilitlendikten sonra değerlendir:
.\.venv\Scripts\python.exe -m payables_system2.pipeline evaluate --run-id yeni-pilot --provider ollama --model 'qwen3.5:9b-q8_0'
.\.venv\Scripts\python.exe -m payables_system2.pipeline evaluate --run-id yeni-pilot --provider evren --model deepseek-v4.1-flash

# Ölçülen raporu yerel araştırma ekranına kaydet:
.\.venv\Scripts\python.exe -m payables_system2.pipeline publish --run-id yeni-pilot --provider ollama --model 'qwen3.5:9b-q8_0'
.\.venv\Scripts\python.exe -m payables_system2.pipeline publish --run-id yeni-pilot --provider evren --model deepseek-v4.1-flash
```

Değerlendirme ve yayımlama ağ çağrısı yapmaz; anahtar gerekmez. `publish` yalnız projenin yerel sonuç dizinine kayıt yapar; internete site veya TÜBİTAK başvurusu göndermez.

## Kayıtlar ve hata davranışı

`outputs/payables_system2_v1/<deney>/` planı, cevap içermeyen girdileri, örnekleme manifestini ve sağlayıcı yanıtlarını saklar. Her yanıt hemen kaydedilir; kesilen çalıştırma aynı ayarlarla devam ettirildiğinde tamamlanmış çağrılar tekrar gönderilmez. Başarısız çağrı da gözlemdir ve kendiliğinden yeniden denenmez.

İstem, kod, şema veya girdiler değişirse eski plan reddedilir; yeni deney gerekir. `.running` aynı sağlayıcı dizininde ikinci süreci engeller. Zorla durdurulmuş bir süreçten kalan bu dosya, yalnız sürecin durduğu doğrulandıktan sonra kaldırılmalıdır.

Yanıt ve değerlendirme kilitleri yerel bütünlük kontrolleridir; dış kurum körlemesi değildir. EVREN modeli sabit kimlikle çağrılır; `auto` ve ücretli yedek yoktur. Sıfır fiyat doğrulanamazsa çağrı yapılmaz. Ücretsiz dönem değişebilir; yerel model ayrı seçenektir.

## Belgeler

- [Başvuru taslağı](tubitak2209/BASVURU_TASLAGI_2026.md)
- [Hazırlık listesi](tubitak2209/HAZIRLIK_LISTESI.md)
- [Önceki System 1 kanıt sözleşmesi](SYSTEM1_SYSTEM2_CONTRACT.md)
- [EVREN API](https://evren.ssyz.org.tr/llm/models)
- [Ollama API](https://docs.ollama.com/api/chat)

