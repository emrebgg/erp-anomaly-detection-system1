"""Create the new annual-cap source edition from audited official captures."""
from hashlib import sha256
from pathlib import Path
import json
import shutil
from procurement_legal.corpus import docx_paragraphs

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT/'output/goal-budget-cap-audit'
TARGET = ROOT/'procurement_budget'


def build():
    assert json.loads((AUDIT/'source-audit.json').read_text(encoding='utf-8'))['passed']
    assert json.loads((AUDIT/'refresh-2026-11-04.json').read_text(encoding='utf-8'))['passed']
    directory = TARGET/'corpus'
    directory.mkdir(parents=True, exist_ok=False)
    documents = {}
    captures = [
        ('law', '4734.docx', AUDIT/'refresh-2026-11-04/4734-current.docx', 'https://dosyalar.kik.gov.tr/genel/IhaleGovTr/Kanunlar/4734.docx', 'docx'),
        ('teblig', '62i.docx', AUDIT/'refresh-2026-11-04/62i-current.docx', 'https://www.kik.gov.tr/DokumanDownload.aspx?DokumanID=1223', 'docx'),
        ('publication', '31351.pdf', AUDIT/'sources/62i-official-publication.pdf', 'https://dosyalar.kik.gov.tr/genel/IhaleGovTr/31351.pdf', 'pdf'),
        ('amendment', '4964.html', AUDIT/'sources/4964-tbmm.html', 'https://cdn.tbmm.gov.tr/KKBSPublicFile/D22/Y1/T1/KanunMetni/64e77265-29e5-4987-af1b-3403c4302a41.html', 'html_cp1254'),
        ('limits2025', 'limits-2025.docx', AUDIT/'refresh-2026-11-04/limit-2025.docx', 'https://www.kik.gov.tr/DokumanDownload.aspx?DokumanID=1473', 'docx'),
        ('limits2026', 'limits-2026.docx', AUDIT/'refresh-2026-11-04/limit-2026.docx', 'https://www.kik.gov.tr/DokumanDownload.aspx?DokumanID=1541', 'docx'),
    ]
    for identity, file, source, url, kind in captures:
        shutil.copy2(source, directory/file)
        documents[identity] = {'file': file, 'url': url, 'kind': kind, 'sha256': sha256(source.read_bytes()).hexdigest()}
    excerpts = []
    def excerpt(identity, document, indices, article):
        paragraphs = docx_paragraphs((directory/documents[document]['file']).read_bytes())
        text = '\n'.join(paragraphs[i] for i in indices)
        excerpts.append({'id': identity, 'document_id': document, 'paragraph_indices': list(indices),
                         'article': article, 'text': text, 'text_sha256': sha256(text.encode()).hexdigest()})
    excerpt('4734-62i', 'law', [1065], '62/1-(ı)')
    excerpt('4734-4964-publication', 'law', [1432, 1433], '4964 yayım kaydı')
    for identity, indices, article in [
        ('62i-4-2', [27], '4/2'), ('62i-4-3', [28], '4/3'), ('62i-4-4', [29], '4/4'),
        ('62i-4-5', range(30, 34), '4/5'), ('62i-4-6', range(34, 38), '4/6'),
        ('62i-5-3', range(41, 46), '5/3'), ('62i-5-7', [54], '5/7'), ('62i-5-8', [55], '5/8'),
        ('62i-6-4', [61], '6/4'), ('62i-7', [64], '7')]:
        excerpt(identity, 'teblig', indices, article)
    periods = []
    for year, paragraph, start, end, f, metropolitan, other in [
        (2025, 22, '2025-02-01', '2026-01-31', '2668214', '800366', '266618'),
        (2026, 18, '2026-02-01', None, '3406508', '1021827', '340391')]:
        document = f'limits{year}'
        excerpt(f'limits-{year}-21f', document, [paragraph], '3 · 21/f limiti')
        excerpt(f'limits-{year}-22d', document, [paragraph+1], '3 · 22/d limitleri')
        effectivity = 33 if year == 2025 else 29
        excerpt(f'limits-{year}-effectivity', document, [effectivity], '5 · yürürlük')
        periods.append({'effective_from': start, 'effective_to': end, 'document_id': document,
                        'negotiated_21f': f, 'direct_22d_metropolitan': metropolitan, 'direct_22d_other': other,
                        'excerpt_ids': [f'limits-{year}-21f', f'limits-{year}-22d', f'limits-{year}-effectivity']})
    registry = {'version': 'annual_budget_sources_v1', 'effective_from': '2021-01-01', 'verified_through': '2026-11-04',
                'law_effective_from': '2003-08-15', 'law': '4734 sayılı Kamu İhale Kanunu',
                'teblig': '4734 Sayılı Kamu İhale Kanununun 62 nci Maddesinin (ı) Bendi Kapsamında Yapılacak Başvurulara İlişkin Tebliğ',
                'documents': documents, 'excerpts': excerpts, 'limit_periods': periods,
                'verification_limit': 'Yalnız seçili 62/ı, Tebliğ hükümleri ve 2025/2026 standart limitleri. Kurum kapsamı, ödenek sınıflaması ve gerçek belge doğruluğu ayrıca incelenir.'}
    raw = json.dumps(registry, ensure_ascii=False, indent=2).encode('utf-8')
    (TARGET/'source_registry.json').write_bytes(raw)
    return {'registry_sha256': sha256(raw).hexdigest(), 'documents': len(documents), 'excerpts': len(excerpts)}


if __name__ == '__main__':
    print(json.dumps(build()))
