#!/usr/bin/env python3
r"""Create a designed A4 PDF from Markdown with reportlab (BSD): report, offer, letter, one-page sheet.

  python make_pdf.py IN.md OUT.pdf [--type auto|relazione|offerta|lettera|scheda|documento]
         [--theme istituzionale|verde|grafite|bordeaux] [--brand "#RRGGBB"] [--title T] [--author A]
         [--font Arial|Calibri] [--lang it-IT] [--no-numbers]

Optional front matter (between two `---` lines at the very top) takes: type, theme, brand, title, subtitle, org,
address, author, date, recipient, number, validity, subject, signer, role (use `;` for line breaks).

Markdown: # title, ## ### headings, paragraphs, - and 1. lists, | tables | (a row starting with "Totale" is the
total), **bold**, *italic*, `---` alone = page break, `> note` = callout box, `Tabella: text` just before a table =
numbered caption, and fenced blocks ```grafico barre|linea|barre-orizzontali (Titolo: ..., then label: value) and
```firme (role: name, one signature column per line). Fonts are embedded; Helvetica only if no TTF is found.
"""
import argparse
import re
import sys
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.graphics.charts.barcharts import HorizontalBarChart, VerticalBarChart
from reportlab.graphics.charts.linecharts import HorizontalLineChart
from reportlab.graphics.shapes import Drawing, Group, String
from reportlab.graphics.widgets.markers import makeMarker
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Frame, KeepTogether, ListFlowable, ListItem,
                                NextPageTemplate, PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents
from reportlab.platypus.doctemplate import IndexingFlowable, LayoutError

FONTS = {  # family -> (regular, bold, italic, bold-italic)
    "Arial": ("arial.ttf", "arialbd.ttf", "ariali.ttf", "arialbi.ttf"),
    "Calibri": ("calibri.ttf", "calibrib.ttf", "calibrii.ttf", "calibriz.ttf"),
    "LiberationSans": ("LiberationSans-Regular.ttf", "LiberationSans-Bold.ttf", "LiberationSans-Italic.ttf",
                       "LiberationSans-BoldItalic.ttf"),
    "DejaVuSans": ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf", "DejaVuSans-Oblique.ttf", "DejaVuSans-BoldOblique.ttf"),
}
FONT_DIRS = (Path(r"C:\Windows\Fonts"), Path("/usr/share/fonts/truetype/dejavu"),
             Path("/usr/share/fonts/truetype/liberation"), Path("/Library/Fonts"))
THEMES = {  # primary, accent, light, text, muted, negative, positive
    "istituzionale": ("1F3A5F", "C2701C", "EEF2F7", "1F2933", "5B6770", "B5473C", "2E7D5B"),
    "verde": ("2D5F3F", "B7791F", "EEF4EE", "1F2A24", "5A675F", "B5473C", "2D7A5F"),
    "grafite": ("2B2F36", "0F766E", "F1F3F4", "22262B", "5F666E", "B5473C", "2E7D5B"),
    "bordeaux": ("6B2737", "9A6B1F", "F7F0F1", "2B2023", "6B5C60", "A63D2F", "2E7D5B"),
}
NUMBER = re.compile(r"[<>≤≥~]?\s*[-+−]?\s*(€\s*)?\d[\d.\s]*(,\d+)?\s*(€|%)?")
MARGIN = 22 * mm
WIDTH = A4[0] - 2 * MARGIN


def register(family="Arial"):
    """Register the first available family (the requested one first); 'Helvetica' when no TTF is found."""
    for name in dict.fromkeys((family, "Arial", "LiberationSans", "DejaVuSans")):
        files = FONTS.get(name)
        for d in FONT_DIRS:
            if files and all((d / f).exists() for f in files):
                if name not in pdfmetrics.getRegisteredFontNames():
                    for suffix, f in zip(("", "-B", "-I", "-BI"), files):
                        pdfmetrics.registerFont(TTFont(name + suffix, str(d / f)))
                    pdfmetrics.registerFontFamily(name, normal=name, bold=name + "-B", italic=name + "-I",
                                                  boldItalic=name + "-BI")
                if name != family:
                    print(f"warning: font {family} not found, using {name}", file=sys.stderr)
                return name
    print(f"warning: font {family} not found, using Helvetica (not embedded)", file=sys.stderr)
    return "Helvetica"


def bold_of(font):
    return "Helvetica-Bold" if font == "Helvetica" else font + "-B"


def missing_glyphs(text, font):
    """Characters the TTF cannot draw (they would come out as empty boxes)."""
    glyphs = getattr(pdfmetrics.getFont(font).face, "charToGlyph", None)
    return "" if glyphs is None else "".join(sorted({c for c in text if not c.isspace() and ord(c) not in glyphs}))


def contrast(hex_color):
    """Contrast ratio against white (WCAG)."""
    lum = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
           for v in (int(hex_color[i:i + 2], 16) / 255 for i in (0, 2, 4))]
    return 1.05 / (0.2126 * lum[0] + 0.7152 * lum[1] + 0.0722 * lum[2] + 0.05)


class Theme:
    def __init__(self, name="istituzionale", brand=None):
        if name not in THEMES:
            sys.exit(f"error: unknown theme {name!r} (use {', '.join(THEMES)})")
        values = list(THEMES[name])
        if brand:
            brand = brand.lstrip("#")
            if not re.fullmatch(r"[0-9a-fA-F]{6}", brand):
                sys.exit("error: --brand takes a RRGGBB colour")
            dark = brand
            while contrast(dark) < 4.5:
                dark = "".join(f"{int(int(dark[i:i + 2], 16) * 0.92):02X}" for i in (0, 2, 4))
            if dark != brand:
                print(f"note: brand colour #{brand.upper()} is too light for white text (contrast "
                      f"{contrast(brand):.1f}:1): darkened to #{dark}", file=sys.stderr)
            values[0] = dark
        self.primary, self.accent, self.light, self.text, self.muted, self.negative, self.positive = (
            colors.HexColor("#" + v) for v in values)


def inline(text):
    t = escape(text)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)((?:<b>[^<]*</b>|[^<])+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", t)
    t = re.sub(r"(?<=\d) (?=[€%])|(?<=€) (?=\d)", "\xa0", t)  # an amount never wraps away from its symbol
    return re.sub(r"`(.+?)`", r"\1", t)


class Written(float):
    """A number that remembers how the user typed it: decimals and the € or % around it."""
    decimals = None
    before = after = ""


def number(s):
    """'1.234,5', '-48,6' or '21.4' -> float; ValueError on anything else."""
    t = re.sub(r"[€%\s]", "", s.replace("−", "-")).lstrip("+")
    if re.fullmatch(r"-?[1-9]\d{0,2}(\.\d{3})+(,\d+)?|-?\d+(,\d+)?", t):  # Italian: dots are thousands
        t = t.replace(".", "").replace(",", ".")
    elif not re.fullmatch(r"-?\d+\.\d+", t):  # a dot that cannot be a thousands separator
        raise ValueError(s)
    if len(t.lstrip("-0.").replace(".", "")) > 15:  # more than a float keeps: it would print other digits
        raise ValueError(s)
    value = Written(t)
    value.decimals = len(t.partition(".")[2])
    if m := re.match(r"\s*([-+−]?)\s*(€\s*)", s):
        value.before = m.group(2).strip() + " "
    if m := re.search(r"\d\s*(€|%)\s*$", s):
        value.after = ("" if m.group(1) == "%" else " ") + m.group(1)
    return value


def italian(v):
    decimals = getattr(v, "decimals", None)  # typed by the user: printed as typed, never rounded
    if decimals is None:  # axis ticks computed by reportlab
        decimals = 0 if float(v).is_integer() else 2
    s = f"{v:,.{decimals}f}".translate(str.maketrans(",.", ".,"))
    return getattr(v, "before", "") + s + getattr(v, "after", "")


class Heading(Paragraph):
    pass


class Pages:
    """Page total for 'Pagina X di Y' and for the multi-pass build (indexing-flowable protocol)."""

    def __init__(self):
        self.now = self.last = 0


class PageCount(IndexingFlowable):
    def __init__(self, pages):
        super().__init__()
        self.pages = pages

    def beforeBuild(self):
        self.pages.last, self.pages.now = self.pages.now, 0

    def isSatisfied(self):
        return self.pages.now == self.pages.last

    def wrap(self, *a):
        return 0, 0

    def draw(self):
        pass


class Doc(BaseDocTemplate):
    def afterFlowable(self, flowable):
        if isinstance(flowable, Heading):
            key, text, level = flowable.key, flowable.getPlainText(), flowable.level
            self.canv.bookmarkPage(key)
            level = min(level, getattr(self, "_level", -1) + 1)  # outline levels cannot skip
            self._level = level
            self.canv.addOutlineEntry(text, key, level, closed=level > 0)
            if level < 2:
                self.notify("TOCEntry", (level, escape(text), self.page, key))

    def beforeDocument(self):
        self._level = -1
        self.canv.showOutline()


class Writer:
    def __init__(self, font, theme, scale=1.0):
        self.font, self.bold, self.t = font, bold_of(font), theme
        self.body = ParagraphStyle("body", fontName=font, fontSize=10.5 * scale, leading=15 * scale,
                                   spaceAfter=7 * scale, textColor=theme.text, allowWidows=0, allowOrphans=0,
                                   bulletFontName=font)
        self.scale, self.tables, self.figures, self.headings = scale, 0, 0, 0

    def style(self, **kw):
        kw.setdefault("leading", kw.get("fontSize", self.body.fontSize) * 1.3)
        return ParagraphStyle("s", self.body, **{"spaceAfter": 0, **kw})

    def heading(self, text, level):
        size = (15, 12, 11)[level] * self.scale
        h = Heading(inline(text), self.style(fontName=self.bold, fontSize=size, textColor=self.t.primary,
                                             spaceBefore=(14, 10, 8)[level] * self.scale,
                                             spaceAfter=6 * self.scale, keepWithNext=1))
        self.headings += 1
        h.key, h.level = f"h{self.headings}", level
        return h

    def caption(self, kind, text):
        if kind == "Tabella":
            self.tables += 1
            n = self.tables
        else:
            self.figures += 1
            n = self.figures
        return Paragraph(f"<b>{kind} {n}.</b> {inline(text)}",
                         self.style(fontSize=9 * self.scale, textColor=self.t.muted, spaceBefore=6, spaceAfter=4,
                                    keepWithNext=1))

    def table(self, lines, caption=None):
        rows = [[c.strip().replace("\\|", "|") for c in
                 re.split(r"(?<!\\)\|", re.sub(r"^\||(?<!\\)\|$", "", r.strip()))] for n, r in enumerate(lines)
                if not (n == 1 and re.fullmatch(r"\s*\|?[\s:|-]+\|?\s*", r))]
        cols = max(map(len, rows))
        rows = [r + [""] * (cols - len(r)) for r in rows]
        size = 9.5 * self.scale
        right = [all(not r[c] or NUMBER.fullmatch(r[c].replace("*", "")) for r in rows[1:]) and
                 any(r[c] for r in rows[1:]) and c > 0 for c in range(cols)]
        total = [i for i, r in enumerate(rows) if i and r[0].lstrip("*").lower().startswith("totale")]

        def width(s, head):
            return pdfmetrics.stringWidth(s.replace("*", ""), self.bold if head else self.font, size) + 13

        natural = [max(width(r[c], not i or i in total) for i, r in enumerate(rows)) for c in range(cols)]
        least = [min(max(width(w, not i or i in total) for i, r in enumerate(rows) for w in re.sub(r"(?<=\d) (?=[€%])|(?<=€) (?=\d)", "_", r[c]).split(" ")),
                     WIDTH / cols * 1.6) for c in range(cols)]
        if sum(natural) <= WIDTH:
            widths = [n * WIDTH / sum(natural) for n in natural]
        else:
            spare, want = max(WIDTH - sum(least), 0), [n - m for n, m in zip(natural, least)]
            widths = [m + spare * w / (sum(want) or 1) for m, w in zip(least, want)]
            widths = [w * WIDTH / sum(widths) for w in widths]
        cells = [[Paragraph(inline(v), self.style(fontSize=size, fontName=self.bold if not i or i in total else self.font,
                                                  textColor=colors.white if not i else self.t.text,
                                                  alignment=TA_RIGHT if right[c] else 0))
                  for c, v in enumerate(r)] for i, r in enumerate(rows)]
        look = [("BACKGROUND", (0, 0), (-1, 0), self.t.primary), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTNAME", (0, 0), (-1, -1), self.font), ("TOPPADDING", (0, 0), (-1, -1), 4 * self.scale),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5 * self.scale),
                ("LINEBELOW", (0, 1), (-1, -1), 0.4, colors.HexColor("#D5DAE1"))]
        look += [("BACKGROUND", (0, i), (-1, i), self.t.light) for i in range(2, len(rows), 2) if i not in total]
        for i in total:
            look += [("LINEABOVE", (0, i), (-1, i), 1.2, self.t.primary), ("BACKGROUND", (0, i), (-1, i), self.t.light)]
        table = Table(cells, colWidths=widths, repeatRows=1, style=TableStyle(look), spaceAfter=10 * self.scale)
        head = [self.caption("Tabella", caption)] if caption else []
        if len(rows) <= 12:
            return [KeepTogether(head + [table])]
        return [*head, table]

    def chart(self, kind, lines):
        title, data = "", []
        for line in filter(str.strip, lines):
            key, colon, value = line.partition(":")
            if key.strip().lower() == "titolo":
                title = value.strip()
                continue
            key, colon, value = line.rpartition(":")
            if not colon or not key.strip():
                sys.exit(f"error: chart line without `label: value`: {line!r}")
            try:
                data.append((key.strip(), number(value)))
            except ValueError:
                sys.exit(f"error: not a number in the chart: {line!r}")
        if not data:
            sys.exit("error: a chart block needs `label: value` lines")
        style = " ".join(kind[len("grafico"):].split()) or "barre"
        if style not in ("barre", "linea", "barre-orizzontali", "barre orizzontali"):
            sys.exit(f"error: unknown chart type {style!r} (barre, linea, barre-orizzontali): nothing written")
        values = [v for _, v in data]

        def wide(s):
            return pdfmetrics.stringWidth(s, self.font, 8.5)

        names, amounts = max(wide(k) for k, _ in data), max(wide(italian(v)) for v in values)
        line, flat = style == "linea", "orizzontali" in style
        slot = (WIDTH - 70) / len(data)  # room of one column; the axis takes the rest
        crowded = names > slot - 4 or amounts > slot - 2
        if crowded and not line:
            flat = True  # horizontal bars always have room for long names and amounts
        turned = line and crowded
        if turned and slot < 11:
            sys.exit("error: too many points for a line chart: use fewer, or barre-orizzontali (nothing written)")
        if flat and len(data) > 31:  # a month of days fits; more would be taller than a page
            sys.exit("error: a chart taller than a page (at most 31 bars): split the data into two charts (nothing written)")
        height = min(max(40 * mm, len(data) * 8 * mm), 200 * mm) if flat else 62 * mm  # one page at most
        if turned:
            height += names + amounts
        left = names + 8 if flat else 36
        chart = (HorizontalBarChart if flat else HorizontalLineChart if line else VerticalBarChart)()
        # the value of a negative horizontal bar is written left of its end: that needs its own room
        room = max((wide(italian(v)) + 12 for v in values if v < 0), default=0) if flat else 0
        bottom = names + 12 if turned else 20
        chart.x, chart.y = left + room, bottom
        chart.width, chart.height = WIDTH - left - room - 34, height - bottom - (amounts + 8 if turned else 10)
        if chart.width < 0.2 * WIDTH:
            sys.exit("error: the labels of the horizontal chart are too long: shorten them (nothing written)")
        chart.data = [list(reversed(values)) if flat else values]
        cat, val = chart.categoryAxis, chart.valueAxis
        cat.categoryNames = [k for k, _ in (reversed(data) if flat else data)]
        cat.labelAxisMode = "low"
        if flat:
            cat.labels.dx = -5 - room
        for axis in (cat, val):
            axis.labels.fontName, axis.labels.fontSize, axis.labels.fillColor = self.font, 8.5, self.t.muted
            axis.strokeColor = colors.HexColor("#B8C0CA")
        low, high = min(0, min(values) * 1.15), max(0, max(values) * 1.15) or 1
        if low < 0 and not flat:  # the number under a negative point stays above the category names
            low = min(low, min(values) - (high - min(values)) * (amounts + 14 if turned else 18) / chart.height)
        val.valueMin, val.valueMax = low, high
        if turned:
            cat.labels.angle, cat.labels.boxAnchor, cat.labels.dy = 90, "e", -4
        val.labelTextFormat, val.visibleGrid, val.gridStrokeColor = italian, 0, colors.HexColor("#E3E7EC")
        val.visibleAxis = val.visibleTicks = val.visibleLabels = 0
        if line:
            chart.lines[0].strokeColor, chart.lines[0].strokeWidth = self.t.primary, 2
            chart.lines[0].symbol = makeMarker("FilledCircle", size=5, fillColor=self.t.primary)
            chart.lineLabels.fontName, chart.lineLabels.fontSize = self.font, 8.5
            chart.lineLabels.fillColor, chart.lineLabelNudge = self.t.text, 9
            chart.lineLabelFormat = None if turned else italian
        else:
            chart.bars[0].fillColor, chart.bars.strokeColor = self.t.primary, None
            for i, v in enumerate(chart.data[0]):
                if v < 0:
                    chart.bars[(0, i)].fillColor = self.t.negative
            chart.barLabelFormat, chart.barLabels.nudge = italian, 8
            chart.barLabels.fontName, chart.barLabels.fontSize = self.font, 8.5
            chart.barLabels.fillColor, chart.barLabels.boxAnchor = self.t.text, "w" if flat else "c"
        drawing = Drawing(WIDTH, height, chart, initialFontName=self.font)
        if turned:  # many points: the values stand in a row above the plot, where the line cannot cross them
            for i, v in enumerate(values):
                label = Group(String(0, 0, italian(v), fontName=self.font, fontSize=8.5, fillColor=self.t.text))
                label.translate(chart.x + (i + 0.5) * chart.width / len(values) + 3, chart.y + chart.height + 4)
                label.rotate(90)
                drawing.add(label)
        return [KeepTogether([self.caption("Figura", title or "Andamento"), drawing, Spacer(1, 10)])]

    def callout(self, lines):
        inner = [Paragraph(inline(t), self.style()) for t in " ".join(x or "\n" for x in lines).split("\n") if t.strip()]
        return [Table([[inner]], colWidths=[WIDTH], spaceBefore=4, spaceAfter=10, style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), self.t.light), ("LINEBEFORE", (0, 0), (0, -1), 3, self.t.accent),
            ("FONTNAME", (0, 0), (-1, -1), self.font), ("LEFTPADDING", (0, 0), (-1, -1), 12),
            ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 9)]))]

    def signatures(self, lines):
        cells = []
        for line in lines:
            role, _, name = line.partition(":")
            cells.append([Paragraph(inline(role.strip()), self.style(fontSize=9.5, textColor=self.t.muted)),
                          Spacer(1, 16 * mm),
                          Table([[""]], colWidths=[62 * mm], rowHeights=[2], hAlign="LEFT",
                                style=TableStyle([("LINEABOVE", (0, 0), (-1, 0), 0.7, self.t.text),
                                                  ("FONTNAME", (0, 0), (-1, -1), self.font)])),
                          Paragraph(inline(name.strip()) or "&nbsp;", self.style(fontSize=9.5))])
        rows = [cells[i:i + 2] + [""] * (2 - len(cells[i:i + 2])) for i in range(0, len(cells), 2)]
        return Table(rows, colWidths=[WIDTH / 2] * 2, spaceBefore=14, style=TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("FONTNAME", (0, 0), (-1, -1), self.font), ("BOTTOMPADDING", (0, 0), (-1, -1), 10)]))

    def markdown(self, lines):
        """Markdown lines -> flowables. Heading level 0 is the highest one used."""
        levels = [len(m.group(1)) for line in lines if (m := re.match(r"(#{1,6})\s", line))]
        top = min(levels, default=1)
        story, i, caption = [], 0, None
        while i < len(lines):
            line = lines[i].rstrip()
            if not line.strip():
                i += 1
            elif line.strip() == "---":
                story.append(PageBreak()); i += 1
            elif m := re.match(r"(#{1,6})\s+(.*)", line):
                story.append(self.heading(m.group(2), min(len(m.group(1)) - top, 2))); i += 1
            elif line.startswith("```"):
                kind, block = line[3:].strip().lower(), []
                i += 1
                while i < len(lines) and not lines[i].startswith("```"):
                    block.append(lines[i]); i += 1
                i += 1
                if kind.startswith("grafico"):
                    story += self.chart(kind, block)
                elif kind == "firme":
                    before = [story.pop()] if story and type(story[-1]) is Paragraph else []
                    story.append(KeepTogether(before + [self.signatures([x for x in block if x.strip()])]))
                else:
                    story.append(Paragraph("<br/>".join(escape(x).replace(" ", "&nbsp;") for x in block),
                                           self.style(backColor=self.t.light, borderPadding=6, spaceAfter=12)))
            elif (m := re.match(r"(?:Tabella|Didascalia):\s*(.+)", line)) and next(
                    (x.lstrip() for x in lines[i + 1:] if x.strip()), "").startswith("|"):
                caption = m.group(1); i += 1
            elif line.lstrip().startswith("|"):
                rows = []
                while i < len(lines) and lines[i].lstrip().startswith("|"):
                    rows.append(lines[i]); i += 1
                block = self.table(rows, caption)
                if isinstance(block[-1], Table):  # a long table: move its heading with it, not the table alone
                    n = len(story)
                    while n and isinstance(story[n - 1], Heading):
                        n -= 1
                    for flowable in story[n:] + block[:-1]:  # or reportlab moves the whole group to a new page
                        flowable.keepWithNext = 0
                    story.insert(n, CondPageBreak(55 * mm))
                story += block
                caption = None
            elif line.startswith(">"):
                block = []
                while i < len(lines) and lines[i].startswith(">"):
                    block.append(lines[i][1:].strip()); i += 1
                story += self.callout(block)
            elif re.match(r"\s*([-*]|\d+[.)])\s+", line):
                item = re.compile(r"\s*(?:[-*]|(\d+)[.)])\s+(.*)")
                ordered, found = bool(item.match(line).group(1)), []
                while i < len(lines):
                    m = item.match(lines[i])
                    if m and bool(m.group(1)) == ordered:
                        found.append((int(m.group(1) or 0), m.group(2))); i += 1
                        continue
                    j = next((k for k in range(i, len(lines)) if lines[k].strip()), len(lines))
                    m = item.match(lines[j]) if j > i and j < len(lines) else None
                    if not (m and bool(m.group(1)) == ordered):
                        break
                    i = j  # blank lines between items do not restart the numbering
                lazy = len({n for n, _ in found}) == 1  # "1. 1. 1." counts up; otherwise keep the written numbers
                items = [ListItem(Paragraph(inline(text), self.style(spaceAfter=3)),
                                  **({"value": n} if ordered and not lazy else {})) for n, text in found]
                story.append(ListFlowable(items, bulletType="1" if ordered else "bullet", bulletFontName=self.font,
                                          bulletColor=self.t.primary, bulletFontSize=self.body.fontSize,
                                          leftIndent=16, spaceAfter=8 * self.scale,
                                          **({"bulletFormat": "%s.", "start": found[0][0]} if ordered
                                             else {"start": "•"})))
            else:
                para = [line.strip()]; i += 1
                while i < len(lines) and lines[i].strip() and not re.match(r"\s*(#|\||>|```|---|[-*]\s|\d+[.)]\s)",
                                                                           lines[i]):
                    para.append(lines[i].strip()); i += 1
                story.append(Paragraph(inline(" ".join(para)), self.body))
        return story


KEYS = ("type", "theme", "brand", "title", "subtitle", "org", "address", "author", "date", "recipient", "number",
        "validity", "subject", "signer", "role")


# front matter keys each type puts on the page; any other key with a value is refused before writing
PRINTED = {
    "relazione": ("title", "subtitle", "org", "author", "date", "recipient", "number", "validity"),
    "offerta": ("title", "subtitle", "org", "address", "author", "date", "recipient", "number", "validity"),
    "lettera": ("title", "org", "address", "date", "recipient", "subject", "signer", "role"),
    "scheda": ("title", "subtitle", "org"),
    "documento": ("title", "subtitle", "org", "author", "date"),
}


def check_printed(meta, kind, title):
    used = set(PRINTED[kind]) | {"type", "theme", "brand"}
    if not meta.get("org") or meta.get("author") == meta.get("org"):
        used.add("author")  # it stands in for the organisation
    if not meta.get("signer"):
        used.discard("role")
    lost = sorted(k for k, v in meta.items() if v and k not in used)
    if kind == "lettera" and meta.get("subject") and title and title != meta["subject"]:
        lost.append("title (the letter prints `subject` as its heading)")
    if lost:
        sys.exit(f"error: type {kind!r} does not print {', '.join(lost)}: that text would be lost, nothing written. "
                 "Move it into the body or choose another type (table in references/design.md)")


def front_matter(lines):
    if lines[:1] == ["---"] and "---" in lines[1:]:
        end = lines.index("---", 1)
        head = [x.strip() for x in lines[1:end] if x.strip()]
        rows = [x for x in head if not x.startswith("#")]
        pairs = [re.match(r"([A-Za-z_]+)\s*:(.*)", x) for x in rows]
        known = any(m and m.group(1).lower() in KEYS for m in pairs)
        if rows and (known or len(rows) == len(head) and all(pairs)):
            if not all(pairs):
                sys.exit(f"error: front matter line is not `key: value`: {rows[pairs.index(None)]!r}")
            meta = {m.group(1).lower(): m.group(2).strip().strip('"') for m in pairs}
            if len(meta) < len(rows):
                sys.exit("error: a front matter key is written twice: only one value would be printed")
            if set(meta) - set(KEYS):
                sys.exit(f"error: unknown front matter keys {sorted(set(meta) - set(KEYS))}: their text would be "
                         f"lost. Known: {', '.join(KEYS)}")
            return meta, lines[end + 1:]
    return {}, lines


def draw(canvas, text, style, x, top, width):
    """Paragraph drawn with its top at `top`; returns the bottom."""
    p = Paragraph(text, style)
    height = p.wrap(width, A4[1])[1]
    p.drawOn(canvas, x, top - height)
    return top - height


def one_line(text, font, size, width):
    if pdfmetrics.stringWidth(text, font, size) <= width:
        return text
    while text and pdfmetrics.stringWidth(text + "…", font, size) > width:
        text = text[:-1]
    return text.rstrip() + "…"


def build(src, out, title=None, author=None, family="Arial", numbers=True, kind=None, theme=None, brand=None,
          lang="it-IT"):
    meta, lines = front_matter(Path(src).read_text(encoding="utf-8-sig").splitlines())
    kind = kind or meta.get("type") or "auto"
    title = title or meta.get("title")
    for i, line in enumerate(lines):
        if line.strip():
            if line.startswith("# "):  # the leading H1 is the document title
                if not title or title == line[2:].strip():
                    title, lines = title or line[2:].strip(), lines[i + 1:]
            break
    given, title = title, title or Path(src).stem
    if kind == "auto":
        long = sum(x.startswith("## ") for x in lines) >= 3 and len("\n".join(lines)) > 2500
        kind = "relazione" if long else "documento"
    if kind not in ("relazione", "offerta", "lettera", "scheda", "documento"):
        sys.exit(f"error: unknown type {kind!r}")
    check_printed(meta, kind, given)
    author = author or meta.get("author") or meta.get("org") or ""
    org = meta.get("org") or author
    font = register(family)
    t = Theme(theme or meta.get("theme") or "istituzionale", brand or meta.get("brand"))
    bad = missing_glyphs(Path(src).read_text(encoding="utf-8-sig") + title, font)
    if bad:
        print(f"warning: the font has no glyph for: {bad}", file=sys.stderr)

    for scale in (1.0, 0.93, 0.86) if kind == "scheda" else (1.0,):
        try:
            pages = render(out, lines, meta, kind, title, author, org, font, t, scale, numbers, lang)
        except LayoutError:
            sys.exit("error: a block is taller than a page (a callout, one table cell, or a chart with too many "
                     "rows): split or shorten it. Nothing written")
        if pages == 1:
            break
    if kind == "scheda" and pages > 1:
        print(f"warning: the sheet takes {pages} pages: shorten the content", file=sys.stderr)
    print(f"written {out} ({kind}, {pages} pages)")


def render(out, lines, meta, kind, title, author, org, font, t, scale, numbers, lang):
    w = Writer(font, t, scale)
    pages = Pages()
    W, H = A4
    white = w.style(textColor=colors.white)
    split = lambda key: "<br/>".join(inline(x.strip()) for x in meta.get(key, "").split(";") if x.strip())
    doc = Doc(str(out), pagesize=A4, title=title, author=author, subject=meta.get("subject") or title,
              creator="zero1code", lang=lang, displayDocTitle=1, initialFontName=font, leftMargin=MARGIN,
              rightMargin=MARGIN, topMargin=MARGIN, bottomMargin=20 * mm)

    def footer(c, number_it=True):
        pages.now = max(pages.now, c.getPageNumber())
        c.setFont(font, 8.5)
        c.setFillColor(t.muted)
        if numbers and number_it:
            c.drawRightString(W - MARGIN, 11 * mm, f"Pagina {c.getPageNumber()} di {pages.last or pages.now}")

    def later(c, d):
        c.saveState()
        footer(c)
        if kind != "lettera":
            c.drawString(MARGIN, H - 13 * mm, one_line(org, font, 8.5, WIDTH / 2 - 10))
            c.drawRightString(W - MARGIN, H - 13 * mm, one_line(title, font, 8.5, WIDTH / 2))
        c.restoreState()

    def first(c, d):  # title area of the types without a cover
        c.saveState()
        footer(c, kind != "lettera" or (pages.last or 1) > 1)
        c.restoreState()

    def cover(c, d):
        c.saveState()
        pages.now = max(pages.now, 1)
        info = [("recipient", "Destinatario" if kind != "offerta" else "Cliente"), ("number", "Numero"),
                ("date", "Data"), ("validity", "Validità"), ("author", "A cura di")]
        info = [(key, label) for key, label in info if meta.get(key)]
        sender = split("address") if kind == "offerta" else ""
        for info_size in (11, 9.5, 8):
            cell = w.style(fontSize=info_size)
            needed = sum(Paragraph(split(key), cell).wrap(WIDTH - 36 * mm, H)[1] + 3 * mm for key, _ in info)
            for size in (30 if len(title) < 60 else 23, 19, 15):
                head = Paragraph(inline(title), w.style(textColor=colors.white, fontName=w.bold, fontSize=size,
                                                        leading=size * 1.18))
                sub = Paragraph(inline(meta.get("subtitle", "")), w.style(textColor=colors.white, fontSize=13))
                hs = sub.wrap(WIDTH, H)[1] + 5 * mm if meta.get("subtitle") else 0
                hh = head.wrap(WIDTH, H)[1]
                top = Paragraph(sender, w.style(fontSize=9.5)).wrap(WIDTH, H)[1] if sender else 0
                least = 24 * mm + 8 * mm + top + 14 * mm + hh + hs + 16 * mm  # org, sender, accent, title
                most = H - needed - 36 * mm  # what is left above the information and the footer
                if least <= most:
                    break
            if least <= most:
                break
        else:
            sys.exit("error: too much text for the cover (title, subtitle, address, recipient): shorten it. "
                     "Nothing written")
        band = max(least, min(H * 0.52, most))
        c.setFillColor(t.primary)
        c.rect(0, H - band, W, band, stroke=0, fill=1)
        y = draw(c, inline(org), w.style(textColor=colors.white, fontSize=12, fontName=w.bold), MARGIN, H - 24 * mm,
                 WIDTH)
        if sender:
            draw(c, sender, w.style(textColor=colors.white, fontSize=9.5), MARGIN, y - 2 * mm, WIDTH)
        y = H - band + 16 * mm
        if meta.get("subtitle"):
            sub.drawOn(c, MARGIN, y)
            y += hs
        head.drawOn(c, MARGIN, y)
        c.setFillColor(t.accent)
        c.rect(MARGIN, y + hh + 6 * mm, 24 * mm, 1.8 * mm, stroke=0, fill=1)
        y = H - band - 16 * mm
        for key, label in info:
            draw(c, label, w.style(textColor=t.muted, fontSize=9.5), MARGIN, y, 34 * mm)
            y = draw(c, split(key), w.style(fontSize=info_size), MARGIN + 36 * mm, y + 1, WIDTH - 36 * mm) - 3 * mm
        c.restoreState()

    def sheet(c, d):
        c.saveState()
        footer(c, (pages.last or 1) > 1)
        c.setFillColor(t.primary)
        c.rect(0, H - band, W, band, stroke=0, fill=1)
        y = draw(c, inline(org), w.style(textColor=colors.white, fontSize=9.5), MARGIN, H - 8 * mm, WIDTH)
        y = draw(c, inline(title), w.style(textColor=colors.white, fontName=w.bold, fontSize=20), MARGIN, y - 5,
                 WIDTH)
        if meta.get("subtitle"):
            draw(c, inline(meta["subtitle"]), white, MARGIN, y - 4, WIDTH)
        c.restoreState()

    frame = lambda name, top: Frame(MARGIN, 20 * mm, WIDTH, H - 20 * mm - top, 0, 0, 0, 0, id=name)
    story = []
    body = []
    for flowable in w.markdown(lines):  # no page break at the start, at the end or twice in a row
        if not (isinstance(flowable, PageBreak) and (not body or isinstance(body[-1], PageBreak))):
            body.append(flowable)
    while body and isinstance(body[-1], PageBreak):
        body.pop()
    templates = [PageTemplate("later", [frame("later", MARGIN)], onPage=later)]
    if kind in ("relazione", "offerta"):
        templates.insert(0, PageTemplate("cover", [frame("cover", MARGIN)], onPage=cover))
        story += [NextPageTemplate("later"), PageBreak()]
        meta.setdefault("date", date.today().strftime("%d/%m/%Y"))
        if sum(isinstance(f, Heading) for f in body) >= (3 if kind == "relazione" else 8):
            toc = TableOfContents(dotsMinLevel=0, tableStyle=TableStyle([
                ("FONTNAME", (0, 0), (-1, -1), font), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
            toc.levelStyles = [w.style(fontName=w.bold, fontSize=11, leading=15, spaceBefore=7),
                               w.style(fontSize=10, leading=14, leftIndent=14, textColor=t.muted)]
            story += [Paragraph("Sommario", w.style(fontName=w.bold, fontSize=17, textColor=t.primary,
                                                    spaceAfter=8)), toc, PageBreak()]
    elif kind == "scheda":
        lines_of_title = Paragraph(inline(title), w.style(fontName=w.bold, fontSize=20)).wrap(WIDTH, H)[1]
        band = lines_of_title + (26 * mm if meta.get("subtitle") else 19 * mm)
        templates.insert(0, PageTemplate("sheet", [frame("sheet", band + 7 * mm)], onPage=sheet))
        story.append(NextPageTemplate("later"))
    else:
        templates.insert(0, PageTemplate("first", [frame("first", 16 * mm)], onPage=first,
                                         autoNextPageTemplate="later"))
        if kind == "lettera":
            small = w.style(fontSize=9, textColor=t.muted)
            story += [Paragraph(inline(org), w.style(fontName=w.bold, fontSize=16, textColor=t.primary)),
                      Paragraph(split("address"), small), Spacer(1, 14 * mm)]
            if meta.get("recipient"):
                story.append(Paragraph(split("recipient"), w.style(leftIndent=92 * mm)))
            story += [Spacer(1, 12 * mm), Paragraph(inline(meta.get("date") or date.today().strftime("%d/%m/%Y")),
                                                    w.style(spaceAfter=10))]
            story.append(Paragraph(f"<b>Oggetto: {inline(meta.get('subject') or title)}</b>", w.style(spaceAfter=14)))
        else:
            story.append(Paragraph(inline(title), w.style(fontName=w.bold, fontSize=20, leading=25,
                                                          textColor=t.primary, spaceAfter=5)))
            by = meta.get("author") if meta.get("author") != meta.get("org") else None
            sub = " · ".join(x for x in (meta.get("subtitle"), meta.get("org"), by, meta.get("date")) if x)
            if sub:
                story.append(Paragraph(inline(sub), w.style(textColor=t.muted, spaceAfter=10)))
    if kind == "lettera" and meta.get("signer"):
        sign = [Spacer(1, 6 * mm), Paragraph(split("role") or "&nbsp;", w.style(leftIndent=92 * mm)), Spacer(1, 14 * mm),
                Paragraph(split("signer"), w.style(leftIndent=92 * mm))]
        keep = []
        while body and len(keep) < 2 and not isinstance(body[-1], PageBreak):  # never a signature alone on a page
            keep.insert(0, body.pop())
        body.append(KeepTogether(keep + sign))
    doc.addPageTemplates(templates)
    doc.multiBuild(story + body + [PageCount(pages)])
    return pages.now


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # Windows console code page would mangle accents
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input"); ap.add_argument("out")
    ap.add_argument("--title"); ap.add_argument("--author"); ap.add_argument("--font", default="Arial")
    ap.add_argument("--type", choices=["auto", "relazione", "offerta", "lettera", "scheda", "documento"])
    ap.add_argument("--theme", choices=list(THEMES)); ap.add_argument("--brand"); ap.add_argument("--lang", default="it-IT")
    ap.add_argument("--no-numbers", action="store_true")
    ap.add_argument("--force", action="store_true", help="replace an existing output file")
    a = ap.parse_args()
    if Path(a.input).resolve() == Path(a.out).resolve():
        sys.exit("error: output must differ from the input")
    if Path(a.out).exists() and not a.force:
        sys.exit(f"error: {a.out} already exists: choose a new name (--force only if the user asked to replace it)")
    if not Path(a.input).is_file():
        sys.exit(f"error: file not found: {a.input}")
    try:
        build(a.input, a.out, a.title, a.author, a.font, not a.no_numbers, a.type, a.theme, a.brand, a.lang)
    except Exception as exc:
        sys.exit(f"error: {exc.__class__.__name__}: {str(exc)[:200]}: nothing usable was written")
