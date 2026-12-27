"""Small openpyxl helpers for workbooks that look finished.

Use from a script:  sys.path.insert(0, "<this folder>"); from helpers import *

Typical order: title_block -> kpi_row -> data_table -> autofit_columns -> add_chart -> fit_to_page -> save.
"""
import datetime as _dt
import os
import re
import tempfile
import zipfile
from pathlib import Path
from xml.sax.saxutils import quoteattr

from openpyxl.chart import BarChart, DoughnutChart, LineChart, Reference
from openpyxl.chart.axis import ChartLines
from openpyxl.chart.label import DataLabel, DataLabelList
from openpyxl.chart.marker import DataPoint, Marker
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.chart.text import RichText, Text
from openpyxl.chart.title import Title
from openpyxl.drawing.line import LineProperties
from openpyxl.drawing.text import CharacterProperties, Paragraph, ParagraphProperties, RegularTextRun
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import column_index_from_string, get_column_letter, quote_sheetname, range_boundaries
from openpyxl.worksheet.pagebreak import Break
from openpyxl.worksheet.table import Table, TableStyleInfo

__all__ = ["EUR", "EUR0", "PCT", "DATE", "INT", "THEMES", "theme", "write_rows", "style_header", "title_block",
           "data_table", "kpi_row", "present", "add_chart", "autofit_columns", "add_table", "mark_input",
           "fit_to_page", "thin_borders", "save"]

# Number formats are stored in US notation; Excel shows them with the reader's own separators.
EUR = '#,##0.00 "€"'
EUR0 = '#,##0 "€"'
PCT = "0.0%"
DATE = "dd/mm/yyyy"
INT = "#,##0"

FONT = "Calibri"  # always named: a Font() without name becomes a serif in LibreOffice and numbers turn into ####
INPUT_FONT = Font(name=FONT, color="0000FF")  # blue = typed-in assumption, black = formula (financial-model convention)

_KEYS = ("primary", "accent", "light", "text", "muted", "negative", "positive")
THEMES = {name: dict(zip(_KEYS, values.split())) for name, values in {
    "istituzionale": "1F3A5F C2701C EEF2F7 1F2933 5B6770 B5473C 2E7D5B",
    "verde": "2D5F3F B7791F EEF4EE 1F2A24 5A675F B5473C 2D7A5F",
    "grafite": "2B2F36 0F766E F1F3F4 22262B 5F666E B5473C 2E7D5B",
    "bordeaux": "6B2737 9A6B1F F7F0F1 2B2023 6B5C60 A63D2F 2E7D5B",
}.items()}
GRID = "D9DDE3"


def _mix(color, other, amount):
    a, b = (bytes.fromhex(c) for c in (color, other))
    return "".join(f"{round(x + (y - x) * amount):02X}" for x, y in zip(a, b))


def _contrast_on_white(color):
    lum = sum(w * (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
              for w, c in zip((0.2126, 0.7152, 0.0722), (v / 255 for v in bytes.fromhex(color))))
    return 1.05 / (lum + 0.05)


def theme(name="istituzionale", brand=None):
    """Colours of a ready theme; `brand` ("#RRGGBB") becomes primary, darkened when white text would be unreadable
    (then theme(...)["note"] says so: tell the user)."""
    if isinstance(name, dict):
        return name
    t = dict(THEMES[name or "istituzionale"])
    if brand:
        color = brand.lstrip("#").upper()
        if not re.fullmatch(r"[0-9A-F]{6}", color):
            raise ValueError(f"brand colour must be #RRGGBB, not {brand!r}")
        original = color
        while _contrast_on_white(color) < 4.5:
            color = _mix(color, "000000", 0.05)
        t["primary"] = color
        t["light"] = _mix(color, "FFFFFF", 0.93)
        if color != original:
            t["note"] = f"colore del marchio #{original} scurito in #{color} per leggibilità (contrasto 4,5:1)"
    return t


def _distance(a, b):
    """Rough perceptual distance between two colours ("redmean")."""
    (r1, g1, b1), (r2, g2, b2) = bytes.fromhex(a), bytes.fromhex(b)
    mean = (r1 + r2) / 2
    return ((2 + mean / 256) * (r1 - r2) ** 2 + 4 * (g1 - g2) ** 2 + (2 + (255 - mean) / 256) * (b1 - b2) ** 2) ** 0.5


def series_colors(t, count=6):
    """`count` chart colours from the theme, each as far as possible from the ones before (also with a brand colour
    that matches the accent)."""
    pool = [t["accent"], t["muted"], t["text"]]
    for base in (t["primary"], t["accent"], t["muted"]):
        pool += [_mix(base, "FFFFFF", n) for n in (0.3, 0.5, 0.65)] + [_mix(base, "000000", n) for n in (0.4, 0.65)]
    pool = [c for c in pool if _contrast_on_white(c) >= 1.7]  # a paler slice or bar would vanish on the page
    colors = [t["primary"]]
    while len(colors) < count:
        best = max(pool, key=lambda c: min(_distance(c, used) for used in colors))
        if len(colors) == 1 and _distance(t["accent"], colors[0]) > 150:
            best = t["accent"]
        colors.append(best)
    return colors


def write_rows(ws, rows, start_row=1, start_col=1):
    """Write a list of lists; strings starting with '=' become formulas. Returns the last row written."""
    r = start_row
    for r, values in enumerate(rows, start=start_row):
        for c, value in enumerate(values, start=start_col):
            ws.cell(row=r, column=c, value=value)
    return r


def style_header(ws, row=1, fill="1F3A5F", font_color="FFFFFF", freeze=True):
    """Bold coloured header over the used columns; optionally freezes the rows above and including it."""
    for cell in ws[row]:
        if cell.value is not None:
            cell.font = Font(name=FONT, bold=True, color=font_color)
            cell.fill = PatternFill("solid", fgColor=fill)
            cell.alignment = Alignment(vertical="center", wrap_text=True)
    ws.zero1_header_row = row
    if freeze:
        ws.freeze_panes = ws.cell(row=row + 1, column=1)


def title_block(ws, title, subtitle=None, theme_=None, brand=None):
    """Title in A1 and subtitle (unit, period, source) in A2. Returns the first free row for content."""
    t = theme(theme_ or "istituzionale", brand)
    ws["A1"] = title
    ws["A1"].font = Font(name=FONT, size=16, bold=True, color=t["primary"])
    ws.row_dimensions[1].height = 24
    if subtitle:
        ws["A2"] = subtitle
        ws["A2"].font = Font(name=FONT, size=10, color=t["muted"])
    ws.zero1_title_rows = 2 if subtitle else 1
    present(ws)
    return ws.zero1_title_rows + 2


def present(ws):
    """Presentation sheet: no screen gridlines."""
    ws.sheet_view.showGridLines = False


def data_table(ws, rows, start_row=1, theme_=None, formats=None, total_rows=(), subtotal_rows=(), section_rows=(),
               freeze=True, brand=None):
    """Header + body from column A, styled. `formats` is {"B": EUR0, ...}; total/subtotal/section rows are sheet row
    numbers (the same ones the formulas use). Negative numbers are also coloured. Returns the range, e.g. "A4:E20"."""
    t = theme(theme_ or "istituzionale", brand)
    formats = formats or {}
    if not rows:
        raise ValueError("data_table needs at least the header row")
    last = write_rows(ws, rows, start_row)
    cols = max(len(r) for r in rows)
    style_header(ws, start_row, t["primary"], freeze=freeze)
    hair, strong = Side(style="thin", color=GRID), Side(style="thin", color=t["primary"])
    sample = rows[min(1, len(rows) - 1)]
    rights = [get_column_letter(c) in formats or isinstance(sample[c - 1] if c <= len(sample) else None,
                                                            (int, float, _dt.date)) for c in range(1, cols + 1)]
    for r in range(start_row, last + 1):
        for c in range(1, cols + 1):
            cell = ws.cell(r, c)
            letter = get_column_letter(c)
            right = rights[c - 1]
            gap = 1 if c > 1 and not right and rights[c - 2] else 0  # or the two texts would touch
            if r == start_row:
                cell.alignment = Alignment(horizontal="right" if right and c > 1 else "left",
                                           vertical="center", wrap_text=True, indent=gap)
                continue
            if letter in formats:
                cell.number_format = formats[letter]
            color = cell.font.color.rgb if cell.font.color is not None and cell.font.color.type == "rgb" else None
            if r in total_rows:
                cell.font = Font(name=FONT, bold=True, color=t["text"])
                cell.fill = PatternFill("solid", fgColor=t["light"])
                cell.border = Border(top=Side(style="medium", color=t["primary"]), bottom=strong)
            elif r in subtotal_rows:
                cell.font = Font(name=FONT, bold=True, color=t["text"])
                cell.border = Border(top=strong, bottom=hair)
            elif r in section_rows:
                cell.font = Font(name=FONT, bold=True, color=t["primary"])
                cell.border = Border(bottom=hair)
            else:
                cell.font = Font(name=FONT, color=color or t["text"])
                cell.border = Border(bottom=hair)
                if c == 1 and section_rows:
                    cell.alignment = Alignment(indent=1)
            cell.alignment = Alignment(horizontal="left" if gap else cell.alignment.horizontal,
                                       indent=cell.alignment.indent or gap, vertical="center")
    if last > start_row and cols > 1:
        ws.conditional_formatting.add(f"B{start_row + 1}:{get_column_letter(cols)}{last}",
                                      CellIsRule(operator="lessThan", formula=["0"], font=Font(color=t["negative"])))
    return f"A{start_row}:{get_column_letter(cols)}{last}"


def kpi_row(ws, row, items, theme_=None, start_col=1, span=1, brand=None):
    """Key figures: items = [(label, value or formula, number_format)], one card every `span` columns.
    Returns the first free row after the cards. With span=1, autofit_columns makes the cards equally wide."""
    t = theme(theme_ or "istituzionale", brand)
    for i, item in enumerate(items):
        _card(ws, row, start_col + i * span, span, item, t)
    if span == 1:
        ws.zero1_kpi = getattr(ws, "zero1_kpi", []) + [(row, start_col, list(items), t)]
    ws.row_dimensions[row + 1].height = 26
    return row + 3


def _card(ws, row, col, span, item, t):
    label, value, fmt = item
    gap = Side(style="thick", color="FFFFFF")
    for r, v, font in ((row, label, Font(name=FONT, size=9, color=t["muted"])),
                       (row + 1, value, Font(name=FONT, size=16, bold=True, color=t["primary"]))):
        for c in range(col, col + span):
            cell = ws.cell(r, c)
            cell.fill = PatternFill("solid", fgColor=t["light"])
            cell.border = Border(left=gap if c == col else Side(), right=gap if c == col + span - 1 else Side())
        cell = ws.cell(r, col, v)
        cell.font = font
        cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
        if span > 1:
            ws.merge_cells(start_row=r, start_column=col, end_row=r, end_column=col + span - 1)
    ws.cell(row + 1, col).number_format = fmt or "General"


def _even_cards(ws):
    """Lay the key figures on groups of columns of the same total width (card 1 sets the target)."""
    for row, start_col, items, t in getattr(ws, "zero1_kpi", []):
        def px(c):
            return col_width(ws, c) * 7 + 5

        for i in range(len(items)):  # take the cards off their provisional one-column places
            for r in (row, row + 1):
                ws.cell(r, start_col + i).value = None
                ws.cell(r, start_col + i).style = "Normal"
        need = max(max(len(str(label)), 19 if str(v).startswith("=") else shown_length(v, fmt) * 1.6)
                   for label, v, fmt in items)
        target = max(px(start_col), (need + 3) * 7 + 5)
        groups, col = [], start_col
        for _ in items:
            first, total = col, px(col)
            col += 1
            while total < 0.6 * target or abs(total + px(col) - target) < abs(total - target):
                total += px(col)
                col += 1
            groups.append((first, col - first, total))
        widest = max(total for _, _, total in groups)
        for item, (first, span, total) in zip(items, groups):
            last = first + span - 1
            if widest - total > 1:
                ws.column_dimensions[get_column_letter(last)].width = col_width(ws, last) + (widest - total) / 7
            _card(ws, row, first, span, item, t)
    ws.zero1_kpi = []


def shown_length(value, number_format="General"):
    """Approximate number of characters Excel shows for a value."""
    if value is None:
        return 0
    if isinstance(value, (_dt.date, _dt.time)):
        return 10
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return max((len(line) for line in str(value).splitlines()), default=0)
    # first section only; quoted text may hold ; , and . that are not part of the number
    section = re.match(r'(?:"[^"]*"|\\.|[^;"])*', number_format or "General").group(0)
    fmt = re.sub(r'"[^"]*"|\\.|\[[^\]]*\]', "", section)
    if fmt.strip() == "General":
        return min(len(f"{value:.10g}"), 11)
    if "%" in fmt:
        value *= 100
    decimals = len(re.search(r"\.(0*)", fmt).group(1)) if "." in fmt else 0
    value /= 1000 ** len(re.search(r"[0#](,*)(?=[^0#,]*$)", fmt).group(1)) if re.search(r"[0#],", fmt) else 1
    text = f"{value:{',' if ',' in fmt else ''}.{decimals}f}"
    extra = "".join(re.findall(r'"([^"]*)"', section)) + "".join(re.findall(r"[€$£% ()]", fmt))
    return len(text) + len(extra)


def cell_length(cell, value=None):
    """shown_length scaled by the cell font (size and bold), in column-width units."""
    n = shown_length(cell.value if value is None else value, cell.number_format)
    return n * ((cell.font.sz or 11) / 11) * (1.08 if cell.font.b else 1)


def autofit_columns(ws, min_width=8, max_width=60):
    """Column width from the longest displayed value; formulas count as 12 characters, texts longer than
    `max_width` wrap. Title rows are ignored."""
    merged = {(r, c) for m in ws.merged_cells.ranges if m.max_col > m.min_col
              for r in range(m.min_row, m.max_row + 1) for c in range(m.min_col, m.max_col + 1)}
    widths = {}
    cards = {r for row, *_ in getattr(ws, "zero1_kpi", []) for r in (row, row + 1)}
    for row in ws.iter_rows(min_row=getattr(ws, "zero1_title_rows", 0) + 1):
        for cell in row:
            if cell.value is None or cell.row in cards or (cell.row, cell.column) in merged:
                continue
            size = cell_length(cell, "x" * 12 if cell.data_type == "f" else None)
            if cell.alignment.wrap_text:
                size = min(size, max([18] + [len(w) for w in str(cell.value).split()]))
            elif size + 2.5 > max_width and isinstance(cell.value, str) and cell.data_type != "f":
                cell.alignment = Alignment(wrap_text=True, vertical="center", indent=cell.alignment.indent)
            size += 2 * (cell.alignment.indent or 0)
            widths[cell.column_letter] = max(widths.get(cell.column_letter, 0), size)
    for letter, size in widths.items():
        ws.column_dimensions[letter].width = max(min_width, min(max_width, round(size + 2.5, 1)))
    _even_cards(ws)


def col_width(ws, index):
    """Width in characters of column `index` (1-based), also for loaded files that group equal columns."""
    for letter, dim in list(ws.column_dimensions.items()):
        low = dim.min or column_index_from_string(letter)
        if low <= index <= (dim.max or low) and dim.width and dim.customWidth:
            return 0 if dim.hidden else dim.width
    return ws.sheet_format.defaultColWidth or 8.43


def _col_pt(ws, index):
    return (col_width(ws, index) * 7 + 5) * 0.75


def _row_pt(ws, index):
    dim = ws.row_dimensions.get(index)
    return dim.height if dim is not None and dim.height else 15


def _anchor(chart):
    """(column, row) 1-based of the top-left corner of a chart."""
    a = chart.anchor
    if isinstance(a, str):
        col, row, _, _ = range_boundaries(a)
        return col, row
    return a._from.col + 1, a._from.row + 1


def _chart_box(ws, chart):
    """(last column, last row) covered by a chart."""
    col, row = _anchor(chart)
    width, height = chart.width * 28.35, chart.height * 28.35
    ext = getattr(chart.anchor, "ext", None)
    if ext is not None:
        width, height = ext.width / 12700, ext.height / 12700
    while width > _col_pt(ws, col) + 1:
        width -= _col_pt(ws, col)
        col += 1
    while height > _row_pt(ws, row) + 1:
        height -= _row_pt(ws, row)
        row += 1
    to = getattr(chart.anchor, "to", None)
    if to is not None:
        col, row = to.col + 1, to.row + 1
    return col, row


def content_size(ws):
    """(last column, last row, width pt, height pt) of what would be printed: print area, or cells and charts."""
    if ws.print_area:
        # "'Sheet, 1'!$A$1:$B$2,..." : the sheet name may hold commas and !
        area = re.search(r"\$?[A-Z]{1,3}\$?\d+(?::\$?[A-Z]{1,3}\$?\d+)?(?=,|$)", str(ws.print_area)).group(0)
        _, _, last_col, last_row = range_boundaries(area.replace("$", ""))
    else:
        boxes = [_chart_box(ws, c) for c in ws._charts]
        last_col = max([ws.max_column] + [b[0] for b in boxes])
        last_row = max([ws.max_row] + [b[1] for b in boxes])
        for r in range(1, getattr(ws, "zero1_title_rows", 0) + 1):  # long titles spill over the next columns
            cell = ws.cell(r, 1)
            need = (cell_length(cell) * 7 + 5) * 0.75
            while sum(_col_pt(ws, c) for c in range(1, last_col + 1)) < need:
                last_col += 1
    return (last_col, last_row, sum(_col_pt(ws, c) for c in range(1, last_col + 1)),
            sum(_row_pt(ws, r) for r in range(1, last_row + 1)))


def page_area(landscape):
    """Printable points on A4 with the margins set by fit_to_page."""
    return (770, 495) if landscape else (523, 742)


def fit_to_page(ws, landscape=None, header_row=None, min_scale=0.6):
    """Print on A4: orientation (auto), print area including charts, one page wide while the text stays readable
    (otherwise more pages, repeating column A), header rows repeated, footer with page numbers.
    Call it last, after widths and charts."""
    ws.print_area = None  # recompute: a previous area would freeze the old size
    last_col, last_row, width, height = content_size(ws)
    if landscape is None:
        # prefer the orientation that keeps the whole sheet on one page at a comfortable size
        fits = {o: min(1, page_area(o)[0] / width, page_area(o)[1] / height) for o in (False, True)}
        best = max(fits, key=fits.get)
        landscape = best if fits[best] >= 0.7 else width > page_area(False)[0]
    page_w, page_h = page_area(landscape)
    header_row = header_row or getattr(ws, "zero1_header_row", 1)
    setup = ws.page_setup
    setup.paperSize = ws.PAPERSIZE_A4
    setup.orientation = "landscape" if landscape else "portrait"
    ws.print_area = f"A1:{get_column_letter(last_col)}{last_row}"
    by_width = min(1, page_w / width)
    one_page = min(by_width, page_h / height)
    ws.print_title_rows = None
    if by_width >= min_scale:
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        setup.fitToWidth = 1
        setup.fitToHeight = 1 if one_page >= max(min_scale, 0.75 * by_width) else 0
        scale = by_width
    else:
        ws.sheet_properties.pageSetUpPr.fitToPage = False
        setup.scale = round(min_scale * 100)
        scale = min_scale
        ws.print_title_cols = "A:A"
    one_sheet = ws.sheet_properties.pageSetUpPr.fitToPage and setup.fitToHeight == 1
    table_height = sum(_row_pt(ws, r) for r in range(1, ws.max_row + 1))  # charts below do not need a header
    if not one_sheet and table_height * scale > page_h:
        ws.print_title_rows = f"{header_row}:{header_row}"
    ws.row_breaks.brk = []
    if setup.fitToHeight != 1:  # keep each chart whole on one page
        start = 1
        for chart in sorted(ws._charts, key=lambda c: _anchor(c)[1]):
            top, bottom = _anchor(chart)[1], _chart_box(ws, chart)[1]
            if sum(_row_pt(ws, r) for r in range(start, bottom + 1)) * scale > page_h and top > start:
                ws.row_breaks.append(Break(id=top - 1))
                start = top
    ws.print_options.horizontalCentered = True
    m = ws.page_margins
    m.left = m.right = 0.5
    m.top = m.bottom = 0.6
    m.header = m.footer = 0.3
    ws.oddFooter.center.text, ws.oddFooter.center.size = "Pagina &P di &N", 8
    ws.oddFooter.left.text, ws.oddFooter.left.size = "&A", 8


def _text(size, color, bold=False):
    props = CharacterProperties(sz=size * 100, b=bold, solidFill=color)
    return RichText(p=[Paragraph(pPr=ParagraphProperties(defRPr=props), endParaRPr=props)])


def _title(text, size, color):
    props = CharacterProperties(sz=size * 100, b=True, solidFill=color)
    para = Paragraph(pPr=ParagraphProperties(defRPr=props), r=[RegularTextRun(rPr=props, t=text)])
    return Title(tx=Text(rich=RichText(p=[para])), overlay=False)


def _line(color=None, width=9525):
    line = LineProperties(noFill=True) if color is None else LineProperties(solidFill=color, w=width)
    return GraphicalProperties(ln=line)


def add_chart(ws, kind, data, categories, title, anchor=None, theme_=None, number_format=None, width=None,
              height=7.5, x_title=None, y_title=None, stacked=False, alt=None, brand=None, y_min=None):
    """A finished chart. kind: column, bar, line, doughnut. `data` is a range whose first row holds the series names
    ("B4:C16", or "Dati!B4:C16"), `categories` the labels without header ("A5:A16"). One series: no legend.
    Column and bar axes start at zero unless a typed value is negative or `y_min` says otherwise (formulas that turn
    out negative are reported by `describe.py --check` after recalculation: pass `y_min` below them). Without `anchor` it goes below the content, as wide as the columns (run autofit_columns first)."""
    if kind not in ("column", "bar", "line", "doughnut"):
        raise ValueError(f"kind must be column, bar, line or doughnut, not {kind!r}")
    t = theme(theme_ or "istituzionale", brand)

    def ref(text):
        sheet, _, cells = text.rpartition("!")
        if sheet.startswith("'"):
            sheet = sheet[1:-1].replace("''", "'")
        source = ws.parent[sheet] if sheet else ws
        return source, Reference(source, range_string=f"{quote_sheetname(source.title)}!{cells}")

    source, values = ref(data)
    if values.max_row == values.min_row:
        raise ValueError(f"data {data} is one row: series are read down columns (first row = names). Put the figures "
                         "in a vertical table, one row per category")
    chart = {"column": BarChart, "bar": BarChart, "line": LineChart, "doughnut": DoughnutChart}[kind]()
    chart.add_data(values, titles_from_data=True)
    chart.set_categories(ref(categories)[1])
    parts = values.max_row - values.min_row if kind == "doughnut" else len(chart.series)
    if parts > 6:
        raise ValueError(f"{parts} categories or series are too many to tell apart by colour: group the smallest "
                         'into "Altro" (or use kind="bar" with one series)')
    colors = series_colors(t)
    first = source.cell(values.min_row + 1, values.min_col)
    number_format = number_format or (first.number_format if first.number_format != "General" else INT)
    every = []
    for i, series in enumerate(chart.series):
        color = colors[i % len(colors)]
        if kind == "line":
            series.smooth = False
            series.graphicalProperties.line.solidFill = color
            series.graphicalProperties.line.width = 28575
            series.marker = Marker(symbol="circle", size=5, spPr=GraphicalProperties(
                solidFill=color, ln=LineProperties(solidFill=color)))
        else:
            series.graphicalProperties.solidFill = color
            series.graphicalProperties.line.solidFill = "FFFFFF" if kind == "doughnut" else color
        points = [source.cell(r, values.min_col + i).value for r in range(values.min_row + 1, values.max_row + 1)]
        every += points
        if kind in ("column", "bar"):
            series.invertIfNegative = False
            if len(chart.series) == 1:  # formulas have no value yet: only typed negatives can be coloured
                series.dPt = [DataPoint(idx=n, invertIfNegative=False,
                                        spPr=GraphicalProperties(solidFill=t["negative"]))
                              for n, v in enumerate(points) if isinstance(v, (int, float)) and v < 0]
        if kind == "doughnut":
            series.dPt = [DataPoint(idx=n, spPr=GraphicalProperties(solidFill=colors[n % len(colors)],
                                                                    ln=LineProperties(solidFill="FFFFFF", w=19050)))
                          for n in range(len(points))]
    chart.varyColors = kind == "doughnut"
    chart.title = _title(title, 12, t["text"])
    if kind == "doughnut":
        chart.holeSize = 55
        chart.dataLabels = DataLabelList()
        chart.dataLabels.showPercent = True
        for flag in ("showVal", "showCatName", "showSerName", "showLegendKey", "showLeaderLines"):
            setattr(chart.dataLabels, flag, False)
        chart.dataLabels.txPr = _text(9, "FFFFFF", True)
        chart.dataLabels.dLbl = [  # dark text on the pale slices
            DataLabel(idx=n, showPercent=True, showVal=False, showCatName=False, showSerName=False,
                      showLegendKey=False, txPr=_text(9, "000000", True))
            for n in range(parts) if _contrast_on_white(colors[n]) < 4]
    else:
        if kind in ("column", "bar"):
            chart.type = "bar" if kind == "bar" else "col"
            chart.gapWidth = 60
            if stacked:
                chart.grouping, chart.overlap = "stacked", 100
        x, y = chart.x_axis, chart.y_axis
        if y_min is None and kind != "line" and not any(isinstance(v, (int, float)) and v < 0 for v in every):
            y_min = 0  # a cut column axis exaggerates the differences; --check catches formulas that go negative
        y.scaling.min = y_min
        x.delete = y.delete = False
        x.majorTickMark = y.majorTickMark = "none"
        x.tickLblPos = "low"  # category labels stay outside the plot when values are negative
        x.spPr, y.spPr = _line("BFC5CD"), _line()
        x.txPr = y.txPr = _text(9, t["muted"])
        x.majorGridlines, y.majorGridlines = None, ChartLines(spPr=_line(GRID, 6350))
        y.number_format = number_format
        y.numFmt.sourceLinked = False
        if kind == "bar":  # first category on top, values axis still at the bottom
            x.scaling.orientation = "maxMin"
            y.crosses = "max"
        if x_title:
            x.title = _title(x_title, 9, t["muted"])
        if y_title:
            y.title = _title(y_title, 9, t["muted"])
    if kind == "doughnut" or len(chart.series) > 1:
        chart.legend.position = "r" if kind == "doughnut" else "b"
        chart.legend.overlay = False
        chart.legend.txPr = _text(9, t["text"])
    else:
        chart.legend = None
    chart.roundedCorners = False
    chart.graphical_properties = _line()
    if anchor is None:
        last_col, last_row = content_size(ws)[:2]
        anchor = f"A{last_row + 2}"
    if width is None:
        used = sum(_col_pt(ws, c) for c in range(1, ws.max_column + 1)) / 28.35
        width = max(14, min(25, used))
    chart.width, chart.height = width, height
    chart.zero1_alt = alt or f"Grafico: {title}"
    ws.add_chart(chart, anchor)
    return chart


def add_table(ws, first_cell="A1", name="Dati", style="TableStyleMedium2", ref=None):
    """Turn the block that starts at `first_cell` into an Excel table (filters, banding, structured references).
    Pass `ref` when something (totals, notes) sits below or beside it."""
    start = ws[first_cell]
    ref = ref or f"{start.coordinate}:{get_column_letter(ws.max_column)}{ws.max_row}"
    for cell in ws[ref][0]:  # Excel rejects a table whose column names are not text
        if cell.value is not None and not isinstance(cell.value, str):
            cell.value = str(cell.value)
    table = Table(displayName=name, ref=ref)
    table.tableStyleInfo = TableStyleInfo(name=style, showRowStripes=True)
    ws.add_table(table)
    return table


def mark_input(*cells):
    """Blue font for cells the user is meant to change."""
    for cell in cells:
        cell.font = INPUT_FONT


def thin_borders(ws, ref):
    side = Side(style="thin", color="BFBFBF")
    for row in ws[ref]:
        for cell in row:
            cell.border = Border(left=side, right=side, top=side, bottom=side)


_SAVED = set()


def save(wb, path, overwrite=False):
    """Save, ask Excel to calculate on open and give every chart its alternative text. A file that this script did
    not create is never replaced, unless `overwrite=True` (only for a file you made yourself)."""
    target = Path(path).resolve()
    if target.exists() and target not in _SAVED and not overwrite:
        raise FileExistsError(f"{path} already exists: save under a new name (overwrite=True only for your own file)")
    wb.calculation.fullCalcOnLoad = True
    # written beside the file and moved over it at the end: a failure never leaves a broken workbook
    handle, temporary = tempfile.mkstemp(suffix=target.suffix, dir=target.parent)
    os.close(handle)
    try:
        wb.save(temporary)
        _alt_texts(wb, temporary)
        os.replace(temporary, target)
    finally:
        Path(temporary).unlink(missing_ok=True)
    _SAVED.add(target)


def _alt_texts(wb, path):
    # openpyxl numbers drawings in the order it writes them: worksheets first, then chart sheets
    sheets = list(wb.worksheets) + list(wb.chartsheets)
    alts = [[getattr(c, "zero1_alt", "") for c in ws._charts] for ws in sheets
            if ws._charts or getattr(ws, "_images", None)]
    if not any(any(a) for a in alts):
        return
    with zipfile.ZipFile(path) as z:
        parts = [(i, z.read(i.filename)) for i in z.infolist()]
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for info, data in parts:
            found = re.fullmatch(r"xl/drawings/drawing(\d+)\.xml", info.filename)
            if found and int(found.group(1)) <= len(alts):
                texts = alts[int(found.group(1)) - 1]

                def describe_chart(m):
                    n = int(m.group(1))
                    text = texts[n - 1] if n <= len(texts) else ""
                    return m.group(0) + (f" descr={quoteattr(text)}" if text else "")

                data = re.sub(r'name="Chart (\d+)"', describe_chart, data.decode("utf-8")).encode("utf-8")
            z.writestr(info, data)
