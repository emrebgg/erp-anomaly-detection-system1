# ADBench controls V1: fit öncesi plan

Önceki deney: `adbench_supervised_literature_v1`, değiştirilmeyecek.
Yeni çalışma: `adbench_controls_v1`. Kod ve plan eğitim başlamadan SHA-256 ile bağlanır.

Amaç: aynı dört alt modelle tek model seçimi, eşit olasılık ortalaması ve stacking katkısını ayırmak; daha güçlü, eğitimde ayarlanmış CatBoost/LightGBM kontrolleri eklemek; yüksek recall kararının yanlış alarm yükünü göstermek.

- Üç veri: fault, PageBlocks, Wilt. Tohumlar 1, 2, 3. Dokuz dış bölümün hepsi raporlanır.
- V1 ile aynı dış `group_holdout` %70/%30; dış eğitim gruplarının %20'si yalnız karar eşiği doğrulamasına ayrılır. Yaklaşık %56 model eğitimi, %14 doğrulama, %30 test. Doğrulamada yeniden eğitim yok.
- Aynı girdiye sahip kayıtlar eğitim, doğrulama, test ve iç beş kat arasında ayrı tutulur. Ölçekleyiciler her iç eğitim katında yeniden öğrenilir.
- Sabit alt modeller V1'in CatBoost, LightGBM, ExtraTrees ve SVM yapılandırmalarıdır. Ortalama ve stacking tam olarak aynı tahminleri kullanır. Meta model `LogisticRegression(C=1)`.
- CatBoost: sabit yapılandırma; ayrıca depth4, depth8, l2_leaf_reg10. LightGBM: sabit yapılandırma; ayrıca leaves31, leaves63/minchild20, trees1000/lr.02. Diğer parametreler sabittir.
- Aday seçimi yalnız model eğitimindeki grup ayrımlı OOF AP ile; eşitlikte ilk aday. Tek üye ve ayarlanmış aile seçimi de yalnız OOF AP ile yapılır.
- Her ayarlanmış aile 4 aday × 5 kat + 1 yeniden eğitim = 21 temel fit; aile başına tavan24. Stacking 24 temel fit + 1 meta fit. İki aile arasında seçim yapan ek güçlü kontrol42 temel fit kullanır. Bu **eşit duvar saati/CPU bütçesi değildir**. Gerçek süreler ayrıca saklanır; SVC'nin dahili probability hesapları temel fit sayısına dahil değildir.
- Sabit eşik0.5 yanında her yönteme ayrı doğrulama eşiği: doğrulamada recall≥%90 veren en yüksek eşik, bağlı skorların tamamı pozitif. Testte %90 recall garantisi yoktur. Test precision, recall, F1, TP/FP/FN/TN ve inceleme oranı birlikte sunulur.
- Bütün modeller, seçimler ve doğrulama eşikleri dokuz dış bölümde tamamlanıp dondurulmadan hiçbir yeni test tahmini hesaplanmaz.
- Önceden belirlenmiş ana karşılaştırma: fault üzerinde stacking − eğitimde seçilen güçlü ayarlanmış model. Basit ortalama ve tek üye farkları ayrıca raporlanır.
- Testler önceki deneyde görülmüştür. Bu, **geliştirme ve açıklama deneyi**; yeni kör test, bağımsız doğrulama veya doğrulayıcı üstünlük sınaması değildir. Yeni eğitim miktarı farklı olduğundan V1 / makale sayılarıyla doğrudan AP yarışı yapılmaz.
- Koşullu eşleştirilmiş grup bootstrap1000, seed20261018. Tekrarlanan testlerde ortak kaynak grubuna aynı ağırlık; yeniden eğitim belirsizliği veya çoklu karşılaştırma düzeltmesi yok. Olumsuz sonuçlar dahil bütün sonuçlar korunur.

Yöntem dayanakları: [scikit-learn model seçimi ve iç/dış değerlendirme](https://scikit-learn.org/stable/auto_examples/model_selection/plot_nested_cross_validation_iris.html), [OOF stacking](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.StackingClassifier.html).

Ücretsiz OpenCode araştırma işi `75ac6cee1330431d84ffba6d9f3a9b56`, sağlayıcı HTTP500 nedeniyle çıktı üretmeden başarısız oldu. Başarılı inceleme sayılmadı; ana ajan yerel incelemeyi yürüttü.

Test işi `95b4eb5db381460c8183666076604a8b` ve kod inceleme işi `02e714b47375407c9685a05dbc5ccf00` da aynı sağlayıcı HTTP500 hatasıyla, dosya değişikliği veya çıktı olmadan başarısız oldu. Üçü de `get_subagent` ile toplandı. Ücretli modele geçilmedi; test ve inceleme ana ajan tarafından tamamlandı.
