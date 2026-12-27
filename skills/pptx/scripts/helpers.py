"""python-pptx helpers for decks that look finished: themed widescreen decks, fitted pictures, styled tables,
native charts, notes, slide duplicate/delete/move, and safe edits of existing decks (text, table rows, chart data,
new slides with the deck's own layouts). Composed slides are in pptx_slides.py.

Use from a script:  sys.path.insert(0, "<this folder>"); from helpers import *
"""
import copy
import functools
import io
import math
import re
import sys
import zipfile
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION, XL_MARKER_STYLE, XL_TICK_LABEL_POSITION
from pptx.enum.dml import MSO_THEME_COLOR
from pptx.opc.packuri import PackURI
from pptx.oxml.ns import qn
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls
from pptx.util import Emu, Inches, Pt

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pptx_theme import THEMES, apply_theme, is_ours  # noqa: E402

__all__ = ["Presentation", "new_deck", "set_title", "add_bullets", "add_textbox", "estimate_font_size", "add_picture_fit", "add_table",
           "add_bar_chart", "add_line_chart", "add_doughnut_chart", "style_chart", "set_notes", "duplicate_slide",
           "delete_slide", "move_slide", "set_text", "add_table_row", "update_chart", "add_slide", "add_footer",
           "THEMES"]

WIDE_W, WIDE_H = Inches(13.333), Inches(7.5)
_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_P14 = "http://schemas.microsoft.com/office/powerpoint/2010/main"


def _as_presentation(path):
    """A .potx in memory with the content type of a presentation: python-pptx refuses the template one."""
    buf = io.BytesIO()
    with zipfile.ZipFile(path) as src, zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            data = src.read(item)
            if item.filename == "[Content_Types].xml":
                data = data.replace(b"presentationml.template.main", b"presentationml.presentation.main")
            dst.writestr(item.filename, data)      # never the source ZipInfo: writing changes it
    return buf


def new_deck(template=None, widescreen=True, theme="istituzionale", brand=None, footer=None, lang="it-IT"):
    """Presentation from the user's template, or a new themed 16:9 deck.

    Without a template the theme, master and layouts are written from `theme` (see THEMES) and `brand` (hex colour that
    becomes the primary one). With a template its own style wins and theme/brand are ignored. `footer` is the text put
    in the footer of the composed slides. `widescreen` applies only without a template.
    """
    prs = Presentation(_as_presentation(template)) if template else Presentation()
    # a user's file keeps its size: resizing it would not move what is already on the slides
    if widescreen and not template and prs.slide_width != WIDE_W:
        factor = WIDE_W / prs.slide_width
        prs.slide_width, prs.slide_height = WIDE_W, WIDE_H
        for container in [prs.slide_master, *prs.slide_layouts]:
            for shape in container.shapes:
                # only shapes with their own geometry: the others inherit it from the master, already scaled
                if shape._element.xpath("./p:spPr/a:xfrm"):
                    shape.left, shape.width = int(shape.left * factor), int(shape.width * factor)
    if not template:
        apply_theme(prs, theme, brand, lang)
    prs._zero1_footer = footer
    return prs


def set_title(slide, text):
    if slide.shapes.title is None:
        raise ValueError("this layout has no title placeholder: pick another layout")
    slide.shapes.title.text = text


def add_bullets(slide, items, placeholder_idx=1, size_pt=None):
    """Fill the body placeholder. `items` are strings, or (text, level) pairs for indented sub-points."""
    frame = slide.placeholders[placeholder_idx].text_frame
    frame.clear()
    for i, item in enumerate(items):
        text, level = (item, 0) if isinstance(item, str) else item
        paragraph = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        paragraph.text = text
        paragraph.level = level
        if size_pt:
            for run in paragraph.runs:
                run.font.size = Pt(size_pt)
    return frame


def estimate_font_size(text, width_in, height_in, max_pt=28, min_pt=12, line_spacing=1.2, char_em=0.5):
    """Largest size in [min_pt, max_pt] at which `text` should fit the box (average glyph width = `char_em` em).

    A heuristic for proportional fonts; confirm with render.py. Returns min_pt when even that is too big, which is
    the signal to shorten the text or split the slide.
    """
    for size in range(int(max_pt), int(min_pt) - 1, -1):
        chars_per_line = max(1, int(width_in * 72 / (size * char_em)))
        longest = max((len(word) for word in text.split()), default=0)
        if longest > chars_per_line and size > min_pt:
            continue                                      # a word that would break in the middle
        lines = sum(max(1, math.ceil(len(part) / chars_per_line)) for part in text.split("\n"))
        if lines * size * line_spacing <= height_in * 72:
            return size
    return min_pt


def add_textbox(slide, text, left_in, top_in, width_in, height_in, size_pt=None, bold=False, color=None, align=None):
    """Word-wrapped text box; with no `size_pt` the size is estimated to fit the box."""
    box = slide.shapes.add_textbox(Inches(left_in), Inches(top_in), Inches(width_in), Inches(height_in))
    frame = box.text_frame
    frame.word_wrap = True
    size = size_pt or estimate_font_size(text, width_in, height_in)
    for i, line in enumerate(text.split("\n")):
        paragraph = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        run = paragraph.add_run()
        run.text = line
        run.font.size = Pt(size)
        run.font.bold = bold
        if color:
            run.font.color.rgb = RGBColor.from_string(color)
        if align is not None:
            paragraph.alignment = align
    return box


def add_picture_fit(slide, path, left_in, top_in, width_in, height_in, alt):
    """Picture scaled to fit inside the box without distortion, centered in it, with alt text."""
    from PIL import Image
    with Image.open(path) as img:
        ratio = img.width / img.height
    w, h = (width_in, width_in / ratio) if width_in / height_in < ratio else (height_in * ratio, height_in)
    pic = slide.shapes.add_picture(str(path), Inches(left_in + (width_in - w) / 2), Inches(top_in + (height_in - h) / 2),
                                   Inches(w), Inches(h))
    pic._element.nvPicPr.cNvPr.set("descr", alt)
    return pic


def _scheme(fill_or_color, name):
    fill_or_color.theme_color = getattr(MSO_THEME_COLOR, name)


def _solid(fill, color):
    """Solid fill from a theme colour name ("ACCENT_1") or a hex string."""
    fill.solid()
    if len(color) == 6 and all(ch in "0123456789abcdefABCDEF" for ch in color):
        fill.fore_color.rgb = RGBColor.from_string(color)
    else:
        _scheme(fill.fore_color, color)


_NUMBER = r"^\s*[-+−]?\s*(€\s*)?\d[\d.\s]*(,\d+)?\s*(%|€|k€|M€)?\s*$"


def _border(cell, side, scheme, width_pt):
    tc_pr = cell._tc.get_or_add_tcPr()
    tag = "a:" + side
    old = tc_pr.find(qn(tag))
    if old is not None:
        tc_pr.remove(old)
    paint = (f'<a:solidFill><a:schemeClr val="{scheme}"><a:lumMod val="25000"/><a:lumOff val="75000"/></a:schemeClr>'
             '</a:solidFill>') if scheme else "<a:noFill/>"
    line = parse_xml(f'<{tag} {nsdecls("a")} w="{int(width_pt * 12700)}">{paint}</{tag}>')
    order = ["lnL", "lnR", "lnT", "lnB"]
    later = [qn("a:" + n) for n in order[order.index(side) + 1:]]
    for index, child in enumerate(tc_pr):
        if child.tag in later or child.tag in (qn("a:solidFill"), qn("a:noFill")):
            tc_pr.insert(index, line)
            return
    tc_pr.append(line)


def add_table(slide, header, rows, left_in, top_in, width_in, row_height_in=0.4, size_pt=14, header_fill=None,
              header_color=None, align_right=None, col_widths=None, emphasize_last=False):
    """Table in the theme colours: coloured header, thin row rules, numeric columns right-aligned.

    `align_right` lists column indexes (default: the columns whose values are all numbers); `col_widths` are relative
    weights; `emphasize_last` makes the last row bold on a tinted background (totals).
    """
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    rows = [list(r) for r in rows]
    if any(len(r) != len(header) for r in rows):
        raise ValueError(f"every row needs {len(header)} values")
    if align_right is None:
        align_right = [c for c in range(1, len(header))
                       if rows and all(re.match(_NUMBER, str(r[c])) or not str(r[c]).strip() for r in rows)]
    shape = slide.shapes.add_table(len(rows) + 1, len(header), Inches(left_in), Inches(top_in), Inches(width_in),
                                   Inches(row_height_in * (len(rows) + 1)))
    table = shape.table
    shape._element.graphic.graphicData.tbl[0][0].text = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"   # no style, no grid
    table.horz_banding = False
    weights = col_widths or [max(6, min(40, max(len(str(r[c])) for r in [header, *rows]))) for c in range(len(header))]
    for c, weight in enumerate(weights):
        table.columns[c].width = int(Inches(width_in) * weight / sum(weights))
    for r, values in enumerate([header, *rows]):
        total = emphasize_last and r == len(rows)
        for c, value in enumerate(values):
            cell = table.cell(r, c)
            cell.text = str(value)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = cell.margin_right = Inches(0.14)
            for paragraph in cell.text_frame.paragraphs:
                if c in align_right:
                    paragraph.alignment = PP_ALIGN.RIGHT
                for run in paragraph.runs:
                    run.font.size = Pt(size_pt)
                    run.font.bold = r == 0 or total
                    if r == 0 and header_color:
                        run.font.color.rgb = RGBColor.from_string(header_color)
                    else:
                        _scheme(run.font.color, "BACKGROUND_1" if r == 0 else "TEXT_1")
            _solid(cell.fill, (header_fill or "ACCENT_1") if r == 0 else "BACKGROUND_2" if total else "BACKGROUND_1")
            for side in ("lnL", "lnR"):
                _border(cell, side, None, 0)
            _border(cell, "lnT", "tx1", 0.75)
            _border(cell, "lnB", "tx1", 0.75)
    return shape


_SERIES_COLORS = ["ACCENT_1", "ACCENT_2", "ACCENT_5", "ACCENT_6", "ACCENT_3"]
_BAR_KINDS = ("COLUMN", "BAR")


def _number_format(series):
    values = [v for vs in series.values() for v in vs if v is not None]
    return "#,##0" if all(float(v).is_integer() for v in values) else "#,##0.0"


def _paint_negatives(chart, negative, keep=False):
    """Bars below zero in the negative colour (theme ACCENT_4 in our decks); never "inverted" to white."""
    for series in chart.plots[0].series:
        series.invert_if_negative = False
        own = {d.find(qn("c:idx")).get("val") for d in series._element.findall(qn("c:dPt"))
               if d.find(qn("c:spPr")) is not None} if keep else set()      # points coloured by hand stay
        for i, value in enumerate(series.values):
            if value is not None and value < 0 and str(i) in own:       # their colour stays, but must not be inverted
                dpt = next(d for d in series._element.findall(qn("c:dPt")) if d.find(qn("c:idx")).get("val") == str(i))
                flag = dpt.find(qn("c:invertIfNegative"))
                if flag is None:
                    dpt.find(qn("c:idx")).addnext(parse_xml(f'<c:invertIfNegative {nsdecls("c")} val="0"/>'))
                else:
                    flag.set("val", "0")
            elif value is not None and value < 0:
                point = series.points[i]
                _solid(point.format.fill, negative)
                dpt = next(d for d in series._element.findall(qn("c:dPt")) if d.find(qn("c:idx")).get("val") == str(i))
                if dpt.find(qn("c:invertIfNegative")) is None:       # absent means TRUE: a white, invisible bar
                    dpt.find(qn("c:idx")).addnext(parse_xml(f'<c:invertIfNegative {nsdecls("c")} val="0"/>'))


def style_chart(chart, series=None, negative="ACCENT_4", number_format=None, size_pt=14):
    """Theme colours, readable axes, values on the marks, light grid. `series` is the {name: values} of the chart."""
    plot = chart.plots[0]
    series = series or {s.name: list(s.values) for s in plot.series}
    number_format = number_format or _number_format(series)
    kind = chart.chart_type.name
    round_kind = "PIE" in kind or "DOUGHNUT" in kind
    chart.font.size = Pt(size_pt)
    _scheme(chart.font.color, "TEXT_1")
    plot.vary_by_categories = round_kind
    chart.has_legend = round_kind or len(plot.series) > 1
    if chart.has_legend:
        chart.legend.position = XL_LEGEND_POSITION.RIGHT if round_kind else XL_LEGEND_POSITION.TOP
        chart.legend.include_in_layout = False
        chart.legend.font.size = Pt(size_pt + 6 if round_kind else size_pt)
    if round_kind:
        one = plot.series[0]
        for i in range(len(one.values)):
            fill = one.points[i].format.fill
            _solid(fill, _SERIES_COLORS[i % len(_SERIES_COLORS)])
        plot.has_data_labels = True
        labels = plot.data_labels
        labels.show_value, labels.show_percentage = False, True
        labels.number_format, labels.number_format_is_linked = "0%", False
        labels.font.size = Pt(size_pt)
        labels.font.bold = True
        _scheme(labels.font.color, "BACKGROUND_1")
        if "DOUGHNUT" in kind:
            hole = chart._chartSpace.find(".//" + qn("c:holeSize"))
            if hole is not None:
                hole.set("val", "58")
        return chart
    bars = any(k in kind for k in _BAR_KINDS)
    for i, one in enumerate(plot.series):
        color = _SERIES_COLORS[i % len(_SERIES_COLORS)]
        if bars:
            _solid(one.format.fill, color)
        else:
            line = one.format.line
            line.width = Pt(2.75)
            _scheme(line.color, color)
            one.smooth = False
            one.marker.style, one.marker.size = XL_MARKER_STYLE.CIRCLE, 8
            _solid(one.marker.format.fill, color)
            _scheme(one.marker.format.line.color, color)
    if bars:
        plot.gap_width = 60
        if len(plot.series) > 1:
            plot.overlap = 100 if "STACKED" in kind else -10
        _paint_negatives(chart, negative)
    category, value = chart.category_axis, chart.value_axis
    category.tick_label_position = XL_TICK_LABEL_POSITION.LOW
    category.format.line.width = Pt(1)
    _scheme(category.format.line.color, "ACCENT_5")
    value.has_major_gridlines = True
    grid = value.major_gridlines.format.line
    grid.width = Pt(0.5)
    _scheme(grid.color, "TEXT_1")
    grid.color.brightness = 0.85
    value.format.line.fill.background()
    value.tick_labels.number_format, value.tick_labels.number_format_is_linked = number_format, False
    values = [v for vs in series.values() for v in vs if v is not None]
    if bars and values and min(values) >= 0 and "STACKED_100" not in kind:
        value.minimum_scale = 0                       # bars that do not start at zero lie about the proportions
    points = sum(len(vs) for vs in series.values())
    if points <= 16 and "STACKED" not in kind and (bars or len(plot.series) == 1):
        plot.has_data_labels = True
        labels = plot.data_labels
        labels.number_format, labels.number_format_is_linked = number_format, False
        labels.position = XL_LABEL_POSITION.OUTSIDE_END if bars else XL_LABEL_POSITION.ABOVE
        labels.font.size = Pt(size_pt)
        value.visible = False                          # the values are on the marks: no duplicated axis
        value.has_major_gridlines = False
    return chart


def add_bar_chart(slide, categories, series, left_in, top_in, width_in, height_in, title=None,
                  kind=XL_CHART_TYPE.COLUMN_CLUSTERED, number_format=None, negative="ACCENT_4", alt=None):
    """Native, editable chart. `series` maps a series name to its list of values (same length as `categories`)."""
    if not series or any(len(values) != len(categories) for values in series.values()):
        raise ValueError("every series needs one value per category")
    data = CategoryChartData()
    data.categories = categories
    for name, values in series.items():
        data.add_series(name, values)
    frame = slide.shapes.add_chart(kind, Inches(left_in), Inches(top_in), Inches(width_in), Inches(height_in), data)
    chart = frame.chart
    style_chart(chart, series, negative, number_format)
    chart.has_title = bool(title)
    if title:
        chart.chart_title.text_frame.text = title
        font = chart.chart_title.text_frame.paragraphs[0].font
        font.size, font.bold = Pt(16), True
    frame._element.nvGraphicFramePr.cNvPr.set("descr", alt or _description(title, categories, series))
    return chart


def add_line_chart(slide, categories, series, left_in, top_in, width_in, height_in, **kwargs):
    return add_bar_chart(slide, categories, series, left_in, top_in, width_in, height_in,
                         kind=XL_CHART_TYPE.LINE_MARKERS, **kwargs)


def add_doughnut_chart(slide, categories, values, left_in, top_in, width_in, height_in, name="Quota", **kwargs):
    """Parts of a whole: at most about 5 slices."""
    return add_bar_chart(slide, categories, {name: values}, left_in, top_in, width_in, height_in,
                         kind=XL_CHART_TYPE.DOUGHNUT, **kwargs)


# ---------------------------------------------------------------- edits of existing decks
def _set_run(run, text):
    """Text of a run; line breaks (\n, or \v as python-pptx reads them) become real breaks, not _x000B_."""
    parts = re.split("[\n\v]", text)
    run.text = parts[0]
    last = run._r
    for part in parts[1:]:
        br = parse_xml(f'<a:br {nsdecls("a")}/>')
        props = last.find(qn("a:rPr"))
        if props is not None:
            br.append(copy.deepcopy(props))
        clone = copy.deepcopy(run._r)
        clone.find(qn("a:t")).text = part
        last.addnext(br)
        br.addnext(clone)
        last = clone


def set_text(target, text):
    """Replace the text of a shape, cell or text frame keeping paragraph and run formatting.

    `text` is a string (newlines make paragraphs) or a list of strings / (text, level) pairs. Paragraph i keeps the
    format of the old paragraph i; extra ones copy the last; surplus ones are removed.
    """
    if getattr(target, "is_spanned", False):
        raise ValueError("this cell is hidden inside a merged one: write into the cell the merge starts from")
    frame = target if hasattr(target, "paragraphs") else target.text_frame
    _forget_titles(frame.part.package)
    items = text.split("\n") if isinstance(text, str) else list(text)
    for item in items:
        if not isinstance(item, str) and not (len(item) == 2 and isinstance(item[0], str) and item[1] in range(9)):
            raise ValueError(f"each paragraph is a string or (text, level 0-8), got {item!r}")
    old = list(frame.paragraphs)
    while len(old) < len(items):
        clone = copy.deepcopy(old[-1]._p)
        old[-1]._p.addnext(clone)
        old = list(frame.paragraphs)
    for extra in old[max(1, len(items)):]:
        extra._p.getparent().remove(extra._p)
    for paragraph, item in zip(frame.paragraphs, items or [""]):
        value, level = (item, None) if isinstance(item, str) else item
        for node in paragraph._p.findall(qn("a:br")) + paragraph._p.findall(qn("a:fld")):
            paragraph._p.remove(node)
        runs = list(paragraph.runs)
        if runs:
            _set_run(runs[0], value)
            for run in runs[1:]:
                run._r.getparent().remove(run._r)
        else:
            run = paragraph.add_run()
            end = paragraph._p.find(qn("a:endParaRPr"))
            if end is not None:                          # an empty cell keeps its size and colour here
                props = copy.deepcopy(end)
                props.tag = qn("a:rPr")
                old_props = run._r.find(qn("a:rPr"))
                if old_props is not None:
                    run._r.remove(old_props)
                run._r.insert(0, props)
            _set_run(run, value)
        if level is not None:
            paragraph.level = level
    return frame


def add_table_row(shape, values, before=None):
    """Insert a row formatted like its neighbour. `before` is the row index it takes (default: at the end; use -1 to
    stay above a totals row)."""
    table = shape.table
    count = len(table.rows)
    if len(values) != len(table.columns):
        raise ValueError(f"{len(values)} values for {len(table.columns)} columns")
    index = count if before is None else before % count
    model = max(1, index - 1) if count > 1 else 0
    rows = table._tbl.tr_lst
    merged_down = any(int(tc.get("rowSpan", "1")) > 1 or tc.get("vMerge") in ("1", "true") for tc in rows[model].tc_lst)
    inside = index < count and any(tc.get("vMerge") in ("1", "true") for tc in rows[index].tc_lst)
    if merged_down or inside:
        raise ValueError("the table has vertically merged cells where the row would go: add it in PowerPoint, or "
                         "choose another position")
    for tc, value in zip(rows[model].tc_lst, values):
        if tc.get("hMerge") in ("1", "true") and str(value):
            raise ValueError("a value falls in a cell hidden by a horizontal merge: pass '' for it")
    row = copy.deepcopy(rows[model])
    if index == count:
        table._tbl.tr_lst[-1].addnext(row)
    else:
        table._tbl.tr_lst[index].addprevious(row)
    for c, value in enumerate(values):
        if not table.cell(index, c).is_spanned:
            set_text(table.cell(index, c), str(value))
    shape.height = shape.height + table.rows[index].height
    return table.rows[index]


_PLOTS = ("barChart", "lineChart", "areaChart", "pieChart", "doughnutChart")
_SERIES_PARTS = {"idx", "order", "tx", "spPr", "invertIfNegative", "pictureOptions", "marker", "dPt", "dLbls",
                 "trendline", "cat", "val", "smooth", "explosion", "extLst"}
_BOOK_PARTS = ("[content_types].xml", "_rels/", "docprops/", "customxml/", "xl/workbook.xml", "xl/_rels/",
               "xl/styles.xml", "xl/theme/", "xl/sharedstrings.xml", "xl/worksheets/", "xl/tables/",
               "xl/printersettings/", "xl/calcchain.xml", "xl/metadata.xml")


def _column(number):
    return (_column((number - 1) // 26) if number > 26 else "") + chr(65 + (number - 1) % 26)


def _points(node):
    """Number of points of a c:val / c:cat element."""
    count = node.find(".//" + qn("c:ptCount")) if node is not None else None
    return int(count.get("val")) if count is not None else 0


def _why_not_update(chart):
    """Why new data cannot be written into this chart without losing something, or None."""
    space = chart._chartSpace
    area = space.find(qn("c:chart") + "/" + qn("c:plotArea"))
    plots = [_local(n) for n in area if _local(n).endswith("Chart")]
    if len(plots) != 1 or plots[0] not in _PLOTS:
        return f"chart type {' + '.join(plots) or 'unknown'} is not handled (only column, bar, line, area, pie, doughnut)"
    if area.find(qn("c:dateAx")) is not None or space.find(".//" + qn("c:multiLvlStrRef")) is not None:
        return "date or multi-level categories are not handled"
    if any(_local(n).startswith(("datalabelsRange", "filtered", "fullRef")) for n in space.iter()):
        return "it takes labels from cells or has filtered data"
    if any(n.find(qn("c:tx")) is not None for n in space.iter(qn("c:dLbl"))):
        return "it has hand-written data labels, which would keep the old numbers"
    series = list(space.iter(qn("c:ser")))
    extra = sorted({_local(c) for s in series for c in s} - _SERIES_PARTS)
    if extra:
        return f"its series have {', '.join(extra)}, which is not handled"
    if any(rel.is_external for rel in chart.part.rels.values()):
        return "it is linked to an external file"
    workbook = chart.part.chart_workbook.xlsx_part
    if workbook is None:
        return None
    rows = _points(series[0].find(qn("c:val"))) + 1
    sheets = set()
    for number, one in enumerate(series):
        column = _column(number + 2)
        for tag, wanted in (("tx", (column, "1", None, None)), ("cat", ("A", "2", "A", str(rows))),
                            ("val", (column, "2", column, str(rows)))):
            node = one.find(qn("c:" + tag))
            if node is None and tag != "val":
                continue
            ref = node.findtext(".//" + qn("c:f")) if node is not None else None
            found = re.fullmatch(r"(.+)!\$?([A-Z]+)\$?(\d+)(?::\$?([A-Z]+)\$?(\d+))?", ref or "")
            single = found is not None and found.group(4) is None and rows == 2 and tag != "tx"
            if not found or (found.groups()[1:] != wanted and not (single and found.groups()[1:3] == wanted[:2])):
                return "its data sheet is not laid out as a plain table (categories in A, one series per column)"
            sheets.add(found.group(1))
    try:
        book = zipfile.ZipFile(io.BytesIO(workbook.blob))
        with book:
            names = book.namelist()
            tabs = [n for n in etree.fromstring(book.read("xl/workbook.xml")).iter("{*}sheet")]
            pages = [n for n in names if re.fullmatch(r"(?i)xl/worksheets/[^/]+\.xml", n)]
            if len(tabs) != 1 or len(pages) != 1 or len(sheets) != 1:
                return "its data workbook has other sheets"
            if any(not n.lower().startswith(_BOOK_PARTS) and not n.endswith("/") for n in names):
                return "its data workbook holds other content (comments, drawings, pivot tables...)"
            for cell in etree.fromstring(book.read(pages[0])).iter("{*}c"):
                if cell.find("{*}f") is not None:
                    return "its data workbook has formulas"
                if cell.find("{*}v") is None and cell.find("{*}is") is None:
                    continue
                letters, row = re.fullmatch(r"([A-Z]+)(\d+)", cell.get("r", "")).groups()
                if len(letters) > 1 or letters > _column(len(series) + 1) or int(row) > rows:
                    return f"its data workbook has content outside the chart table (cell {cell.get('r')})"
    except (zipfile.BadZipFile, KeyError, AttributeError, etree.XMLSyntaxError):
        return "its data workbook cannot be read"
    return None


def _description(title, categories, series):
    """The alternative text add_bar_chart writes."""
    def number(v):
        return int(v) if isinstance(v, float) and v.is_integer() else v

    data = "; ".join(f"{name}: " + ", ".join(f"{c} {number(v)}" for c, v in zip(categories, values))
                     for name, values in series.items())
    return f"Grafico. {title + '. ' if title else ''}{data}"


def _chart_props(chart):
    """cNvPr of the frames that show this chart."""
    for other in chart.part.package.iter_parts():
        for rId, rel in other.rels.items():
            if not rel.is_external and rel.target_part is chart.part:
                for frame in other._element.iter(qn("p:graphicFrame")):
                    if any(n.get("{%s}id" % _R) == rId for n in frame.iter(qn("c:chart"))):
                        yield frame.find(qn("p:nvGraphicFramePr") + "/" + qn("p:cNvPr"))


def _skill_negative(point, values):
    """A dPt that _paint_negatives surely wrote: accent4 without tints, not inverted, on a value that was negative."""
    colour = point.find(qn("c:spPr") + "/" + qn("a:solidFill") + "/" + qn("a:schemeClr"))
    flag = point.find(qn("c:invertIfNegative"))
    index = int(point.find(qn("c:idx")).get("val"))
    return colour is not None and colour.get("val") == "accent4" and not len(colour) and flag is not None \
        and flag.get("val") == "0" and index < len(values) and values[index] is not None and values[index] < 0


def update_chart(chart, categories, series):
    """New data in an existing native chart: colours (also of single points), labels, axes and number formats stay;
    negative bars are painted. Refuses, before changing anything, every chart or data workbook it could not rewrite
    without loss; if writing fails, the chart is left as it was."""
    why = _why_not_update(chart)
    if why:
        raise ValueError(f"this chart cannot be updated safely: {why}. Edit its data in PowerPoint, or add a new chart")
    categories = list(categories)
    names = [one.name for plot in chart.plots for one in plot.series]
    if sorted(names) != sorted(series):
        raise ValueError(f"the chart has the series {names}, you gave {list(series)}: pass all of them, with the same "
                         "names (replacing would silently drop or rename one)")
    series = {name: list(series[name]) for name in names}      # replaced by position: keep the chart's order
    if not categories or any(len(values) != len(categories) for values in series.values()):
        raise ValueError("every series needs one value per category")
    if any(v is not None and (isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v))
           for values in series.values() for v in values):
        raise ValueError("values must be numbers, or None for a gap")
    workbook = chart.part.chart_workbook.xlsx_part
    before = copy.deepcopy(chart._chartSpace), None if workbook is None else workbook.blob
    try:
        _rewrite_chart(chart, categories, series)
    except Exception:
        chart._chartSpace[:] = list(before[0])
        if workbook is not None:
            workbook._blob = before[1]
        raise
    return chart


def _rewrite_chart(chart, categories, series):
    title = chart.chart_title.text_frame.text if chart.has_title and chart.chart_title.has_text_frame else None
    plot = chart.plots[0]
    old_categories = list(plot.categories)
    old = _description(None, old_categories, {s.name: list(s.values) for s in plot.series})[len("Grafico. "):]
    formats = [s._element.findtext(qn("c:val") + "//" + qn("c:formatCode")) or "General" for s in plot.series]
    bars = plot._element.tag == qn("c:barChart")
    painted, by_hand = False, False
    for one in plot.series:
        values = list(one.values)
        for point in one._element.findall(qn("c:dPt")):
            if bars and _skill_negative(point, values):
                one._element.remove(point)
                painted = True
            else:
                by_hand = True
    data = CategoryChartData(number_format=formats[0])
    data.categories = categories
    for (name, values), code in zip(series.items(), formats):
        data.add_series(name, values, number_format=code)
    chart.replace_data(data)
    if bars and (painted or any(v is not None and v < 0 for vs in series.values() for v in vs)):
        _paint_negatives(chart, "ACCENT_4", keep=True)
        chart.category_axis.tick_label_position = XL_TICK_LABEL_POSITION.LOW
    if by_hand and [str(c) for c in categories] != old_categories:
        print("note: some points are coloured or set by hand: they stay at the same position, check they still mark "
              "the right category", file=sys.stderr)
    new = _description(None, categories, series)[len("Grafico. "):]
    for props in _chart_props(chart):
        descr = props.get("descr") or ""
        if descr.startswith("Grafico. ") and descr.endswith(old):      # written by add_bar_chart or chart_slide
            props.set("descr", descr[:len(descr) - len(old)] + new)
        elif descr:
            print(f"note: check the alternative text of the chart, it was not rewritten: {descr!r}", file=sys.stderr)


def _inherited_props(slide, holder):
    """rPr with the size, colour and font a footer placeholder inherits from its layout or master."""
    master = slide.slide_layout.slide_master
    kind = holder.element.ph.get("type")
    level = qn("a:lstStyle") + "/" + qn("a:lvl1pPr") + "/" + qn("a:defRPr")
    sources = [holder._element.find(qn("p:txBody") + "/" + level)]
    sources += [s._element.find(qn("p:txBody") + "/" + level) for s in master.placeholders
                if s.element.ph.get("type") == kind]
    sources.append(master.element.find(qn("p:txStyles") + "/" + qn("p:otherStyle") + "/" + qn("a:lvl1pPr") + "/"
                                       + qn("a:defRPr")))
    sources = [s for s in sources if s is not None]
    size = next((s.get("sz") for s in sources if s.get("sz")), "1100")
    props = parse_xml(f'<a:rPr {nsdecls("a")} lang="it-IT" sz="{size}"/>')
    fill = next((f for s in sources for f in [s.find(qn("a:solidFill"))] if f is not None), None)
    if fill is not None:
        props.append(copy.deepcopy(fill))
    face = next((f for s in sources for f in [s.find(qn("a:latin"))] if f is not None), None)
    props.append(copy.deepcopy(face) if face is not None
                 else parse_xml(f'<a:latin {nsdecls("a")} typeface="+mn-lt"/>'))
    return props


def add_footer(prs, slide, text=None, number=True):
    """Footer and slide number placeholders of the slide's layout (python-pptx does not copy them)."""
    wanted = {"sldNum": number, "ftr": bool(text)}
    present = {s.placeholder_format.idx for s in slide.placeholders}
    for holder in slide.slide_layout.placeholders:
        ph = holder.element.ph
        kind = ph.get("type")
        if not wanted.get(kind) or ph.idx in present:
            continue
        shape_id = max(int(v) for v in slide.shapes._spTree.xpath(".//p:cNvPr/@id")) + 1
        inner = ('<a:fld id="{B6F15528-21DE-4FAA-801E-634DDDAF4B2B}" type="slidenum"><a:rPr lang="it-IT"/>'
                 f'<a:t>{list(prs.slides).index(slide) + 1}</a:t></a:fld>') if kind == "sldNum" else "<a:r><a:t/></a:r>"
        element = parse_xml(
            f'<p:sp {nsdecls("p", "a", "r")}><p:nvSpPr><p:cNvPr id="{shape_id}" name="{kind} {shape_id}"/><p:cNvSpPr>'
            f'<a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr><p:ph type="{kind}" sz="quarter" idx="{ph.idx}"/></p:nvPr>'
            f'</p:nvSpPr><p:spPr/><p:txBody><a:bodyPr/><a:lstStyle/><a:p>{inner}</a:p></p:txBody></p:sp>')
        if kind == "ftr":
            room = int(Emu(holder.width).inches * 72 / (11 * 0.47)) if holder.width else len(text)
            short = text if len(text) <= room else text[:room - 1].rsplit(" ", 1)[0].rstrip(" ·,;:-") + "…"
            element.find(".//" + qn("a:t")).text = short
        # LibreOffice does not inherit these from the layout: write them on the run
        props = _inherited_props(slide, holder)
        node = element.find(".//" + qn("a:t")).getparent()
        old = node.find(qn("a:rPr"))
        if old is not None:
            node.remove(old)
        node.insert(0, props)
        slide.shapes._spTree.insert_element_before(element, "p:extLst")


def _find_layout(prs, layout):
    layouts = list(prs.slide_layouts)
    if isinstance(layout, int):
        return layouts[layout]
    if layout is None:                                   # "title and content" of this deck, however it is named
        for one in layouts:
            if one._element.get("type") == "obj":
                return one
        layout = layouts[1].name
    for test in (lambda n: n == layout.lower(), lambda n: layout.lower() in n):
        for one in layouts:
            if test(one.name.lower()):
                return one
    raise ValueError(f"no layout {layout!r}; this deck has: {', '.join(one.name for one in layouts)}")


def _common_transition(slides):
    """The transition most slides of the deck share (at least half), else None. Ones with a sound are not copied."""
    found = {}
    for slide in slides:
        for child in slide._element:
            is_transition = child.tag == qn("p:transition") or child.tag.endswith("}AlternateContent") \
                and child.find(".//" + qn("p:transition")) is not None
            if is_transition and not any(k.startswith("{%s}" % _R) for n in child.iter() for k in n.attrib):
                found.setdefault(etree.tostring(child), []).append(child)
    best = max(found.values(), key=len, default=[])
    return best[0] if best and len(best) * 2 >= len(slides) else None


def _number_slides(prs):
    """python-pptx names a new slide part slide<count+1>: keep the listed slides numbered 1..count, and move any other
    part off those names, so that the name is always free."""
    listed = [prs.part.related_part(s.rId) for s in prs.slides._sldIdLst]
    for number, part in enumerate(prs.part.package.iter_parts()):
        if part not in listed and re.fullmatch(r"(?i)/ppt/slides/slide\d+\.xml", str(part.partname)):
            part.partname = PackURI(f"/ppt/slides/orphan{number}.xml")
    prs.part.rename_slide_parts([s.rId for s in prs.slides._sldIdLst])
    # python-pptx remembers each relationship's target name from the first save: forget it, or a renamed part is
    # written under one name and pointed to with another
    package = prs.part.package
    for rels in [package._rels, *(part.rels for part in package.iter_parts())]:
        for rel in rels.values():
            rel.__dict__.pop("target_ref", None)
            rel.__dict__.pop("target_partname", None)


def _new_slide(prs, layout):
    _number_slides(prs)
    return prs.slides.add_slide(layout)


def _whole(function):
    """A function that adds a slide adds all of it or none: if it fails, the half-made slide is removed."""
    @functools.wraps(function)
    def wrapper(prs, *args, **kwargs):
        before = len(prs.slides)
        try:
            return function(prs, *args, **kwargs)
        except Exception:
            while len(prs.slides) > before:
                delete_slide(prs, len(prs.slides) - 1)
            raise
    return wrapper


@_whole
def add_slide(prs, title, content=None, layout=None, after=None, notes=None):
    """New slide with the deck's OWN layouts. `layout` is a name (or part of it) or an index; `content` is a list for
    the body, or {placeholder idx: text or list}. Unused placeholders are removed; footer and number follow the other
    slides. `after` is the 0-based index of the slide it goes after."""
    existing = list(prs.slides)
    footer, numbered = None, False
    for other in existing:
        for shape in other.placeholders:
            kind = shape.element.ph.get("type")
            if kind == "ftr":
                footer = shape.text_frame.text
            numbered = numbered or kind == "sldNum"
    transition = _common_transition(existing)
    slide = _new_slide(prs, _find_layout(prs, layout))
    if slide.shapes.title is None and title:
        raise ValueError("this layout has no title placeholder: pick another layout")
    if title:
        slide.shapes.title.text = title
    holders = {s.placeholder_format.idx: s for s in slide.placeholders}
    if content is not None and not isinstance(content, dict):
        body = [i for i in sorted(holders) if i != 0]
        if not body:
            raise ValueError("this layout has no body placeholder: pick another layout")
        content = {body[0]: content}
    for idx, value in (content or {}).items():
        set_text(holders[idx], value)
    for shape in list(slide.placeholders):
        if shape.has_text_frame and not shape.text_frame.text:
            shape._element.getparent().remove(shape._element)
    if numbered or footer:
        add_footer(prs, slide, footer, numbered)
    if transition is not None:
        # serialised and parsed again: the clone keeps every namespace prefix it names, also in attribute values
        slide._element.append(parse_xml(etree.tostring(transition)))
    if notes:
        set_notes(slide, notes)
    if after is not None:
        move_slide(prs, len(prs.slides) - 1, after + 1)
    return slide


def set_notes(slide, text):
    """Speaker notes."""
    slide.notes_slide.notes_text_frame.text = text


_SHAPES = {qn(t) for t in ("p:sp", "p:pic", "p:cxnSp", "p:grpSp", "p:graphicFrame", "p:nvGrpSpPr", "p:grpSpPr",
                           "p:extLst")}
_COPIED_RELS = ("slideLayout", "notesSlide", "image", "hdphoto", "hyperlink", "slide")
_MEDIA = ("videoFile", "audioFile", "audioCd", "wavAudioFile", "quickTimeFile", "media")


def _local(node):
    return node.tag.split("}")[-1] if isinstance(node.tag, str) else ""


def _cannot_copy(slide):
    """What on this slide is outside the closed list of things duplicate_slide can copy."""
    why = {f"relationship '{rel.reltype.rsplit('/', 1)[-1]}'" for rel in slide.part.rels.values()
           if rel.reltype.rsplit("/", 1)[-1] not in _COPIED_RELS}
    root = slide._element

    def shapes(group):
        for child in group:
            if child.tag not in _SHAPES:
                why.add(f"element '{_local(child)}'")
            elif child.tag == qn("p:grpSp"):
                shapes(child)
            elif child.tag == qn("p:graphicFrame"):
                data = child.find(qn("a:graphic") + "/" + qn("a:graphicData"))
                uri = data.get("uri", "") if data is not None else ""
                if not uri.endswith("/table"):
                    why.add("SmartArt" if uri.endswith("/diagram") else f"{uri.rsplit('/', 1)[-1] or 'unknown'} object")
            elif any(_local(node) in _MEDIA for node in child.iter()):
                why.add("audio or video")

    shapes(slide.shapes._spTree)
    if any(_local(node) == "AlternateContent" for node in root.cSld.iter()):
        why.add("AlternateContent (equation, ink, 3D model, newer chart)")
    why |= {f"element '{_local(c)}'" for c in root.cSld if c.tag not in (qn("p:bg"), qn("p:spTree"), qn("p:extLst"))}
    ids = set(root.cSld.xpath(".//p:cNvPr/@id"))
    for child in root:
        name = _local(child)
        if name == "AlternateContent":       # PowerPoint wraps newer transitions like this
            inside = [_local(n) for branch in child for n in branch]
            if not inside or set(inside) != {"transition"}:
                why.add("AlternateContent outside the shapes")
        elif name == "timing":
            linked = any(k.startswith("{%s}" % _R) for n in child.iter() for k in n.attrib)
            if linked or any(n.get("spid") not in ids for n in child.iter() if n.get("spid") is not None):
                why.add("animation that refers to something else")
        elif name not in ("cSld", "clrMapOvr", "transition", "extLst"):
            why.add(f"element '{name}'")
    if slide.has_notes_slide:
        notes = slide.notes_slide
        if any(rel.reltype.rsplit("/", 1)[-1] not in ("notesMaster", "slide") for rel in notes.part.rels.values()) \
                or any(c.tag not in (qn("p:nvGrpSpPr"), qn("p:grpSpPr"), qn("p:extLst"))
                       and c.find(".//" + qn("p:ph")) is None for c in notes.shapes._spTree):
            why.add("speaker notes with links or extra shapes")
    return sorted(why)


def duplicate_slide(prs, index):
    """Append a copy of slide `index`: text, shapes, pictures, tables, connectors and groups of these, layout,
    background, links, transition, animations of its own shapes, speaker notes. Anything else (charts, SmartArt,
    embedded objects, media, comments, AlternateContent, unknown relationships) is refused before the deck changes."""
    src = prs.slides[index]
    why = _cannot_copy(src)
    if why:
        raise ValueError(f"slide {index + 1} cannot be copied reliably ({', '.join(why)}): duplicate it in PowerPoint, "
                         "or rebuild it with add_slide and the helpers (add_bar_chart, add_table, ...)")
    dst = _new_slide(prs, src.slide_layout)
    mapping = {}
    for rel in src.part.rels.values():
        if rel.reltype.endswith("/notesSlide") or rel.reltype.endswith("/slideLayout"):
            continue
        if rel.is_external:
            mapping[rel.rId] = dst.part.rels.get_or_add_ext_rel(rel.reltype, rel.target_ref)
        else:
            mapping[rel.rId] = dst.part.rels.get_or_add(rel.reltype, rel.target_part)

    def adopt(element):
        """Deep copy of `element` pointing at the new slide's relationships."""
        element = copy.deepcopy(element)
        for node in element.iter():
            for attr, value in list(node.attrib.items()):
                if attr.startswith("{%s}" % _R) and value in mapping:
                    node.set(attr, mapping[value])
        return element

    # the copy IS the source XML (attributes, colour mapping, namespaces, transition, animations: shape ids are unchanged)
    xml = adopt(src._element)
    for extra in xml.findall(qn("p:extLst")):              # holds the identity of the original slide
        xml.remove(extra)
    part = dst.part
    part._element = xml
    part.__dict__.pop("slide", None)                       # python-pptx cached the proxy of the empty slide
    dst = part.slide
    if src.has_notes_slide and src.notes_slide.notes_text_frame is not None:
        target = dst.notes_slide.notes_text_frame
        body = target._txBody
        body.getparent().replace(body, copy.deepcopy(src.notes_slide.notes_text_frame._txBody))
    return dst


def _forget_titles(package):
    """docProps/app.xml lists the slide titles and the thumbnail pictures the old first slide: drop both, or old
    content stays in the file."""
    for rId, rel in list(package._rels.items()):
        if rel.reltype.endswith("/thumbnail"):
            package.drop_rel(rId)
    for part in package.iter_parts():
        if str(part.partname).lower() != "/docprops/app.xml":
            continue
        root = etree.fromstring(part.blob)
        old = [n for n in root if _local(n) in ("TitlesOfParts", "HeadingPairs")]
        if old:
            for node in old:
                root.remove(node)
            part._blob = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def delete_slide(prs, index):
    """Remove slide `index`. Links that jump to it are removed first (a linked slide would stay inside the file with
    all its text); any other kind of reference to it is refused."""
    ids = prs.slides._sldIdLst
    slide_id = list(ids)[index]
    target = prs.slides[index].part
    for number, slide in enumerate(prs.slides, start=1):       # a zoom names its target by slide id, not by a link
        if slide.part is not target and any(_local(n).endswith("ZmObj") and n.get("sldId") == str(slide_id.id)
                                            for n in slide._element.iter()):
            raise ValueError(f"slide {index + 1} is the target of a slide zoom on slide {number}: remove the zoom in "
                             "PowerPoint first")
    own = {target} | {rel.target_part for rel in target.rels.values()
                      if not rel.is_external and rel.reltype.endswith("/notesSlide")}
    links = []
    for part in list(prs.part.package.iter_parts()):
        if part in own or part is prs.part:
            continue
        for rId, rel in list(part.rels.items()):
            if rel.is_external or rel.target_part is not target:
                continue
            users = [node for node in part._element.iter()
                     if any(k.startswith("{%s}" % _R) and v == rId for k, v in node.attrib.items())]
            if any(node.tag not in (qn("a:hlinkClick"), qn("a:hlinkHover"), qn("a:hlinkMouseOver")) for node in users):
                raise ValueError(f"slide {index + 1} is used by {part.partname}: remove that reference in PowerPoint")
            links.append((part, rId, users))
    for part, rId, users in links:
        for node in users:
            node.getparent().remove(node)
        part.rels.pop(rId)
    root = prs.part._element
    for node in root.xpath(".//p:custShow/p:sldLst/p:sld"):
        if node.get("{%s}id" % _R) == slide_id.rId:
            node.getparent().remove(node)
    for node in list(root.iter("{%s}sldId" % _P14)):     # sections list slides by their id
        if node.get("id") == str(slide_id.id):
            node.getparent().remove(node)
    prs.part.rels.pop(slide_id.rId)
    ids.remove(slide_id)
    _number_slides(prs)
    _forget_titles(prs.part.package)


def move_slide(prs, old_index, new_index):
    """Reorder: the slide at `old_index` ends up at `new_index`."""
    ids = prs.slides._sldIdLst
    items = list(ids)
    element = items[old_index]
    ids.remove(element)
    ids.insert(new_index, element)
