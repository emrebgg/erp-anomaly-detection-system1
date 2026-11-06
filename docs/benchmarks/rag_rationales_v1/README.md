# RAG ile kaynaklı açıklama geliştirme kanıtları

6 Kasım 2026. Üç geliştirme evresinin altışar vaka makbuzu, istekleri, ham yanıtları, raporları ve kendi dondurulmuş politikası saklanır. Bütün örnekler daha önce görülmüş sentetik geliştirme verisidir. Bu dizin bağımsız getirim, anlam veya hukuk doğruluğu ölçümü değildir.

- `first-pilot`: dört gerçek çağrıda üç metin/atıf kabulü, bir sayısal yazım reddi; iki çağrısız çekimserlik. Serbest eksik-belge metnindeki sorunlar korunur.
- `question-selection`: doğrulama konuları kayıtlı kimliklerden seçilir; Türkçe tutar gösterimi eşleştirilir. Dört çağrı kabulü ve iki çağrısız çekimserlik. Bu kabul, metnin hukuken yeterli olduğu anlamına gelmez.
- `conditional`: hukuk bağlantıları açık koşulla başlar; fatura kimliği yalnız bağlamdır. Dört gerçek çağrının üçü kabul edildi; biri `12.10.2026` / `2026-10-12` tarih gösterimi yüzünden reddedildi. İki vakada model çağrılmadı. Özgün ret kaydı değiştirilmedi.
- `date-replay.json`: son sayısal/tarih denetimi, istekleri değiştirmeden önceki dört ham yanıta yeniden uygulandı. Dördü geçti; bunlar yeni model çağrıları veya yeni örnekler değildir.
- `current-policy` ve `final-browser-receipt.json`: son kodla, ayrı test deposunda ekrandan bir gerçek üretim, indirme, kayıt/yeniden açma, rapor ve mobil akış doğrulandı.

Pilotlarda toplam 12 gerçek çağrı vardır. Dört ayrı tarayıcı evresinde birer çağrı daha gözlendi; son makbuz burada, son iki tarayıcı evresinin makbuzları yerel `output/playwright/rag-rationale/run-*` dizinlerinde korunur. İlk iki ekran denemesinin aynı adlı indirmesi sonraki koşuda üzerine yazılmıştır; bunlar tam ham yayın makbuzu bulunan bağımsız gözlemler sayılmamalıdır. İlk pilotlardaki bütün başarısız model yanıtları korunur.

Mevcut V7 resmî kaynak dosyalarıyla, model çağırmadan tekrar kontrol:

```powershell
.\.venv\Scripts\python.exe -m research_tools.verify_procurement_rag_receipts docs/benchmarks/rag_rationales_v1
```

Doğrulayıcı, yalnız kaynak kodunda sabitlenmiş politika dosya özetleriyle eşleşen dondurulmuş kodu kullanır. Manifestolar dosya bütünlüğü içindir; model kökenini veya hukuki doğruluğu bağımsız doğrulamaz. Eski pilot politika kayıtları canlı uygulamanın güncel RAG kayıt formatı yerine geçirilmez. SQLite test depoları yayımlanmamıştır; yedekler yalnız bu sentetik vakaları içerir.
