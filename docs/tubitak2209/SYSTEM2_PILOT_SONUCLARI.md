# System 2 pilot sonuçları · 28 Ekim 2026

**Sonuç:** İlk seçici birleşim, precision ve recall'ı birlikte iyileştirmedi. EVREN bazı doğru ML alarmlarını kapattı. Yerel model ağırlıklı olarak çekimser kaldı; birleşik kararlar ML ile aynı kaldı. Bu modeller mevcut ana ML kararlarının yerine geçirilmedi.

## Örneklem ve karşılaştırma

Aynı100 kayıt iki LLM koşulunda çalıştırıldı:45 SynB2B ve 55 FinRCA. Her kaynakta 19 hedef pozitif örneklendi. Örnekler gerçek etikete göre seçilmedi; kaynak/ağ/ML skor bölgesine göre tabakalandırılıp rastgele çekildi. Alarm ve inceleme grupları fazla örneklendiği için aşağıdaki sayılar bütün veri evreninin prevalansını temsil etmez.

ML karşılaştırması dondurulmuş V3'ün11 numaralı eğitim tohumudur; önceki raporların üç tohum ortalaması değildir. LLM, kaynak kayıtları görür; ML tahmini/skoru ve gerçek etiketler verilmez. Çekimserlik ve geçersiz yanıt kayıtları hesaplamadan çıkarılmaz.

## Aynı pilot kayıtlardaki doğrudan sonuçlar

| Kaynak | Yöntem | Precision | Recall | F1 | TP | FP | FN |
|---|---|---:|---:|---:|---:|---:|---:|
| synb2b | ML · V3 | %86,67 | %68,42 | %76,47 | 13 | 2 | 6 |
| synb2b | EVREN DeepSeek · yalnız LLM | %100,00 | %31,58 | %48,00 | 6 | 0 | 13 |
| synb2b | EVREN DeepSeek · birleşik | %100,00 | %31,58 | %48,00 | 6 | 0 | 13 |
| synb2b | Yerel Qwen3.5 · yalnız LLM | Hesaplanamaz | %0,00 | %0,00 | 0 | 0 | 19 |
| synb2b | Yerel Qwen3.5 · birleşik | %86,67 | %68,42 | %76,47 | 13 | 2 | 6 |
| finrca | ML · V3 | %94,74 | %94,74 | %94,74 | 18 | 1 | 1 |
| finrca | EVREN DeepSeek · yalnız LLM | %69,57 | %84,21 | %76,19 | 16 | 7 | 3 |
| finrca | EVREN DeepSeek · birleşik | %84,21 | %84,21 | %84,21 | 16 | 3 | 3 |
| finrca | Yerel Qwen3.5 · yalnız LLM | Hesaplanamaz | %0,00 | %0,00 | 0 | 0 | 19 |
| finrca | Yerel Qwen3.5 · birleşik | %94,74 | %94,74 | %94,74 | 18 | 1 | 1 |

Yerel LLM hedef alarmı üretmediği için precision paydası sıfırdır; precision %0 veya %100 olarak gösterilmez. Çekimserlikler pozitif kayıtları recall paydasından çıkarmaz; bu nedenle yalnız LLM taramasının uçtan uca recall'ı %0'dır. Bu, çekimser olmayan cevapların koşullu başarısı değildir.

## Çağrı ve kalite durumu

- EVREN DeepSeek V4.1 Flash:100/100 biçim ve atıf kontrolünü geçen yanıt; çekimserlik veya teknik hata yok. Bunların doğru cevap olduğu anlamına gelmez.
- Yerel Qwen3.5:9b-q8_0:100 çağrı;95 doğrulamadan geçen yanıtın 94'ü çekimser, 1'i normal. Diğer 5 yanıt sağlanmayan kayda atıf yaptığı için reddedildi. Geçerli atıf kontrolünün geçmesi semantik doğruluğu doğrulamaz.
- Yerel birleşik karar, çekimserlik ve geçersiz atıfta dondurulmuş ML'yi korudu; iki kaynakta da değişmedi.
- EVREN birleşimi SynB2B'de 2 yanlış alarmı kaldırırken 7 doğru hedefi kaybetti; ek hedef bulmadı. FinRCA'da 1 yanlış alarmı kaldırdı, 3 yeni yanlış alarm ekledi ve 2 doğru hedefi kaybetti; ek hedef bulmadı.
- Ücretsiz API fiyatları çalıştırmada kontrol edildi.200 pilot çağrısının100'ü yereldir;100 EVREN yanıtındaki toplam `credits_held_cr` değeri 0'dır. Ek bağlantı denemeleri pilot metriklerine karıştırılmadı.

## Ağırlıklı evren tahminleri · kesin evren ölçümü değil

Aşağıdaki oranlar tabaka içindeki N/n ağırlıklarıyla tahmin edilir. Bütün evrende LLM çalıştırılmamıştır. Küçük örneklem ve seyrek pozitifler nedeniyle oynaktır; belirsizlik aralığı hesaplanmadı ve üstünlük iddiası kurulmaz.

| Kaynak | Yöntem | Tahmini precision | Tahmini recall | Tahmini F1 |
|---|---|---:|---:|---:|
| synb2b | ML · ağırlıklı pilot | %86,69 | %83,81 | %85,22 |
| synb2b | EVREN · yalnız LLM | %100,00 | %38,38 | %55,47 |
| synb2b | EVREN · birleşik | %100,00 | %38,38 | %55,47 |
| synb2b | Yerel · yalnız LLM | Hesaplanamaz | %0,00 | %0,00 |
| synb2b | Yerel · birleşik | %86,69 | %83,81 | %85,22 |
| finrca | ML · ağırlıklı pilot | %95,04 | %99,81 | %97,37 |
| finrca | EVREN · yalnız LLM | %66,02 | %87,64 | %75,31 |
| finrca | EVREN · birleşik | %99,46 | %87,64 | %93,18 |
| finrca | Yerel · yalnız LLM | Hesaplanamaz | %0,00 | %0,00 |
| finrca | Yerel · birleşik | %95,04 | %99,81 | %97,37 |

Örneklem belirsizliğini görünür kılmak için, aynı tek tohumlu ML'nin tam evrendeki **kesin** karşılığı: SynB2B 500.000 kayıt üzerinde precision %92,24/recall %73,30; FinRCA 11.250 vaka üzerinde precision %92,88/recall %99,86. Ağırlıklı pilot ML oranlarının bunlardan sapması, LLM evren tahminlerine temkinli yaklaşmak gerektiğini gösterir.

## Araştırma yorumu ve sonraki geliştirme

İlk pilot, LLM'nin mevcut ML kararını doğrudan değiştirmesinin güvenilir kazanç sağlamadığını gösterir. Yerel model için eksik-kanıt istemi ile modelin çekimserlik eğilimi; EVREN için de kararların doğru ML alarmlarını söndürmesi incelenmelidir. Bunlar veri/istem etkisiyle ilgili araştırılacak açıklamalardır; nedensel olarak doğrulanmış sonuç değildir.

Destek dönemindeki geliştirme; daha yeterli ilişkisel kanıt getirme, hesaplanmış tutar/zaman ilişkilerinin sunumu, eksik kanıt ile normal kararın ayrılması, gerektiğinde System 1 hipoteziyle çalışan ayrı bir LLM koşulu ve birleştirme kuralının yalnız geliştirme verisinde belirlenmesi üzerine kurulabilir. Bu alternatifler henüz ölçülmedi. Bu pilotun sonuçlarına göre tasarlanan yöntemler aynı kayıtlarda bağımsız doğrulama yapılmış gibi sunulmayacaktır; ayrı geliştirme/kalibrasyon ve yeni test gerekir.

Başvuruda kullanılabilecek ön bulgu: **“İlk pilot, LLM entegrasyonunun tespit başarısını kendiliğinden artırmadığını; kanıt yeterliliği, çekimserlik ve seçici birleşim tasarımının ayrıca araştırılması gerektiğini göstermiştir.”**

## Bütünlük ve kapsam

Deney: `pilot-20261028-b`. Plan, kaynak kodu/istem/şema özetleri, örnekleme manifesti, cevap içermeyen girdiler, yanıt kilitleri ve değerlendirme kilitleri yerel `outputs/payables_system2_v1/` altında korunur. Yayımlanan toplu JSON sonuçları `docs/benchmarks/payables_system2_v1/` dizinindedir. Ham sağlayıcı yanıtları ve hesap kullanım metaverisi Git'e eklenmez; API anahtarı kaynaklara veya raporlara yazılmamıştır.

Önceden görülmüş sentetik V3 testleridir; bağımsız yeni kör test, farklı üretici, gerçek şirket veya hukuki ihlal doğrulaması değildir. FinRCA başlangıç kaydı verilmiş vaka görevidir; tüm şirket defterinde keşif ölçülmüş sayılmaz. Kaynaklar tek başarı yüzdesinde birleştirilmez.
