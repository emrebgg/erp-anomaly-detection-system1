"""Build the meeting brief from saved, verified experiment outputs."""
import json
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'output/pdf/satinalma-toplanti-2026-11-02.pdf'
STUDY = ROOT/'docs/benchmarks/procurement_study_v1'


def load(path): return json.loads(path.read_text(encoding='utf-8-sig'))


def main():
    control, llm = load(STUDY/'controls.json'), load(STUDY/'llm.json')
    workspace = load(ROOT/'output/procurement-legal/workspace-20261102.json')
    recheck = load(ROOT/'output/procurement-legal/source-recheck-20261102.json')
    assert control['cases'] == 720 and control['operational']['passed'] == 720
    assert llm['attempts'] == 11 and llm['accepted'] == 10 and llm['fallback'] == 1
    assert len(recheck['remote']) == 17 and all(r['status'] == 'unchanged' for r in recheck['remote'])
    pdfmetrics.registerFont(TTFont('Arial', 'C:/Windows/Fonts/arial.ttf'))
    pdfmetrics.registerFont(TTFont('ArialBold', 'C:/Windows/Fonts/arialbd.ttf'))
    pdfmetrics.registerFontFamily('Arial', normal='Arial', bold='ArialBold', italic='Arial', boldItalic='ArialBold')
    navy, teal = colors.HexColor('#132B3C'), colors.HexColor('#087E7D')
    muted, pale = colors.HexColor('#4B5E6C'), colors.HexColor('#EEF7F6')
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name='BodyTR', fontName='Arial', fontSize=10, leading=15, textColor=navy, spaceAfter=10))
    styles.add(ParagraphStyle(name='SmallTR', parent=styles['BodyTR'], fontSize=8.5, leading=12, textColor=muted, spaceAfter=7))
    styles.add(ParagraphStyle(name='TitleTR', fontName='ArialBold', fontSize=24, leading=29, textColor=navy, spaceAfter=18))
    styles.add(ParagraphStyle(name='H2TR', fontName='ArialBold', fontSize=14, leading=18, textColor=teal, spaceBefore=12, spaceAfter=9))
    styles.add(ParagraphStyle(name='H3TR', fontName='ArialBold', fontSize=10.5, leading=15, textColor=navy, spaceBefore=5, spaceAfter=6))
    styles.add(ParagraphStyle(name='CellTR', fontName='Arial', fontSize=8.5, leading=12, textColor=navy))
    styles.add(ParagraphStyle(name='WhiteTR', parent=styles['CellTR'], fontName='ArialBold', textColor=colors.white))
    story = []
    def p(text, style='BodyTR'): return Paragraph(text, styles[style])
    def add(text, style='BodyTR'): story.append(p(text, style))
    def h(text): add(text, 'H2TR')
    def table(rows, widths, header=True):
        cells = [[p(str(v), 'WhiteTR' if header and i == 0 else 'CellTR') for v in row] for i, row in enumerate(rows)]
        t = Table(cells, colWidths=widths, hAlign='LEFT', repeatRows=1 if header else 0)
        rules = [('VALIGN', (0,0), (-1,-1), 'TOP'), ('LEFTPADDING',(0,0),(-1,-1),9),
                 ('RIGHTPADDING',(0,0),(-1,-1),9), ('TOPPADDING',(0,0),(-1,-1),6),
                 ('BOTTOMPADDING',(0,0),(-1,-1),6), ('LINEBELOW',(0,0),(-1,-1),.35,colors.HexColor('#D9E3E8'))]
        if header: rules += [('BACKGROUND',(0,0),(-1,0),navy), ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,pale])]
        else: rules += [('BACKGROUND',(0,0),(-1,-1),pale)]
        t.setStyle(TableStyle(rules)); story.append(t); story.append(Spacer(1,10))
    def page(label, title):
        if story: story.append(PageBreak())
        add('ARAŞTIRMA PROTOTİPİ  /  2 KASIM 2026  /  '+label, 'SmallTR')
        add(title, 'TitleTR')

    page('01 - PROBLEM VE YÖNTEM', 'ERP ve Hastane Satın Alma<br/>Süreçlerinde Anomali ve<br/>Mevzuat İncelemesi')
    add('Kaynak kayıtlarından hesaplanan işaretleri, işlem tarihinde ilgili olabilecek mevzuatla ilişkilendiren ve yerel LLM ile gerekçe taslağı hazırlayan prototip.')
    h('Araştırma sorusu')
    add('Bir satın alma işareti; somut kayıt, tarihli düzenleme ve kurum kapsamı ile izlenebilir biçimde açıklanabilir mi? LLM bu kanıt sınırları içinde denetlenebilir bir gerekçe taslağı üretebilir mi?')
    h('Çalışan kanıt zinciri')
    table([
        ['Adım', 'İşlev'],
        ['1. Kayıt ve aday', 'ERP dosyası yüklenir veya mevcut kilitli modelden aday seçilir.'],
        ['2. Hesaplanan olgu', 'Sipariş, fatura, ödeme ve kabul kayıtları birlikte karşılaştırılır.'],
        ['3. Mevzuat dayanağı', 'Resmî dosya bütünlüğü, seçili hüküm, işlem günü ve kapsam ayrılır.'],
        ['4. LLM taslağı', 'Yalnız izinli olgu ve kaynaklarla yerel açıklama hazırlanır; hatalı yanıt kaynak özetine döner.'],
        ['5. İnsan değerlendirmesi', 'Asıl belgeler, alternatif açıklamalar ve hukuki ilişki uzman tarafından incelenir.'],
    ], [112, 395])
    h('Kapsam ve veri')
    add('Odak satın alma sürecidir. Türkiye, kamu/özel kurum, istisna ve belge tamlığı ayrı alanlardır. Tıbbi alım örnekleri hasta kimliği veya klinik kayıt gerektirmez.')
    add('Mevcut veriler: 500.000 SynB2B sentetik faturası; 11.250 FinRCA sentetik vakası; BPI 2019 gerçek açık satın alma süreç verisi. Bu kaynaklar Türk hastanesi mevzuat ihlal etiketleri içermez.', 'SmallTR')
    add('<b>Üretilen çıktı:</b> inceleme adayı ve kaynaklı gerekçe taslağı. Kesin hukuki ihlal kararı veya doğrulanmış uzman görüşü değildir.', 'SmallTR')

    page('02 - VERİ VE KONTROL DENEYİ', '720 vaka ile davranış sınaması')
    add('<b>10 kontrol ailesi, 200 ilişkili grup.</b> Her ailede 20 deterministik kurulum ve birden fazla karşı koşul var. Girdiler ve geliştirici cevap anahtarı ayrı dosyalarda; cevaplar motora veya LLM’ye gönderilmiyor.')
    rows = [['Kontrol ailesi', 'Beklenti', 'Aday', 'İşaret yok', 'Değerlendirilemedi']]
    for f in control['families']:
        total = lambda status: sum(row[status] for row in f['confusion'].values())
        rows.append([escape(f['title']), f"{f['passed']}/{f['checks']}", total('review_candidate'), total('no_signal'), f['abstained']])
    table(rows, [175, 65, 50, 75, 142])
    add('<b>Toplam:</b> 200 inceleme adayı, 260 işaret bulunmayan ve 260 değerlendirilemeyen durum. Son toplamda 240 kanıt eksikliği ve 20 açık kapsam dışı limit vakası var; bunlar alarm yok sayılmıyor.', 'SmallTR')
    table([['Ayrı kontrol', 'Sonuç'], ['İzinli kaynak / tarih / kapsam beklentisi', '720 / 720'],
           ['Kayıt sırası ve serbest talimatın dışarıda tutulması', '720 / 720'],
           ['Önceki sabit geliştirici seti', '67 senaryo<br/>136 / 136 kontrol<br/>18 / 18 kaynak politikası']], [350,157])
    h('Bu sayılar neyi ölçüyor?')
    add('Senaryo kurulumunda önceden yazılmış odak kontrol davranışını. Cevaplar geliştirme sırasında görüldü; ilişkili sürümler bağımsız örneklem değildir. Bu set üzerinde yeni model eğitilmedi ve eşik ayarlanmadı. Gerçek hastane precision/recall veya hukuki doğruluk ölçülmedi.', 'SmallTR')
    add('Önceki model deneyi ayrı tutuluyor', 'H3TR')
    v3 = next(r for r in workspace['model_results'] if r['version'] == 'payables_model_v3')
    add('V3 sentetik sonuçlar: '+ '; '.join(f"{r['source']}: precision %{r['precision']*100:.2f}, recall %{r['recall']*100:.2f}".replace('.', ',') for r in v3['results'])+'.', 'SmallTR')
    add('Beş test grubu ve üç eğitim tohumu ortalaması. V3 üretime terfi ettirilmedi; FinRCA’da V2 modeli korunuyor. Sürüm test grupları ve kapsamları farklı olduğundan tablo otomatik iyileşme iddiası değildir.', 'SmallTR')

    page('03 - LLM VE KAYNAK DOĞRULAMA', 'Gerçek üretim, görünür sınırlar')
    add('<b>12 örnek önceden seçildi:</b> her aileden bir aday, bir tıbbi kanıt eksikliği ve bir bulgusuz kontrol. Model sonucuna göre örnek elenmedi.')
    table([['Yerel Qwen koşusu', 'Sonuç'], ['Gerçek LLM çağrısı', '11'], ['Atıf ve biçim denetimini geçen taslak', '10'],
           ['Reddedilip kaynak özetine dönen', '1'], ['Bulgusuz, model çağrısı yapılmayan', '1'],
           ['Ortanca / en uzun çağrı süresi', f"{llm['latency']['median_seconds']:.3f} / {llm['latency']['max_seconds']:.3f} saniye".replace('.', ',')]], [350,157])
    add('Model: qwen3.5:9b-q8_0. Süreye model yükleme ve doğrulama dahildir. Model içerik özeti, belirteç sayıları ve durma nedeni raporda saklanır. Tarihli limit örneği kesin hüküm/atıf denetiminden dönmüştür.', 'SmallTR')
    h('10 mekanik geçiş, 10 doğru gerekçe değildir')
    add('Kaydedilen taslakların geliştirici ön kontrolünde iki tür sorun görüldü: miktarın tutar diye anlatılması; yalnız onay referansı eksikken fiyat araştırmasının da eksikmiş gibi yazılması. Doğru kaynak kimlikleri bu anlam hatalarını kendiliğinden yakalamıyor.')
    add('<b>İnsan puanları boş tutuldu.</b> Hukuki doğruluk alanı ölçülmedi. Bağımsız uzman puanı olmadan bu koşudan hukuki başarı yüzdesi çıkarılmıyor.', 'SmallTR')
    h('Resmî kaynak ve tarih sınırı')
    add('17 resmî dosya ve 26 seçili metin parçası doğrulandı. 2 Kasım yeniden indirmesinde 17 dosyanın tamamı aynı bayt özetini verdi. Paket tarih kapsamı otomatik ileri taşınmadı; seçili doğrulama 1 Kasım 2026’ya kadar.')
    add('4734, Doğrudan Temin Tebliği, 2025/2026 standart limitleri ve seçili diğer hükümler kaynak havuzundadır. <b>5018 m.33’ün güncel değişiklik zinciri açık kalır;</b> arşiv metni tarihsel olarak doğrulanmış LLM dayanağına yükseltilmez.', 'SmallTR')
    h('Ölçülen toplu iş optimizasyonu')
    add('Aynı 36 girdide sonuç nesneleri tamamen eşit: kaynakları her çağrıda doğrulamada ortanca 616,786 ms; doğrulanmış anlık görüntüyü toplu işte yeniden kullanmada 4,460 ms. İlk anlık görüntü maliyeti toplu süreye dahil değildir. HTTP incelemeleri yeniden doğrulamayı sürdürür; bu ölçüm web veya LLM hızlanması değildir.', 'SmallTR')
    add('Resmî kaynaklar: kik.gov.tr, dosyalar.kik.gov.tr, tbmm.gov.tr ve gib.gov.tr. Tam URL, alıntı konumu, yürürlük kapsamı ve içerik özetleri uygulamadaki Kaynaklar ekranında ve paket raporlarında bulunur.', 'SmallTR')

    page('04 - TOPLANTI AKIŞI', 'Gösterim ve danışman kararları')
    h('Sekiz dakikalık gösterim')
    table([['Süre', 'Gösterilecek nokta'],
        ['0-1 dakika', 'Proje özeti: araştırma sorusu ve kayıt - olgu - mevzuat - taslak - insan zinciri.'],
        ['1-3 dakika', 'İnceleme ekranında aynı belge / ödeme / tıbbi alım örneğini aç; kaynak kayıt ve madde bağlantısını göster.'],
        ['3-4 dakika', 'Tek koşullu karşılaştırma: işlem günü veya veri tamlığı değişince sonuç neden değişiyor?'],
        ['4-6 dakika', '720 vakalık aile tablosu ve gerçek LLM deneyi: bir reddi ve mekanik/anlamsal doğruluk ayrımını göster.'],
        ['6-8 dakika', 'Kaynaklar ve boş uzman paketi; bağımsız doğrulama için aşağıdaki kararları al.'],
    ], [90,417])
    h('Danışmanla netleştirilecek üç karar')
    add('<b>1. Hedef kurum ve işlem:</b> Kamu hastanesi mi, özel hastane mi? İlk pilotta hangi alım usulü ve hangi anomali aileleri öncelikli?')
    add('<b>2. Gerçek belge ve uzman:</b> Kimlikten arındırılmış hangi kayıtlar alınabilir? İki bağımsız incelemeci kim olacak; görüş ayrılığı nasıl çözülecek?')
    add('<b>3. Başarı ölçütü:</b> Yanlış alarm, kaçırma, çekimserlik ve gerekçenin olgu/kaynak/tarih doğruluğu ayrı nasıl ölçülecek?')
    h('Önerilen sonraki deney')
    add('Geliştirmeden ayrı vaka gruplarını ve cevap anahtarını önceden sabitle. Önce model çıktısı gösterilmeyen belgelerle iki uzman görüşü al; ardından LLM taslaklarını ayrı değerlendir. İlişkili kayıtları aynı grupta tut. Sentetik kontrol ölçümlerini gerçek kurum ve hukuki başarıyla birleştirme.', 'SmallTR')
    h('Toplantıda kullanılacaklar')
    add('<link href="http://127.0.0.1:8775/proje-ozeti" color="#087E7D">http://127.0.0.1:8775/proje-ozeti</link><br/>İnceleme: /satin-alma-inceleme &nbsp; | &nbsp; Kaynaklar: /mevzuat', 'SmallTR')
    add('Bu tur doğrulama: <b>361 ilgili Python testi, 61 uzman paketi sözleşme kontrolü, üç gerçek Edge tarayıcı akışı</b> geçti. Masaüstü ve 390 piksel mobil görünüm sınandı. Web derlemesi geçti; lint yalnız önceden var olan üç ortak bileşen uyarısını bildirdi.', 'SmallTR')
    add('Paket: bu dört sayfalık not, güncel toplantı rehberi, yöntem/sınır notu, sentetik girdiler, ayrı cevaplar, kontrol ve LLM raporları, kaynak yeniden indirme kaydı ve performans ölçümü.', 'SmallTR')

    def footer(canvas, doc):
        canvas.setStrokeColor(colors.HexColor('#D9E3E8')); canvas.line(44,40,A4[0]-44,40)
        canvas.setFont('Arial',8); canvas.setFillColor(muted)
        canvas.drawString(44,27,'ERP / hastane satın alma incelemesi - toplantı notu - 02.11.2026')
        canvas.drawRightString(A4[0]-44,27,f'{doc.page} / 4')
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(OUT), pagesize=A4, rightMargin=44, leftMargin=44, topMargin=40, bottomMargin=54,
                            title='ERP ve Hastane Satın Alma - Toplantı Notu', author='Satın Alma Araştırma Prototipi')
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    reader = PdfReader(OUT)
    if len(reader.pages) != 4: raise ValueError(f'Expected 4 pages, got {len(reader.pages)}')
    text = '\n'.join(page.extract_text() for page in reader.pages)
    for term in ['720', '361', '5018', '200', '11', '10', 'Satın Alma']:
        if term not in text: raise ValueError('Missing PDF text: '+term)
    print(json.dumps({'pdf': str(OUT), 'pages': len(reader.pages), 'text_verified': True}, ensure_ascii=False))


if __name__ == '__main__': main()
