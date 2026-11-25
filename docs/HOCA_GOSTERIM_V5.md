# Hoca gösterimi · yaklaşık 5–7 dakika

Uygulamayı açın; sol menü **Doğrulama ve sunum → Hoca gösterimi**.
Doğrudan yol: `/arastirma-masasi?bolum=sunum`.

1. **Kaynağı gösterin.** Yeni ağ örneğinin sentetik olduğunu ve üreticinin
   CC BY 4.0 kaynağını belirtin. Kaynak etiketi, model kararı ve hukuk hükmü
   farklı bilgilerdir. Gerçek kamu kaynağı için Avrupa/BPI örneğini de açın.
2. **Yeni bulunan tekrar faturayı açın.** İlk SynB2B yeni-ağ düğmesine basın.
   İşlem alanlarını, yakın tutarlı daha eski fatura referansını, model skoru
   ve dondurulmuş eşiği gösterin. Ölçülmüş katkı tablosunda hangi alanın
   ham skoru yükselttiğini/düşürdüğünü açın; nedensellik iddiası kurmayın.
3. **Başarısızlığı da gösterin.** Eski SynB2B kaçırılan örneğini açın: model
   işaretlemediğinden gerekçe uydurulmaz. İnceleme listesinden yeni ağdaki
   yanlış alarmı da seçin; kaynakta normal etiketi görünür.
4. **Mevzuat ve açıklamayı açın.** Türkiye ihale/sözleşme veya Avrupa
   örneğinde kapsam, tarih ve özgün mevzuat alıntısını gösterin. Dayanak
   kurulamadığında bu durum görünür. Varsa kaydedilmiş gerçek LLM yanıtını
   açın. Kaynak bağı denetimi, uzman anlam/hukuk onayı değildir.
5. **Ölçümleri karşılaştırın.** Yeni değerlendirme bölümünde bütün üç ağın
   300.000 kaydını gösterin: kütüphane %85,39 kesinlik/%79,36 yakalama;
   çok ağlı geçmiş yöntemi %89,77/%93,44. 634 ek hedef ve 132 daha az yanlış
   alarm. Her ağın beş türünü açın. Aynı üreticinin yeni sentetik ağlarıdır;
   gerçek şirket aktarımı veya bütün 17 kaynak için tek başarı oranı değildir.
6. **Denetlenebilir teslimi gösterin.** Bütün kanıt paketini indirin.
   Uzman inceleme formunun beş ölçütünü açın; ad/notları gerçek inceleyen
   kişi doldurur. Formlar uzman onayı bekliyor; otomatik hukuk doğruluğu
   puanı yoktur. Canlı veri kütüphanesinde mevcut kaynakları yeniden analiz
   etmek ayrı akıştır; arşiv ekranını açmak yeni eğitim gibi gösterilmez.

Beklenen sorular:

- **“Bu sayılar gerçek hesap mı?”** Üç yeni ağ üretici/model/eşik mühüründen
  sonra oluşturuldu. Özgün Parquet, tahminler ve özetler yerel çalışma
  dizininde; JSON kanıtında kimlikleri ve bütün hata sayıları bulunur.
- **“Neden %99 doğruluk yeterli değil?”** Hedefler %1,5; bütün hedefleri
  kaçıran bir yöntem bile %98,5 doğruluk verir. Kesinlik/yakalama/FN/FP
  birlikte gösterilir.
- **“Mevzuat ihlali kanıtlandı mı?”** Hayır. Kaynak kapsamı ve koşullu
  bağlam gösterildi; bağımsız uzman incelemesi henüz tamamlanmadı.
- **“Her veri seti aynı başarıyı veriyor mu?”** Hayır. Beş kaynakta eski
  hatalar ve V4'ün gerilemeleri de görünür. Yeni sonuç bu özel geçmiş
  yöntemin yeni sentetik B2B ağlarında ölçümüdür.
