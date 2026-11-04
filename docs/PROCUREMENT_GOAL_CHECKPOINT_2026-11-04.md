# Satın alma hedefi · 1.8.0 sonrası çalışma noktası

**Güncel sürüm 1.9.0:** Bu belge 1.8.0 sonrasının geçmiş kaydıdır. [Yeni devam noktası](PROCUREMENT_GOAL_CHECKPOINT_2026-11-04_V190.md) ve [yerel insan değerlendirmesi raporu](PROCUREMENT_LOCAL_REVIEW_V1.md) kullanılmalıdır.

Hedef aktiftir. Kullanıcı belirli ERP/HBYS yerine **genel Excel/JSON** akışını seçti. Gerçek kurum dosyası, geliştiriciden bağımsız anomali etiketleri ve bağımsız mevzuat/gerekçe doğrulaması henüz yoktur. Geliştirici testlerini ve yerel modelin mekanik kabulünü bu doğrulamanın yerine geçirme.

## Çalışan sürüm ve sabit kimlikler

- Ana uygulama `http://127.0.0.1:8780`, 1.8.0; yeni ekran `/yillik-alim-siniri`. Kullanıcı deposu `C:/Users/EMRE/SatinalmaInceleme`; bir kayıt, aynı sonuç/not/geçmiş ve revision=1.
- Çalışan kurulum `output/goal-budget-cap-audit/verified final 1.8.0/satinalma-inceleme-windows-x64-1.8.0`.
- **Son ZIP** `output/releases/2026-11-04/final/satinalma-inceleme-windows-x64-1.8.0.zip`; SHA-256 `aaec008f81ce6866aa3cf08d2e6fc34c4c041cf0aff97ed8874d13214a6bfccd`; 4.788 dosya / 108.695.885 bayt. Aynı gün üretilen üst klasördeki ilk ZIP ve `verified release 1.8.0` ilk adaydır; son dağıtım olarak kullanma.
- Son kurulum özeti `c1cb76460fd0352ce2380ecbdfd40cd24969050815a5856716ad30d290244b19`.
- Yeni motor `67c9521cba8478b8b5eb3f9f1b2e50eb2a0bfc24095e42e32571d59e8cd213f5`; ana V6 kaynak dizini `56464ba06d7bf2adba7aec9ba0d2e57e9bcd0ac9955cb63061886fa0b41f2c5f` değişmedi.
- Yeni `procurement_budget` kaynak dizini `61fe82beff68ca866b4ee584b3bc81491715845d7e05c514b8f2b0b266c33079`: 6 belge / 18 seçili parça; yalnız bu seçili hükümler Nov4'e yenilendi. Ana korpusun tarihlerini genişletme.
- Eski toplu seçim politikası `914231163d05c78b1ddd46e9309af3142157623c067b5d9e0030fc9d530d5b15` değişmedi. Yeni bütçe politikası ayrı `procurement_budget/runtime.py`, SHA-256 `46c121eda106f18b447dbfd78ddbe8e3ed96581cbfea9b6d153bf4981e44dd9e`.

## Tamamlanan çalışma

Yıllık alım kontrolü; bütçe sahibi/yıl/tür ayrımı, Tebliğ 4/5–6, tarihli standart limitler, tam yıllık kayıt ve gider tekilliği, uygun Kurul görüşü, aynı gün sıra belirsizliği ve geçmiş adayın sonraki kararla silinmemesini kapsar. Sınırlar, veri alanları ve resmî kaynak zinciri [ayrıntılı raporda](PROCUREMENT_ANNUAL_BUDGET_V1.md). Yılbaşından eksik geçmişe limit/uygunluk tahmin edilmez.

835 satın alma testi 675,44 saniyede geçti. Sonradan yalnız ekran yükleme durumu ve kullanım metni değişti; bütün Python baytlarının aynı olduğu doğrulandı. Son derleme ve ekran denetimi geçti; ortak üç UI dosyasındaki eski Fast Refresh uyarıları kalır. Son ZIP temiz klasöre manifestle açıldı; 231 kaynak/ekran dosyası çalışma alanıyla eşleşti. Kullanıcı verisi paketlenmedi.

Son pakette yedi gerçek Edge karşı örneği, Excel/JSON, hatalı dosyada eski girdinin temizlenmesi, taslak, kaynaklar, kaydetme/rapor/yeniden açma, açık/koyu mobil görünüm ve gerçek yerel model geçti. Model tek POST'ta aynı sentetik yıllık durumun iki tarih kesiti için Tebliğ dayanağı seçti. Bunlar bağımsız hukuki vakalar değildir.

V4/V5/V6 ve 1.7.1 motorlarının 14 test incelemesi sonuç/notları değiştirilmeden geri yüklendi; beklenen yeni restore olayı eklendi. Son pakette dört motor yönlendirmesi tekrar geçti. Kullanıcı kopyasının geçişinde mevcut bir kaydın bütün saklanan alanları ve raporu korundu. Test kayıtları yalnız ayrı deneme deposundadır.

1.7.1 arşivi `procurement_desktop/history/application-1.7.1.zip`, SHA-256 `6e1d0c62247c69f187c82fb019d80f90f32072b6f9e597c1f771e1ac63f5382e`, motor `71a22e43cd03488c4a4cc2f7fd61c02fd577a635916ab65b7dd926c320d2e1aa` + V6 korpus çiftini korur. Önceki üç arşiv de kalır. Kimliği genişleten yeni `analysis_identity.py` dosyasına dikkat et: alan modülü değişiklikleri artık motoru değiştirir. Sonuçlar veya eski deney etiketleri sessizce güncellenmemeli.

## Ortam ve devam önceliği

Ana Ollama 11434'te; model `qwen3.5:9b-q8_0`, özet `441ec31e4d2aedceb97dd834b036db104d943fbe3dbc1e5c8ac95eeaa9141c77`. Bu devamda hizmet çalışmıyordu; normal hizmet gizli başlatıldı ve gerçek çağrılar geçti. Sürücü/kalıcı ortam ayarı değiştirilmedi. Önceki CUDA yükleme sorununa kalıcı çözüm iddia edilmez. 8792/8793 deneme uygulamaları iş sonunda kendi başlatıcılarıyla kapatılır; 8780 ve 11434 açık kalır. Durumu `cleanup.json` kaydından doğrula.

Ücretsiz DeepSeek'in iki yeni görevi 150/180 saniyede değerlendirme çıktısı vermeden zaman aşımına uğradı. Köprü süreç ağaçlarını durdurdu; görevler toplandı, ücretli yedek kullanılmadı. Bunları başarılı bağımsız inceleme sayma. Detay `free-worker-results.json`.

Kanıtlar `output/goal-budget-cap-audit/evidence-index.json`; geniş test, kaynak yenileme, başarısız denemeler, gerçek model, son paket, tarihî kayıtlar ve kullanıcı geçişi burada ilişkilidir. Kullanıcı yedekleri yerel denetim izidir; dağıtıma ekleme.

Sonraki işte [gereksinim matrisindeki](PROCUREMENT_GOAL_REQUIREMENTS_2026-11-03.md) açıkları esas al. Bütün satın alma aşamalarının veya bağımsız hukuk doğruluğunun tamamlandığını ilan etme. Yeni kontrol gerekiyorsa önce resmî hüküm/yürürlük, veri gereksinimi ve karşı örnekleri sınırla. Gerçek kurum kabulü için gizlenmiş kamu kararlarındaki tarih/tutarları doldurarak ERP verisi üretme. Öğrenilmiş anomali modelleri araştırma uygulamasında ayrıdır; bu yerel ekranda genel öğrenilmiş model iddiası yoktur.
