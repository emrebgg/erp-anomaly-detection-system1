# Proje değerlendirmesi · 17 Aralık 2026

Soru: sistem, ERP/satın alma verisinde anomalileri **gerçek veri setlerinde yüksek doğrulukla** buluyor mu ve her uyarının
**mevzuata uygun LLM gerekçesi** güvenilir mi? Kısa cevap: **mimari ve ölçüm disiplini güçlü, ama ikisi de gerçek veride
kanıtlanmış değil.** Aşağıdaki her satır depodaki kayıtlara dayanır; ölçülmeyen şey ölçülmedi diye yazılmıştır.

## 1. Bu oturumda birleştirilen iş (durum)

| PR | İçerik | Karar |
|---|---|---|
| #21 | Windows junction testleri, `exceljs` kaldırıldı (npm audit 7 → 0), CI parçalama (`--shard`) | Birleştirildi (CI temizdi) |
| #22–#28 (yığın) | Ek metin denetimi, inceleme araçları, ölçek, kalibrasyon, Excel, atıf denetimi, yeni inceleme işaretleri (kör 921–926, 941–946) | Birleştirildi (aralarında çakışma yok) |
| #20 | Uzman doğrulama protokolü ve örnek set | Birleştirildi (yalnız yeni dosya) |
| #19 | IEEE-CIS iyileştirmesi, AB kartelleri ülke-dışarıda CV | Birleştirildi (dondurulmuş kayıtlara dokunmuyor) |
| #29 | Arayüz: hızlı inceleme, erişilebilirlik | Birleştirildi; `ErpAuditPage.tsx` import satırı çakışması elle çözüldü |

Doğrulama (birleşik aday): `tsc`, `eslint`, `vitest` 88/88, `vite build` temiz. Python (birleşik adayda, düzeltme sonrası): ERP denetimi, V3 gerekçe, HTTP sınırı, API sözleşmesi, ana korpus bütünlüğü (freeze/history/snapshot), uzman doğrulama ve junction testleri: **237 geçti, 10 atlandı, 0 hata** (8 dk 13 sn).
**Birleşimde bulunan hata:** `erp_audit/scale.py` `import resource` kullanıyordu; bu modül Windows'ta yok, bu yüzden
`test_erp_audit_scale_calibration.py` Windows'ta toplanamıyordu. Düzeltildi (Windows'ta tepe bellek `null`).
Tam Python paketi seri koşuda zaman sınırına takıldı; CI'daki parçalı koşu (#21) bunun için vardır.

## 2. Güçlü yanlar

1. **Doğru mimari ayrımı:** aday arama → değiştirilmemiş kural motoruyla teyit → işlem tarihinde geçerli hüküm paketi → yerel LLM taslağı → doğrulayıcı. LLM yeni hüküm uyduramaz; sayı, kaynak ve kesin hüküm denetlenir.
2. **Ölçüm dürüstlüğü:** önceden kayıtlı kör testler (911–916, 921–926, 931–936, 941–946), commit'li protokoller, kullanılmış tohumların yasaklanması, post-hoc kararların açıkça yazılması.
3. **Mevzuat tarihselliği:** 22/d limitleri yıl yıl (2024 eki + 2025/2026 çekirdekte), kurum kapsamı kapısı.
4. **Yerel LLM:** veri dışarı çıkmıyor; kamu/sağlık verisi için doğru tasarım.
5. **Ürün katmanı:** Excel/JSON yükleme, inceleme durumu, tedarikçi riski, yazdırılabilir rapor, klavye ile hızlı inceleme, erişilebilirlik.

## 3. Eksikler (önem sırasıyla)

### 3.1 Gerçek veride doğruluk kanıtı yok (kritik)

- Yüksek sayılar (isabet %99,3–99,5, yakalama %97,0–98,7) **sentetik** hastane defterindedir ve etiketleri aynı geliştirici yazmıştır.
  Kural türlerinde etiket tanımı ile dedektör tanımı örtüştüğü için %100'e yakın sonuç **tanım uyumunu** gösterir, gerçek başarıyı değil (belgede de yazılı).
  Tek gerçekten bilgi veren sonuç: yakın-mükerrer eşleştirici (yalnız birebir kural %28,3 → eşleştirici %92–98 yakalama).
- Gerçek veri durumu:
  - BPI 2019 (251.734 kalem): **etiketsiz**; içe aktarıcı (#22) fixture ile test edildi, **gerçek log bu ortamda hiç koşulmadı** (figshare buluttan erişilemiyor).
  - ULB kart sahtekârlığı gerçek ve etiketli ama ERP/satın alma değil.
  - IEEE-CIS F1 ≈ %41, AB kartelleri F1 ≈ %52 (seçilim yanlılığı), SAP BKPF = 32 şablonun çoğaltılması: hiçbiri "yüksek doğruluk" değil.
- **Sonuç:** "gerçek ERP/satın alma verisinde yüksek doğrulukla anomali buluyor" cümlesi bugün **desteklenmiyor**. Desteklenen cümle: "sentetik, kural tanımlı defterde yüksek; gerçek veride etiketsiz inceleme adayı üretir".
- Gerçekçi çıkış yolu (bkz. bulut istemi, iş A ve C): (a) bağımsız denetim etiketli herhangi bir gerçek satın alma kaynağı (Prozorro ihlal izleme, Opentender kırmızı bayrakları = **vekil** etiket, SECOP/CompraNet yaptırımları); (b) olmazsa BPI 2019 gibi gerçek bir logda **rastgele örnekli elle denetim** ile precision@k ve güven aralığı (recall bilinemez, açıkça yazılır).

### 3.2 LLM gerekçesinin hukuki doğruluğu bağımsız ölçülmedi (kritik)

- `legal_validation: false`, `semantic_validation: false`, `expert_evaluation_performed: false` bayrakları doğru biçimde duruyor; uzman değerlendirmesi yapılmadı (#20 protokolü hazır, uygulayıcı yok).
- Doğrulayıcı yüzeyseldir: "20.000 / 3.000 gün" gibi sayı hatası ve "aykırı olduğu açıktır" kalıbı V3'ten geçti (#20, #22'de uyarıya çevrildi, V3 değişmediği için engellenmiyor).
- Tekrarlanabilirlik: sıcaklık 0'da bile metin 46 uyarının yalnız 14'ünde aynı. Kabul/ret aynı kalıyor, metin kalmıyor.
- İstem karşılaştırması 3 sonuçsuz, 4 (955–958) yerelde koşulmayı bekliyor (`llm_prompt_roles1_955.json` izlenmeyen, **kısmi** çıktı olarak diskte duruyor; commit edilmedi).
- Bağımsız ölçüt yok: Sayıştay 8. Daire ve Kamu İhale Kurulu kararları gerçek "olay → ihlal edilen hüküm" çiftleri sağlar; bunlarla hüküm isabeti hiç ölçülmedi (bulut istemi iş B).

### 3.3 Mevzuat kapsamı ve güncelliği

- Korpus ≤ 03.11.2026; sonrasında değişiklik taraması yapılmadı. `resmigazete.gov.tr` tarayıcı dışı istemciyi reddettiği için otomatik güncellik denetimi yok.
- Yalnız beş çekirdek metin: 4734 m.5, DT Yönetmeliği m.4/m.14, 5018 m.33/71, VUK m.230, 22/d limiti. Eksik: 4734 m.21 diğer istisnalar, 4735 sözleşme artışı/fiyat farkı, KDV/stopaj (KDVK, GİB e-fatura), 6183, Genel Tebliğler, kurum iç yönergeleri.
- `docs/ERP_AUDIT_2026-12-16.md` §15'teki "Ocak 2025 ve öncesi limit yok" satırı eskidir (2024 eki var); belge düzeltilmeli.

### 3.4 Anomali kapsamı

- 8 uyarı türü + 6 inceleme işareti. Yok: fiyat sapması ve kalem miktarı, sözleşme artışı, görev ayrılığı (isteyen = onaylayan = ödeyen), IBAN/banka değişikliği, hafta sonu/tatil kaydı, Benford, ihale düzeyi (ihaleye fesat, kartel, tek teklifçi).
- Bunların bir kısmı tek vaka modüllerinde (`procurement_*`) var ama defter taramasına bağlı değil.
- `siparişten önce tarihli fatura` işareti: sentetik benzer-normallerde isabet %66,7; korpusta hüküm yok (doğru şekilde işaret olarak kalıyor).

### 3.5 Gerçek ERP'ye bağlanabilirlik

- Girdi yalnız tek şemalı JSON/Excel. SAP (EKKO/EKPO/RBKP/BSEG/EKBE), Logo, Mikro, Netsis dışa aktarımları için **alan eşleme katmanı yok**; kurumdan gelen gerçek veri, eşleme varsayımları doğrulanmadan sonuç üretir.
- Rol/kimlik alanları (alıcı/tedarikçi, 22/d dosya referansı) gerçek ERP'de sıklıkla boş; sentetik veri bu eksikliği taklit etmiyor. Eksik alan kaynaklı yanlış alarmın gerçek oranı bilinmiyor.

### 3.6 Mühendislik ve süreç

- İki metin denetçisi (`prose_lint.py`, `prose_audit.py`) çakışıyor; tek yerde toplanmalı (V3'e dokunmadan).
- CI tek başına 20 dakikayı aşıyordu; #21 parçalıyor, ancak koşucu 2 vCPU ve en uzun parça ~13,5 dk: sınır çok yakın.
- Depo çok geniş (onlarca ayrı araştırma paketi, 40+ belge). Yeni geliştirici veya jüri için tek giriş yolu `docs/NEXT_SESSION_PROMPT.md` ve bu belge; README çok uzun.
- Eski `codex/*` dalları (yaklaşık 20) ve `develop` (271 commit önde) birikmiş; `main` ile ilişkisi belirsiz, temizlik/arşiv kararı kullanıcının.
- Tohum havuzu tükeniyor: kör testler aynı üreteci kullanıyor; yeni bir kör test aynı jeneratör kusurlarını paylaşır.

## 4. Önerilen sıra

1. **Gerçek etiketli kaynak veya elle örneklem ölçümü** (bulut istemi A, C): tezin en zayıf noktasını kapatır.
2. **Resmî bulgularla hüküm isabeti** (B): LLM'siz, tekrarlanabilir; mevzuat iddiasının tek bağımsız ölçüsü.
3. Yerelde Ollama ile karşılaştırma 4 ve yeni kör LLM setleri (bulut yapamaz).
4. SAP/Logo alan eşleme katmanı ve gerçek dışa aktarım örnekleriyle deneme.
5. Mevzuat güncelliği: Kasım sonrası değişiklik taraması (kullanıcının tarayıcısından Resmî Gazete).
6. Çift denetçi birleştirmesi, README sadeleştirmesi, eski dal arşivi.
