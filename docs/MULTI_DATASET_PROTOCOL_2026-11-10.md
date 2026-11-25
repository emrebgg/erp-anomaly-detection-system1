# Çok veri seti ve başlık kapsamı protokolü

10 Kasım 2026. Yeni çalışma, önceki BPI taramasını korur. Veri seti sayısı ile
bağımsız yayıncı/kaynak ailesi ayrı sayılır. Aynı kaynağın bölümleri bağımsız veri
seti başarısı olarak toplanmaz. Yeni deneyler görülmüş kaynaklarda geliştirme
kontrolüdür; kör test veya gerçek kurum başarısı olarak sunulmaz.

Uygulanacak kaynaklar: BPI 2019; SynB2B; FinRCA'nın 14 operasyon tablosu;
SAP IDES muhasebe ve değişiklik tabloları; ERPsim'in beş kaynak koşusu;
Contracts Finder Ocak 2025 OCDS yayını; Avrupa kamu ihale kartelleri;
Invoice Agent'ın 50 yapılandırılmış fatura örneği; ayrı belirtilen geliştirici
satın alma, süreç, ihale, sözleşme, banka ve yıllık bütçe kontrol korpusları.

Ek dış kaynak araştırmasıyla OCEL SAP P2P simülasyonu ve NAO Ocak/Mart
2026 gerçek ödeme yayınları indirildi; aynı kabul koşullarıyla kapsama eklendi.
Kanada'nın erişim sınırına takılan kaynağı çalışan veri sayısına alınmadı.

Kabul koşulları:

- Her kaynakta köken, lisans, özgün dosya kimliği, alan dönüşümleri ve tam/altküme kapsamı.
- Kaynakta bulunan alanlarla canlı hesap; eksik sipariş/kabul/kurum/tarih uydurulmaması.
- ML girdilerinden yayıncı etiketleri ve açıklama/yanıt alanlarının çıkarılması.
- Öğrenme, kalibrasyon ve değerlendirmede aynı kaynak grubunun paylaşılmaması;
  ölçümün geliştirici/kaynak etiketinin niteliğiyle birlikte raporlanması.
- Kural, ML ve süreç bulgularının ayrı kökenlerle, ham kayda ve hesaba bağlanması.
- Ülke, kurum ve işlem tarihi uygun olduğunda mevcut mevzuat motoru ve sorgulu RAG;
  uygun olmadığında kayıtlı çekimserlik. Yabancı veriye Türk kanunu yakıştırılmaması.
- Gerçek yerel model isteği/yanıtı ve başarısızlıklarının korunması; çalışmayan
  adımın başarı veya önceden hazır metnin model üretimi sayılmaması.
- Kaynak × kayıt hazırlama/kural/ML/süreç/RAG/LLM matrisi; uygulanamayan hücrede gerekçe.
- Arayüzden çoklu gerçek çalışma, kayıt inceleme, kaynaklı rapor indirme ve yeniden üretim.

Bir kaynağın bütün alanları taşımaması, sonuçta açık kapsam sınırıdır. Başlığın
bütün işlevleri uygun kaynaklarda birlikte; diğer kaynaklarda uygulanabilen
işlevler ve çekimserlik birlikte doğrulanır. Uzman hukuk doğruluğu iddia edilmez.
