# BPI 2019 eşleme v3 · bağımsız tekrar · ön kayıt (18.12.2026)

`protocol_v3.md` ile aynı yöntem, aynı kod (commit `d487406`), **kullanılmamış tohumlar**. Amaç: v3 sonucunun tohum
seçimine bağlı olmadığını göstermek. Bu dosya koşudan önce commit'lenir; koşudan sonra değiştirilmez.

- Enjeksiyon: tohum **991–996** (parça sırasıyla), parça başı tür başına 50. Geliştirme koşusu yok.
- Doğal uyarı örneği: **tohum 964**, 100 uyarı, aynı yazılı ölçüt. Gözden geçiren Claude'dur, insan denetçi değildir.
- `erp_audit/`, `research_tools/bpi_injection.py` ve `research_tools/bpi2019_alert_review.py` değişmez.

Başarı ölçütü (`protocol_v3.md` ile aynı): her iki türde yakalama ≥ %95 ve enjeksiyon kaynaklı isabet ≥ %95; örnekte
belirsiz fazla ödeme ≤ 30; kabulden önce ödemede meşru süreç = 0. Ölçüt tutmazsa sonuç olduğu gibi yazılır.

Not: doğal uyarı nüfusu (218) aynıdır; 964 örneği 963 ile çakışabilir. Çakışan uyarı sayısı raporlanır.
Sonuç: `result_v3_replication.json`, `bpi2019_alert_review_v3_964.json`.
