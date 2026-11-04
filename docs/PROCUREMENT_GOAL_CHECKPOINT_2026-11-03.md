# Satın alma hedefi: 1.7.1 sonrası çalışma noktası

**Güncel devam noktası 4 Kasım:** 1.8.0 yayımlandı. Bu belge 1.7.1 tarihli geçmiş kaydıdır. [Yeni çalışma noktası](PROCUREMENT_GOAL_CHECKPOINT_2026-11-04.md) ve [yıllık alım raporu](PROCUREMENT_ANNUAL_BUDGET_V1.md) kullanılmalıdır.

Hedef aktiftir; bütün satın alma işlemlerinde sorunsuzluk veya bağımsız hukuk doğruluğu ilan edilmedi. Kullanıcı belirli ERP/HBYS yerine genel Excel/JSON akışını seçmiştir. Gerçek kurum dosyası varsayılmamalı, sentetik kapasite kayıtları bağımsız hukuki vakalar sayılmamalıdır.

## Çalışan ve dağıtılan sürüm

- Ana uygulama: `http://127.0.0.1:8780`, 1.7.1. Kurulum `output/goal-relationship-audit/verified release 1.7.1/satinalma-inceleme-windows-x64-1.7.1`; kullanıcı deposu `C:/Users/EMRE/SatinalmaInceleme`.
- ZIP: `output/releases/2026-11-03/satinalma-inceleme-windows-x64-1.7.1.zip`; 4.771 dosya, SHA-256 `a20ec911fe26aca611b00e137345ebd049e06bbd02db4a61e51c5867b22ffb8a`.
- Paket kurulum özeti: `5ac59c14140b07503bcaf4157eeb5296e2c13f09bc5e9c59d51bab9f1266323c`. Çalışma alanında dağıtılmayan üç araştırma dosyası olduğundan tüm çalışma alanının kurulum özeti farklıdır; dağıtılan 212 dosyanın bayt eşliği doğrulanmıştır.
- Güncel motor: `71a22e43cd03488c4a4cc2f7fd61c02fd577a635916ab65b7dd926c320d2e1aa`; V6 kaynak dizini özeti `56464ba06d7bf2adba7aec9ba0d2e57e9bcd0ac9955cb63061886fa0b41f2c5f`.
- Önceki V6 motoru `b5d089b8a64504db62ea567167453f115096804fd4838ecdd441fff35536c489`, `procurement_desktop/history/application-1.7.0.zip` üzerinden korunur. Arşiv özeti `acf09f62cc5ac4b54d2404e3e4ac469e4578029c7b3fad09b3dc4e27425a3342`; 142 dosya / 17.881.900 açılmış bayt. V4/V5 arşivleri de korunur.
- Grup seçimi politika özeti: `914231163d05c78b1ddd46e9309af3142157623c067b5d9e0030fc9d530d5b15`. Bu dosyayı veya donmuş alan çekirdeklerini değiştirmek saklanan kayıtların doğrulamasını etkiler; önceki politika/motor için arşiv veya açık uyumluluk yolu gerekir.

## Tamamlanan doğrulama

1.7.1'de başka bir alıcı kurumun ortak banka referansıyla kalem kabul incelemesini bozması yeniden üretildi ve düzeltildi. Aynı/bilinmeyen kurum belirsizliği korunur. 758 satın alma testi (`tests/test_procurement*.py`) geçti; önceki 751 kümesiyle aynı dosya kümesi varsayılmaz. Son pakette beş arayüz karşı örneği, kayıt/rapor ve mobil görünüm geçti. Gerçek yerel model düzeltilen bulguda bir POST ile Yönetmelik dayanağını seçti (96,83 saniye); olgu ve seçimi kayıtta, raporda ve arayüzde korundu. Eski üç motorun 13 gerçek test incelemesi, dört modülün toplu seçimleri dahil değişmeden açıldı; geri yükleme geçmişine bir yeni olay eklenmesi doğrulandı. Kullanıcı deposundaki bir kaydın bütün alanları ve eski raporu 1.7.1 geçişinde korundu.

Güncel kanıtlar `output/goal-relationship-audit/evidence-index.json` ve [kurum ayrımı raporundadır](PROCUREMENT_BUYER_ISOLATION_2026-11-03.md). Önceki 1.7.0 kapasite ölçümü (200 sentetik bulgu/19 POST) kendi sürümüne ait kalır; [grup seçimi raporu](PROCUREMENT_BATCH_REASONING_V1.md) doğal hataları da açıklar. Önceki deney etiketleri veya saklanan eski sonuçlar değiştirilmedi.

## Yerel model ve ortam

Ana Ollama hizmeti `http://127.0.0.1:11434`; model `qwen3.5:9b-q8_0`, özet `441ec31e4d2aedceb97dd834b036db104d943fbe3dbc1e5c8ac95eeaa9141c77`. Önceki Windows/CUDA ilk yükleme hatası ve kaynak baskısına kalıcı çözüm doğrulanmış değildir. Önceki hizmet yeniden başlatma işlemi otomatik güvenlik denetimince reddedildi; ayrı EAGER denemesi hazır olma zaman aşımıyla sonuçlandı. 1.7.1'de tek model koşusu başarılı oldu; ortam/sürücü ayarı değiştirilmedi. Geçici 8791 test hizmeti ve önceki bütün test hizmetleri kapatıldı. Ana uygulama ile ana Ollama açık bırakıldı. Başarısız ayar denemelerini tekrar etmeden önce yeni ve somut gerekçe gerekir.

## Devam ederken öncelikler

1. [Gereksinim matrisindeki](PROCUREMENT_GOAL_REQUIREMENTS_2026-11-03.md) açıkları esas al. Kurum verisi ve bağımsız anomali/hukuk değerlendirmesi olmadan gerçek başarı oranı üretme. Kamu kararlarından eksik ERP tarih/tutarlarını doldurarak gerçek test türetme.
2. Kapsam genişletilecekse tek bir somut kontrol ailesi seç; önce resmî hüküm, yürürlük zinciri, gerekli veri alanları ve karşı örnekleri belirle. Mevcut hükümleri veya bütün kanunu sırf yeni gün geldi diye yeniden doğrulanmış ilan etme.
3. Gerçek kurum dosyası olmadan yapılabilecek bağımsız veri/kaynak çalışmalarına ilerle; aynı geliştirici örneklerinde tekrar koşarak bağımsız doğruluk iddiasını artırma. Öğrenilmiş araştırma modellerinin ayrı uygulamada olduğuna dikkat et.
4. Kullanıcı veritabanını araştırma girdileriyle doldurma. Değişiklikten önce mevcut sürümü, kaydedilmiş kayıtları ve çalışma alanındaki önceden var olan değişiklikleri koru.

Ücretsiz OpenCode işçisinde son görev `9197fe819cc04a5a95c75ec46035704b` kota hatasıyla hiç araç çalıştıramadan tamamlanamadı; bu başarılı inceleme sayılmadı, ücretli modele geçilmedi. Yeni delegasyon gerekiyorsa kullanıcı AGENTS.md kurallarını ve köprü kayıtlarını izleyerek her işi gerçekten topla/doğrula.
