# Canlı fatura inceleme akışı kanıtı

12 Kasım 2026. Girdi: açık ekrandaki özgün 100 binlik sentetik ağ.
Model/eşik yeniden seçilmedi; değerlendirme etiketi yazılı model isteğine verilmedi.

- `source-preservation.json`: güncelleme öncesindeki 100 bin skor tekrar üretildi;
  girdi kimliği doğrulanarak aynı tarama arşive alındı.
- `all-candidates-audit.json`: 1.551 dosyanın tümünde model/skor/kayıt bağı,
  paket kimliği, daha eski kaynak kayıtları ve altı kapsam kontrolü doğrulandı.
- `source-prepare.json`: gerçek tarayıcıdaki hazırlama eylemi; 1.551 kanıt
  dosyası, 0 model çağrısı ve 0 tamamlanmış insan formu.
- `source-local-model.json`: gerçek yerel Gemma ile 3 kayıt; ham istek/yanıt,
  model kimliği, kaynak bağları, etiketin isteğe verilmemesi, rapor ve ekran genişlikleri.
- `local-model-receipt-*.json`: bu üç gerçek çağrının tam kanıt paketi.
  Kimlik ve bağ doğrulaması, metnin anlam/hukuk doğruluğu demek değildir.
- `source-reopen.json`: uygulama gerçekten kapatılıp açıldı; aynı 100 binlik
  tarama, 1.551 dosya ve 3 yanıt yeni model çağrısı olmadan geri geldi.
- `portable-*.json`: ZIP'ten açılan Python 3.14.10 uygulamasındaki kontroller.
- `completion.json`: son testler, paket doğrulaması ve bilinen sınırlar.

İnsan formuna yalnız otomatik arayüz testi notu yazıldı; bütün ölçütler
**pending** bırakıldı. Tamamlanmış insan incelemesi / uzman onayı **0**.
Mevzuat kapsamı doğrulanamayan kayıt **1.551**, getirilen hüküm **0**.
Üç yanıt, tüm 1.551 adayda LLM yürütüldüğü anlamına gelmez; kalan kayıtlar
uygulamanın durdurulup sürdürülebilen sırasına alınabilir.

Önceki 16 çoklu analiz, önceki 2 taşınabilir rapor ve kullanıcının 3 dosya /
7 olayının bütün satırları korunur. Geniş eski tam test taraması tekrar
çalıştırılmadı; bu değişikliğin hedefli testleri ve gerçek tarayıcı akışları çalıştırıldı.

Kaynak: SynB2B Fraud, Abhishek Sharma (2026), CC BY 4.0,
https://zenodo.org/records/21668281. Kanıtlardaki kayıtlar aynı kamuya açık
üreticiyle projenin sonradan ürettiği sentetik ağdandır; gerçek şirket başarısı değildir.
ZIP içindeki belgeler paketleme anındaki görüntüdür; son ZIP açılımı ve paket
kimliği kontrolü bu çalışma deposunda tamamlanır.

Son kontroller: **49 Python testi**, **71 arayüz testi**, lint ve derleme geçti.
Taşınabilir sürümde kopyalanmış üç yanıt korundu; ayrıca bir yeni gerçek yerel
model çağrısı yapıldı. Ana uygulamadaki yanıt sayısı üç olarak kaldı.
Tek kayıt indirmesi sunucunun özgün JSON baytlarıyla karşılaştırıldı; paket ve
model yanıtı kimlikleri yeniden doğrulandı. Test notu temizlendi; geçmişte korunur.
