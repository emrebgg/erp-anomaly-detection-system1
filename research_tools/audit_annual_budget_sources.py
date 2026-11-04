"""Recheck the captured official 62(i) source chain without changing live rules."""
from hashlib import sha256
from pathlib import Path
import json
import re

from pypdf import PdfReader
from procurement_legal.corpus import docx_paragraphs, glyphs, plain

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/goal-budget-cap-audit'


def audit():
    sources = OUT/'sources'
    manifest = json.loads((OUT/'downloaded-source-manifest.json').read_text(encoding='utf-8'))
    for row in manifest:
        assert sha256((sources/row['file']).read_bytes()).hexdigest() == row['sha256'], row['file']
    current = docx_paragraphs((sources/'4734-current.docx').read_bytes())
    law = current[1065]
    amendment_raw = (sources/'4964-tbmm.html').read_bytes()
    assert b'charset=windows-1254' in amendment_raw[:1000].lower()
    amendment = plain(amendment_raw.decode('cp1254'))
    original = re.search(r'ı\) Bu Kanunun 21 ve 22 nci maddelerindeki.*?aşamaz\.', amendment)
    assert original
    normalized = re.sub(r'^ı\)\s*\(Ek:[^)]*\)\s*', '', law).strip()
    assert glyphs(normalized) == glyphs(re.sub(r'^ı\)\s*', '', original[0]))
    assert 'diğer maddeleri yayımı tarihinde yürürlüğe girer' in amendment
    assert current[1433].strip() == '15/8/2003'
    pdf = PdfReader(sources/'62i-official-publication.pdf')
    pdf_text = '\n'.join(p.extract_text() for p in pdf.pages)
    current_teblig = docx_paragraphs((sources/'62i-current.docx').read_bytes())
    selected = list(range(27, 38)) + list(range(45, 69))
    assert all(glyphs(current_teblig[i]) in glyphs(pdf_text) for i in selected)
    assert any('1/1/2021' in p for p in current_teblig)
    excerpts = []
    for year, i in ((2025, 22), (2026, 18)):
        path = ROOT/'procurement_legal/corpus_v6'/f'limit-teblig-{year}.docx'
        paragraphs = docx_paragraphs(path.read_bytes())
        excerpts.append({'year': year, 'file': str(path.relative_to(ROOT)), 'file_sha256': sha256(path.read_bytes()).hexdigest(),
                         '21f_paragraph': i, '21f_text': paragraphs[i], '22d_paragraph': i+1, '22d_text': paragraphs[i+1]})
    report = {'passed': True, 'selected_law_matches_4964_article_38': True,
              'law_effective_from': '2003-08-15', 'law_effectivity_basis': '4964 m.50 and official consolidated publication row 1433',
              'amendment_encoding': 'Windows-1254, explicitly declared in source HTML',
              'teblig_effective_from': '2021-01-01', 'teblig_selected_current_publication_match': True,
              'selected_teblig_paragraph_indices': selected, 'publication_pages': len(pdf.pages),
              'publication_visual_pages_reviewed': [1, 2, 3],
              'current_4734_matches_existing_v6': (sources/'4734-current.docx').read_bytes() == (ROOT/'procurement_legal/corpus_v6/4734.docx').read_bytes(),
              'selected_verified_through': '2026-11-03', 'whole_law_verified': False,
              'limits_excerpts': excerpts, 'not_implemented_in_active_application': True}
    (OUT/'source-audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    attempts = json.loads((OUT/'source-acquisition.json').read_text(encoding='utf-8'))
    for row in attempts:
        if row.get('error'):
            path = sources/row['file']
            row['recovery'] = {'method': 'Windows curl with certificate validation enabled',
                               'bytes': path.stat().st_size, 'sha256': sha256(path.read_bytes()).hexdigest()}
    (OUT/'source-acquisition-with-recovery.json').write_text(json.dumps(attempts, indent=2), encoding='utf-8')
    return {k: v for k, v in report.items() if k not in ('limits_excerpts', 'selected_teblig_paragraph_indices')}


if __name__ == '__main__':
    print(json.dumps(audit(), ensure_ascii=True))
