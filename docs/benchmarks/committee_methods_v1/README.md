# Komisyon usul eşlemesi: dondurulmuş kabul kaydı

1.15.0; kaynak kod `d443594256df6692f0ea6b23da4788ca71e8e531`. [Davranış, kaynak kapsamı ve sınırlar](../../PROCUREMENT_COMMITTEE_METHODS_2026-11-06.md).

`manifest.json` her kanıt dosyasının özgün bayt özetini bağlar. Kaynaklar değişmedi; V7 gözlem aralığı genişletilmedi. Önceki 1.14.0 uygulaması kendi arşivinden doğrulanır.

- `final-focused-tests.xml`: 156 ilgili test geçti. `focused-tests.xml` ilk dört test beklentisi hatasını korur; `test-reconciliation.json` düzeltmeleri açıklar. Bütün depo için temiz test koşusu iddia edilmez.
- `final-*-input.json`, `final-*-summary.json`, `final-*-draft.json`: iki yeni usulde dört gerçek yerel taslak ve ham yanıt. `development-*` önceki dört çağrıyı, `browser-formation-draft.json` ekran çağrısını korur. Toplam dokuz çağrı; hukuk doğruluğu puanı yok.
- İlk geliştirme girdilerinde yöntem değişirken eski sentetik açık-ihale referans etiketi kalmıştır. Girdiler değiştirilmedi. Etiket asıl belge içeriği sayılmaz ve model paketine girmez. Son iki girdinin etiketi bildirilen usulle tutarlıdır. Bu ayrım `model-trials.json` ve ana raporda belirtilir.
- `packaged-acceptance.json`: paket ortamında 18 inceleme/rapor ve karma yedeğin korunması. Temiz ZIP için `zip-verification.json`, üç seçili API incelemesi için `fresh-acceptance.json`, üç tarayıcı mevzuat sekmesi için `fresh-browser.json` ayrı kanıttır.
- `user-upgrade-result.json` ve `user-browser.json`: çalışan sürüm 1.15.0, kullanıcı kaydı/not/geçmişi korunmuş. Kullanıcıya ait içerikler ve veritabanı burada yayımlanmaz. Bütün örnek girdileri sentetiktir.
- `worker-receipts.json`: tamamlanan aktarım incelemesi ve süre aşımına uğrayan son inceleme ayrı. Süre aşımı başarılı işçi incelemesi sayılmaz.

Kaynak kimliği ve atıf/biçim denetimi, hukuki veya anlamsal doğrulukla eşitlenmez. Gerçek kurum başarımı ve bağımsız hukuk değerlendirmesi açık kalır.
