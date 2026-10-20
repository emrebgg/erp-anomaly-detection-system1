# Yeni veri setlerinin kullanılabilirliği — 20 Ekim 2026

İki öncelikli kaynağın **gerçek dosyaları** açıldı. FinRCA için çalıştırılabilir karşılaştırma ve vaka açıklama ekranı eklendi; Avrupa ihale kaynağında büyük Rdata dosyası bağımsız olarak sayıldı. Diğer adaylarda 19 Ekim ön incelemesini, bugün tamamlanmış bir model deneyi gibi sunmuyoruz.

## Karar

| Kaynak | Erişim ve etiket | Karar |
|---|---|---|
| [FinRCA-AI-Bench](https://github.com/PratikGhawate/FinRCA-AI-Bench) | Sabit Git sürümünden 228 dosya / 37.943.555 bayt indirildi; Git blob SHA1 ve SHA256 kontrolü. 14 operasyonel tablo, 2.250 etiketli sentetik vaka. Depoda MIT lisansı. | **Şimdi kullanılabilir:** fatura–sipariş–ödeme–muhasebe–banka ilişkilerinde türü belli mutabakat hataları. Dar görev: başlangıç kaydı verilmiş vakayı sınıflandırma. |
| [Public procurement cartels](https://zenodo.org/records/17595875) | 51.604.665 bayt Rdata, yayıncı MD5 eşleşti. Bağımsız okuma: **3.861.477 ham kayıt**, 18.807 etiketli / 3.842.670 etiketsiz, 7 ülke, 73 kartel grubu. CC-BY-NC-3.0 kaynak metaverisi. | **Araştırma için kullanılabilir:** gerçek satın alma kayıtlarında kartel dönemi taraması. Yayıncı filtreleri/özellikleri ve grup ayırması ayrıca yeniden kurulmalı. Bu tur model eğitilmedi. |
| [BPS sağlık satın almaları](https://dadosabertos.saude.gov.br/dataset/bps) | 19 Ekim dosya incelemesi: 2025 için 29.338 satın alma satırı. Anomali etiketi yok; birim/paket karşılaştırması ve lisans metaverisi eksik. | Etiketsiz inceleme kuyruğu için aday. Precision/recall karşılaştırmasına hazır değil. |
| [Brezilya kamu satın alma ağı](https://zenodo.org/records/17859755) | 19 Ekim arşiv incelemesi: 799.554 sözleşme / 18.788 tedarikçi / 468 yaptırım işareti. Yaptırım, her işlemin hileli olduğu anlamına gelmez. | Tarih/grup denetiminden sonra pozitif–etiketsiz sıralama adayı. İşaretsizleri normal sayan hile sınıflandırması uygun değil. |
| [DataCo V5](https://data.mendeley.com/datasets/8gx2fvg2k6/5) | 19 Ekim özgün dosya kontrolü: 180.519 kalem / 65.752 sipariş; 1.488 siparişte `SUSPECTED_FRAUD` iş akışı durumu. | Satışa yakın, fakat **şüphe durumu** tahmini. Kesinleşmiş hile etiketi değildir; sonuç sonrası sevkiyat/ödeme alanları ve aynı sipariş kalemlerinin bölümlere karışması önlenmeli. |

## Avrupa verisinde neyi doğruladık?

Dosyadaki nesne `df_full`, 22 sütun. Ham okuma sonrası `is_cartel=True` **8.045**, `False` **10.762**, eksik **3.842.670**. Bu sayılar ülkeye göre kazanan teklif vb. yayıncı filtrelerinden **önceki satır sayılarıdır**; hepsine bağımsız ihale/sözleşme denmez.

Etiketli satırlar: İspanya 7.860, Letonya 3.308, Macaristan 3.203, Fransa 1.797, İsveç 1.788, Portekiz 512, Bulgaristan 339. Etiket semantiği, kartel üyesi şirketin belgelenmiş kartel dönemi ve kartel sonrası dönemidir. Her pozitif kaydın tek başına yargıyla hileli bulunmuş olduğu iddia edilmez. Etiketsiz milyonları negatif örnek yaparak yüksek accuracy üretmeyeceğiz.

`rdata==1.1.0` ile okundu; yayıncının R kodu çalıştırılmadı. R `Date` / tibble sınıfları için ayrıştırıcı uyarıları kaydedildi. Sayım bu tarih alanlarını model girdisi yapmaz; tarih dönüşümleri eğitimden önce ayrıca doğrulanmalı. [Sayım kanıtı](docs/research/2026-10-20/cartel_source_audit.json) dosya özetini, sütunları, ülke ve etiket sayımlarını içerir.

Tam veri ve yalnız etiketli satırlar ayrıca yerel Parquet önbelleğine alındı; yeniden okunan değerler ve türler kaynakla birebir karşılaştırıldı. Böylece sonraki deney Rdata'yı yeniden ayrıştırmak zorunda değil. [Önbellek dosya özetleri](docs/research/2026-10-20/cartel_cache_manifest.json); ham satırlar Git'e eklenmedi.

Sonraki gerçek-veri deneyi: yayıncının kazanan teklif filtreleri ve ekran göstergelerini yeniden kurmak; şirket–yıl/kartel/ülke ayırmalarını eşleştirmek; aynı eğitim/test ve aynı metrikte yayıncı temel modelini çalıştırmak. Eksik değer, kategorik toplulaştırma ve geçmiş özelliklerini eğitim dışında öğrenme riski açıkça denetlenmeli. Bu adımlar tamamlanmadan makaleyi geçtiğimiz söylenmez.

## FinRCA'da önemli sınırlar

- 14 tablonun şeması ve bütün birincil anahtarları yerelde denetlendi; yinelenen anahtar yok. Kaynakta 8.147 fatura, 6.200 ödeme, 5.000 sipariş, 6.263 banka işlemi var.
- Vaka kimlikleri bölümler arasında ayrı, fakat bozulmuş kayıtlardaki bazı **doğrudan satıcılar ortak**. Eğitim–test 12, eğitim–doğrulama 15 satıcı. Bu, enjeksiyon öncesi kaynak grup tanımıyla aynı kontrol değildir.
- Önceden sabitlenen ek görünüm, eğitim/doğrulamayla ortak doğrudan satıcıları ve satıcısı doğrudan çözülemeyen vakaları dışarıda tutar: 349 test / 158 challenge vakası. Tam ilişki ağı bağımsızlığı anlamına gelmez.
- Geçmiş veri tabanı bir bütün olarak verilir; ödeme öncesi/çevrimiçi tahmin ve tüm defteri tarayarak vaka keşfi ölçülmez. Başlangıç kayıt türü rota bilgisi de 147 yayıncı girdisinden biridir.
- Model girdileri temiz veri, cevap anahtarı, hata türü, kanıt etiketleri veya mutasyon günlüğü kullanmaz. Soruların içindeki cevaplar rota yükleyicisinde atılır. Yayıncı girdi denetimi soruların kökenini onaylamaz; bu sınır ayrıca açıklanır.
- Yerel sonuç, aynı 147 girdide 22 adaylı yayıncı ML aramasına karşı dört CatBoost adayının kontrollü karşılaştırmasıdır. Yayıncının toplu raporu önceden görüldü. Bireysel yerel test etiketleri seçimden ve bütün tahminlerin kilitlenmesinden sonra değerlendirilir.

[Deney, açıklamalar ve tekrarlama](docs/FINRCA_COMPARISON.md). Ekran: `/karsilastirmalar` → “Fatura–ödeme mutabakatı · FinRCA”. Bu veri başarısı gerçek şirket, mevzuat ihlali veya bütün ERP anomalilerinin bulunması iddiasına dönüştürülmez.

## Ücretsiz işçiler ve doğrulama

Resmî [OpenCode model listesi](https://dev.opencode.ai/v2/docs/console/models/) ve canlı CLI'da `opencode/minimax-m3.1-flash-free` ile `opencode/deepseek-v4.1-flash-free` doğrulandı. MiniMax ücretsiz sürümüyle görev gerçekten tamamlandı; ana Codex modeli veya genel OpenCode ayarı değiştirilmedi. DeepSeek'in sağlayıcı içi derleme numarasına ilişkin ek doğrulama yapılmadı.

- DeepSeek `77a1c7f7c1c7407b8e3da84d9477ff1f`: 19 Ekim araştırma özeti/şema kanıtı incelemesi; tamamlandı, raporlanan maliyet 0.
- MiniMax `68f20add818c43a2a2d19edd9bb7485e`: Avrupa kartel README/öncelik kaydı incelemesi; 86 saniyede tamamlandı, raporlanan maliyet 0. Statik MCP listesinde yeni kimlik bulunmadığından belgelenmiş Python köprüsünde yalnız işlem ömrü boyunca doğrulanmış ücretsiz kimlik eklendi. Genel yapılandırma değişmedi.
- DeepSeek `df7f0f96e6f94a378cb01cd5d0443c0c`: yalnız dört **halka açık**, sabit sürümlü GitHub dosyasından girdi denetimi; tamamlandı, raporlanan maliyet 0. Rota bilgisi, geçmiş görünümü ve ortak varlık sınırları bağımsız olarak işaretlendi ve ana ajan tarafından kontrol edildi.

Ek yerel kaynak inceleme talebi otomatik onay sistemi tarafından özel kod aktarımı endişesiyle reddedildi. Bu çağrı tamamlanmış iş sayılmadı; sonraki görev yalnız halka açık GitHub URL'leriyle sınırlandı ve başarıyla tamamlandı. İlk MiniMax işine farklı MCP sürecinden yapılan durum sorgusu yanlış bir kesilme kaydı oluşturdu; asıl Python köprü süreci çalışmaya devam etti ve kendi `get_subagent` çağrısıyla başarıyla toplandı. İşçi görüşleri, tek başına veri uygunluğu onayı değildir.
