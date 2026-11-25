# Doğrulama ve sunum V5 kanıtları

[Yöntem ve sonuç](../../RESEARCH_DESK_V5.md) · [Önceden sabit plan](../../RESEARCH_DESK_PROTOCOL_V5.md)
· [Hoca gösterimi](../../HOCA_GOSTERIM_V5.md).

- `error-analysis.json`: Beş kaynağın bütün değerlendirme hata dilimleri.
- `fresh-freeze.json` / `fresh-validation.json`: Üretimden önce model/eşik
  bağları, üç yeni ağın bütün sayıları ve türleri. Eski ağ tohumları kullanılmadı.
- `python.xml` / `frontend-summary.json`: 64 hedefli Python ve 71 arayüz
  testi; lint, tür kontrolü ve derleme başarılı.
- `source-browser.json`: Gerçek uygulamada bütün 19 örnek, beş hata
  tablosu, 60 oran hesabı, formun saklanması/kayıt ayrımı ve sahte uzman
  onayı üretilmemesi, indirmeler, hoca akışı ve 16 bölüm/genişlik denetimi.
- `external-workers.json`: Ücretsiz dış araştırma okuması tamamlandı ve
  ana oturumda doğrulandı. Arayüz yazma denemesi 240 saniyede değişiklik
  üretmeden zaman aşımına uğradı; başarılı uygulama sayılmadı. Arayüz ana
  oturumda tamamlandı. Ücretli modele geçilmedi.
- `raw-prediction-audit.json`: 300.000 kaydın etiketleri ve kaydedilmiş
  tahminlerinden hata/ölçüm yeniden hesabı; özgün eşikler, model dosyaları,
  kaynaklar ve Git'teki önceden sabit plan/araç özetleri eşleşti.
- `performance-regression.json`: Ana uygulamada beş eski modelin oranları,
  20 karar grubu, özgün kayıtlar ve kayıtlı model bilgileri yeni sürümde geçti.
- `user-data-preserved.json`: Gerçek yeniden açılış sonrası üç kullanıcı
  dosyası/yedi olayın bütün alanları aynı; içerikleri yayımlanmaz.
- `package-*.json`: 8.291 ZIP dosyası doğrulandı, güncel kaynakla 202
  çalışma/arayüz dosyası ve sabit araştırma kanıtı aynı.
- `portable-browser.json` / `portable-performance.json`: ZIP'ten çıkarılmış
  gerçek ortamda yeni dört bölüm ve eski iki raporun uygulama kabulü geçti.
- `completion.json`: Beş istenen işin bütün kanıtları birlikte doğrulandı;
  uzman onayı ve bağımsız gerçek şirket doğrulaması yapılmış sayılmadı.

Asıl üç yeni ağ, tahminler ve eski model ağırlıkları yerel `output`/`outputs`
dizinlerinde kalır. Dağıtım ve bu dizin kullanıcı veritabanı, yerel anahtar,
CatBoost ağırlığı veya lisansı doğrulanmamış ERPsim kayıtları içermez.
Uygulama kanıtı 19 örneğin izinli kaynaklarını ve iki yeni örneğin 74
katkısını taşır; insan değerlendirmeleri boş/bekliyor durumundadır.
