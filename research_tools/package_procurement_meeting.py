"""Package the reviewed meeting artifacts with a verified content inventory."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import zipfile

from procurement_legal.evaluation import verified_report
from procurement_legal.study import verified_bundle

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'output/meeting'


def main():
    bundle = verified_bundle(); previous = verified_report()
    assert bundle['controls']['cases'] == 720 and previous['cases'] == 67
    sources = [
        'output/pdf/satinalma-toplanti-2026-11-02.pdf',
        'docs/PROCUREMENT_STUDY_2026-11-02.md',
        'docs/benchmarks/procurement_study_v1/README.md',
        *['docs/benchmarks/procurement_study_v1/'+p for p in ('inputs.json','answers.json','controls.json','llm.json','release.json')],
        'docs/benchmarks/procurement_legal_v4_scenarios.json',
        'output/procurement-legal/source-recheck-20261102.json',
        'output/procurement-legal/snapshot-performance-20261102.json',
        'output/procurement-legal/workspace-20261102.json',
        'output/tests/procurement-meeting-20261102.xml',
        'output/tests/expert-packet-contract.json',
        'output/playwright/procurement-study/result.json',
        'output/playwright/procurement-project/result.json',
        'output/playwright/procurement-v4/result.json',
        'procurement_legal/corpus/registry.json',
    ]
    files = {p: (ROOT/p).read_bytes() for p in sources}
    guide = (ROOT/'HOCA_TOPLANTI_REHBERI.md').read_text(encoding='utf-8').split('## 1 Kasım 2026 · önceki anlatım')[0]
    # Include only the current presentation notes; historical links/claims are
    # retained in the source repository, not mixed into the meeting handout.
    guide = guide.replace('[toplantı paketi](output/meeting/satinalma-toplanti-2026-11-02.zip)', 'bu arşivdeki dosyalar')
    files['TOPLANTI_REHBERI.md'] = guide.encode('utf-8')
    files['BASLANGIC.md'] = '''# Satın alma araştırması - 2 Kasım 2026 toplantı paketi

1. `output/pdf/satinalma-toplanti-2026-11-02.pdf`: dört sayfalık toplantı notu.
2. `TOPLANTI_REHBERI.md`: bir dakikalık açılış, sekiz dakikalık gösterim ve danışman kararları.
3. `docs/PROCUREMENT_STUDY_2026-11-02.md`: yöntem, tekrar üretim ve açık sınırlar.
4. `docs/benchmarks/procurement_study_v1/`: 720 sentetik girdi, ayrı cevap anahtarı, kontrol/LLM raporları ve yayın içerik özetleri.
5. `output/procurement-legal/`: kaynak yeniden indirme, mevcut modellerin ayrı sonuçları ve toplu iş performans kaydı.
6. `output/tests/` ve `output/playwright/`: tamamlanmış doğrulama kayıtları.

Canlı gösterim: http://127.0.0.1:8775/proje-ozeti
Mevcut tez klasöründe başlatma: `powershell -ExecutionPolicy Bypass -File .\\run_web.ps1 -Port 8775`.
Bu arşiv toplantı belgeleri ve deney verilerini içerir; uygulama mevcut tez projesinden çalışır.

720 vaka geliştiricinin sentetik stres setidir; ilişkili 200 grup ve 10 kontrol ailesi vardır. Bağımsız uzman testi değildir. 12 seçili örnekte 11 gerçek yerel LLM çağrısı, 10 mekanik kabul, 1 kaynak özetine dönüş, 1 çağrısız bulgusuz sonuç vardır. Mekanik kabul anlamsal/hukuki doğruluk değildir; gözlenen anlam sorunları yöntem notunda korunmuştur. İnsan puanları boştur. 5018 m.33 güncel değişiklik zinciri açık kalır.

`MANIFEST.json` arşiv içeriğinin SHA-256 özetlerini verir; dijital imza veya uzman kimlik doğrulaması değildir. `registry.json` resmî kaynakların konum ve bütünlük sicilidir; asıl kaynak dosyaları mevcut projede bulunur.
'''.encode('utf-8')
    manifest = {'generated_at': datetime.now(timezone.utc).isoformat(), 'purpose': 'meeting_artifacts',
                'synthetic': True, 'expert_validated': False, 'legal_accuracy': None,
                'files': {p: {'sha256': hashlib.sha256(b).hexdigest(), 'bytes': len(b)} for p,b in sorted(files.items())}}
    files['MANIFEST.json'] = (json.dumps(manifest, ensure_ascii=False, indent=2)+'\n').encode('utf-8')
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT/'satinalma-toplanti-2026-11-02.zip'
    with zipfile.ZipFile(target, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items(): archive.writestr(name, content)
    with zipfile.ZipFile(target) as archive:
        if archive.testzip() is not None: raise ValueError('archive_crc_failed')
        for name, entry in manifest['files'].items():
            if hashlib.sha256(archive.read(name)).hexdigest() != entry['sha256']: raise ValueError('archive_hash_failed')
    result = {'path': str(target), 'files': len(files), 'bytes': target.stat().st_size,
              'sha256': hashlib.sha256(target.read_bytes()).hexdigest(), 'all_entries_verified': True}
    (OUT/'verification-20261102.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__': main()
