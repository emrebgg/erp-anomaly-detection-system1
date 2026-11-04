"""Create the current meeting brief from locked local experiment reports."""
import json
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/pdf/tez-uzmansiz-deneyler-2026-11-02.pdf'


def load(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))


def main():
    llm = load('docs/benchmarks/procurement_llm_v1/report.json')
    ml = load('docs/benchmarks/repeat_specialist_v1/report.json')
    proof = load('output/tests/procurement-llm-delivery.json')
    assert proof['verified'] and proof['publication_verified'] and proof['actual_attempts'] == 72
    assert ml['unique_test_rows'] == 250000 and ml['acceptance']['met'] is False
    assert llm['arms']['json']['contract_ok'] == 28 and llm['arms']['schema']['contract_ok'] == 34
    pdfmetrics.registerFont(TTFont('Arial', 'C:/Windows/Fonts/arial.ttf'))
    pdfmetrics.registerFont(TTFont('ArialBold', 'C:/Windows/Fonts/arialbd.ttf'))
    pdfmetrics.registerFontFamily('Arial', normal='Arial', bold='ArialBold', italic='Arial', boldItalic='ArialBold')
    navy, teal, muted = [colors.HexColor(c) for c in ('#132B3C', '#087E7D', '#4B5E6C')]
    styles = {
        'body': ParagraphStyle('body', fontName='Arial', fontSize=10, leading=14.5, textColor=navy, spaceAfter=9),
        'small': ParagraphStyle('small', fontName='Arial', fontSize=8.4, leading=11.5, textColor=muted, spaceAfter=7),
        'title': ParagraphStyle('title', fontName='ArialBold', fontSize=23, leading=28, textColor=navy, spaceAfter=16),
        'heading': ParagraphStyle('heading', fontName='ArialBold', fontSize=13, leading=17, textColor=teal, spaceBefore=9, spaceAfter=8),
        'cell': ParagraphStyle('cell', fontName='Arial', fontSize=9, leading=12.5, textColor=navy),
        'white': ParagraphStyle('white', fontName='ArialBold', fontSize=9, leading=12.5, textColor=colors.white),
    }
    story = []

    def p(text, style='body'):
        return Paragraph(text, styles[style])

    def add(text, style='body'):
        story.append(p(text, style))

    def page(label, title):
        if story:
            story.append(PageBreak())
        add('TEZ TOPLANTISI  /  2 KASIM 2026  /  '+label, 'small')
        add(title, 'title')

    def table(rows, widths):
        cells = [[p(str(v), 'white' if n == 0 else 'cell') for v in row] for n, row in enumerate(rows)]
        table = Table(cells, colWidths=widths, hAlign='LEFT', repeatRows=1)
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), navy), ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#EEF7F6')]),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8), ('TOPPADDING', (0, 0), (-1, -1), 7),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 7),
            ('LINEBELOW', (0, 0), (-1, -1), .3, colors.HexColor('#D9E3E8')),
        ]))
        story.append(table)
        story.append(Spacer(1, 10))

    page('01 - KAPSAM VE MEVCUT KANIT', 'Uzman erişimi olmadan<br/>ölçülebilir bir tez kapsamı')
    add('ERP ve hastane <b>satın alma</b> kayıtlarında anomali işaretlerinin tespiti ve mevzuat kaynaklarıyla izlenebilir açıklanması.')
    add('Erişim durumu: bağımsız uzman ve gerçek kurum verisi yok. Mevcut çalışma sentetik deneyler, kaynak politikası ve çıktı denetimleriyle yürütülüyor. Kesin hukuki hüküm ve gerçek hastane başarısı ölçülmüyor.')
    add('Araştırma sorusu', 'heading')
    add('Hesaplanan satın alma işaretleri; kayıt, olgu, işlem günü ve kurum kapsamı üzerinden kaynaklara bağlanabilir mi? Yerel LLM bu kanıt kimliklerine ve açıklama sözleşmesine bağlı kalabiliyor mu?')
    table([
        ['Kanıt', 'Tamamlanan çalışma', 'Ölçüm sınırı'],
        ['Hedefe odaklanan tespit', '6 yeni ikili model, 9 korunan karşılaştırma; 250.000 farklı yeni sentetik değerlendirme kaydı.', 'Bir sentetik üretici. Yeni modeller kabul şartını sağlayamadı.'],
        ['Satın alma verisi V2', '1.016 farklı girdi; 1.152 kontrol sorusu. İlişkili varyantlar ve tekilleştirme korunuyor.', 'Geliştirici beklentisi. 36 muhafazakâr uyuşmazlık açıkça raporlu.'],
        ['Kaynak paketi', '17 resmî dosya, 26 seçili parça; tarih/kapsam ve içerik özetleri.', 'Seçili deliller 1 Kasım tarih sınırında. Bütün mevzuat doğrulaması değil.'],
        ['Yeni açıklama deneyi', '48 sentetik vaka; 72 gerçek yerel LLM çağrısı; üç karşılaştırma kolu.', 'Sözleşme geçişi, hukuki veya tam anlamsal doğruluk değil.'],
    ], [106, 228, 173])
    add('Olumsuz model sonucu korunuyor', 'heading')
    cat = ml['contrasts']['catboost']['average_precision']['mean'] * 100
    hgb = ml['contrasts']['hgb']['average_precision']['mean'] * 100
    cat_text, hgb_text = f'{cat:+.2f}'.replace('.', ','), f'{hgb:+.2f}'.replace('.', ',')
    add(f'İkili eksi çok sınıflı model AP farkı: birincil CatBoost {cat_text}, ikincil HGB {hgb_text} yüzde puan. Birincil kabul başarısız; yeni model üretime alınmadı.')
    add('Katkı: yeni bir öğrenme algoritması iddiası yerine hedefe özgü deney, kaynakların uygulanabilirlik sınırı ve model gerekçesinin denetlenebilirliğini ayrı ölçen tekrar üretilebilir iş akışı.', 'small')

    page('02 - EŞLEŞMİŞ AÇIKLAMA DENEYİ', 'Şema yapı hatalarını azaltıyor;<br/>anlamı garanti etmiyor')
    add('Aynı talimat, aynı model ve aynı kanıt paketi. JSON kolunda alan değerleri serbest; şema kolunda bulgu/olgu/kaynak kimlikleri kısıtlı. 48 farklı girdiden 34 farklı olgu paketi var; 32 ilişkili grup kullanıldı.')
    table([
        ['Kol', 'Gerçek çağrı', 'Tam kimlik atfı', 'Metin sözleşmesi', 'Geri dönüş'],
        ['Şablon referansı', '0', '36/36', 'Uygulanmaz*', '0'],
        ['JSON biçimli LLM', '36', '29/36', '28/36 (%77,8)', '8'],
        ['Şema kısıtlı LLM', '36', '36/36', '34/36 (%94,4)', '2'],
    ], [148, 80, 90, 105, 84])
    add('* Şablon hesaplanmış rakamları içerebilir; LLM metnine özgü rakamsızlık şartına tabi değil. Her kolda bulgusuz 12 vaka için çağrı yapılmadı ve bunlar model başarısına eklenmedi.', 'small')
    story.append(Image(str(ROOT / 'docs/figures/procurement_llm_v1/contract_comparison.png'), width=507, height=273, kind='proportional'))
    story.append(Spacer(1, 10))
    add('Sonuç nasıl okunmalı?', 'heading')
    add('Şema kolunda altı ek vaka sözleşmeden geçti; iki kolda da reddedilen iki vaka var. Retler ve şablona geri dönüşler başarısız LLM üretimi olarak korundu. Cevaplar puanlamadan önce kilitlendi; örnek veya istem değiştirilmedi.')
    add('Sözleşme: ayrıştırma, tam bulgu kapsaması, tam olgu/kaynak atfı ve mevcut metin filtresi. Başarılı kimlik kopyalama, cümledeki ilişkinin veya hukuki yorumun doğru olduğunu göstermiyor. Tek model/tohum ve geliştiricinin seçtiği sentetik vakalarla genel üstünlük iddia edilmiyor.', 'small')

    page('03 - SINIRLAR VE TOPLANTI KARARI', 'Güçlü sonuç: neyi<br/>ölçebildiğimizi açık tutmak')
    add('Kabul edilen metinlerde görülen sınır', 'heading')
    add('<b>Miktar vakası:</b> doğru olgu kimliklerini taşıyan metin, sipariş miktarını “sipariş tutarı” diye anlatabiliyor. <b>Belge vakası:</b> araştırma referansı mevcutken yalnız onay eksikliğini iki belgenin de eksikliği gibi anlatabiliyor. Bu örnekler geliştirici incelemesidir; uzman puanı veya bütün metinler için hata oranı değildir.')
    add('Sabit sözcük taramaları bu durumların bir kısmını bayraklıyor. Aynı tarama şablondaki “onay veya araştırma” ifadesini de yakaladı. Dolayısıyla bayrak sayısı doğrudan yanlış gerekçe sayısı yapılamaz; sıfır bayrak da doğruluk kanıtı değildir.', 'small')
    table([
        ['Ölçülen', 'Ölçülmeyen'],
        ['Sentetik üretici hedefi, açık kontrol beklentisi, izinli kaynak politikası, ham çıktı sözleşmesi ve çağrı süresi.', 'Bağımsız hukuk uzmanına göre doğruluk, insan okunabilirliği, gerçek hastane precision/recall.'],
        ['Kaynak ve işlem günü için paketlenmiş seçili hüküm delilleri.', 'Bütün mevzuat ve somut kurum kapsamının hukuken doğrulanması. 5018 m.33 güncel değişiklik zinciri açık.'],
    ], [254, 253])
    add('Hocayla sabitlenecek kapsam', 'heading')
    add('1. Başlık ve katkıyı sentetik tespit, kaynak izlenebilirliği ve açıklama denetimi etrafında sabitlemek.<br/>2. Üç deneyi ayrı sonuç tablolarıyla yazmak; veri birimlerini ve başarı yüzdelerini birleştirmemek.<br/>3. Uzman/kurum pilotunu gelecek çalışma olarak belirtmek; geliştirmeyi bu erişime bağlamamak.<br/>4. Sonraki iyileştirmeyi açık belge durumu ve ölçü türü aktarımı üzerine kurmak; yeni sürüm ve ayrı değerlendirme kullanmak.')
    add('Toplantı dosyaları ve doğrulama', 'heading')
    add('Tez yöntemi, veri V2, model karşılaştırması, yeni LLM planı/sonuçları, grafikler, ham cevaplar ve okunabilir inceleme eki aynı pakette bulunur. 42 ilgili test geçti. 144 kayıt ve 72 çağrı için kod/kaynak/ham veri bütünlüğü ve raporun yeniden hesabı doğrulandı.', 'small')
    add('Yöntemsel kaynaklar: Gao ve diğerleri, EMNLP 2023, ALCE (doi:10.18653/v1/2023.emnlp-main.398); Prokhorenkova ve diğerleri, NeurIPS 2018, CatBoost. JSON/şema mekanizması: docs.ollama.com/capabilities/structured-outputs. Bu çalışmalardaki başarı sayıları bu sisteme aktarılmadı.', 'small')

    def footer(canvas, doc):
        canvas.setStrokeColor(colors.HexColor('#D9E3E8'))
        canvas.line(44, 38, A4[0]-44, 38)
        canvas.setFont('Arial', 8)
        canvas.setFillColor(muted)
        canvas.drawString(44, 25, 'Sentetik araştırma prototipi | Hukuki doğruluk ölçülmedi')
        canvas.drawRightString(A4[0]-44, 25, f'{doc.page} / 3')

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=44, rightMargin=44, topMargin=40, bottomMargin=54,
                           title='Uzman erişimi olmadan tez deneyleri - 2 Kasım 2026', author='Tez araştırma çalışma paketi')
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    reader = PdfReader(OUT)
    assert len(reader.pages) == 3, f'Unexpected page count: {len(reader.pages)}'
    text = '\n'.join(page.extract_text() for page in reader.pages)
    assert all(value in text for value in ('28/36', '34/36', '72', 'ölçülmedi', '5018'))
    print(json.dumps({'pdf': str(OUT), 'pages': len(reader.pages), 'text_checks': True}, ensure_ascii=False))


if __name__ == '__main__':
    main()
