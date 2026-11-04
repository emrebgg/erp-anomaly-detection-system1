"""Extract selected m.41 provisions without changing the frozen legal corpus."""
from datetime import date, timedelta
from hashlib import sha256
import json
from pathlib import Path
import re
import unicodedata
from pypdf import PdfReader
from procurement_legal.corpus import Corpus

ROOT=Path(__file__).resolve().parents[1]
TARGET=ROOT/'procurement_tender/source_registry.json'


def glyphs(text): return re.sub(r'\s+','',unicodedata.normalize('NFKC',text))


def evidence():
    c=Corpus(); paragraphs=c.documents['kik-4734']['paragraphs']
    assert '5812/14' in paragraphs[702]
    current=[paragraphs[703],paragraphs[707]]
    base=json.loads((ROOT/'procurement_legal/corpus/registry.json').read_text(encoding='utf-8'))
    document=base['documents']['tbmm-5812']
    pdf=PdfReader(ROOT/'procurement_legal/corpus'/document['file'])
    article=glyphs(pdf.pages[7].extract_text())
    for text in current: assert glyphs(text) in article,'Amendment does not match consolidated article'
    effect=glyphs(pdf.pages[23].extract_text())
    assert re.search(r'b\)14,21,22ve23.*?otuzgünsonra',effect,re.S)
    assert '5/12/2008' in glyphs(pdf.pages[0].extract_text())
    commencement=str(date(2008,12,5)+timedelta(days=30))
    data={'version':'tender_sources_v1','source_id':'TR-4734-41','law':'4734 sayılı Kamu İhale Kanunu',
          'article':'41 · birinci ve üçüncü fıkra','effective_from':commencement,'verified_through':'2026-11-01',
          'temporal_basis':'5812 m.14 ile değişen m.41; 5812 m.35(b) otuz günlük yürürlük kuralı; yayın 05.12.2008. Seçili metinler KİK konsolide nüshasıyla harf dizisi olarak eşleşir.',
          'documents':{k:{f:base['documents'][k][f] for f in ('file','url','sha256')} for k in ('kik-4734','tbmm-5812')},
          'excerpts':[{'id':f'4734-41p{n}','paragraph_index':i,'text':text,'text_sha256':sha256(text.encode()).hexdigest()}
                      for n,i,text in [(1,703,current[0]),(3,707,current[1])]],
          'proof_pages_1based':{'amendment':8,'commencement':24,'publication':1},
          'amendment_matches_current_selected_text':True,'legal_validation':False,
          'limits':['Only selected article 41 paragraphs; not an all-procedure or complaint deadline engine',
                    'No current status beyond 2026-11-01 is asserted','This does not resolve the 5018 source gap']}
    return data


def prepare():
    if TARGET.exists(): raise ValueError('Existing source registry must not be overwritten')
    TARGET.write_text(json.dumps(evidence(),ensure_ascii=False,indent=2),encoding='utf-8')
    print(sha256(TARGET.read_bytes()).hexdigest())


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['prepare','verify']);args=parser.parse_args()
    if args.action=='prepare':prepare()
    else:
        from procurement_tender.sources import definition
        assert definition()==evidence()
        print(json.dumps({'verified':True,'amendment_and_commencement_recomputed':True}))
