"""Build reviewable 2026 TYBS fields and a Word proposal without uploading anything."""
from pathlib import Path
import csv
import hashlib
import html
import json
import re
from docx import Document
from docx.shared import Inches,Pt,RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT,WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'docs/tubitak2209/teslim_2026/icerik.json'
DEST=ROOT/'output/tubitak2209a_2026'
OFFICIAL='https://tubitak.gov.tr/tr/burslar/lisans-onlisans/destek-programlari/2209-universite-ogrencileri-arastirma-projeleri-destekleme-programi'
CALL='https://tubitak.gov.tr/sites/default/files/2026-10/2209-A_2026_Yili_Cagri_Duyurusu.pdf'
CONTENT='https://tubitak.gov.tr/sites/default/files/2026-10/2209-A_Basvuru_Icerigi_Bilgi_Notu.pdf'
PRICE='https://support.claude.com/en/articles/8325606-what-is-the-pro-plan'


def write(path,text):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(text,encoding='utf-8')


def table_word(doc,table):
    if doc.paragraphs:doc.paragraphs[-1].paragraph_format.keep_with_next=True
    t=doc.add_table(rows=1,cols=len(table['headers']))
    t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.autofit=False
    for cell,width in zip(t.rows[0].cells,table['widths']):cell.width=Inches(width)
    for col,width in zip(t.columns,table['widths']):col.width=Inches(width)
    for i,value in enumerate(table['headers']):t.rows[0].cells[i].text=value
    for row in table['rows']:
        cells=t.add_row().cells
        for i,value in enumerate(row):cells[i].text=value;cells[i].width=Inches(table['widths'][i])
    for row_index,row in enumerate(t.rows):
        cant=OxmlElement('w:cantSplit');row._tr.get_or_add_trPr().append(cant)
        if row_index==0:
            repeat=OxmlElement('w:tblHeader');row._tr.get_or_add_trPr().append(repeat)
        for index,cell in enumerate(row.cells):
            cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            props=cell._tc.get_or_add_tcPr()
            margins=OxmlElement('w:tcMar')
            for side in ['top','left','bottom','right']:
                value=OxmlElement('w:'+side);value.set(qn('w:w'),'90');value.set(qn('w:type'),'dxa');margins.append(value)
            props.append(margins)
            shading=OxmlElement('w:shd');shading.set(qn('w:fill'),'34414A' if row_index==0 else ('F0F3F5' if row_index%2 else 'FFFFFF'));props.append(shading)
            for p in cell.paragraphs:
                p.paragraph_format.space_after=Pt(3);p.paragraph_format.space_before=Pt(3);p.paragraph_format.line_spacing=1.05
                if row_index==0:p.paragraph_format.keep_with_next=True
                if len(str(cell.text))<16:p.alignment=WD_ALIGN_PARAGRAPH.CENTER
                for run in p.runs:
                    run.font.size=Pt(10.5);run.font.bold=row_index==0
                    run.font.color.rgb=RGBColor.from_string('FFFFFF' if row_index==0 else '111111')
    doc.add_paragraph().paragraph_format.space_after=Pt(2)


def word(data):
    doc=Document();section=doc.sections[0]
    section.page_width=Inches(8.5);section.page_height=Inches(11)
    section.top_margin=section.bottom_margin=Inches(.7)
    section.left_margin=section.right_margin=Inches(.7)
    section.header_distance=section.footer_distance=Inches(.3)
    normal=doc.styles['Normal'];normal.font.name='Calibri';normal.font.size=Pt(11)
    normal.paragraph_format.space_after=Pt(6);normal.paragraph_format.line_spacing=1.08
    normal.paragraph_format.widow_control=True
    for name,size in [('Title',21),('Heading 1',14),('Heading 2',12)]:
        style=doc.styles[name];style.font.name='Calibri';style.font.size=Pt(size);style.font.color.rgb=RGBColor(0,0,0)
        style.paragraph_format.keep_with_next=True;style.paragraph_format.space_before=Pt(12);style.paragraph_format.space_after=Pt(6)
    for style in doc.styles:
        for border in list(style.element.iter(qn('w:pBdr'))):border.getparent().remove(border)
    header=section.header.paragraphs[0]
    r=header.add_run('2209-A 2026   |   Satıcı faturası ve ödeme araştırması');r.font.size=Pt(9);r.font.color.rgb=RGBColor.from_string('555555')
    footer=section.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.RIGHT
    r=footer.add_run('Araştırma önerisi   |   ');r.font.size=Pt(9)
    field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');footer._p.append(field)
    title=doc.add_paragraph(data['title'],style='Title')
    for border in list(title._p.iter(qn('w:pBdr'))):border.getparent().remove(border)
    m=data['metadata']
    for text in [
        'Yürütücü: '+m['lead']+'   |   Proje ortağı: '+m['partner'],
        'Akademik danışman: '+m['advisor'],
        m['institution']+'   |   '+m['department'],
        'Önerilen süre: 6 ay   |   Hazırlanma tarihi: '+data['date']
    ]:
        p=doc.add_paragraph(text);p.paragraph_format.space_after=Pt(3)
    p=doc.add_paragraph('TYBS alanlarına aktarım ve danışman kontrolü için hazırlanmıştır. Bu dosya, sistemde oluşturulan ve onaylanan başvuru formunun yerine geçmez.')
    for r in p.runs:r.font.size=Pt(9);r.italic=True
    subheads={'Araştırma tasarımı ve veriler','Örnekleme','System 1 ve kanıt getirme','Karşılaştırma koşulları','Çıktı doğrulama ve birleşim','Değişkenler ve istatistiksel değerlendirme','Açıklama değerlendirmesi','Ön çalışmalar'}
    for f in data['fields']:
        doc.add_heading(f['title'],level=1)
        for paragraph in f['text'].split('\n\n'):
            if paragraph in subheads:doc.add_heading(paragraph,level=2)
            else:doc.add_paragraph(paragraph)
        if f['id']=='ozet':doc.add_paragraph('Anahtar kelimeler: '+', '.join(data['keywords']))
        if 'table' in f:table_word(doc,f['table'])
    refs_heading=doc.add_heading('Kaynaklar',level=1);refs_heading.paragraph_format.page_break_before=True
    for ref in data['references']:
        p=doc.add_paragraph(ref);p.paragraph_format.space_after=Pt(8)
        for r in p.runs:r.font.size=Pt(10)
    doc.core_properties.title=data['title'];doc.core_properties.author=m['lead']+'; '+m['partner']
    doc.core_properties.subject='TÜBİTAK 2209-A 2026 araştırma önerisi'
    doc.save(DEST/'01_Arastirma_Onerisi.docx')


def markdown(data):
    m=data['metadata']
    lines=['# '+data['title'],'','28 Ekim 2026. Altı aylık güncel metin; TYBS alanlarına aktarım ve danışman kontrolü içindir. Başvuru gönderilmemiştir.','',
        '- Yürütücü: '+m['lead'],'- Proje ortağı: '+m['partner'],'- Akademik danışman: '+m['advisor'],
        '- Üniversite: '+m['institution'],'- Bölüm: '+m['department'],'- Süre: 6 ay','']
    for f in data['fields']:
        lines+=['## '+f['title'],'',f['text'],'']
        if 'table' in f:
            t=f['table'];lines+=['| '+' | '.join(t['headers'])+' |','|'+'|'.join(['---']*len(t['headers']))+'|']
            lines+=['| '+' | '.join(row)+' |' for row in t['rows']];lines.append('')
    lines+=['## Kaynaklar','',*data['references'],'','## Bütçe durumu','',data['budget']['status'],
        'Üç aylık aday hizmet: 3 × 20 USD = 60 USD; uygulanacak vergiler ve TL toplam henüz kesinleşmedi. Bu kalem otomatik olarak uygun gider kabul edilmemiştir.','']
    canonical=ROOT/'docs/tubitak2209/BASVURU_TASLAGI_2026.md'
    archive=canonical.with_name('BASVURU_TASLAGI_2026_ARSIV_8AY.md')
    if not archive.exists() and canonical.exists():archive.write_bytes(canonical.read_bytes())
    write(canonical,'\n'.join(lines));write(DEST/'Arastirma_Onerisi.md','\n'.join(lines))


def main():
    data=json.loads(SOURCE.read_text(encoding='utf-8'));DEST.mkdir(parents=True,exist_ok=True)
    abstract=data['fields'][0]['text'];assert 25<=len(abstract.split())<=450
    for f in data['fields']:
        if f['id'] in ['bilimsel_nitelik','amac_hedef','yontem']:assert len(f['text'])>=350
    schedule=next(f for f in data['fields'] if f['id']=='calisma_takvimi')['table']
    assert sum(int(row[-1].strip('%')) for row in schedule['rows'])==100
    field_dir=DEST/'TYBS_Alanlari';field_dir.mkdir(exist_ok=True)
    for i,f in enumerate(data['fields'],1):
        write(field_dir/(f'{i:02d}_'+f['id']+'.txt'),f['text']+'\n')
        if 'table' in f:
            with (field_dir/(f'{i:02d}_'+f['id']+'_tablo.tsv')).open('w',encoding='utf-8-sig',newline='') as h:
                w=csv.writer(h,delimiter='\t');w.writerow(f['table']['headers']);w.writerows(f['table']['rows'])
    write(field_dir/'12_kaynaklar.txt','\n\n'.join(data['references'])+'\n')
    write(field_dir/'00_baslik_anahtar_kelimeler.txt',data['title']+'\n\n'+', '.join(data['keywords'])+'\n')
    write(DEST/'icerik.json',json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    budget=data['budget']
    write(DEST/'04_Butce_ve_Gerekce.md',f"""# Koşullu bütçe ve gerekçe

Kullanıcının 2-3 aylık ihtiyaç beyanına göre üç aylık üst süre hazırlanmıştır. Abonelik başlatılmamış, ödeme yapılmamıştır.

| Kalem | Miktar | Kaynak fiyatı | Baz toplam | Durum |
|---|---:|---:|---:|---|
| {budget['item']} | 3 ay | 20 USD / ay | 60 USD | Uygunluk ve vergiler dahil TL teklif bekliyor |
| Mevcut kişisel bilgisayar ve yerel deney araçları | Mevcut | Yeni satın alma yok | Yeni gider yok | Mevcut kaynak |

Gerekçe: {budget['rationale']}

Aday ürün Claude Pro'dur. Üyelik, API kullanım bedeli değildir. Toplam 60 USD baz ücret, uygulanacak vergileri içermez. Ödeme ekranında kullanıcı ülkesine göre görülen tutar, belge tarihi, para birimi ve vergi durumu saklanmalıdır. Dövizden TL'ye dönüşüm kullanılacaksa kur kaynağı ve tarihi ayrıca belirtilmelidir. Başvuruya girilecek kesin TL tutarı uydurulmamıştır; TYBS alanları HTML dosyasında hesap/teklif girişi vardır.

2026 çağrısı hizmet alımını genel olarak destekler; bu tüketici aboneliğinin özel olarak kabul edildiği doğrulanamamıştır. Proje ofisi/BİDEB'den gider ve fatura uygunluğu teyidi alınmadan uygun gider olarak beyan edilmemelidir. Sorgu metni aynı pakettedir. Yeni gider bulunmazsa sıfır tutarlı başvurunun TYBS'de ve programda kabulü de teyit edilmelidir; bu paket sıfır bütçenin kabul edildiğini varsaymaz.

B planı: {budget['fallback']}

Resmî fiyat kaynağı: {PRICE}

Çağrı kaynağı: {CALL}
""")
    write(DEST/'05_UYZ_Kullanim_Notu.txt',"""Üretken yapay zekâ kullanım açıklaması

Proje önerisinin taslak metninin düzenlenmesi, deney yazılımının geliştirilmesi, kod ve hata incelemesi, sonuçların tablolaştırılması ve teknik dokümantasyonda Codex desteği kullanılmıştır. Araştırma kapsamındaki gerçek LLM deneyleri yerel Ollama Qwen3.5:9b-q8_0 ve ücretsizliği denetlenen EVREN DeepSeek V4.1 Flash ile yürütülmüştür. Deney girdileri, komut sürümleri, ham yanıtlar ve başarısızlıklar yerel kayıtlarla ilişkilidir. Gerçek test sınıfları LLM girdisine verilmemiştir.

Claude Pro, destek döneminde isteğe bağlı geliştirme/dokümantasyon hizmeti için bütçe adayıdır; satın alındığı veya deneylerde kullanıldığı beyan edilmemektedir. Ücretsiz OpenCode yardımcı incelemesi de denenmiştir; son çağrı kota nedeniyle tamamlanmamış ve bilimsel doğrulama sonucu sayılmamıştır.

Kaynak atfı ve sayısal destek kontrolleri otomatik yapılmıştır; açıklamaların insan açısından anlam doğruluğunun kanıtlandığı iddia edilmemektedir. Yürütücü ve danışman; nihai metni, özgünlüğü, kaynakları, hesapları ve yapılmış/planlanan iş ayrımını kontrol ederek sorumluluğu üstlenmelidir. Bu metin onların adına verilmiş bir onay veya imza değildir. TYBS'de araç ve kullanım alanları sorulursa gerçek kullanıma göre eksiksiz girilmelidir.

Dayanak: 2026 çağrısı 8.4-8.5 ve TÜBİTAK ÜYZ rehberi.
https://tubitak.gov.tr/sites/default/files/2026-10/2209-A_2026_Yili_Cagri_Duyurusu.pdf
https://tubitak.gov.tr/tr/kurumsal/hakkimizda/uretken-yapay-zeka-rehberi
""")
    write(DEST/'07_Butce_Uygunluk_Sorgusu.txt',"""2209-A 2026 bütçe uygunluğu hakkında bilgi talebi

Satıcı faturası ve ödemelerde kanıt getirme destekli iki aşamalı anomali tespiti ve açıklama projemiz için bir giderin uygunluğunu netleştirmek istiyoruz. Araştırma kişisel bilgisayarlar, yerel model ve ücretsiz araçlarla yürütülebilmektedir. Üç ay boyunca kod inceleme ve teknik dokümantasyon desteği amacıyla, aylık baz fiyatı 20 ABD doları olan bir üretken yapay zekâ yazılım aboneliği değerlendiriyoruz. Baz toplam 60 ABD dolarıdır; vergi ve TL teklif henüz kesinleşmemiştir. Abonelik API kredisi sağlamamaktadır.

Bu hizmet 2026 2209-A bütçesinde kabul edilebilir mi? Yurt dışı dijital hizmet faturası/ödeme belgesinin proje öğrencisi adına düzenlenmesi, vergi ve TL dönüşümünde hangi koşullar uygulanmalıdır? Gider uygun değilse ve başka bir satın alma gerekmiyorsa, destek tutarı sıfır olan başvuru program/TYBS açısından kabul edilir mi?

Giderin uygunluğu netleşmeden satın alma yapmayı veya bu gideri uygun kabul ederek beyan etmeyi planlamıyoruz. Başvuru bütçesini doğru düzenleyebilmemiz için yönlendirmenizi rica ederiz.

Emre Berk Güç
Kocaeli Sağlık ve Teknoloji Üniversitesi
Bilgisayar Mühendisliği

Bu metin gönderilmemiştir; proje ofisi/BİDEB'e iletmek için hazırlanmıştır.
""")
    write(DEST/'09_Aciklama_Degerlendirme_Yonergesi.txt',"""Kör açıklama değerlendirme yönergesi

Destek dönemi için planlanan değerlendirme: Kaynak başına 30 ortak vaka, toplam 60 vaka. K0 kodla üretilmiş kaynak gözlemi, K1 yalnız ana kayıt ve ML hipotezi, K2 ilişkili kanıtla destekli seçilmiş LLM koşulu. Üç metin/vaka, toplam 180 metin.

Model kimliği ve gerçek test etiketi gösterilmez. Her metin, verilen kaynak kaydı ve hesaplanmış olgularla karşılaştırılır. İki bağımsız değerlendirici hedeflenir; erişim ve gerekli etik onay/muafiyet veri toplamadan önce kesinleştirilir. Önceki pilotlardaki formlar doldurulmuş insan değerlendirmesi sayılmaz.

Boyutlar: olgusal doğruluk, konuyla ilgililik, kanıt desteği, sonraki kontrolün uygulanabilirliği. Her boyut 1 çok zayıf, 2 zayıf, 3 kısmen yeterli, 4 iyi, 5 güçlü olarak puanlanır. Seçilmemiş alan sıfır puan değildir; eksik puandır. Desteklenmeyen iddia evet/hayır/belirsiz; karşı kanıtın bulunması ayrıca işaretlenir. Sorunlu cümle ve atıf not edilir.

Şablon çıktıları ve geçerli LLM yanıtları özel eşleme üzerinden ayrı analiz edilir. İlk puanlamalar bağımsız saklanır; uzlaştırma ilk puanları silmez. Boyut bazında ağırlıklı kappa, puan dağılımları, eksik puanlar ve uyuşmazlıklar raporlanır. Formda kimlik bilgisi yerine yalnız gerekli takma değerlendirici kodu kullanılır.
""")
    write(DEST/'06_Basvuru_Adimlari.md',f"""# Başvuru paketi nasıl kullanılacak

Bu paket TYBS'ye aktarım içindir. 2026'da araştırma önerisi yüklemek yerine alanlar doldurulur ve form sistemde oluşur. Word/PDF danışman incelemesi kopyasıdır; başvuru gönderilmemiştir.

1. 01 numaralı Word veya 02 numaralı PDF metnini danışmanla kontrol edin. Altı aylık takvim desteğin başlamasına göredir; 2027 yaz mezuniyet planıyla uygulanabilirliğini teyit edin.
2. Koşullu bütçe için 04 ve 07 numaralı dosyaları kullanın. Üç aylık baz 60 USD'dir. Uygunluk teyidi, vergi/fatura ve kesin TL tutarı olmadan bütçe kesinleşmiş sayılmaz.
3. ARBİS ve öğrenim bilgilerini; danışmanın YÖKSİS/ARBİS kaydını kontrol edin. Kullanıcı beyanıyla öğrencilik, başka destek bulunmaması ve danışman kabulü not edildi; sistem doğrulaması yapılmadı.
4. https://tybsng.tubitak.gov.tr adresinde 2209-A 2026 başvurusunu yürütücü hesabında açın. Parola, tek kullanımlık kod, T.C. kimlik numarası ve IBAN'ı bu dosyalara yazmayın; yalnız resmî sisteme girin.
5. 03 numaralı HTML dosyasından veya TYBS_Alanlari klasöründen ilgili bölümleri ayrı ayrı kopyalayın. Tabloları TYBS'nin tablo aracında oluşturun; TSV dosyaları satır/sütun verisini içerir. Özet 253 kelimedir; bilimsel nitelik, amaç ve yöntem asgari 350 karakteri aşar. İş paketi katkıları %100'dür.
6. Kaynakların tümünü kaynakça alanına, DOI'leriyle girin. ÜYZ kullanımını 05 numaralı dosyadaki gerçek kullanımla uyumlu beyan edin. Resmî alan sınıflandırmasında yapay zekâ ilişkisini danışmanla eşleyin.
7. Sistem ön izlemesinde metin, tablo, özel karakter ve kaynakları kontrol edin. Öğrenci son onayı danışmana iletim başlatır. Öğrenci ve danışman işlemlerini 11 Kasım 2026 17.30'dan önce tamamlayın.
8. Kuruluş yetkilisi e-imza sürecini 16-23 Kasım 2026 döneminde takip edin. Danışman kabulü, TYBS onayı veya kuruluş imzasının verildiği anlamına gelmez.

Etik onay/muafiyet gerekliliği insan değerlendirmesi başlamadan netleştirilmeli; gerekiyorsa destek başlatma aşamasındaki resmî bildirim izlenmelidir. İnsan puanlamasının başvurudan önce bitmiş olması bu pakette önkoşul sayılmamıştır.

Resmî kaynaklar, 28 Ekim 2026:
- Program ve takvim: {OFFICIAL}
- Çağrı: {CALL}
- TYBS içerik notu: {CONTENT}
- ÜYZ rehberi: https://tubitak.gov.tr/tr/kurumsal/hakkimizda/uretken-yapay-zeka-rehberi
""")
    fields=[]
    for f in data['fields']:
        fields.append({'id':f['id'],'characters':len(f['text']),'words':len(f['text'].split())})
    status={'content_version':data['version'],'duration_months':6,'fields':fields,'abstract_words':len(abstract.split()),'work_package_contributions_total':100,
        'scientific_text_ready_for_advisor_review':True,'application_submitted':False,'advisor_TYBS_approval':False,'institution_e_signature':False,
        'eligibility_user_declaration_received':True,'advisor_acceptance_user_declaration_received':True,
        'budget':budget,'source_metadata':{'synb2b':'Saved publisher record.json and README; current web endpoint could not be reached','papers':'Primary arXiv and ACL pages checked 2026-10-28'},
        'external_review':{'status':'failed','reason':'OpenCode free usage limit','paid_fallback':False,'job_id':'5f9b95b6c19b45fa98c6fd4a50d9a4e5'},
        'remaining':['Danışmanın bilimsel metin ve altı aylık takvim kontrolü','Abonelik gideri uygunluğu ve vergiler dahil kesin TL bütçesi','TYBS kişi/öğrenim alanları, son onaylar ve kuruluş e-imzası'],
        'source_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),'document_render_verified':False}
    write(DEST/'08_Son_Kontrol.json',json.dumps(status,ensure_ascii=False,indent=2)+'\n')
    write(DEST/'00_ONCE_OKU.txt','2026 TYBS başvuru paketi\n\nÖnce 06_Basvuru_Adimlari.md dosyasını okuyun. 03_TYBS_Alanlari.html dosyası yerelde açılır ve alan kopyalamayı sağlar. 01 Word ve 02 PDF, danışman incelemesi içindir; 2026 başvurusu TYBS alanlarında oluşturulur.\n\nBütçe: 3 aylık aday abonelik, baz 60 USD. Gider uygunluğu, vergi/fatura ve kesin TL toplam bekleniyor. Bu yüzden paket bilimsel metin olarak hazırdır; tüm başvuru onayları tamamlanmış sayılmaz.\n\nŞifre, API anahtarı, IBAN veya T.C. kimlik numarası bu pakette yoktur. Başvuru gönderilmemiştir.\n')
    write(DEST/'03_TYBS_Alanlari.html',HTML.replace('__DATA__',json.dumps(data,ensure_ascii=False).replace('<','\\u003c').replace('>','\\u003e')))
    word(data);markdown(data)
    print(json.dumps({'output':str(DEST),'abstract_words':len(abstract.split()),'duration':6,'budget_base_usd':60,'tl_total':None},ensure_ascii=False))


HTML='''<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>2209 A başvuru alanları</title>
<style>body{margin:0;background:#f5f6f7;color:#15232b;font:16px system-ui}main{max-width:1100px;margin:auto;padding:28px}header,section{background:white;border:1px solid #ced7dc;border-radius:10px;padding:22px;margin-bottom:18px}h1{font-size:25px;line-height:1.35}h2{font-size:20px}p{line-height:1.6}small{color:#506570}textarea{display:block;box-sizing:border-box;width:100%;height:230px;padding:12px;font:15px/1.6 system-ui;border:1px solid #b6c5cc;border-radius:6px;margin:12px 0}button{background:#1b4858;color:white;border:0;border-radius:6px;padding:10px 15px;font:inherit;cursor:pointer}button:disabled{opacity:.45;cursor:default}table{border-collapse:collapse;width:100%;font-size:14px}td,th{border:1px solid #cfdbdf;padding:9px;text-align:left;vertical-align:top}th{background:#eef3f5}.scroll{overflow:auto;margin:16px 0}label{display:block;margin:12px 0}input[type=number]{padding:9px;font:inherit;width:180px}.notice{font-weight:600}a{color:#164b68}</style>
<main><header><h1 id="title"></h1><p id="meta"></p><p>Bu alanlar TYBS'ye ayrı ayrı aktarılır. 2026'da öneri formu sistemde oluşur; Word veya PDF öneri yükleme adımı değildir. Henüz başvuru gönderilmedi.</p><p class="notice">Bilimsel metin hazır. Bütçenin kesin TL tutarı ve abonelik gideri uygunluğu henüz netleşmedi.</p><p>Öğrenci ve danışman işlemleri için resmî son tarih 11 Kasım 2026 saat 17.30; kuruluş e-imza dönemi 16-23 Kasım 2026.</p><p id="msg" role="status"></p></header><div id="fields"></div><section><h2>Bütçe için kesinleştirilecek bilgiler</h2><p>Üç aylık aday abonelik: 3 × 20 USD = 60 USD baz ücret. Vergiler ve TL teklif tutarı buna eklenebilir. Bu üyelik API kullanımını kapsamaz. Gider uygunluğu ayrıca teyit edilmelidir.</p><label>Üç ay için belgelenecek vergiler dahil TL toplamı <input id="amount" type="number" min="0" step="0.01"></label><label><input id="confirmed" type="checkbox"> Bu kalemin proje gideri olarak uygunluğunu ve fatura koşullarını teyit ettim.</label><button id="budgetcopy" disabled>Bütçe satırını kopyala</button><p>Bu giriş yalnız kopyalanacak satırı hazırlar; resmî uygunluk veya başvuru onayı sağlamaz. Satın alma ve ödeme yapmaz.</p></section><section><h2>Resmî kaynaklar</h2><p><a href="https://tubitak.gov.tr/tr/burslar/lisans-onlisans/destek-programlari/2209-universite-ogrencileri-arastirma-projeleri-destekleme-programi">Program ve takvim</a> · <a href="https://tubitak.gov.tr/sites/default/files/2026-10/2209-A_Basvuru_Icerigi_Bilgi_Notu.pdf">2026 içerik notu</a> · <a href="https://tybsng.tubitak.gov.tr">TYBS</a></p></section></main>
<script type="application/json" id="data">__DATA__</script><script>
const data=JSON.parse(document.getElementById('data').textContent),make=(tag,text)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;return e;};
document.getElementById('title').textContent=data.title;document.getElementById('meta').textContent=data.metadata.lead+' · '+data.metadata.partner+' · Danışman '+data.metadata.advisor+' · 6 ay';
async function copy(text){try{await navigator.clipboard.writeText(text);document.getElementById('msg').textContent='Alan kopyalandı. TYBS ön izlemesinde biçimi kontrol edin.';}catch{document.getElementById('msg').textContent='Otomatik kopyalama kullanılamıyor. Metin kutusundan seçip kopyalayın.';}}
function area(parent,text,label){const ta=make('textarea');ta.value=text;ta.readOnly=true;ta.setAttribute('aria-label',label);parent.append(ta);const button=make('button','Bu alanı kopyala');button.onclick=()=>copy(ta.value);parent.append(button);}
const root=document.getElementById('fields');const title=make('section');title.append(make('h2','Proje başlığı ve anahtar kelimeler'));area(title,data.title,'Proje başlığı');area(title,data.keywords.join(', '),'Anahtar kelimeler');root.append(title);
for(const f of data.fields){const section=make('section');section.append(make('h2',f.title),make('small',f.text.trim().split(/\\s+/).length+' kelime · '+f.text.length+' karakter'));area(section,f.text,f.title);if(f.table){const wrap=make('div');wrap.className='scroll';const t=make('table'),head=make('tr');for(const h of f.table.headers)head.append(make('th',h));t.append(head);for(const row of f.table.rows){const tr=make('tr');for(const c of row)tr.append(make('td',c));t.append(tr);}wrap.append(t);section.append(wrap,make('p','Bu tabloyu TYBS tablo aracında oluşturun. Aşağıdaki veriler sekmeyle ayrılmıştır; düz metin tablonun biçimini korumayabilir.'));area(section,[f.table.headers,...f.table.rows].map(r=>r.join('\\t')).join('\\n'),f.title+' tablo verisi');}root.append(section);}
const refs=make('section');refs.append(make('h2','Kaynaklar'));area(refs,data.references.join('\\n\\n'),'Kaynaklar');root.append(refs);
const amount=document.getElementById('amount'),confirmed=document.getElementById('confirmed'),budget=document.getElementById('budgetcopy');
function refresh(){budget.disabled=!(Number(amount.value)>0&&Number(amount.value)<=12000&&confirmed.checked);}
amount.oninput=refresh;confirmed.onchange=refresh;budget.onclick=()=>copy('Hizmet alımı: '+data.budget.item+'; 3 ay; vergiler dahil toplam '+Number(amount.value).toLocaleString('tr-TR',{minimumFractionDigits:2,maximumFractionDigits:2})+' TL. Gerekçe: '+data.budget.rationale);
</script></html>'''


if __name__=='__main__':main()
