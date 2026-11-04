"""Package the current meeting snapshot and verify every ZIP member."""
import json
from pathlib import Path
import zipfile

from procurement_llm_study.core import ROOT, file_sha, write
from procurement_llm_study.pipeline import verify

OUT = ROOT / 'output/meeting/tez-uzmansiz-calisma-2026-11-02.zip'


def main():
    proof = verify(ROOT / 'docs/benchmarks/procurement_llm_v1')
    names = [
        'output/pdf/tez-uzmansiz-deneyler-2026-11-02.pdf', 'output/meeting/llm-v1-claim-audit.md',
        'docs/THESIS_NO_EXPERT_ROUTE.md', 'docs/THESIS_METHOD_AND_EVALUATION.md',
        'docs/THESIS_PROGRESS_2026-11-02.md', 'docs/PROCUREMENT_LLM_PLAN.md', 'docs/PROCUREMENT_LLM_RESULTS.md',
        'docs/REPEAT_SPECIALIST_PLAN.md', 'docs/REPEAT_SPECIALIST_RESULTS.md', 'docs/PROCUREMENT_DATA_V2.md',
        'docs/research/thesis_core_sources_2026-11-02.bib', 'HOCA_TOPLANTI_REHBERI.md', 'KAPSAM.md',
        'procurement_legal/corpus/registry.json', 'tests/test_procurement_llm_study.py',
        'output/tests/procurement-llm-study.xml', 'output/tests/procurement-llm-delivery.json',
        'research_tools/report_procurement_llm.py', 'research_tools/build_no_expert_brief_pdf.py',
        'research_tools/package_no_expert_meeting.py',
    ]
    folders = ['docs/benchmarks/procurement_llm_v1', 'docs/benchmarks/repeat_specialist_v1',
               'docs/benchmarks/procurement_data_v2', 'docs/figures/procurement_llm_v1',
               'docs/figures/repeat_specialist_v1', 'output/procurement-data-v2/ornekler']
    paths = {ROOT / name for name in names}
    paths.update((ROOT / 'procurement_llm_study').glob('*.py'))
    paths.update(p for folder in folders for p in (ROOT / folder).rglob('*') if p.is_file())
    assert all(p.is_file() and p.resolve().is_relative_to(ROOT.resolve()) for p in paths)
    manifest = {'kind': 'meeting_reading_and_audit_package', 'version': '2026-11-02-no-expert',
                'llm_verification': proof, 'expert_validated': False, 'legal_accuracy': None,
                'files': {p.relative_to(ROOT).as_posix(): file_sha(p) for p in sorted(paths)}}
    guide = '''# Tez toplantı paketi - 2 Kasım 2026

Önce output/pdf/tez-uzmansiz-deneyler-2026-11-02.pdf dosyasını açın (3 sayfa).
Güncel kapsam: docs/THESIS_NO_EXPERT_ROUTE.md. Uzman ve gerçek kurum erişimi yok.
Yeni açıklama deneyinin tam raporu: docs/PROCUREMENT_LLM_RESULTS.md.
Ham metin okuma eki: output/meeting/llm-v1-claim-audit.md.

LLM: aynı 48 vaka, 72 gerçek çağrı; JSON 28/36, şema 34/36 sözleşme geçişi.
Her kolda bulgusuz 12 vaka çağrılmadı. Anlam/hukuk doğruluğu ölçülmedi.
Önceki tespit deneyinin olumsuz birincil sonucu ve V2'nin 36 uyuşmazlığı korunur.

Ham cevaplar ve deney kilitleri docs/benchmarks/procurement_llm_v1/ içindedir.
MANIFEST.json her dosyanın SHA-256 özetini içerir. Kod ve kaynakları aynı olan
asıl proje ortamında şu işlem yeni model çağrısı yapmadan yeniden doğrular:

.venv/Scripts/python.exe -m procurement_llm_study.pipeline verify --folder docs/benchmarks/procurement_llm_v1

Bu paket toplantı okuması ve deney kayıtları içindir. Tam eğitim modeli/veri
ortamı asıl projede korunur. Şekillerin PNG ve SVG kopyaları paylaşılabilir.
Uzman görüşü ve insan okunabilirliği puanları üretilmedi; doldurulmuş gibi sunulmaz.
'''
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUT, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(paths):
            archive.write(path, path.relative_to(ROOT).as_posix())
        archive.writestr('MANIFEST.json', json.dumps(manifest, ensure_ascii=False, indent=2))
        archive.writestr('ONCE_OKU.md', guide)
    import hashlib
    with zipfile.ZipFile(OUT) as archive:
        assert archive.testzip() is None
        assert len(archive.namelist()) == len(set(archive.namelist()))
        for name, expected in manifest['files'].items():
            assert hashlib.sha256(archive.read(name)).hexdigest() == expected, name
    result = {'package': str(OUT), 'files': len(paths)+2, 'bytes': OUT.stat().st_size,
              'sha256': file_sha(OUT), 'all_members_verified': True}
    write(ROOT / 'output/tests/no-expert-meeting-package.json', result)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
