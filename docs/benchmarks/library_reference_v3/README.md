# V3 referans ve gerekçe kabulü

11 Kasım 2026. [Yöntem, sonuçlar ve sınırlar](../../LIBRARY_REFERENCE_V3_2026-11-11.md).

`output/research/library-reference-v3/` altındaki tam çalışma çıktıları
yereldir. Bu dizin küçük, denetlenebilir özetleri ve gerçek seçili kayıt
makbuzlarını tutar. Sonuçsuz ücretsiz işçi çalışması başarılı inceleme
sayılmaz; denetçi önerileri kod ve testlerle ayrıca doğrulanır.

- `diagnostic.json`, `development.json`: etiket körü öğrenme tanısı ve ayrı doğrulama.
- `evaluation-comparison.json`: eski/yeni kararların bütün TP/FP/FN/TN ve oranları.
- `sensitivity-acceptance.json`: beş kaynakta 2.597 aday; model ağırlığı, eşik,
  skor ve kararın açıklama hesabıyla değişmediğinin gerçek API karşılaştırması.
- `*-example.json`: özgün kayıt, gerçek bulgu ve ölçülmüş alan duyarlılığı.
- `source-browser-acceptance.json`: beş öğrenilmiş kaynak, dört genişlik ve
  iki gerçek model üretiminin tarayıcı kabulü.
- `*-actual-model.json`: ham gerçek istek/yanıt; `*-offline-model-failure.json`
  kapanmış yerel hizmetten alınan başarısız denemeyi de korur.
- `portable-comparison.json`: iki değişen kaynaktaki 118.807 kaydın bütün
  satırları, duyarlılıkları, eşikleri ve metrikleri kaynak kurulumla aynı.

AB örneğinde ülke kodunun değiştirilmesi puanı güçlü etkiler. Bu, ülkenin
usulsüzlük gerekçesi olduğunu göstermez; modelin kaynak/kohort farklarına
duyarlı olabileceğini görünür yapar. AP gerilemesiyle birlikte korunur.

Son dış kabul: V8 Windows ZIP'inin 8.208 dosyası doğrulandı. Kaynak
kurulumda iki kütüphane ve bir BPI; temiz V8 kurulumunda iki kütüphane
olmak üzere beş gerçek model üretimi geçti. Kaynak ve taşınabilir
kurulumlar yeniden açıldığında ham son makbuzlar aynı; yeni üretim yok.
`package-*.json`, `source-reopen.json`, `final-source-receipts.json`,
`bpi-reopen.json`, `portable-*.json` bu son kabulü kaydeder.

Model duyarlılığı, modelin tepkisini ölçer; kesin neden veya hukuk
doğruluğu değildir. Gerçek yerel model makbuzunun `accepted` olması
yalnız şema ve kaynak kimliği bağlarının geçtiğini gösterir. Anlam ve
hukuk doğrulaması yapılmış sayılmaz.
