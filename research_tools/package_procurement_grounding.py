"""Meeting package with current PDF, imports, immutable records and test proof."""
import hashlib
import json
from pathlib import Path
import zipfile

from procurement_grounding.study import verify
from research_tools.audit_5018_sources import verify as verify_5018
from procurement_llm_study.core import ROOT, file_sha, read, write

OUT = ROOT / 'output/meeting/tez-kanita-bagli-aciklama-2026-11-02.zip'


def main():
    proof = verify(ROOT/'docs/benchmarks/procurement_grounding_v1')
    audit_5018 = verify_5018()
    examples = ROOT/'output/procurement-grounding/ornekler'
    for item in read(ROOT/'docs/benchmarks/procurement_grounding_v1/inputs.json')[:12]:
        body = item['input']; body['provider'] = 'template'
        write(examples/(item['variant']+'.json'), body)
    names = [
        'output/pdf/tez-kanita-bagli-aciklama-2026-11-02.pdf', 'output/meeting/grounding-claim-audit.md',
        'docs/PROCUREMENT_GROUNDING_PLAN.md', 'docs/PROCUREMENT_GROUNDING_RESULTS.md',
        'docs/5018_SOURCE_AUDIT.md', 'research_tools/audit_5018_sources.py', 'tests/test_5018_source_audit.py',
        'output/tests/5018-source-audit.xml',
        'docs/THESIS_METHOD_AND_EVALUATION.md', 'docs/THESIS_NO_EXPERT_ROUTE.md', 'docs/THESIS_PROGRESS_2026-11-02.md',
        'docs/PROCUREMENT_LLM_PLAN.md', 'docs/PROCUREMENT_LLM_RESULTS.md', 'docs/PROCUREMENT_DATA_V2.md',
        'docs/REPEAT_SPECIALIST_PLAN.md', 'docs/REPEAT_SPECIALIST_RESULTS.md',
        'docs/research/TYPED_EXPLANATION_NOTES_2026-11-02.md', 'docs/research/typed_explanation_sources_2026-11-02.bib',
        'docs/research/thesis_core_sources_2026-11-02.bib', 'HOCA_TOPLANTI_REHBERI.md',
        'procurement_legal/corpus/registry.json',
        'tests/test_procurement_grounding.py', 'tests/test_procurement_grounding_study.py', 'tests/test_procurement_grounding_service.py',
        'web/src/lib/procurement-grounding.ts', 'web/src/components/procurement-grounded-explanation.tsx',
        'web/src/components/procurement-grounding-study.tsx', 'web/e2e/smoke-procurement-grounding.cjs',
        'output/tests/procurement-grounding-all.xml', 'output/tests/procurement-grounding-delivery.json',
        'output/tests/procurement-grounding-imports.json',
        'output/playwright/procurement-grounding/result.json', 'output/playwright/procurement-grounding/evidence-desktop.png',
        'output/playwright/procurement-project/result.json', 'output/playwright/procurement-v4/result.json',
        'research_tools/report_procurement_grounding.py', 'research_tools/build_grounding_brief_pdf.py',
        'research_tools/package_procurement_grounding.py',
    ]
    folders = ['docs/benchmarks/procurement_grounding_v1', 'docs/benchmarks/procurement_llm_v1',
               'docs/research/5018_source_audit_2026-11-02',
               'docs/benchmarks/repeat_specialist_v1', 'docs/figures/procurement_grounding_v1',
               'output/procurement-grounding/ornekler']
    paths = {ROOT/n for n in names}
    paths.update((ROOT/'procurement_grounding').glob('*.py'))
    paths.update(p for folder in folders for p in (ROOT/folder).rglob('*') if p.is_file())
    assert all(p.is_file() and p.resolve().is_relative_to(ROOT.resolve()) for p in paths)
    manifest = {'kind': 'grounded_explanation_meeting_package', 'version': '2026-11-02',
                'verification': proof, 'source_audit_5018': audit_5018,
                'expert_validated': False, 'semantic_accuracy': None, 'legal_accuracy': None,
                'files': {p.relative_to(ROOT).as_posix(): file_sha(p) for p in sorted(paths)}}
    guide = '''# Güncel toplantı paketi - kanıta bağlı açıklama

Önce output/pdf/tez-kanita-bagli-aciklama-2026-11-02.pdf dosyasını açın (3 sayfa).
Tam sonuç: docs/PROCUREMENT_GROUNDING_RESULTS.md. Ön plan, ham yanıt ve kaynakça dahil.

Uygulama: http://127.0.0.1:8775/satin-alma-inceleme
Proje özeti: http://127.0.0.1:8775/proje-ozeti

output/procurement-grounding/ornekler/ altındaki 12 JSON dosyasından birini
inceleme ekranına yükleyin. İncelemeyi başlatın, sonuçlardaki Kanıta bağlı
açıklama panelini açın. Varsayılan model çağırmaz; model yalnız sunumu seçebilir.
Referans eksikliği gerçek belgenin bulunmadığına dair kesin karar değildir.

Yeni deney: 60 girdi, 126 benzersiz model çağrısı, 24 tekrar kullanım.
Mevcut metin sözleşmesi 43/46, ek alanlarla 37/46. Olumsuz sonuç korunur.
Sunum seçimi 34/34, daha dar bir görev; genel anlam veya hukuk başarısı değildir.
93 ilgili test ve üç gerçek tarayıcı akışı geçti.
Paketin 12 örneği içe alma, inceleme ve kanıta bağlı açıklama işlemlerinden geçti.
Ek 5018 kaynak denetiminde dört test geçti. docs/5018_SOURCE_AUDIT.md belgesinde
doğrulanan tarihsel bağlantı ile doğrulanamayan 2026 güncellik zinciri ayrılır.
Madde yeni bir güncel LLM dayanağı olarak etkinleştirilmedi.

MANIFEST.json her dosyanın SHA-256 özetidir. Paket toplantı okuması ve denetim
kayıtları içindir; tam çalışma ortamı ve büyük eğitim modelleri asıl projededir.
Asıl proje ortamında yeni model çağrısı olmadan doğrulama:

.venv/Scripts/python.exe -m procurement_grounding.study verify --folder docs/benchmarks/procurement_grounding_v1

Uzman, gerçek kurum performansı ve insan okunabilirliği ölçülmedi.
Önceki model ve açıklama deneyleri ayrı dosyalarda korunur.
'''
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUT,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for path in sorted(paths): archive.write(path,path.relative_to(ROOT).as_posix())
        archive.writestr('ONCE_OKU.md',guide)
        archive.writestr('MANIFEST.json',json.dumps(manifest,ensure_ascii=False,indent=2))
    with zipfile.ZipFile(OUT) as archive:
        assert archive.testzip() is None
        assert len(archive.namelist()) == len(set(archive.namelist()))
        for name,sha in manifest['files'].items(): assert hashlib.sha256(archive.read(name)).hexdigest()==sha
    result={'package':str(OUT),'files':len(paths)+2,'bytes':OUT.stat().st_size,'sha256':file_sha(OUT),'all_members_verified':True}
    write(ROOT/'output/tests/procurement-grounding-package.json',result)
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__': main()
