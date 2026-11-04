# System 2 V2 · kaynaklı anomali açıklaması

28 Ekim 2026. Çalışan uygulama `payables_system2_v2/` paketindedir. Bu dosya yöntem açıklamasıdır; ölçülmüş başarı için ayrı sonuç raporu kullanılmalıdır. Önceki V1 kodu, sonuçları ve V3 modeli korunmuştur.

[100 ortak kayıttaki tamamlanmış iki sağlayıcı sonucuna](SONUCLAR_20261028.md) ve [60 açıklamalık kör pilot puanlama formuna](../../outputs/payables_system2_v2/human_review/kor_aciklama_degerlendirme.html) erişilebilir. Form hazırdır; insan puanlaması tamamlanmış değildir. Özel eşleme dosyası puanlama sırasında açılmamalıdır.

## İşleyiş

1. **System 1:** Dondurulmuş V3 tahmini, skor ve eşik elde edilir. Skor kalibre edilmiş hile olasılığı değildir.
2. **İlişkisel kanıt getirme:** Birincil kayıt ve açık operasyonel bağları getirilir. FinRCA'da fatura–tahsis–ödeme bileşeni kapanana kadar aranır; banka hareketi açık referansla, muhasebe satırları kaynak işlem kimliğiyle bağlanır. Benzer fatura adayları doğrulanmış bağlantılardan ayrılır. Satıcı hesabı ödeme tarihindeki değişiklik geçmişinden türetilir.
3. **Sayısal kanıt:** Tutarlar Decimal ile toplanır. Fatura/tahsis bakiyesi, banka/ERP farkı, hesap eşleşmesi ve yakın işlem karşılaştırmaları kodla hesaplanır. Her `F` olgusu dayandığı `R` kayıtlarını taşır. LLM yeni aritmetik üretmek yerine bu olguları kullanır.
4. **Yöntem RAG'i:** Altı sürümlü araştırma yöntemi kartından kaynak ailesiyle uyumlu kartlar TF-IDF ile sıralanır. Bu kartlar hukuki otorite değildir. İlişkisel kayıt getirme ile metin kartı getirme ayrı işlemlerdir; yeni bir vektör modeli eğitildiği iddia edilmez.
5. **LLM görüşü:** Yerel Qwen3.5 ve ücretsizliği doğrulanan EVREN DeepSeek için aynı kanıt sözleşmesi kullanılır. Çıktı sınıf, Türkçe özet, olgu/kayıt/kart atıflı iddialar, karşı kanıt, eksik bilgi ve sonraki kontrollerdir.
6. **Doğrulama:** JSON yapısı, kaynakta desteklenen sınıf, olgu ve kayıt kimlikleri denetlenir. Hesaplanmış olgu bulunan paketlerde her iddia en az bir olguya, olgunun bütün kaynak kayıtlarına bağlanır. Olgu çıkarılamayan paketlerde mevcut kaynak kaydına atıf gerekir. En fazla bir sözleşme düzeltme çağrısı yapılır; tamamlanan düzeltme denemelerinde ilk yanıt ve doğrulama hatası da saklanır. Düzeltmeye yeni kanıt veya gerçek sınıf verilmez.
7. **Birleşim:** Geçersiz/çekimser yanıtta ML korunur. Yeni hedef alarmı yalnız sabit aday havuzunda ve atıflı pozitif olguyla eklenir. Hedef alarmının normal sayılması yalnız birincil faturanın tam, aynı para birimli tahsis bakiyesinin sıfır olması ve buna atıflı karşı kanıt sunulmasıyla mümkündür. Alarm kapatmayan ayrı birleşim sütunu da raporlanır.
8. **İnceleme ekranı:** Ölçülmüş vakalarda iddiadan `F` hesabına ve `R` kaynak alanlarına geçilir. Kullanıcı ayrıca yerel/EVREN açıklaması isteyebilir. Bu yanıt önbelleğe alınır, ölçülmüş rapora katılmaz.

SynB2B araması yalnız birincil kayıttan kesin olarak önceki işlemleri kullanır. Aynı alıcı/satıcının en son beş kaydı, aynı ilişkinin son 90 gündeki en yakın tutarlı beş kaydı ve satıcının en son beş kaydı tekilleştirilerek birleştirilir. Son-kayıt kolları 90 günden eski gözlemler de getirebilir; 90 günlük sınır yalnız yakın-tutar kolunundur. %3 ve 14 günlük pencereler geliştirmede sabitlenmiş aday üretim toleransıdır; sentetik üreticinin doğru etiket kuralı veya genel muhasebe standardı değildir. Fatura numarası ve ödeme tahsisi bu kaynakta yapısal olarak yoktur.

## İstem ve veri sınırları

- Asıl sistem istemi: `payables_system2_v2/protocol.py` içindeki `INSTRUCTION`. Önceki `SYSTEM_PROMPT_V2.txt` ilk taslaktır; güncel çalışma istemi değildir. Her deney gerçek kaynak kodunun kopyasını saklar.
- Yanıt/etiket, üretici nedeni ve mutasyon günlükleri LLM girdisine girmez. Anlam taşıyan kimlik belirteçleri eşitlikleri korunarak maskelenir; serbest neden ve tekrar bayrağı alanları dışlanır.
- Kör kolda ML tahmini verilmez. Destekli kolda yalnız doğrulanmamış ML hipotezi verilir; gerçek sınıf hiçbir kolda verilmez. Henüz ölçülmeyen kol tamamlanmış sayılmaz.
- Model/digest, ücretsiz fiyat kontrolü, sıcaklık 0, tohum 2209, düşünme kapalı, yerel bağlam 16.384 ve çıktı sınırı 1.800 token kaydedilir. Sağlayıcı kaynaklı tam deterministik tekrar garanti edilmez.
- Anahtar yalnız sunucuda kullanıcı dosyasından okunur. Kod, API yanıtı, tarayıcı ve toplu rapora yazılmaz. Ücretli model veya otomatik ücretli yedek yoktur.

## Deney kaydı

`outputs/payables_system2_v2/v2-holdout-20261028-a/` içindeki 100 kayıt önceki 100 pilot kaydıyla kesişmez. Örnekleme etiketten bağımsız kaynak/ağ/skor tabakalarıyla yapılır; 511.150 kayıtlık kalan çerçeveden seçim olasılıkları saklanır. Bu **önceden analiz edilmiş sentetik dünyalarda ayrılmış kayıt testidir**. Yeni dünya veya gerçek işletme doğrulaması değildir.

Girdiler, istem, kod, ML ve seçim manifesti önce kilitlenir. İlgili sağlayıcı/kolun bütün yanıtları veya teknik başarısızlıkları kaydedilip yanıt kilidi oluşmadan değerlendirme etiketleri açılmaz. Diğer kollar aynı dondurulmuş ayarlarla sürdürülür; görülen etiketlerle uyarlanmaz. Teknik hatalar ve çekimserlik paydada kalır. Doğrudan örneklem P/R/F1 ile seçim ağırlıklı evren tahminleri ayrı gösterilir. Hiçbiri bütün evrende LLM çalıştırıldığı anlamına gelmez. Belirteç toplamları yalnız sağlayıcının döndürdüğü kullanım bilgilerini kapsar; kesilen veya yanıtsız kalan çağrıların toplam tüketimi bilinmeyebilir.

İstem ve getirme birlikte değiştirildiğinden V1/V2 farkı yalnız system prompt veya yalnız RAG etkisi olarak yorumlanamaz. Bilinen altı geliştirme örneğinin genel P/R başarı oranı raporlanmaz. Başarısız ve önceki geliştirme denemeleri silinmez; farklı kod sürümleri tek sonuçmuş gibi birleştirilmez.

## Açıklama kalitesi

Otomatik olarak geçerli yanıt, teknik hata, çekimserlik, iddia sayısı, olguya bağlı iddia ve kaynak atfı sayılır. Atfın varlığı ve sayının kodla hesaplanması, açıklama metninin semantik doğruluğunu kanıtlamaz. Bir kaynak gerçekten mevcut olsa bile LLM onu yanlış yorumlayabilir.

Arayüz ayrıca iddia metnindeki `F`/`R` kodları ile iddianın yapılandırılmış atıf listesinin uyuşmadığı durumları uyarır. Bu metin kontrolü, deney raporundaki şema ve yapılandırılmış atıf sayımlarından ayrıdır. Raporda kontrolü geçen yanıt sayısı, anlamsal olarak doğru açıklama sayısı gibi yorumlanmamalıdır.

Danışman değerlendirmesinde her seçilmiş açıklama için şu boyutlar ayrı puanlanmalıdır: kaynakla doğruluk (0/1/2), birincil anomaliyle ilgililik (0/1/2), karşı kanıtın ele alınması (0/1/2), uydurulmuş bilgi varlığı (evet/hayır), sonraki kontrolün uygulanabilirliği (0/1/2). Değerlendiren kişi model adını görmemeli; ikinci değerlendiriciyle uyuşmazlıklar kaydedilmelidir. İnsan değerlendirmesi henüz yapılmış sayılmaz.

## Tekrar çalıştırma

PowerShell, depo kökünde:

```powershell
.venv/Scripts/python.exe -m payables_system2_v2.experiment prepare --run-id yeni-kayit-testi --role record_holdout --size 100 --seed 20261029
.venv/Scripts/python.exe -m payables_system2_v2.experiment run --run-id yeni-kayit-testi --provider ollama --arm assisted
.venv/Scripts/python.exe -m payables_system2_v2.experiment evaluate --run-id yeni-kayit-testi --provider ollama --arm assisted
.venv/Scripts/python.exe -m payables_system2_v2.experiment publish --run-id yeni-kayit-testi --provider ollama --arm assisted
```

EVREN için aynı `run/evaluate/publish` adımlarında `--provider evren --key-file C:/Users/EMRE/Desktop/evrenkey.txt` kullanılır. Anahtarın içeriğini komuta yazmayın. Yeni deneyin adı benzersiz olmalıdır; önceki klasör üzerine yazılmaz. Kaynak kod değiştiğinde yeni sürümle yeni deney hazırlanır. `publish` yerel arayüzün toplu sonuç dizinini günceller; internete yayımlama veya TÜBİTAK başvurusu gönderme işlemi değildir.

Arayüz: `/fatura-odeme`. Sonuçlar: `GET /api/payables-system2-v2/reports`; vaka listesi `GET /cases`; kaynaklı açıklama `GET /case/{report_id}/{sample_id}`; yalnız açık istekle yeni açıklama `POST /review`. Bu yolların tamamı `/api/payables-system2-v2` öneki altındadır. Salt okunur sonuç görüntüleme LLM çağrısı başlatmaz.
