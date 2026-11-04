"""Offline-verifiable amendment evidence, never automatic current-law promotion."""
import argparse
from datetime import date
from hashlib import sha256
from html.parser import HTMLParser
from io import BytesIO
import json
from pathlib import Path
import re
import unicodedata

import httpx
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT/'docs/research/5018_source_audit_2026-11-02'
SOURCES = {
    'original': ('5018-original-tbmm.html', 'https://cdn.tbmm.gov.tr/KKBSPublicFile/D22/Y2/T1/KanunMetni/e8ca123e-02ca-4e98-abaa-3c565acb3261.html'),
    'amendment': ('5436-ab.pdf', 'https://www.ab.gov.tr/files/_files/Strateji_Gelistirme_Dairesi/Mevzuat/Kamu_Mali_Yonetimi_Mevzuati/5436_sayili_kanun.pdf'),
}


def digest(raw): return sha256(raw).hexdigest()
def load(path): return json.loads(path.read_text(encoding='utf-8'))
def save(path, value): path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
def normal(text): return ' '.join(unicodedata.normalize('NFKC',text).split())
def glyphs(text): return re.sub(r'\s+','',unicodedata.normalize('NFKC',text))


class Text(HTMLParser):
    def __init__(self): super().__init__(); self.parts=[]
    def handle_data(self, value): self.parts.append(value)


def effectivity(text, item=9):
    # This PDF extractor inserts spaces inside Turkish words. Anchor and compare
    # glyph sequences; do not silently change letters or punctuation.
    section=re.search(r'MADDE18[.\-]*(.*?)MADDE19',glyphs(text),re.I|re.S)
    if not section: raise ValueError('effectivity_section_missing')
    part=section[1]
    exception=re.search(r'10uncumaddesinin\(a\)fıkrasının(.*?)numaralıbentleri',part)
    other=re.search(r'f\)Diğerhükümleri(\d+)\.(\d+)\.(\d+)tarihinde',part)
    if not exception or not other: raise ValueError('effectivity_structure_unknown')
    exceptions=[int(n) for n in re.findall(r'\((\d+)\)',exception[1])]
    # A listed exception requires its publication date separately; never silently
    # give it the residual commencement rule.
    if item in exceptions: raise ValueError('item_uses_exception_rule')
    return {'article':'5436-18-f','effective_from':str(date(int(other[3]),int(other[2]),int(other[1]))),
            'excluded_10a_items':exceptions,'selected_item':item}


def analyse(html_raw, pdf_raw, snapshot):
    try: html=html_raw.decode('utf-8',errors='strict')
    except UnicodeDecodeError: html=html_raw.decode('cp1254',errors='strict')
    parser=Text(); parser.feed(html)
    text=normal(' '.join(parser.parts))
    original=re.search(r'MADDE\s*33\s*[.\-]*\s*(Bütçelerden.*?)Gerçekleştirme görevlileri,',text,re.I|re.S)
    if not original: raise ValueError('original_article_fragment_missing')
    first=re.search(r'(Bütçelerden.*?gerekir\.)',original[1],re.S)
    if not first: raise ValueError('original_first_sentence_missing')
    pages=[p.extract_text() or '' for p in PdfReader(BytesIO(pdf_raw)).pages]
    amendment_text=normal(' '.join(pages))
    replacement=re.search(r'9\)33üncümaddesininbirincifıkrasınınsoncümlesi["“](.*?)["”]',glyphs(amendment_text),re.S)
    if not replacement: raise ValueError('amendment_10a9_missing')
    rule=effectivity(amendment_text)
    target=re.sub(r'^Madde\s*33\s*[.\-]*\s*','',snapshot,flags=re.I)
    target=re.sub(r'\(Değişik son cümle:[^)]*\)','',target)
    reconstructed=glyphs(first[1])+replacement[1]
    matches=reconstructed==glyphs(target)
    return {'scope':'5018-33-paragraph-1 only', 'original_first_sentence':normal(first[1]),
            'replacement_last_sentence_glyphs':replacement[1], 'effectivity':rule,
            'locators':{'amendment_pdf_page_1based':next(i+1 for i,t in enumerate(pages) if '9)33üncümaddesinin' in glyphs(t)),
                        'effectivity_pdf_page_1based':next(i+1 for i,t in enumerate(pages) if 'MADDE18' in glyphs(t)),
                        'hmb_snapshot_page_1based':20},
            'text_comparison':'NFKC glyph sequence, whitespace disregarded; not semantic or complete-law validation',
            'reconstructed_text_sha256':digest(reconstructed.encode('utf-8')),
            'snapshot_text_sha256':digest(glyphs(target).encode('utf-8')),
            'reconstruction_matches_packaged_snapshot':matches,
            'historical_amendment_edge_verified':matches and rule['effective_from']=='2006-01-01',
            'current_2026_status':'not_established', 'verified_through':None,
            'complete_amendment_chain_verified':False, 'llm_source_promotion_allowed':False,
            'legal_validation':False,
            'limits':['official hosted copy of amendment plus parliamentary original; not a complete contemporary consolidation',
                      'URL year, download date and matching text do not prove absence of later changes',
                      'commencement before the selected 2005 amendment is outside this audit',
                      'institution scope and concrete transaction legality are not verified']}


def prepare(folder=DEFAULT, resume=False):
    folder=Path(folder)
    if folder.exists() and any(folder.iterdir()) and not resume: raise ValueError('empty_directory_required')
    if (folder/'manifest.json').exists(): raise ValueError('sealed_audit_exists')
    folder.mkdir(parents=True,exist_ok=True)
    documents={}
    for key,(name,url) in SOURCES.items():
        r=httpx.get(url,timeout=30,follow_redirects=True); r.raise_for_status()
        if len(r.content)>4_000_000 or (key=='amendment' and not r.content.startswith(b'%PDF')):
            raise ValueError('unexpected_official_document')
        if (folder/name).exists() and (folder/name).read_bytes()!=r.content: raise ValueError('partial_download_changed')
        (folder/name).write_bytes(r.content)
        documents[key]={'file':name,'url':url,'sha256':digest(r.content),'bytes':len(r.content)}
    registry=load(ROOT/'procurement_legal/corpus/registry.json')
    source=registry['documents']['hmb-5018-2024']
    raw=(ROOT/'procurement_legal/corpus'/source['file']).read_bytes()
    if digest(raw)!=source['sha256']: raise ValueError('snapshot_changed')
    (folder/'5018-hmb-snapshot.pdf').write_bytes(raw)
    documents['snapshot']={'file':'5018-hmb-snapshot.pdf','url':source['url'],'sha256':digest(raw),'bytes':len(raw)}
    excerpt=registry['excerpts']['5018-33p1-snapshot']['text']
    save(folder/'snapshot-excerpt.json',{'text':excerpt,'origin':'byte-verified existing registry excerpt'})
    attempts=[]
    for url in ('https://www.mevzuat.gov.tr/MevzuatMetin/1.5.5018.pdf',
                'https://www.resmigazete.gov.tr/eskiler/2005/12/20051224-2.htm'):
        try:
            r=httpx.get(url,timeout=15,follow_redirects=True)
            attempts.append({'url':url,'status':r.status_code,'bytes':len(r.content),'incorporated_as_current_text':False})
        except httpx.HTTPError as exc:
            attempts.append({'url':url,'error':type(exc).__name__,'incorporated_as_current_text':False})
    audit=analyse((folder/documents['original']['file']).read_bytes(),(folder/documents['amendment']['file']).read_bytes(),excerpt)
    save(folder/'audit.json',{'checked_on':'2026-11-02','documents':documents,'access_attempts':attempts,**audit})
    save(folder/'manifest.json',{'code_sha256':digest(Path(__file__).read_bytes()),
         'files':{p.name:digest(p.read_bytes()) for p in sorted(folder.iterdir()) if p.name!='manifest.json'}})
    return verify(folder)


def verify(folder=DEFAULT):
    folder=Path(folder); manifest=load(folder/'manifest.json')
    if manifest['code_sha256']!=digest(Path(__file__).read_bytes()): raise ValueError('audit_code_changed')
    for name,sha in manifest['files'].items():
        if digest((folder/name).read_bytes())!=sha: raise ValueError('audit_file_changed')
    r=load(folder/'audit.json')
    current=analyse((folder/r['documents']['original']['file']).read_bytes(),(folder/r['documents']['amendment']['file']).read_bytes(),load(folder/'snapshot-excerpt.json')['text'])
    if any(r[k]!=v for k,v in current.items()): raise ValueError('audit_recalculation_mismatch')
    return {'verified':True,'historical_edge':r['historical_amendment_edge_verified'],
            'current_2026_status':r['current_2026_status'],'llm_source_promotion_allowed':r['llm_source_promotion_allowed']}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('action',choices=['prepare','verify'])
    parser.add_argument('--folder',type=Path,default=DEFAULT); parser.add_argument('--resume',action='store_true'); args=parser.parse_args()
    result=prepare(args.folder,args.resume) if args.action=='prepare' else verify(args.folder)
    print(json.dumps(result,ensure_ascii=False))
