# Uzman olmadan araştırmacı kontrolü

12 Kasım 2026. Menüden **Araştırmacı kontrolü** ekranını açın.
Kaynak paketleri, gerçek yerel model metinleri, otomatik tutarlılık ve araştırmacı
formu ayrı aşamalar olarak görünür. Uzman olmadığı açıkça yazılır.

## Hocaya gösterilecek akış

1. **Model başarımı** veya **Canlı fatura analizi**: tam 100 bin işlemin
   sonuçlarını açın. TP 1.400, FP 151, FN 100, TN 98.349; isabet %90,26,
   yakalama %93,33, F1 %91,77. Bunlar aynı üreticinin sentetik ağına aittir;
   bağımsız gerçek şirket başarısı değildir.
2. **Araştırmacı kontrolü**: 1.571 saklanan dosya kontrol edildi. Bunların
   1.551'i model adayıdır; 20'si kaçırılan/normal kontrol örneğidir. Yeni
   kontrol örnekleri modelin aday sayısını artırmaz.
3. Sabit 40 örneğin her birinde kaynak kaydı, skor/eşik, geçmiş işlemler,
   kapsam eksikleri ve **gerçek yerel model metni** bulunur. Dört sonuç
   grubundan 10'ar örnek vardır. Seçim önceden kaydedilmiş kuralıyla
   tekrarlanabilir; model veya eşik yeniden ayarlanmaz.
4. **Gerçek çağrının kaydı** bölümünde model, zaman, yanıt kimliği ve özgün
   istek/yanıt indirmesi vardır. Açıklama yerine hazır şablon gösterilmez.
5. **Kontrol sonuçları** ve rakam ayrıntılarını açın. Değerin kaynakta
   bulunması, doğru anlam veya birimle kullanıldığını kanıtlamaz.
6. **Araştırmacı değerlendirmesi** formunu siz doldurun. Kaynakla uyum,
   sayıların bağlamı, kapsam sınırı, alternatifler ve kesin hükümden
   kaçınma sorulur. İnceleyenin uzmanlığı doğrulanmaz. Bu çalışma için
   araştırmacı/uzman formu otomatik doldurulmadı.
7. **Araştırmacı paketini indir**: sunucu tarafından üretilen JSON görünümü,
   boş CSV rubriği, protokol ve otomatik kontrol raporu tek ZIP'tedir.
   JSON kendi görünüm kimliğiyle doğrulanır; gizlenen kaynak paketin kimliği
   değiştirilmiş bir paketin kimliğiymiş gibi sunulmaz.

Hedef etiketleri başlangıçta bu ekranda ve pakette gizlidir. Skor/karar
görünür. **Hedef etiketlerini aç ve kaydet** eylemi açılma zamanını saklar;
sonraki raporlar bunu gösterir. Diğer ekranlar erişilebilir olduğundan
bilimsel anlamda kör veya bağımsız değerlendirme yapıldığı iddia edilmez.

## Gerçek çalışma sonucu

40 yeni örneğin **40'ı gerçek yerel modelden yanıt aldı**, başarısız deneme
yok. Önceki 3 yanıt korunarak toplam **43** metin denetlendi. **17** metinde
elle bakılacak sayı/gösterim işareti bulundu: **16** dosyada eşleşmeyen
değer, **1** dosyada belirsiz sayı gösterimi. Örneğin bazı metinler sabit
eşiği `0.3520` diye keserken kaynak eşik `0.3520850197321028` değerindedir;
dört ondalığa olağan yuvarlama `0.3521` olur. Başka bir metin `214.5189…`
günü `214` diye yazmıştır. Sonuçlar değiştirilmedi ve tekrar üretimle
başarılı gösterilmeye çalışılmadı.

Bu sonuç mevcut toplantı inceleme klasöründe saklıdır. Dağıtılan uygulama ZIP'i
kullanıcı veritabanı veya özel saklama anahtarı içermez. Yeni bilgisayarda
canlı 100 binlik gösterimi çalıştırın, dosyaları ve 40 örneği hazırlayın,
ardından yerel modele gerekçeleri üretmesini söyleyin. Yeni model metinlerinin
kontrol işaretleri bu çalışmadaki 17 sayısıyla aynı olmak zorunda değildir.

Bu 17 işaretin tamamı anlam hatası veya yanlış anomali demek değildir.
Dar otomatik kontrolün araştırmacıya gösterdiği sorunlardır. Kaynak/model
bağı doğrulanamayan dosya **0**; geçerli model metni bulunmayan dosya
**1.528**. Metni olmayanlar gerekçe kontrolünü geçmiş sayılmaz.

40 dengeli örnek yeni test seti veya genel doğruluk tahmini değildir.
Anlam/hukuk doğruluğu yüzdesi **ölçülmedi**; uzman onayı **yok**.

## Saklama ve yeniden kontrol

Örnek seçimi, denetim raporları, etiket açma ve araştırmacı formları ayrı
imzalı kayıtlardır. Eski araştırmacı formları yeni model metnine otomatik
taşınmaz. Gerekçe, dosyalar veya kontrol kodu değişirse önceki otomatik
rapor güncel sonuç sayılmaz; yeniden kontrol gerekir. Uygulamayı açmak,
örnek seçmek veya paket indirmek yeni model isteği göndermez.

Etiketsiz kullanıcı verisinde dört sonuç grubu uydurulmaz; otomatik dosya
kontrolü kullanılabilir. Yetersiz grupta eksik örnek başka gruptan doldurulmaz.

Protokol: [sabit yöntem](RESEARCHER_EVALUATION_PROTOCOL_V1.md).
Kanıtlar: [çalışma ve test çıktıları](benchmarks/researcher_evaluation_v1/README.md).
Tam kaynak doğrulaması proje kökünde:

```powershell
.venv/Scripts/python.exe -m research_tools.verify_researcher_evaluation --profile C:/Users/EMRE/SatinalmaIncelemeToplanti --base http://127.0.0.1:8786 --run-id dfd688a1-57ff-48c6-9aac-99776e2b71c5 --output output/research/researcher-evaluation-v1/verified
```

Bu komut var olan kanıtı okur; yeni açıklama veya form üretmez.
