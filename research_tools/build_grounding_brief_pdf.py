"""Three-page current brief, based on the locked grounding publication."""
import json
from pathlib import Path
from xml.etree import ElementTree

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/pdf/tez-kanita-bagli-aciklama-2026-11-02.pdf'


def main():
    report = json.loads((ROOT/'docs/benchmarks/procurement_grounding_v1/report.json').read_text(encoding='utf-8'))
    assert report['actual_attempts'] == 126 and report['deduplicated_reuses'] == 24
    assert report['arms']['schema_base']['contract_pass_unique'] == 43
    assert report['arms']['schema_typed']['contract_pass_unique'] == 37
    xml = ElementTree.parse(ROOT/'output/tests/procurement-grounding-all.xml')
    suites = list(xml.getroot().iter('testsuite'))
    assert sum(int(s.get('tests', 0)) for s in suites) == 93
    assert sum(int(s.get('failures', 0))+int(s.get('errors', 0)) for s in suites) == 0
    for name in ('procurement-grounding', 'procurement-project', 'procurement-v4'):
        result = json.loads((ROOT/f'output/playwright/{name}/result.json').read_text(encoding='utf-8'))
        assert result.get('passed', result.get('ok')) is True
    pdfmetrics.registerFont(TTFont('Arial', 'C:/Windows/Fonts/arial.ttf'))
    pdfmetrics.registerFont(TTFont('ArialBold', 'C:/Windows/Fonts/arialbd.ttf'))
    pdfmetrics.registerFontFamily('Arial', normal='Arial', bold='ArialBold', italic='Arial', boldItalic='ArialBold')
    navy, teal, muted = [colors.HexColor(c) for c in ('#132B3C', '#087E7D', '#4B5E6C')]
    styles = {
        'body': ParagraphStyle('body', fontName='Arial', fontSize=10, leading=14.5, textColor=navy, spaceAfter=9),
        'small': ParagraphStyle('small', fontName='Arial', fontSize=8.3, leading=11.4, textColor=muted, spaceAfter=7),
        'title': ParagraphStyle('title', fontName='ArialBold', fontSize=23, leading=28, textColor=navy, spaceAfter=15),
        'heading': ParagraphStyle('heading', fontName='ArialBold', fontSize=13, leading=17, textColor=teal, spaceBefore=9, spaceAfter=8),
        'cell': ParagraphStyle('cell', fontName='Arial', fontSize=8.7, leading=12.3, textColor=navy),
        'white': ParagraphStyle('white', fontName='ArialBold', fontSize=8.7, leading=12.3, textColor=colors.white),
    }
    story = []
    def p(text, style='body'): return Paragraph(text, styles[style])
    def add(text, style='body'): story.append(p(text, style))
    def page(label, title):
        if story: story.append(PageBreak())
        add('TEZ TOPLANTISI / 2 KASIM 2026 / '+label, 'small'); add(title, 'title')
    def table(rows, widths):
        t = Table([[p(str(v), 'white' if n==0 else 'cell') for v in row] for n,row in enumerate(rows)], colWidths=widths, hAlign='LEFT', repeatRows=1)
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),navy),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#EEF7F6')]),
            ('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),8),('RIGHTPADDING',(0,0),(-1,-1),8),
            ('TOPPADDING',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),7),('LINEBELOW',(0,0),(-1,-1),.3,colors.HexColor('#D9E3E8'))]))
        story.append(t); story.append(Spacer(1,10))

    page('01 - YENİ DENEY', 'Daha çok alan eklemek<br/>tek başına yeterli olmadı')
    add('ERP ve hastane satın alma açıklamalarında ölçü türü ve mevcut belge referansını açık taşımanın etkisi, aynı yerel modelle yeni sentetik vakalarda sınandı.')
    add('<b>60 farklı girdi, 12 koşul, 10 ilişkili grup.</b> Bulgusuz 10 vaka/kol çağrılmadı. Aynı istekler birleştirilerek 150 aktif vaka-kol fırsatı 126 benzersiz çağrıda yürütüldü; 24 tekrar kullanım yeni gözlem sayılmadı.')
    table([['Görev', 'Benzersiz çağrı', 'Kendi sözleşmesini geçen'],
           ['Mevcut paket / serbest metin', '46', '43/46'],
           ['Ölçü ve belge ekli / aynı metin görevi', '46', '37/46'],
           ['Yalnız atom ve sunum seçimi / farklı görev', '34', '34/34']], [263,100,144])
    add('İlk iki satırda talimat ve doğrulayıcı aynı. Eşleşmiş sözleşme farkı -13,04 yüzde puan; olumsuz sonuç korundu. Son satır daha dar görevdir. Bu oranlar ortak anlam veya hukuk doğruluğu sıralaması değildir.', 'small')
    story.append(Image(str(ROOT/'docs/figures/procurement_grounding_v1/typed_evidence_comparison.png'), width=507, height=230, kind='proportional'))
    story.append(Spacer(1,10))
    add('Retleri nasıl yorumlamalı?', 'heading')
    add('Tam bulgu kapsaması ve kimlik atfı iki metin kolunda da 46/46. Retler metin filtresinden geldi. Bazı yanıtlar “kesin ödenen miktar” veya “kesin olarak doğrulanamaz” gibi ifadelerle filtreye takılıyor. Daha fazla bilginin anlam doğruluğunu düşürdüğü sonucu çıkarılmıyor.', 'small')

    page('02 - ÇALIŞAN UYGULAMA', 'İçerik hesaplanan kanıttan,<br/>sunum isteğe bağlı modelden')
    add('Yeni “Kanıta bağlı açıklama” paneli inceleme sonuçlarında kapalı başlar. Varsayılan açıklama model çağırmaz. İstenirse yerel model yalnız izinli anlatım biçimini ve inceleme sorusunu seçer; yeni cümle veya hukuki hüküm yazamaz.')
    story.append(Image(str(ROOT/'output/playwright/procurement-grounding/evidence-desktop.png'), width=507, height=175, kind='proportional'))
    story.append(Spacer(1,10))
    table([['Korunan ayrım', 'Uygulamadaki davranış'],
           ['Miktar, tutar, birim fiyat', 'Karşılaştırmanın tarafı ve ölçü türü korunur; birim fiyat için ürün birimi ve vergi temeli ayrıca taşınır.'],
           ['Onay / piyasa araştırması referansı', 'Her referansın durumu ayrı gösterilir. Birinin eksikliği diğerine aktarılmaz; aktarımda referans olmaması fiziksel belge yokluğu yapılmaz.'],
           ['Aynı gün ve eksik kanıt', 'Gün içindeki sıra belirlenmiş sayılmaz. Uyuşmayan birimde ilk hesaplanan kanıt eksikliği gözlemi korunur.'],
           ['Modelin sınırı', 'Yeni metin, başka bulgunun atomu veya izin dışı seçenek reddedilir. Eski incelemeyle eşleşmeyen cevap gösterilmez.']], [143,364])
    add('Model olmadan ne yapılabiliyor?', 'heading')
    add('Deterministik referans aynı içerik sınırıyla 75 açıklama üretiyor: 60 tanımlı tip/belge ilişkisi, 15 ilk gözlem aktarımı. Sunum seçiminin insan okunabilirliği veya yararlılığına ek katkısı ölçülmedi. Bu sonuç LLM\'nin her açıklama için gerekli olduğunu kanıtlamıyor.', 'small')
    add('Gösterim: 127.0.0.1:8775/satin-alma-inceleme<br/>Deney ve indirilebilir özet: 127.0.0.1:8775/proje-ozeti', 'small')

    page('03 - TEZ KATKISI VE KANIT', 'Sonuçların sınırları<br/>tezin yöntemine dahil')
    add('Uzman ve gerçek kurum verisine erişim yok. Mevcut tez sentetik tespit, seçilmiş resmî kaynakların tarih/kapsam politikası ve açıklama denetlenebilirliğiyle ilerliyor. Hukuki doğruluk, insan okunabilirliği ve gerçek hastane başarısı ölçülmüyor.')
    table([['Araştırma', 'Mevcut kanıt / sınır'],
           ['Hedefe odaklanan anomali tespiti', '250.000 farklı sentetik değerlendirme kaydı. İkili eksi çok sınıflı AP: CatBoost -0,70; HGB +2,98 puan. Birincil kabul başarısız; sonuç korunuyor.'],
           ['Kontrol ve kaynak politikası', 'V2: 1.016 farklı girdi, 1.152 kontrol sorusu. 36 muhafazakâr uyuşmazlık saklandı. 17 resmî dosya / 26 seçili parça; bütün mevzuat veya kurum kapsamı doğrulanmış değil.'],
           ['LLM ve açıklama mimarisi', 'Önceki şema deneyi ve yeni tipli paket karşılaştırması ayrı. Sınırlandırılmış oluşturucunun içerik özelliği tasarım gereği; öğrenilmiş genel anlam doğruluğu değil.']], [165,342])
    add('Bu turdaki doğrulama', 'heading')
    add('<b>93 ilgili Python testi ve üç gerçek Edge akışı geçti.</b> Yeni akış gerçek dosya yükleme, model çağrılmayan açıklama, ayrıca bir açık yerel model çağrısı, indirme, 11 istemci sözleşmesi kontrolü ve 390 piksel mobil denetimi içeriyor. Önceki inceleme ve proje özeti akışları tekrar geçti. Web derlemesi geçti; lint önceki üç ortak bileşen uyarısını verdi.')
    add('126 deney cevabı puanlamadan önce kilitlendi. İstem, kod, kaynak ve veri özetleri korundu; rapor yeniden hesaplandı. Araştırma API\'si yayın manifestini sabit içerik özetiyle denetliyor. İnceleme açıklaması her istekte güncel kayıt ve kaynakla eşleştiriliyor.', 'small')
    add('Toplantıda tartışılacak karar', 'heading')
    add('Katkıyı yeni bir genel algoritma iddiası yerine, satın alma için açık kanıt sözleşmesi ve kontrollü karşılaştırmalar olarak tanımlamak. Serbest metin, sunum seçimi ve hukuki hükmü ayrı tutmak. Yeni bir iyileştirme görülmüş bu değerlendirmeyi değiştirmeden yeni plan ve ayrı vakalarla sınanmalı.')
    add('Kaynaklar: Fang ve diğerleri, ACL Findings 2023, doi:10.18653/v1/2023.findings-acl.351; Thomson ve diğerleri, INLG 2023, doi:10.18653/v1/2023.inlg-main.16; Huang ve diğerleri, ICLR 2024, arXiv:2310.01798. Önceki ALCE/CatBoost/RAG künyeleri ve yeni BibTeX dosyası pakette. Bu çalışmaların insan değerlendirmesi bizim sisteme aktarılmadı.', 'small')
    add('5018 m.33 güncel değişiklik zinciri açık; arşiv nüshası yeni hukuki dayanak yapılmadı. Uzman ve kurum pilotu geleceğe bırakıldı.', 'small')

    def footer(canvas, doc):
        canvas.setStrokeColor(colors.HexColor('#D9E3E8')); canvas.line(44,38,A4[0]-44,38)
        canvas.setFont('Arial',8); canvas.setFillColor(muted)
        canvas.drawString(44,25,'Sentetik araştırma prototipi | Hukuki doğruluk ölçülmedi')
        canvas.drawRightString(A4[0]-44,25,f'{doc.page} / 3')
    OUT.parent.mkdir(parents=True,exist_ok=True)
    SimpleDocTemplate(str(OUT),pagesize=A4,leftMargin=44,rightMargin=44,topMargin=40,bottomMargin=54,
        title='Kanıta bağlı satın alma açıklaması - 2 Kasım 2026',author='Tez araştırma çalışma paketi').build(story,onFirstPage=footer,onLaterPages=footer)
    reader=PdfReader(OUT)
    assert len(reader.pages)==3, len(reader.pages)
    text='\n'.join(p.extract_text() for p in reader.pages)
    assert all(s in text for s in ('43/46','37/46','34/34','126','93','5018'))
    print(json.dumps({'pdf':str(OUT),'pages':len(reader.pages),'text_checks':True},ensure_ascii=False))


if __name__=='__main__': main()
