# Toplantı rehberi · satış faturası pilotu

Yeni karşılaştırma: [V3 fiyat modelleri ve uzman değerlendirme akışı](SALES_PRICE_CONTEXT_V3.md). %1 bütçede iki kat fiyat ailesi 0/80 kaldı; bu başarısızlığı ve bütçe/inceleme yükü farkını açıkça gösterin. V2 ana gösterim korunur.

**Güncel ana gösterim:** [Satış faturaları](http://127.0.0.1:8000/satis-faturalari). [Satış pilotu yöntem ve toplantı akışını](SALES_INVOICE_PILOT.md) izleyin: gerçek şirket fatura satırları → bir inceleme bulgusu → geçmiş ürün referansı ve kaynak kalemi → ayrı kontrollü değişiklik deneyi → kaçırılan iki kat fiyat değişimi → gerçek uzman etiketi ihtiyacı. Kaynak perakendecidir; fabrika, mali fiş görüntüsü veya Türk KDV verisi değildir.

Aşağıdaki ERPsim ve ödeme gösterimleri önceki karşılaştırmalardır; satış faturası başarısına eklenmez.

## Son eklenen gerçek işlem karşılaştırması · IEEE-CIS

[IEEE v1](http://127.0.0.1:8000/ieee-cis?version=v1) ve [bağlam geliştirmesi v2](http://127.0.0.1:8000/ieee-cis?version=v2): 590.540 gerçek Vesta e-ticaret işlemi, 20.663 yayıncı sahtecilik etiketi. İlk 120 gün eğitim, sonraki 30 gün doğrulama, kalan 92.427 işlem değerlendirme. Ödeme sahteciliğidir; ERP veya Türk mevzuatı başarısı değildir.

V1 ana politika %74,97 precision / %39,62 recall verdi. Eğitimden öğrenilmiş işlem bağlamı ve daha güçlü modellerle v2 %71,38 precision / %53,87 recall verdi: **458 ek pozitif**, **269 ek yanlış alarm**. V2 görülen dönem üzerinde geliştirmedir; bağımsız kör test denmez. Yüksek recall modunda %85,56 yakalama, %15,55 precision ve 14.931 yanlış alarm vardır; yalnız recall'ı gösterip bedeli gizlemeyin. Her iki %90 hedefi henüz birlikte karşılanmadı.

Akış: önce sürüm kapsamını okuyun, üç politika kartını karşılaştırın, bir TP/FP/FN işlem açın, bileşen katkılarını inceleyin. Ortalama/maksimum için tek bir SHAP toplamı olmadığına dikkat edin. [Yöntem/sonuç](IEEE_RECALL_EXPERIMENTS.md).

## 15 Ekim 2026 güncellemesi · önce bu iki ekran

1. [ERP grup doğrulaması](http://127.0.0.1:8000/grup-dogrulama): benzer belgelerin karşı tarafa sızmasını engelleyen üç dış/iki iç katlı yöntem. 40 model tamamlandı. Ana sonuç **9 TP / 21 FP / 9 FN**, precision **%30**, recall **%50**. Yalnız 18 pozitif belge bulunduğunu ve bunun daha fazla bağımsız etiket ihtiyacını gösterdiğini söyleyin. Sonra bir TP, bir FP ve bir FN belgesini kaynak ve model katkılarıyla açın.
2. [Gerçek kart işlemleri](http://127.0.0.1:8000/kart-odemeleri): 284.807 gerçek işlem ve 492 yayıncı sahtecilik etiketi. İlk 24 saat eğitim, sonraki 12 saat doğrulama, kalan dönem test. Doğrulamada seçilmiş XGBoost testte **81 TP / 10 FP / 34 FN**, precision **%89,01**, recall **%70,43** verdi. Bu ayrı ödeme sahteciliği karşılaştırmasıdır; ERP/mevzuat başarısı diye sunmayın. Bir yanlış alarm ve kaçırılan işlemi gösterin.

Her iki %90 hedefinin henüz birlikte karşılanmadığını açıkça belirtin. Kart testinden sonra eşik/model değiştirilmedi; test artık yeni araştırmalar için kör değildir. System 2 bu gösterimde yoktur. Toplantıdaki somut talep: ERP muhasebe kapsamını koruyarak yeni dönemden bağımsız pozitif belge ve uzman etiketi sağlanması. [Doğrulama kaydı](VALIDATION_2026-10-15_GROUPED_PAYMENT.md).

Aşağıdaki akış önceki V4 çalışmasının tarihsel gösterimidir; yeni sıkı grup değerlendirmesiyle aynı protokol değildir.

## Açılış

Toplantı ekranı: <http://127.0.0.1:8000/hoca-demo?version=v4>

Tam rapor: <http://127.0.0.1:8000/etiketli-erpsim?version=v4>

Sunucu çalışmıyorsa depo kök dizininde `.\run_web.ps1` komutunu çalıştırın. Arayüzün yeniden derlenmesi gerekiyorsa `.\run_web.ps1 -Rebuild` kullanın. Bu komut modeli eğitmez; v4 çıktılarının ve bağımlılıkların önceden hazır olması gerekir.

## Akış

### 0:00–1:15 · Kapsamı sabitleyin

Şöyle başlayın: “Bu gösterim, SAP ERPsim GAME simülasyonunda tamamlanmış muhasebe belgelerine bakıyor. Yayıncının senaryo etiketlerini referans alıyoruz. Gerçek bir şirketin hile durumunu veya Türk mevzuatına uyumu ölçmüyoruz.”

Toplam 200.629 kaynak satırı üç bölümden geliyor: geliştirme OOF için 108.545 satır, daha önce görülmüş `fraud_3` stres koşusu için 37.407 satır ve negatif `normal_1` stres koşusu için 54.677 satır. Geliştirme bölümü belge bazında üç fold ile değerlendirilir. Fold'lar aynı simülasyon koşularındaki belgeleri böler; üç ayrı şirket veya dönem anlamına gelmez.

### 1:15–2:45 · OOF ölçümünü stres koşusundan ayırın

Seçili model `four_max`; v2 ve v3'teki dört sabit model skorunun maksimum birleşimidir. OOF geliştirmede sonucu **13 TP, 12 FP, 5 FN**, precision **%52,0**, recall **%72,22** ve average precision (AP) **0,47024** oldu.

`promotion_eligible=true` rapordaki geliştirme kapısına ilişkindir: seçilen modelin OOF F1, AP ve TP sayısının önceki `oldadvanced` OOF seçimini geçmesi. Bu sonuç, precision ve recall'ın ikisinin de %90 eşiğine ulaştığı anlamına gelmez; bu hedef karşılanmadı. Ayrıca üretime uygunluk ya da gerçek şirket başarısı göstermez.

`fraud_3`, önceki çalışmada görülmüş bir koşudur ve burada yeniden kullanılmış stres karşılaştırmasıdır; kör test değildir. `four_max` bu koşuda **7 TP, 2 FP, 7 FN**, precision **%77,78**, recall **%50** ve AP **0,71235** verdi. Bu sayılar OOF geliştirme sonuçlarının yerine geçmez.

Negatif `normal_1` koşusunda seçili model 17.087 negatif simülasyon belgesinde 3 FP üretti. Pozitif belge olmadığı için bu koşuda recall ölçülmez. Bu sayı da başka şirketlerdeki yanlış alarm sıklığını tahmin etmez.

### 2:45–4:15 · Bir TP belgesini kaynağına kadar izleyin

TP filtresini seçip ilk örneklerden birini açın. Önce üstteki birleşik model kararını ve yayıncı etiketini ayrı gösterin. Skor, eşik ve alarm; simülasyon referans etiketinden farklı şeylerdir.

“Birleşimi oluşturan model skorları” bölümünde dört bileşenin skoruna, maksimumda katkı verip vermediğine ve kendi v2/v3 eşiğiyle verdiği alarma bakın. Bileşenin kendi eşiği ve bayrağı, birleşik `four_max` kararından ayrıdır. Ardından katkı veren kaynak satırlarını ve gerçek sütunları açın. Girdi ve skor izlenebilirliği nedensel açıklama veya hukuki gerekçe değildir. Belge alarmı belgedeki bütün satırların şüpheli olduğu anlamına da gelmez.

### 4:15–5:15 · FP ile inceleme yükünü konuşun

FP filtresinden bir belge açın. Söyleyin: “Bu, model alarmının yayıncı simülasyon etiketindeki negatif belgeyle uyuşmadığı bir örnek. Gerçek bir denetimde bunun nasıl ele alınacağını bu simülasyon tek başına söylemez.” Normal koşusundaki üç FP'yi de hatırlatın; sınırlı bir negatif stres ölçümüdür.

### 5:15–6:15 · FN ile sınırı gösterin

FN filtresinde seçili bir örneği açın. `fraud_3` içindeki yedi pozitif belge kaçırıldı. Bu, tek başına belirli bir hile türünü tanımama veya gerçek vakayı kaçırma iddiası değildir; burada yalnızca bu yeniden kullanılan simülasyon koşusundaki belge sonuçlarını gösterir.

### 6:15–7:15 · v3 karşılaştırmasını dar tutun

Sürüm düğmelerinden v3'e geçin. v3'ün seçili modeli `doc_source_cb`; `fraud_3` sayımları yine 7 TP, 2 FP, 7 FN'dir. Precision %77,78 ve recall %50 olarak aynı kalırken AP **0,55324**'ten v4'te **0,71235**'e çıktı.

Şöyle çerçeveleyin: “Aynı yeniden kullanılan stres koşusunda, bu iki seçilmiş sürümün AP değerleri farklı. Bu tek farkı genel veya her ölçütte bir iyileşme diye sunmuyoruz; bağımsız kör doğrulama da değil.” Sonra v4'e dönüp toplantıyı yeni, bağımsız şirket verisi veya kör uzman değerlendirmesinin sonraki doğrulama adımı olduğunu söyleyerek kapatın.

## İsteğe bağlı ek · v5 skor açıklaması ve yöntem denetimi

Ana sunumdan sonra <http://127.0.0.1:8000/hoca-demo?version=v5> adresini açabilirsiniz. Beş sabit CatBoost/LightGBM/XGBoost adayı toplam 20 sınıflandırıcıyla karşılaştırıldı. Geliştirmede seçilen v5'in stres sonucu **7 TP / 4 FP / 7 FN**, precision **%63,64**, recall **%50** oldu. Geliştirme kapısı geçilmedi; v4 ana gösterim olarak korundu. Bu bölüm yeni bir doğruluk iyileşmesi iddiası değildir.

Bir belge açıp “Model katkıları (TreeSHAP)” bölümünü gösterin. Başlangıç değeri ve özellik katkıları modelin ham skorunu yeniden oluşturur; ham skorun sigmoid dönüşümü ekrandaki model skoruyla doğrulanır. Katkılar neden sonuç ilişkisi, mevzuat ihlali veya kalibre edilmiş hile olasılığı değildir. Kaynak satırları ve 412 girdi alanı ayrıca incelenebilir.

Yöntem denetiminde, nihai v3 referansına göre eşit girdili **2.724 grubun** katlar arasında dağıldığı görüldü; bu gruplarda **11.940 belge**, biri iki pozitif belge içeren bir pozitif grup var. Katlara özgü referanslar farklı olduğundan bu, her katın girdilerinin birebir aynı olduğunun kanıtı değildir. Mevcut OOF sonuçlarına olası benzerlik etkisini gösteren bir tanıdır. Sonraki deneyde etiketlerden bağımsız ham işlem imzalarıyla grupları ayırmak ve referansları yalnız eğitim tarafında kurmak gerekir.

Yöntem ve tüm adaylar: [ERP_SIM_LEARNERS_V5.md](ERP_SIM_LEARNERS_V5.md). Tam doğrulama kaydı: [VALIDATION_2026-10-15_V5.md](VALIDATION_2026-10-15_V5.md).

## Muhtemel sorular

**Etiket hileyi doğruluyor mu?** Hayır. SAP ERPsim yayıncısının simülasyon senaryosu etiketidir; gerçek şirket, uzman veya hukuki doğrulama değildir.

**`fraud_3` test seti mi?** Önceden görülmüş ve yeniden kullanılmış stres koşusu. Kör veya bağımsız test değildir.

**Skor hile olasılığı mı?** Hayır. Kalibre edilmiş olasılık değildir. Fusion skorları sabit ortalama veya maksimum kuralıyla birleştirilir; öğrenilmiş ağırlık yoktur.

**Bileşenin eşiği neden üstteki alarmdan farklı?** Her bileşen kendi v2/v3 model eşiği ve kararını taşır. Üstteki alarm, birleşik modelin skorunun kendi eşiğiyle karşılaştırılmasıdır.

**Model neden `four_max` oldu?** Seçim geliştirme OOF sonuçlarına ve önceden tanımlı sabit aday ailesine dayanır. `fraud_3` ve `normal_1` stres sonuçları model seçimi için kullanılmaz.

**LLM veya uzman kararı var mı?** Hayır. Bu raporda System 2 kullanılmadı; gösterilen karar dondurulmuş model skorları ve eşiklerinden gelir. Uzman incelemesi ya da mevzuat yorumu içermez.

**Sonraki güvenilir adım ne?** Model seçimi dışında tutulmuş yeni ve bağımsız etiketli veri ya da önceden belirlenmiş protokolle kör uzman değerlendirmesi.
