#!/usr/bin/env python3
"""Create an A4 PDF from Markdown or plain text with reportlab (BSD): offers, minutes, reports.

  python make_pdf.py IN.md OUT.pdf [--title T] [--author A] [--font Arial] [--no-numbers]

Supports # ## ### headings, paragraphs, - / 1. lists, | pipe | tables |, **bold**, *italic*, `code`, and a line
with only `---` as page break. Footer "Pagina X di Y". Uses Arial/Calibri from C:\Windows\Fonts so Italian accents
and the euro sign render; falls back to the built-in Helvetica (WinAnsi: accents and euro still work).
For rich HTML/CSS, print it with Edge instead (see SKILL.md).
"""
import argparse
import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, ListFlowable, ListItem, PageBreak, PageTemplate,
                                Paragraph, Spacer, Table, TableStyle)
from reportlab.pdfgen import canvas

FONTS = {  # family -> (regular, bold, italic, bold-italic)
    "Arial": ("arial.ttf", "arialbd.ttf", "ariali.ttf", "arialbi.ttf"),
    "Calibri": ("calibri.ttf", "calibrib.ttf", "calibrii.ttf", "calibriz.ttf"),
    "DejaVuSans": ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf", "DejaVuSans-Oblique.ttf", "DejaVuSans-BoldOblique.ttf"),
}
FONT_DIRS = (Path(r"C:\Windows\Fonts"), Path("/usr/share/fonts/truetype/dejavu"), Path("/Library/Fonts"))


def register(family):
    """Register the family and return its name; 'Helvetica' when no TTF is found."""
    files = FONTS.get(family)
    for d in FONT_DIRS:
        if files and all((d / f).exists() for f in files):
            for suffix, f in zip(("", "-B", "-I", "-BI"), files):
                pdfmetrics.registerFont(TTFont(family + suffix, str(d / f)))
            pdfmetrics.registerFontFamily(family, normal=family, bold=family + "-B", italic=family + "-I", boldItalic=family + "-BI")
            return family
    print(f"warning: font {family} not found, using Helvetica", file=sys.stderr)
    return "Helvetica"


def inline(text):
    t = escape(text)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", t)
    return re.sub(r"`(.+?)`", r"<font face='Courier'>\1</font>", t)


class Numbered(canvas.Canvas):
    """Two-pass canvas so the footer can say 'of N'."""
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._pages = []

    def showPage(self):
        self._pages.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._pages)
        for state in self._pages:
            self.__dict__.update(state)
            self.setFont(getattr(Numbered, "font", "Helvetica"), 9)
            self.setFillGray(0.4)
            self.drawCentredString(A4[0] / 2, 12 * mm, f"Pagina {self._pageNumber} di {total}")
            super().showPage()
        super().save()


def parse_table(rows, style, head):
    cells = [[Paragraph(inline(c.strip()), style) for c in r.strip().strip("|").split("|")] for r in rows
             if not re.fullmatch(r"\s*\|?[\s:|-]+\|?\s*", r)]
    cols = max(len(r) for r in cells)
    cells = [r + [""] * (cols - len(r)) for r in cells]
    t = Table(cells, repeatRows=1, hAlign="LEFT")
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8ECF1")), ("FONTNAME", (0, 0), (-1, 0), head),
                           ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9AA5B1")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    return t


def build(src, out, title, author, family, numbers):
    font = register(family)
    bold = font + "-B" if font != "Helvetica" else "Helvetica-Bold"
    base = getSampleStyleSheet()["Normal"]
    body = ParagraphStyle("b", base, fontName=font, fontSize=10.5, leading=15, spaceAfter=6)
    heads = {n: ParagraphStyle(f"h{n}", body, fontName=bold, fontSize=s, leading=s + 5, spaceBefore=10, spaceAfter=6)
             for n, s in ((1, 20), (2, 15), (3, 12))}
    story, lines, i = [], Path(src).read_text(encoding="utf-8-sig").splitlines(), 0
    while i < len(lines):
        line = lines[i].rstrip()
        if not line.strip():
            i += 1
        elif line.strip() == "---":
            story.append(PageBreak()); i += 1
        elif m := re.match(r"(#{1,3})\s+(.*)", line):
            story.append(Paragraph(inline(m.group(2)), heads[len(m.group(1))])); i += 1
        elif line.lstrip().startswith("|"):
            rows = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                rows.append(lines[i]); i += 1
            story += [parse_table(rows, ParagraphStyle("t", body, fontSize=9.5, leading=12, spaceAfter=0), bold), Spacer(1, 8)]
        elif re.match(r"\s*([-*]|\d+[.)])\s+", line):
            ordered, items = bool(re.match(r"\s*\d", line)), []
            while i < len(lines) and re.match(r"\s*([-*]|\d+[.)])\s+", lines[i]):
                items.append(ListItem(Paragraph(inline(re.sub(r"^\s*([-*]|\d+[.)])\s+", "", lines[i])), body)))
                i += 1
            story.append(ListFlowable(items, bulletType="1" if ordered else "bullet", bulletFontName=font, leftIndent=14))
        else:
            para = [line.strip()]; i += 1
            while i < len(lines) and lines[i].strip() and not re.match(r"\s*(#|\||---|[-*]\s|\d+[.)]\s)", lines[i]):
                para.append(lines[i].strip()); i += 1
            story.append(Paragraph(inline(" ".join(para)), body))
    Numbered.font = font
    doc = BaseDocTemplate(str(out), pagesize=A4, title=title or Path(src).stem, author=author or "", creator="zero1code-pdf",
                          leftMargin=22 * mm, rightMargin=22 * mm, topMargin=22 * mm, bottomMargin=22 * mm)
    doc.addPageTemplates(PageTemplate(frames=[Frame(22 * mm, 22 * mm, A4[0] - 44 * mm, A4[1] - 44 * mm, id="f")]))
    doc.build(story, canvasmaker=Numbered if numbers else canvas.Canvas)
    print(f"written {out}")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # Windows console code page would mangle accents
    ap = argparse.ArgumentParser()
    ap.add_argument("input"); ap.add_argument("out")
    ap.add_argument("--title"); ap.add_argument("--author"); ap.add_argument("--font", default="Arial")
    ap.add_argument("--no-numbers", action="store_true")
    a = ap.parse_args()
    build(a.input, a.out, a.title, a.author, a.font, not a.no_numbers)
