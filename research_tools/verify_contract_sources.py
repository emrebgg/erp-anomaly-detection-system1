"""Replay selected official-source comparisons without downloading or changing files."""
from html.parser import HTMLParser
import json
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from procurement_contract.sources import ROOT, verify


class Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, value):
        self.parts.append(value)


def audit():
    source = verify()
    parser = Text()
    parser.feed((ROOT / 'corpus/4964.html').read_bytes().decode('cp1254'))
    normalize = lambda value: ' '.join(value.replace('\xa0', ' ').split())
    amendment = normalize(' '.join(parser.parts))
    start = amendment.index('MADDE 46.-')
    end = amendment.index('MADDE 47.-', start)
    section = amendment[start:end]
    selected = [e for e in source['excerpts'] if e['id'].startswith('4735-24-')]
    assert all(normalize(e['text']) in section for e in selected)
    with ZipFile(ROOT / 'corpus/4735.docx') as archive:
        doc = ET.fromstring(archive.read('word/document.xml'))
    ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    rows = [' | '.join(''.join(t.text or '' for t in cell.findall('.//w:t', ns))
                       for cell in row.findall('w:tc', ns)) for row in doc.findall('.//w:tr', ns)]
    row = next(r for r in rows if r == source['proof']['effective_date_row'])
    assert '4964' in row and '24' in row and '15/8/2003' in row
    return {'passed': True, 'matched_article_24_segments': len(selected), 'amendment': '4964 m.46',
            'commencement_row': row, 'source_window': [source['effective_from'], source['verified_through']],
            'official_documents': source['documents'], 'legal_validation': False,
            'scope': 'Selected text/effectivity comparison; not complete legal or institutional validation'}


if __name__ == '__main__':
    print(json.dumps(audit(), ensure_ascii=False, indent=2))
