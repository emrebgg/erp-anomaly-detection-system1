"""Add selected committee provisions without changing the v6 source edition.

Inputs are original KIK downloads, not the Word conversion used for visual QA.
The current consolidated snapshot remains bounded by its 2026-11-01 observation.
"""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
from zipfile import ZipFile

from procurement_legal.corpus import plain

ROOT = Path(__file__).resolve().parents[1]
STAGING = ROOT / 'output/acceptance-committee-20261106'
OLD = ROOT / 'procurement_legal/corpus_v6'
NEW = ROOT / 'procurement_legal/corpus_v7'
OLD_HASH = '56464ba06d7bf2adba7aec9ba0d2e57e9bcd0ac9955cb63061886fa0b41f2c5f'
INPUTS = {
    'committee-2005': ('www2-muay.kab.zip', '4e31b958b666e1794621a419b9b9ff48b52fa957704c3fc3f770d8ea7756e2c6', 'muay.kab.zip'),
    'committee-original': ('www2-malalim_uygkab.zip', 'd39a09153545f049cf02f2c0d5119583940ccb3c34786ec4610601c04256bb37', 'malalim_uygkab.zip'),
}


def prepare():
    if NEW.exists():
        raise ValueError('committee_edition_already_exists')
    raw = (OLD / 'registry.json').read_bytes()
    if sha256(raw).hexdigest() != OLD_HASH:
        raise ValueError('committee_previous_edition_changed')
    data = deepcopy(json.loads(raw))
    documents, texts, files = {}, {}, {}
    for id, (filename, checksum, remote) in INPUTS.items():
        content = (STAGING / filename).read_bytes()
        if sha256(content).hexdigest() != checksum:
            raise ValueError('committee_download_changed')
        with ZipFile(STAGING / filename) as archive:
            members = [n for n in archive.namelist() if n.lower().endswith('.doc')]
            if len(members) != 1:
                raise ValueError('committee_ambiguous_word_member')
            member = archive.read(members[0])
        documents[id] = {'id': id, 'file': filename, 'kind': 'zip_legacy_word',
            'url': 'https://www2.ihale.gov.tr/mevzuat/yonet/mky/' + remote,
            'sha256': checksum, 'bytes': len(content), 'member': members[0],
            'member_sha256': sha256(member).hexdigest()}
        texts[id] = ' '.join(member.decode('utf-16le', errors='ignore').split())
        files[filename] = content
    index = (STAGING / 'kik-archive-index.html').read_bytes()
    if sha256(index).hexdigest() != '737fcdc732c0e26ac2ca69d5d27ae8ff3202bdbb6457f9e49096b41be234e2eb':
        raise ValueError('committee_archive_index_changed')
    documents['committee-index'] = {'id': 'committee-index', 'file': 'committee-archive-index.html',
        'kind': 'html', 'encoding': 'cp1254', 'url': 'https://www2.ihale.gov.tr/mevzuat/yonet/mky/m.htm',
        'sha256': sha256(index).hexdigest(), 'bytes': len(index)}
    texts['committee-index'] = plain(index.decode('cp1254'))
    files['committee-archive-index.html'] = index
    current_doc = data['documents']['kik-goods']
    with ZipFile(OLD / current_doc['file']) as archive:
        current = ' '.join(archive.read(current_doc['member']).decode('utf-16le', errors='ignore').split())
    texts['kik-goods'] = current

    def add(id, document, text, kind='legacy_word_fragment'):
        if text not in texts[document]:
            raise ValueError('committee_fragment_not_in_original:' + id)
        data['excerpts'][id] = {'id': id, 'document_id': document, 'text': text,
            'text_sha256': sha256(text.encode()).hexdigest(), 'locator': {'kind': kind}}

    first = re.search(r'Yetkili makam tarafından biri başkan.*?görevlendirilebilir\.', current).group()
    interim = re.search(r'Ara denetimi gerçekleştiren personel muayene kabul komisyonlarında.*?oluşturulamaz\.', current).group()
    attendance = 'b)Komisyon üyeleri her muayenede hazır bulunmak zorundadır.'
    add('goods-6p1', 'kik-goods', first)
    add('goods-6p2', 'kik-goods', interim)
    add('goods-7b', 'kik-goods', attendance)
    add('goods-2005-2p1', 'committee-2005', first)
    add('goods-2005-2p2', 'committee-2005', interim)
    add('goods-2005-transition', 'committee-2005', re.search(
        r'Geçici Madde 1.*?göre sonuçlandırılır\.', texts['committee-2005']).group())
    add('goods-2005-14', 'committee-2005', re.search(
        r'MADDE 14.*?otuzuncu gün yürürlüğe girer\.', texts['committee-2005']).group())
    add('goods-2005-publication', 'committee-2005', 'RESMİ GAZETE SAYISI: 25853 RESMİ GAZETE TARİHİ: 22.06.2005')
    add('goods-original-7b', 'committee-original', attendance)
    add('goods-original-30', 'committee-original', 'Madde 30- Bu Yönetmelik 01.01.2003 tarihinde yürürlüğe girer.')
    add('goods-2005-index-date', 'committee-index', '(Yürürlük:22.07.2005)', 'html_text_fragment')
    data['documents'].update(documents)
    data['checked_on'] = '2026-11-06'

    def provision(id, start, ids, scope, basis):
        data['provisions'][id] = {'scope': scope, 'verified_through': '2026-11-01',
            'snapshot_excerpt_ids': [], 'versions': [{'version_id': id.lower() + '-' + start.replace('-', ''),
                'effective_from': start, 'effective_to': None, 'verified_through': '2026-11-01',
                'excerpt_ids': ids, 'temporal_basis': basis,
                'verification': 'official_current_original_amendment_and_commencement'}]}
    provision('TR-GOODS-COMMITTEE-6', '2005-07-22',
        ['goods-2', 'goods-6p1', 'goods-6p2', 'goods-2005-2p1', 'goods-2005-2p2',
         'goods-2005-transition', 'goods-2005-14', 'goods-2005-publication', 'goods-2005-index-date'],
        'Yalnız ihale sonucu mal alımı: m.6/1 üye sayısı, başkan, uzman ve yedek; m.6/2 tüm üyelerin ara denetimden oluşturulamaması. İlan/yazılı duyuru tarihi geçiş için ayrıca gerekir. Tüm kuruluş şartları ve kişi yetkileri doğrulanmış değildir.',
        'KİK 22.06.2005/25853 değişiklik m.2 ile güncel m.6/1–2 birebir eşleşir. M.14 otuzuncu gün, KİK arşivinde 22.07.2005. Geçici m.1 önce duyurulan işleri eski kurala bırakır; kontrol bu yüzden duyuru tarihi ve referansı ister. Güncel seçili metin için son gözlem 01.11.2026.')
    provision('TR-GOODS-COMMITTEE-7B', '2003-01-01',
        ['goods-2', 'goods-7b', 'goods-original-7b', 'goods-original-30', 'goods-30'],
        'Yalnız m.7(b): her muayenede komisyon üyelerinin hazır bulunması. Asıl/yedek kişi kimliği, yetki, imza, oy, teknik kalite veya kabul kararı doğrulanmaz.',
        'Özgün KİK 2002 nüshası ve 18.05.2024 değişiklik işlenmiş nüshada m.7(b) aynı. Özgün ve güncel m.30 başlangıcı 01.01.2003. Son güncel metin gözlemi 01.11.2026; bütün yönetmeliğin tarih zinciri iddia edilmez.')
    shutil.copytree(OLD, NEW)
    for filename, content in files.items():
        (NEW / filename).write_bytes(content)
    readme = NEW / 'README.md'
    readme.write_bytes((
        '# V7 komisyon kaynakları\n\n'
        'V6 kaynak dosyaları ve hükümleri aynen korunur. Yeni iki kart: m.6/1–2 kuruluş '
        '(22.07.2005; önce duyurulan işler için geçiş koşulu) ve m.7(b) fiilî katılım '
        '(01.01.2003). 2005 değişikliği, özgün 2002 nüshası ve arşiv dizini 06.11.2026 '
        'tarihinde alındı. Güncel konsolide seçili metnin son gözlemi 01.11.2026 olarak '
        'kalır. 25 belge / 51 seçili parça; bütün yönetmelik veya hukuk doğruluğu iddiası yok.\n\n'
        'Aşağıdaki V6 notları önceki kartların tarihsel kapsamını açıklar; m.2/24 kartı '
        'yeni komisyon maddelerini içerecek biçimde genişletilmemiştir.\n\n'
    ).encode() + (OLD / 'README.md').read_bytes())
    new_raw = (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode()
    (NEW / 'registry.json').write_bytes(new_raw)
    return {'registry_sha256': sha256(new_raw).hexdigest(), 'documents': len(data['documents']),
            'excerpts': len(data['excerpts']), 'previous_edition_preserved': True,
            'current_consolidated_verified_through': '2026-11-01', 'legal_validation': False}


if __name__ == '__main__':
    print(json.dumps(prepare()))
