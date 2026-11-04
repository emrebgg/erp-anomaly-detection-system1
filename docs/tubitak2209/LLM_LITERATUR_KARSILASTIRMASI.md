# LLM ile anomali tespiti · kaynaklı ön karşılaştırma

28 Ekim 2026. Bu not başvurunun literatür bölümünü destekler. Aşağıdaki yayın oranları bizim modellerimizin veya fatura/ödeme veri evrenimizin sonucu değildir.

## Doğrudan precision/recall bildiren örnek

Zhao ve arkadaşlarının TAD-GP çalışması (Scientific Reports, 2025), siber güvenlik tablolarında LLM tabanlı anomali tespitini inceler. Yayının Tablo 2'sinden:

| Model/koşul | Precision | Recall | F1 |
|---|---:|---:|---:|
| Gemma-7b-it · TAD-GP | %79,37 | %80,00 | %78,79 |
| GPT-3.5-turbo | %77,97 | %66,67 | %71,46 |
| Llama-2-70b-chat | %61,38 | %92,87 | %72,48 |

Bu çalışma KDD99, CICIDS2017 ve UNSW-NB15 kaynaklarına dayanır; ön işlemde normal/anomali örneklemesi dengelenir. Finansal mutabakat görevi veya doğal işletme prevalansı değildir. Tablo 2 yayının karşılaştırma özetidir; bizim kaynaklarımızda beklenen precision/recall olarak kullanılamaz. Recall artarken precision düşebileceğini gösteren ilgili bir örnektir.

Kaynak: Zhao, X., Leng, X., Wang, L., Wang, N. ve Liu, Y. (2025). Efficient anomaly detection in tabular cybersecurity data using large language models. Scientific Reports 15, 3344. DOI:10.1038/s41598-025-88050-z. [Yayıncı metni](https://www.nature.com/articles/s41598-025-88050-z), Tablo2.

## Finansal kanıt getirme ile sınıflandırmayı ayıran örnek

FinRCA-Bench (Ghawate,2026), aynı LLM altında kanıt getirme yöntemlerini karşılaştırır:

| Ölçüt | Dense RAG + LLM | TPGR + LLM |
|---|---:|---:|
| 16 sınıflı tam doğruluk | %2,05 | %72,44 |
| Zorunlu kayıtları getirmede macro recall | %0,83 | %77,70 |

**İkinci satır anomali yakalama recall'ı değildir.** Birinci satır da precision değildir. Makale doğrudan LLM kolunun tamamlanmadığını bildirir; bunun için tamamlanmış test skoru uydurulamaz. Sınıf uzayı, kanıt getirme ve değerlendirme birimleri farklı olduğundan bu sayılar bizim altı sınıflı görevimizle yarış tablosuna konmaz.

Kaynak: Ghawate,P. (2026). FinRCA-Bench: Benchmarking Evidence Retrieval and Reasoning for Financial AI Systems. DOI:10.48550/arXiv.2608.18534. [Özet](https://arxiv.org/abs/2608.18534), [tam metin](https://arxiv.org/pdf/2608.18534), Bölüm5.6 ve7.4.

## Başvurunun konumlandırılması için diğer birincil kaynaklar

| Çalışma | Başvuruyla ilişkisi | Doğrudan karşılaştırma sınırı |
|---|---|---|
| Schreyer ve ark. · muhasebe fişlerinde derin otoenkoder | Muhasebe kayıtlarında anomali ve yanlış alarm probleminin önceki araştırması | LLM veya satıcı faturası/ödeme mutabakatı deneyi değildir |
| TABARD · EMNLP 2025 | Tablosal tutarsızlıkların türü ve istem tasarımının LLM başarısına etkisi | Veri birimleri ve hata sınıfları farklıdır |
| RegValidator · ACL 2026 | Veri doğrulama ile mevzuat yönlendirmeli LLM incelemesinin birleştirilmesi | Farklı veri ve düzenlemeler; Türk mevzuatı doğrulaması sağlamaz |

- Schreyer,M. ve ark. Detection of Anomalies in Large Scale Accounting Data using Deep Autoencoder Networks. 2017; güncellenmiş sürüm2018. DOI:10.48550/arXiv.1709.05254. https://arxiv.org/abs/1709.05254
- Roy Choudhury,M. ve ark. TABARD: A Novel Benchmark for Tabular Anomaly Analysis, Reasoning and Detection. Findings of EMNLP 2025. https://aclanthology.org/2025.findings-emnlp.1189/
- Huang,H. ve ark. Integrating Data Validation with Large Language Models for Regulation-Guided Tabular Anomaly Detection. ACL 2026. DOI:10.18653/v1/2026.acl-long.297. https://aclanthology.org/2026.acl-long.297/

## Bizim deneyimizin bu kaynaklardan ayrımı

Bizim pilotta ML, ortak operasyonel kanıtla çalışan LLM ve seçici birleşim aynı kayıtlarda sınanır; yerel Qwen3.5 ile ücretsiz EVREN DeepSeek koşulları ayrı raporlanır. Hata ve çekimserlikler paydada korunur. Hem ML alarmı hem alarm olmayan kayıtlar örneklenir; örneklem sonuçları ile ağırlıklı evren tahminleri ayrılır. Bu düzenin özgün değeri, ilgili çalışmalarla koşul koşul karşılaştırılarak savunulmalıdır; dünya ilki veya bütün LLM'lerden üstünlük iddiası kurulmaz.
