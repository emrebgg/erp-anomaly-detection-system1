"""Render the verified Markdown meeting flow as a printable Cerno handout."""
import argparse
from html import escape
from pathlib import Path
import re

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak


def render(source: Path, target: Path):
    fonts = Path('C:/Windows/Fonts')
    for name, filename in [('Body', 'segoeui.ttf'), ('BodyBold', 'segoeuib.ttf'), ('Display', 'georgia.ttf')]:
        pdfmetrics.registerFont(TTFont(name, str(fonts/filename)))
    pdfmetrics.registerFontFamily('Body', normal='Body', bold='BodyBold', italic='Body', boldItalic='BodyBold')
    ink, brass, muted = colors.HexColor('#292C2A'), colors.HexColor('#8D6C35'), colors.HexColor('#59605B')
    styles = {
        'body': ParagraphStyle('body', fontName='Body', fontSize=9.5, leading=13.7, spaceAfter=7, textColor=ink),
        'title': ParagraphStyle('title', fontName='Display', fontSize=25, leading=30, spaceAfter=12, textColor=ink, keepWithNext=True),
        'h2': ParagraphStyle('h2', fontName='Display', fontSize=18, leading=23, spaceBefore=7, spaceAfter=10, textColor=brass, keepWithNext=True),
        'h3': ParagraphStyle('h3', fontName='BodyBold', fontSize=10.7, leading=14, spaceBefore=10, spaceAfter=5, textColor=ink, keepWithNext=True),
        'cell': ParagraphStyle('cell', fontName='Body', fontSize=8.5, leading=11.5, textColor=ink, alignment=TA_LEFT),
    }

    def inline(text):
        text = text.replace('–', '-').replace('—', '-').replace('\u2011', '-')
        parts = re.split(r'(\*\*.*?\*\*|`[^`]+`|https?://[^\s]+)', text)
        result = []
        for part in parts:
            if part.startswith('**') and part.endswith('**'): result.append('<b>'+escape(part[2:-2])+'</b>')
            elif part.startswith('`') and part.endswith('`'): result.append('<b>'+escape(part[1:-1])+'</b>')
            elif part.startswith(('https://', 'http://')): result.append(f'<link href="{escape(part, quote=True)}" color="#8D6C35">{escape(part)}</link>')
            else: result.append(escape(part))
        return ''.join(result)

    lines = source.read_text(encoding='utf-8').splitlines()
    story, pending, table_rows = [], [], []
    def flush():
        if pending:
            story.append(Paragraph(inline(' '.join(pending)), styles['body'])); pending.clear()
    def flush_table():
        if not table_rows: return
        table = Table([[Paragraph(inline(cell), styles['cell']) for cell in row] for row in table_rows], colWidths=[18*mm, 61*mm, 95*mm], repeatRows=1, hAlign='LEFT')
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#EEE7D9')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F7F7F2')]),
            ('LINEBELOW', (0, 0), (-1, 0), 1, brass),
            ('LINEBELOW', (0, 1), (-1, -1), .3, colors.HexColor('#DADDD5')),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 7),
            ('RIGHTPADDING', (0, 0), (-1, -1), 7), ('TOPPADDING', (0, 0), (-1, -1), 7), ('BOTTOMPADDING', (0, 0), (-1, -1), 7),
        ]))
        story.extend([table, Spacer(1, 11)]); table_rows.clear()
    for line in lines:
        if line.startswith('|'):
            flush()
            if not re.fullmatch(r'[| :\-]+', line): table_rows.append([s.strip() for s in line.strip('|').split('|')])
            continue
        flush_table()
        if line == '<!-- pagebreak -->': flush(); story.append(PageBreak())
        elif line.startswith('# '): flush(); story.append(Paragraph(inline(line[2:]), styles['title']))
        elif line.startswith('## '): flush(); story.append(Paragraph(inline(line[3:]), styles['h2']))
        elif line.startswith('### '): flush(); story.append(Paragraph(inline(line[4:]), styles['h3']))
        elif not line.strip(): flush()
        elif line.startswith('- ') or re.match(r'^\d+\. ', line): flush(); story.append(Paragraph(inline(line), styles['body']))
        else: pending.append(line)
    flush(); flush_table()
    target.parent.mkdir(parents=True, exist_ok=True)

    def chrome(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(muted); canvas.setFont('BodyBold', 8)
        canvas.drawString(18*mm, A4[1]-12*mm, 'CERNO 2.0 / TOPLANTI PROVASI')
        canvas.setFont('Body', 8); canvas.drawRightString(A4[0]-18*mm, A4[1]-12*mm, '8 Kasım 2026')
        canvas.setStrokeColor(brass); canvas.setLineWidth(.6)
        canvas.line(18*mm, A4[1]-15*mm, A4[0]-18*mm, A4[1]-15*mm)
        canvas.setFont('Body', 7.5); canvas.drawString(18*mm, 11*mm, 'Sentetik gösterim / İnceleme adayı / İnsan değerlendirmesi gerekir')
        canvas.drawRightString(A4[0]-18*mm, 11*mm, f'SAYFA {doc.page}')
        canvas.restoreState()

    doc = SimpleDocTemplate(str(target), pagesize=A4, rightMargin=18*mm, leftMargin=18*mm, topMargin=22*mm, bottomMargin=19*mm, title='Cerno - 20 dakikalık toplantı rehberi', author='Cerno', pageCompression=1)
    doc.build(story, onFirstPage=chrome, onLaterPages=chrome)
    print(target.resolve())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('source', type=Path); parser.add_argument('output', type=Path)
    args = parser.parse_args(); render(args.source, args.output)
