"""python-docx has no API for these common needs; each helper adds the missing WordprocessingML.

Use from a script:  sys.path.insert(0, "<this folder>"); from helpers import *
Needs python-docx >= 1.2 (comments come from the library itself: doc.add_comment).
"""
import copy
import datetime
import io
import os
import re
import zipfile

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

__all__ = [
    "open_template", "a4", "portrait", "landscape", "set_base_font", "set_language", "add_field", "add_page_number_footer", "add_toc",
    "update_fields_on_open", "add_hyperlink", "shade_cell", "repeat_header", "add_table", "add_image", "page_break",
    "color", "THEMES", "theme", "contrast", "new_document", "apply_theme", "save", "style", "para", "heading", "bullets",
    "numbered", "cover", "title_block", "facts_table", "callout", "caption", "signature_block", "letter", "add_header",
    "num", "euro", "date_it", "replace_text", "set_text", "bar_chart", "update_chart",
]

# name: primary, accent, light, text, muted, negative, positive
THEMES = {
    name: dict(zip(("primary", "accent", "light", "text", "muted", "negative", "positive"), values.split()))
    for name, values in {
        "istituzionale": "1F3A5F C2701C EEF2F7 1F2933 5B6770 B5473C 2E7D5B",
        "verde": "2D5F3F B7791F EEF4EE 1F2A24 5A675F B5473C 2D7A5F",
        "grafite": "2B2F36 0F766E F1F3F4 22262B 5F666E B5473C 2E7D5B",
        "bordeaux": "6B2737 9A6B1F F7F0F1 2B2023 6B5C60 A63D2F 2E7D5B",
    }.items()
}
RULE = "D5DAE0"  # hairline between table rows
FONT = "Calibri"  # LibreOffice substitutes the metric-compatible Carlito


def open_template(path):
    """Document from a .dotx: python-docx refuses the template content type, so declare it a document (in memory)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(path) as src, zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            data = src.read(item)
            if item.filename == "[Content_Types].xml":
                data = data.replace(b"wordprocessingml.template.main", b"wordprocessingml.document.main")
            dst.writestr(item, data)
    return Document(buf)


def a4(doc, margin_mm=25):
    """A4 portrait with equal margins on every section (python-docx starts from US Letter)."""
    for s in doc.sections:
        s.orientation = WD_ORIENT.PORTRAIT
        s.page_width, s.page_height = Mm(210), Mm(297)
        s.left_margin = s.right_margin = s.top_margin = s.bottom_margin = Mm(margin_mm)


def portrait(section):
    """Turn a section back to portrait (a new section copies the previous one's orientation)."""
    section.orientation = WD_ORIENT.PORTRAIT
    w, h = section.page_width or Mm(215.9), section.page_height or Mm(279.4)
    section.page_width, section.page_height = min(w, h), max(w, h)


def landscape(section):
    """Turn one section to landscape: swap the page size as well as the orientation flag."""
    section.orientation = WD_ORIENT.LANDSCAPE
    w, h = section.page_width or Mm(215.9), section.page_height or Mm(279.4)
    section.page_width, section.page_height = w, h
    if w < h:
        section.page_width, section.page_height = h, w


def set_base_font(doc, name="Calibri", size_pt=11):
    """Body font for the Normal style, including the East Asian and complex-script slots Word reads."""
    style = doc.styles["Normal"]
    style.font.name = name
    style.font.size = Pt(size_pt)
    fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
    for slot in ("w:eastAsia", "w:cs"):
        fonts.set(qn(slot), name)


def set_language(doc, tag="it-IT"):
    """Proofing language for the whole document (spell check and hyphenation follow it)."""
    defaults = doc.styles.element.xpath("w:docDefaults/w:rPrDefault/w:rPr")
    rpr = defaults[0] if defaults else doc.styles.element.get_or_add_docDefaults().get_or_add_rPrDefault().get_or_add_rPr()
    lang = rpr.find(qn("w:lang"))
    if lang is None:
        lang = OxmlElement("w:lang")
        rpr.append(lang)
    for slot in ("w:val", "w:eastAsia", "w:bidi"):
        lang.set(qn(slot), tag)


def add_field(paragraph, instruction, placeholder="1"):
    """Insert a Word field (PAGE, NUMPAGES, DATE, TOC ...). `placeholder` is what shows until Word updates it."""
    def mark(kind):
        run = paragraph.add_run()
        char = OxmlElement("w:fldChar")
        char.set(qn("w:fldCharType"), kind)
        run._r.append(char)

    mark("begin")
    run = paragraph.add_run()
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" {instruction} "
    run._r.append(instr)
    mark("separate")
    paragraph.add_run(placeholder)
    mark("end")


def add_page_number_footer(section, prefix="Pagina "):
    """Centered 'Pagina X di Y' in the section footer (unlinks it from the previous section's footer)."""
    footer = section.footer
    footer.is_linked_to_previous = False
    p = footer.paragraphs[0]
    p.text = ""
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run(prefix)
    add_field(p, "PAGE")
    p.add_run(" di ")
    add_field(p, "NUMPAGES")


def add_toc(doc, levels="1-3", hint="Indice da aggiornare: clic destro, Aggiorna campo.", title=None, own_page=None):
    """Table of contents field built from Heading styles. Word fills it in when fields are updated.
    `title` (e.g. "Sommario") is not a heading, so it does not list itself; with a title, save() puts the text that
    follows on a new page unless own_page=False."""
    if title:
        style(doc, "Z1 TOC Title")
        doc.add_paragraph(title, style="Z1 TOC Title")
    p = doc.add_paragraph()
    add_field(p, f'TOC \\o "{levels}" \\h \\z \\u', placeholder=hint)
    if own_page or (own_page is None and title):
        _state(doc).setdefault("break_after", []).append(p._p)
    return p


def update_fields_on_open(doc):
    """Ask Word to refresh fields (TOC, page counts) when the file is opened; Word shows a one-time prompt."""
    settings = doc.settings.element
    if settings.find(qn("w:updateFields")) is None:
        el = OxmlElement("w:updateFields")
        el.set(qn("w:val"), "true")
        settings.append(el)


def add_hyperlink(paragraph, url, text):
    """External link with the usual blue underline (the default template has no Hyperlink character style)."""
    rid = paragraph.part.relate_to(
        url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), rid)
    run = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "0563C1")
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    rpr.extend([color, underline])
    run.append(rpr)
    t = OxmlElement("w:t")
    t.text = text
    t.set(qn("xml:space"), "preserve")
    run.append(t)
    link.append(run)
    paragraph._p.append(link)
    return link


def shade_cell(cell, fill_hex):
    """Background colour of a table cell, e.g. 'D9E2F3'."""
    tc_pr = cell._tc.get_or_add_tcPr()
    for old in tc_pr.findall(qn("w:shd")):
        tc_pr.remove(old)
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill_hex)
    tc_pr.append(shd)


def repeat_header(row):
    """Mark a table row as the header that repeats on every page."""
    tr_pr = row._tr.get_or_add_trPr()
    if tr_pr.find(qn("w:tblHeader")) is None:
        el = OxmlElement("w:tblHeader")
        el.set(qn("w:val"), "true")
        tr_pr.append(el)


def add_table(doc, header, rows, widths_mm=None, style="Table Grid", header_fill=None, align_right=None,
              total=None, caption=None):
    """Data table with a repeating header row that never splits a row. Numeric columns are right-aligned
    (`align_right` overrides), a last row starting with "Totale"/"Total" is highlighted (`total` overrides).
    With a theme (new_document) it gets the themed look; otherwise it follows the document's own table style."""
    t = _state(doc).get("theme")
    rows = [["" if v is None else str(v) for v in r] for r in rows]
    wrong = [i for i, r in enumerate(rows) if len(r) != len(header)]
    if wrong:
        raise ValueError(f"row {wrong[0]} has {len(rows[wrong[0]])} values, the header has {len(header)}")
    if caption:
        fmt = _caption(doc, caption, "Tabella").paragraph_format
        fmt.keep_with_next, fmt.space_after = True, Pt(3)
    if align_right is None:
        align_right = [i for i in range(len(header)) if rows and any(r[i].strip() for r in rows)
                       and all(_NUMBER.fullmatch(r[i].strip()) for r in rows if r[i].strip())]
    if total is None:
        total = bool(rows) and bool(re.match(r"\s*(totale|total)\b", rows[-1][0], re.I))
    if len(rows) <= 10 and doc.paragraphs and len(doc.paragraphs[-1].text) <= 200:
        doc.paragraphs[-1].paragraph_format.keep_with_next = True  # the lead-in sentence follows its table
    table = doc.add_table(rows=1, cols=len(header))
    if t is None:
        own = doc.tables[0].style if len(doc.tables) > 1 else None
        try:
            table.style = own if own is not None else style
        except KeyError:
            _borders(table, "A6A6A6", inside_v=True)
        header_fill = header_fill or (None if own is not None else "D9E2F3")
    else:
        header_fill = header_fill or t["primary"]
        _borders(table, RULE)
    _cell_margins(table)
    for row in [header] + rows:
        cells = table.rows[0].cells if row is header else table.add_row().cells
        for cell, value in zip(cells, row):
            cell.text = str(value)
    for r, row in enumerate(table.rows):
        _cant_split(row)
        for i, cell in enumerate(row.cells):
            p = cell.paragraphs[0]
            _tight(p)
            if i in align_right:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            if r == 0 or (total and r == len(table.rows) - 1):
                for run in p.runs:
                    run.bold = True
            if r == 0 and header_fill:
                shade_cell(cell, header_fill)
                for run in p.runs:
                    if t is not None:
                        color(run, "FFFFFF" if contrast(header_fill, "FFFFFF") >= 4.5 else t["text"])
            if total and r == len(table.rows) - 1 and t is not None:
                shade_cell(cell, t["light"])
                _cell_border(cell, "top", t["primary"], 12)
    repeat_header(table.rows[0])
    _widths(doc, table, widths_mm or _auto_widths(doc, [header] + rows))
    # short tables stay on one page; long ones only keep the header with the first row
    _keep(table, len(table.rows) - 1 if len(table.rows) <= 10 else 1)
    _state(doc).setdefault("tables", []).append(table._tbl)
    return table


def add_image(doc, path, width_mm, alt, align=WD_ALIGN_PARAGRAPH.CENTER, caption=None):
    """Picture in its own paragraph, with alt text (screen readers and the --check in describe.py need it)."""
    p = doc.add_paragraph()
    p.alignment = align
    shape = p.add_run().add_picture(str(path), width=Mm(width_mm))
    shape._inline.docPr.set("descr", alt)
    if caption:
        p.paragraph_format.keep_with_next = True
        _caption(doc, caption, "Figura")
    return p


def page_break(doc):
    """Hard page break in its own paragraph; prefer 'page break before' on a heading style when possible."""
    from docx.enum.text import WD_BREAK
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def color(run, hex_rgb):
    """Run font colour from 'RRGGBB'."""
    run.font.color.rgb = RGBColor.from_string(hex_rgb.upper())


# ---------------------------------------------------------------- themes, styles, numbers

_NUMBER = re.compile(r"[+\-−]?\s?(€\s?)?\d[\d.\s]*(,\d+)?\s?(€|%|k€|M€)?")
_MONTHS = "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split()


def num(value, decimals=2):
    """1234.5 -> '1.234,50'."""
    return f"{value:,.{decimals}f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def euro(value, decimals=2):
    return f"{num(value, decimals)} €"


def date_it(day=None):
    day = day or datetime.date.today()
    return f"{day.day} {_MONTHS[day.month - 1]} {day.year}"


def contrast(a, b):
    """WCAG contrast ratio of two 'RRGGBB' colours."""
    def lum(h):
        c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def theme(name="istituzionale", brand=None):
    """Theme colours; `brand` ('RRGGBB') becomes primary, darkened until it is readable on white (see 'note')."""
    t = dict(THEMES[name], note="")
    if brand:
        value = brand.lstrip("#").upper()
        while contrast(value, "FFFFFF") < 4.5:
            value = "".join(f"{int(int(value[i:i + 2], 16) * 0.92):02X}" for i in (0, 2, 4))
        if value != brand.lstrip("#").upper():
            t["note"] = f"brand colour {brand} darkened to #{value} to keep text contrast at least 4.5:1"
        t["primary"] = value
        t["light"] = "".join(f"{round(255 - (255 - int(value[i:i + 2], 16)) * 0.07):02X}" for i in (0, 2, 4))
    return t


def _state(doc):
    """Per-document notes kept on the python-docx object until save()."""
    if not hasattr(doc, "_z1"):
        doc._z1 = {}
    return doc._z1


_ALIASES = {
    "list bullet": ("Puntoelenco", "Elenco puntato"), "list number": ("Numeroelenco", "Elenco numerato"),
    "title": ("Titolo",), "subtitle": ("Sottotitolo",), "caption": ("Didascalia",), "normal": ("Normale",),
    "heading 1": ("Titolo1", "Titolo 1"), "heading 2": ("Titolo2", "Titolo 2"), "heading 3": ("Titolo3", "Titolo 3"),
}


def _find_style(doc, name):
    wanted = [name, *_ALIASES.get(name.lower(), ())]
    keys = {w.lower() for w in wanted} | {w.lower().replace(" ", "") for w in wanted}
    found = [s for s in doc.styles if s.type == WD_STYLE_TYPE.PARAGRAPH
             and ((s.name or "").lower() in keys or (s.style_id or "").lower() in keys)]
    exact = [s for s in found if (s.name or "").lower() == name.lower()]
    return (exact or found or [None])[0]


def style(doc, name):
    """Paragraph style by UI name or id (also Italian ids), created when the document lacks it. Returns the style;
    pass the object, or its .name, to add_paragraph."""
    found = _find_style(doc, name)
    if found is not None:
        return found
    new = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
    normal = _find_style(doc, "Normal")
    if normal is not None and name.lower() != "normal":
        new.base_style = new.next_paragraph_style = normal
    key = name.lower()
    fmt = new.paragraph_format
    if key.startswith("heading "):
        level = int(key.split()[1])
        ppr = new.element.get_or_add_pPr()
        _put(ppr, _el("w:outlineLvl", val=level - 1), _PPR)
        fmt.keep_with_next, fmt.space_before, fmt.space_after = True, Pt(14), Pt(6)
        new.font.bold, new.font.size = True, Pt({1: 16, 2: 13}.get(level, 11.5))
    elif key in ("list bullet", "list number"):
        num_id = _new_num(doc, key == "list number")
        _set_num(new.element.get_or_add_pPr(), num_id)
    elif key == "title":
        new.font.size, new.font.bold = Pt(24), True
    elif key == "z1 toc title":
        fmt.keep_with_next, fmt.space_after = True, Pt(10)
        new.font.bold, new.font.size = True, Pt(16)
    elif key == "caption":
        new.font.size, new.font.italic = Pt(9), True
    return new


def para(doc, text="", name="Normal", **fmt):
    """Paragraph with a style that is guaranteed to exist; extra arguments go to paragraph_format."""
    found = style(doc, name)  # before adding: a failure must not leave an orphan paragraph
    p = doc.add_paragraph(text)
    p.style = found
    for key, value in fmt.items():
        setattr(p.paragraph_format, key, value)
    return p


def heading(doc, text, level=1):
    return para(doc, text, f"Heading {level}" if level else "Title")


def bullets(doc, items):
    return [para(doc, item, "List Bullet") for item in items]


def numbered(doc, items):
    """Numbered list that restarts at 1 on every call."""
    found = style(doc, "List Number")
    ids = found.element.xpath("./w:pPr/w:numPr/w:numId/@w:val")
    num_id = _restart_num(doc, ids[0]) if ids else _new_num(doc, True)
    out = [para(doc, item, "List Number") for item in items]
    for p in out:
        _set_num(p._p.get_or_add_pPr(), num_id)
    return out


def _numbering(doc):
    from docx.opc.constants import CONTENT_TYPE as CT, RELATIONSHIP_TYPE as RT
    from docx.opc.packuri import PackURI
    from docx.oxml import parse_xml
    from docx.oxml.ns import nsdecls
    from docx.parts.numbering import NumberingPart
    try:
        return doc.part.part_related_by(RT.NUMBERING).element
    except KeyError:
        part = NumberingPart(PackURI("/word/numbering.xml"), CT.WML_NUMBERING,
                             parse_xml(f"<w:numbering {nsdecls('w')}/>"), doc.part.package)
        doc.part.relate_to(part, RT.NUMBERING)
        return part.element


def _new_num(doc, ordered):
    root = _numbering(doc)
    aid = max([int(v) for v in root.xpath("./w:abstractNum/@w:abstractNumId")], default=-1) + 1
    abstract = _el("w:abstractNum", abstractNumId=aid)
    level = _el("w:lvl", ilvl=0)
    level.append(_el("w:start", val=1))
    level.append(_el("w:numFmt", val="decimal" if ordered else "bullet"))
    level.append(_el("w:lvlText", val="%1." if ordered else "•"))
    ppr = _el("w:pPr")
    ppr.append(_el("w:ind", left=567, hanging=357))
    level.append(ppr)
    abstract.append(level)
    first = root.find(qn("w:num"))
    if first is None:
        root.append(abstract)
    else:
        first.addprevious(abstract)
    return _add_num(root, aid)


def _add_num(root, abstract_id, restart=False):
    nid = max([int(v) for v in root.xpath("./w:num/@w:numId")], default=0) + 1
    node = _el("w:num", numId=nid)
    node.append(_el("w:abstractNumId", val=abstract_id))
    if restart:
        override = _el("w:lvlOverride", ilvl=0)
        override.append(_el("w:startOverride", val=1))
        node.append(override)
    root.append(node)
    return nid


def _restart_num(doc, num_id):
    root = _numbering(doc)
    abstract = root.xpath(f"./w:num[@w:numId='{int(num_id)}']/w:abstractNumId/@w:val")
    return _add_num(root, abstract[0], restart=True) if abstract else _new_num(doc, True)


def _set_num(ppr, num_id):
    numpr = ppr.get_or_add_numPr()
    numpr.get_or_add_ilvl().val = 0
    numpr.get_or_add_numId().val = int(num_id)


# ---------------------------------------------------------------- low-level XML

_PPR = ("pStyle keepNext keepLines pageBreakBefore framePr widowControl numPr suppressLineNumbers pBdr shd tabs "
        "suppressAutoHyphens kinsoku wordWrap overflowPunct topLinePunct autoSpaceDE autoSpaceDN bidi adjustRightInd "
        "snapToGrid spacing ind contextualSpacing mirrorIndents suppressOverlap jc textDirection textAlignment "
        "textboxTightWrap outlineLvl divId cnfStyle rPr sectPr pPrChange").split()
_TBLPR = ("tblStyle tblpPr tblOverlap bidiVisual tblStyleRowBandSize tblStyleColBandSize tblW jc tblCellSpacing tblInd "
          "tblBorders shd tblLayout tblCellMar tblLook tblCaption tblDescription").split()
_TCPR = "cnfStyle tcW gridSpan hMerge vMerge tcBorders shd noWrap tcMar textDirection tcFitText vAlign hideMark".split()


def _el(tag, **attrs):
    el = OxmlElement(tag)
    for key, value in attrs.items():
        el.set(qn("w:" + key), str(value))
    return el


def _put(parent, child, order):
    """Replace/insert `child` at the position the schema wants (Word rejects elements out of order)."""
    for old in parent.findall(child.tag):
        parent.remove(old)
    later = {qn("w:" + n) for n in order[order.index(child.tag.split("}")[1]) + 1:]}
    for i, existing in enumerate(parent):
        if existing.tag in later:
            parent.insert(i, child)
            return child
    parent.append(child)
    return child


def _line(tag, hex_rgb, size=4, space=0):
    return _el(tag, val="single", sz=size, space=space, color=hex_rgb) if hex_rgb else _el(tag, val="nil")


def _borders(table, hex_rgb, inside_v=False):
    """Horizontal hairlines only (no box, no vertical rules) unless inside_v."""
    node = _el("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        on = side in ("top", "bottom", "insideH") or (inside_v and hex_rgb)
        node.append(_line("w:" + side, hex_rgb if on else None))
    _put(table._tbl.tblPr, node, _TBLPR)


def _cell_margins(table, top=60, side=110):
    node = _el("w:tblCellMar")
    for name, value in (("top", top), ("left", side), ("bottom", top), ("right", side)):
        node.append(_el("w:" + name, w=value, type="dxa"))
    _put(table._tbl.tblPr, node, _TBLPR)


def _cell_border(cell, side, hex_rgb, size=4):
    tcpr = cell._tc.get_or_add_tcPr()
    node = tcpr.find(qn("w:tcBorders"))
    if node is None:
        node = _put(tcpr, _el("w:tcBorders"), _TCPR)
    _put(node, _line("w:" + side, hex_rgb, size), ["top", "left", "bottom", "right"])


def _layout_table(table, title):
    """A table used for layout: tell Word (and describe.py) it has no header row."""
    pr = table._tbl.tblPr
    _put(pr, _el("w:tblLook", val="0000", firstRow="0", lastRow="0", firstColumn="0", lastColumn="0",
                 noHBand="1", noVBand="1"), _TBLPR)
    _put(pr, _el("w:tblCaption", val=title), _TBLPR)


def _cant_split(row):
    tr_pr = row._tr.get_or_add_trPr()
    if tr_pr.find(qn("w:cantSplit")) is None:
        tr_pr.append(_el("w:cantSplit"))


def _keep(table, rows):
    for row in list(table.rows)[:rows]:
        for cell in row.cells:
            for p in cell.paragraphs:
                p.paragraph_format.keep_with_next = True


def _tight(p):
    p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0


def _text_width_mm(doc):
    s = doc.sections[-1]
    left, right = (Mm(25.4) if m is None else m for m in (s.left_margin, s.right_margin))
    return ((s.page_width or Mm(215.9)) - left - right) / Mm(1)


def _auto_widths(doc, rows):
    """Columns in proportion to their longest text, never narrower than a short word."""
    weight = [min(max(max(len(str(r[i])) for r in rows), 7), 45) + 3 for i in range(len(rows[0]))]
    return [_text_width_mm(doc) * w / sum(weight) for w in weight]


def _widths(doc, table, widths_mm):
    table.autofit = False
    for col, width in zip(table._tbl.tblGrid.findall(qn("w:gridCol")), widths_mm):
        col.set(qn("w:w"), str(int(width / 25.4 * 1440)))
    for row in table.rows:
        for cell, width in zip(row.cells, widths_mm):
            cell.width = Mm(width)


def _paint(p, fill=None, borders=(), indent_pt=None):
    """Paragraph shading and borders; `borders` = [(side, colour, eighths_of_pt, padding_pt)]."""
    ppr = p._p.get_or_add_pPr()
    if borders:
        node = _el("w:pBdr")
        for side in ("top", "left", "bottom", "right"):
            for name, hex_rgb, size, space in borders:
                if name == side:
                    node.append(_line("w:" + side, hex_rgb, size, space))
        _put(ppr, node, _PPR)
    if fill:
        _put(ppr, _el("w:shd", val="clear", color="auto", fill=fill), _PPR)
    if indent_pt is not None:
        p.paragraph_format.left_indent = p.paragraph_format.right_indent = Pt(indent_pt)


# ---------------------------------------------------------------- document and building blocks

def _font(st, size=None, hex_rgb=None, bold=None, italic=False):
    st.font.name = FONT
    fonts = st.element.get_or_add_rPr().get_or_add_rFonts()
    for slot in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        fonts.set(qn(slot), FONT)
    for slot in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):  # these would win over the names
        fonts.attrib.pop(qn(slot), None)
    if size:
        st.font.size = Pt(size)
    if hex_rgb:
        st.font.color.rgb = RGBColor.from_string(hex_rgb)
    if bold is not None:
        st.font.bold = bold
    st.font.italic = italic


def apply_theme(doc, name="istituzionale", brand=None):
    """Restyle the document with a theme. For new documents: on a user's file or template, do not call it."""
    t = theme(name, brand)
    _state(doc)["theme"] = t
    specs = {  # style: size, colour, bold, space before, space after
        "Normal": (11, t["text"], None, 0, 6), "Title": (26, t["primary"], True, 0, 4),
        "Subtitle": (13, t["muted"], False, 0, 14), "Heading 1": (16, t["primary"], True, 18, 6),
        "Heading 2": (13, t["primary"], True, 12, 4), "Heading 3": (11.5, t["text"], True, 10, 3),
        "List Bullet": (None, None, None, 0, 3), "List Number": (None, None, None, 0, 3),
        "Caption": (9, t["muted"], False, 4, 10), "Z1 TOC Title": (16, t["primary"], True, 0, 10),
        "Header": (9, t["muted"], None, 0, 0), "Footer": (9, t["muted"], None, 0, 0),
    }
    for style_name, (size, rgb, bold, before, after) in specs.items():
        st = style(doc, style_name)
        _font(st, size, rgb, bold)
        fmt = st.paragraph_format
        fmt.space_before, fmt.space_after = Pt(before), Pt(after)
        rpr = st.element.get_or_add_rPr()
        for spacing in rpr.findall(qn("w:spacing")):  # the default template letter-spaces title and subtitle
            rpr.remove(spacing)
        if style_name.startswith(("Heading", "Title")):
            fmt.keep_with_next, fmt.line_spacing = True, 1.0
            ppr = st.element.get_or_add_pPr()
            for border in ppr.findall(qn("w:pBdr")):  # the default template underlines the title
                ppr.remove(border)
    style(doc, "Normal").paragraph_format.line_spacing = 1.1
    for level in (1, 2, 3):
        found = _find_style(doc, f"toc {level}")
        st = found or doc.styles.add_style(f"toc {level}", WD_STYLE_TYPE.PARAGRAPH, builtin=True)
        st.base_style = style(doc, "Normal")
        _font(st, 11 if level == 1 else 10.5, t["text"], level == 1)
        fmt = st.paragraph_format
        fmt.space_before, fmt.space_after = Pt(6 if level == 1 else 0), Pt(2)
        fmt.left_indent = Mm(5 * (level - 1))
        fmt.tab_stops.clear_all()
        fmt.tab_stops.add_tab_stop(Mm(_text_width_mm(doc)), alignment=2, leader=1)  # right, dots
    return t


def new_document(theme_name="istituzionale", brand=None, lang="it-IT", margin_mm=25):
    """A4 themed document. Build it with the helpers, then save(doc, path)."""
    doc = Document()
    a4(doc, margin_mm)
    set_language(doc, lang)
    set_base_font(doc, FONT, 11)
    apply_theme(doc, theme_name, brand)
    doc.core_properties.author = doc.core_properties.comments = ""
    for zoom in doc.settings.element.findall(qn("w:zoom")):
        zoom.set(qn("w:percent"), "100")  # the default template omits this required attribute
    return doc


def save(doc, path, overwrite=False):
    """Finishing touches that depend on what follows each block (space after tables, page breaks), then save.
    An existing file is left alone unless overwrite=True (only to rewrite your own output)."""
    if not overwrite and os.path.exists(path):
        raise FileExistsError(f"{path} already exists: choose a new name (overwrite=True only for your own output)")
    state = _state(doc)
    if state.get("cover"):  # sections added later copy "different first page": only the cover's page is bare
        for section in list(doc.sections)[1:]:
            section.different_first_page_header_footer = False
    for tbl in state.get("tables", []):
        nxt = tbl.getnext()
        if nxt is not None and nxt.tag == qn("w:p"):
            from docx.text.paragraph import Paragraph
            p = Paragraph(nxt, doc._body)
            own = p.paragraph_format.space_before
            if own is None and not (p.style is not None and p.style.name.startswith("Heading")):
                p.paragraph_format.space_before = Pt(10)
    for anchor in state.get("break_after", []):
        nxt = anchor.getnext()
        if nxt is None or nxt.tag == qn("w:sectPr"):
            continue
        if nxt.tag == qn("w:p"):
            _put(nxt.get_or_add_pPr(), _el("w:pageBreakBefore"), _PPR)
        else:
            p = OxmlElement("w:p")
            p.append(_el("w:r"))
            p[0].append(_el("w:br", type="page"))
            anchor.addnext(p)
    doc.save(str(path))
    return path


def add_header(doc, text, section=None):
    """Small right-aligned running header (the cover page, if any, stays clean)."""
    header = (section or doc.sections[0]).header
    header.is_linked_to_previous = False
    p = header.paragraphs[0]
    p.text = text
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    return p


def facts_table(doc, pairs, label_mm=45, title="Dati del documento"):
    """Label/value table without a header row (cover data, meeting details, references)."""
    t = _state(doc).get("theme") or THEMES["istituzionale"]
    table = doc.add_table(rows=0, cols=2)
    _layout_table(table, title)
    _borders(table, RULE)
    _cell_margins(table, 70)
    for label, value in (pairs.items() if isinstance(pairs, dict) else pairs):
        cells = table.add_row().cells
        cells[0].text, cells[1].text = str(label), "" if value is None else str(value)
        for cell in cells:
            _tight(cell.paragraphs[0])
        color(cells[0].paragraphs[0].runs[0], t["muted"])
        _cant_split(table.rows[-1])
    _widths(doc, table, [label_mm, _text_width_mm(doc) - label_mm])
    _keep(table, len(table.rows) - 1)
    _state(doc).setdefault("tables", []).append(table._tbl)
    return table


def title_block(doc, title, subtitle=None, meta=None):
    """Title at the top of the first page (reports and minutes without a cover)."""
    doc.core_properties.title = title
    heading(doc, title, 0)
    if subtitle:
        para(doc, subtitle, "Subtitle")
    if meta:
        facts_table(doc, meta)


def cover(doc, title, subtitle=None, organisation=None, data=None):
    """Cover page: coloured title block, data table, no header or page number. Call it first."""
    t = _state(doc).get("theme") or THEMES["istituzionale"]
    doc.core_properties.title = title
    section = doc.sections[0]
    section.different_first_page_header_footer = True
    _state(doc)["cover"] = True
    lines = [(organisation, "Normal", 12, False), (title, "Title", 30, True), (subtitle, "Subtitle", 14, False)]
    lines = [x for x in lines if x[0]]
    box = [(side, t["primary"], 24, pad) for side, pad in (("top", 24), ("left", 16), ("bottom", 24), ("right", 16))]
    made = []
    for text, name, size, bold in lines:
        p = para(doc, text, name, space_before=Pt(0), space_after=Pt(10), line_spacing=1.0)
        _paint(p, t["primary"], box, 20)
        for run in p.runs:
            color(run, "FFFFFF")
            run.font.size, run.bold = Pt(size), bold
        made.append(p)
    made[0].paragraph_format.space_before = Pt(60)
    made[-1].paragraph_format.space_after = Pt(0)
    if data:
        # the gap lives in this paragraph's spacing: a table cannot carry it
        made[-1].paragraph_format.space_after = Pt(230 if len(data) < 8 else 150)
        table = facts_table(doc, data, title="Dati di copertina")
        _state(doc).setdefault("break_after", []).append(table._tbl)
    else:
        _state(doc).setdefault("break_after", []).append(made[-1]._p)


def callout(doc, text, title=None):
    """Highlighted box (accent bar + light fill) for a key message. `text` is a string or a list of paragraphs."""
    t = _state(doc).get("theme") or THEMES["istituzionale"]
    items = ([title] if title else []) + ([text] if isinstance(text, str) else list(text))
    out = []
    for i, item in enumerate(items):
        p = para(doc, item, "Normal", space_before=Pt(10 if i == 0 else 0),
                 space_after=Pt(12 if i == len(items) - 1 else 4), keep_together=True,
                 keep_with_next=i < len(items) - 1)
        _paint(p, t["light"], [("left", t["accent"], 36, 10), ("top", t["light"], 4, 6),
                               ("bottom", t["light"], 4, 6), ("right", t["light"], 4, 6)], 16)
        if title and i == 0:
            for run in p.runs:
                run.bold = True
                color(run, t["primary"])
        out.append(p)
    return out


def _caption(doc, text, kind):
    number = sum(1 for i in doc.element.body.iter(qn("w:instrText")) if (i.text or "").split()[:2] == ["SEQ", kind]) + 1
    p = para(doc, f"{kind} ", "Caption")
    add_field(p, f"SEQ {kind} \\* ARABIC", str(number))
    p.add_run(f". {text}")
    return p


def caption(doc, text, kind="Figura"):
    """Numbered caption (SEQ field). Put it below a figure, above a table (or pass caption= to add_image/add_table)."""
    return _caption(doc, text, kind)


def signature_block(doc, parties, place_date="Luogo e data"):
    """Signature columns, one per party (a name, or (role, name)), kept on one page with the heading and the
    sentence that introduce them."""
    before = list(doc.paragraphs)
    for p in reversed(before[-4:]):
        p.paragraph_format.keep_with_next = True
        if p.style.name.startswith("Heading"):
            break
    t = _state(doc).get("theme") or THEMES["istituzionale"]
    table = doc.add_table(rows=3, cols=len(parties))
    _layout_table(table, "Firme")
    _borders(table, None)
    _cell_margins(table, 60, 160)
    for i, party in enumerate(parties):
        role, name = party if isinstance(party, (tuple, list)) else (party, "")
        cells = [row.cells[i] for row in table.rows]
        cells[0].text = role
        cells[0].paragraphs[0].runs[0].bold = True
        if name:
            cells[0].add_paragraph(name)
        cells[1].text = place_date or ""
        cells[2].text = "Firma"
        for cell in cells:
            for p in cell.paragraphs:
                _tight(p)
        for cell in cells[1:]:
            cell.paragraphs[0].paragraph_format.space_before = Pt(30)
            _cell_border(cell, "bottom", t["muted"], 6)
            color(cell.paragraphs[0].runs[0] if cell.paragraphs[0].runs else cell.paragraphs[0].add_run(), t["muted"])
    for row in table.rows:
        _cant_split(row)
    _keep(table, 2)
    _widths(doc, table, [_text_width_mm(doc) / len(parties)] * len(parties))
    _state(doc).setdefault("tables", []).append(table._tbl)
    return table


def letter(doc, sender, recipient, place_date, subject, body, signer, salutation=None,
           closing="Cordiali saluti", attachments=()):
    """Italian business letter: letterhead, recipient on the right, date, subject, text, signature. No cover, no TOC.
    `sender`, `recipient`, `signer` are lists of lines; `body` a list of paragraphs."""
    t = _state(doc).get("theme") or THEMES["istituzionale"]
    doc.core_properties.title = subject

    def block(lines, **fmt):
        fmt.setdefault("space_after", Pt(0))
        return [para(doc, line, "Normal", line_spacing=1.0, **fmt) for line in lines]

    head = block(sender)
    for i, p in enumerate(head):
        for run in p.runs:
            run.font.size = Pt(14 if i == 0 else 9)
            run.bold = i == 0
            color(run, t["primary"] if i == 0 else t["muted"])
    to = block(recipient, left_indent=Mm(_text_width_mm(doc) * 0.55))
    to[0].paragraph_format.space_before = Pt(36)
    block([place_date], space_before=Pt(24), space_after=Pt(18))
    subject_p = block([""], space_after=Pt(18))[0]
    subject_p.add_run(f"Oggetto: {subject}").bold = True
    if salutation:
        para(doc, salutation)
    texts = [para(doc, item) for item in body]
    if texts:
        texts[-1].paragraph_format.keep_with_next = True
    block([closing], space_before=Pt(12), keep_with_next=True)
    signed = block(signer, left_indent=Mm(_text_width_mm(doc) * 0.55), keep_with_next=True)
    signed[0].paragraph_format.space_before = Pt(36)
    signed[-1].paragraph_format.keep_with_next = False
    if attachments:
        signed[-1].paragraph_format.keep_with_next = True
        block([f"Allegati: {', '.join(attachments)}"], space_before=Pt(24))


# ---------------------------------------------------------------- editing existing documents

def _field_content(root):
    """w:t inside a field (code or result), also when it spans several paragraphs, as a TOC does."""
    inside, depth = set(), 0
    for el in root.iter(qn("w:fldChar"), qn("w:t"), qn("w:tab"), qn("w:br"), qn("w:cr")):
        if el.tag != qn("w:fldChar"):
            if depth:
                inside.add(el)
            continue
        kind = el.get(qn("w:fldCharType"))
        depth = max(depth + (kind == "begin") - (kind == "end"), 0)
    return inside


_BARRIERS = tuple(qn(n) for n in ("w:tab", "w:br", "w:cr", "w:noBreakHyphen", "w:softHyphen", "w:sym", "w:delText",
                                  "m:oMath"))
_REVISIONS = {qn(n) for n in ("w:ins", "w:del", "w:moveFrom", "w:moveTo")}


def _bound(element):
    """Inside a content control fed by a document property: Word reloads the old value on opening."""
    return any(a.tag == qn("w:sdt") and a.find(f"{qn('w:sdtPr')}/{qn('w:dataBinding')}") is not None
               for a in element.iterancestors())


def _text_nodes(paragraph_el, in_field=frozenset()):
    """w:t of one paragraph in reading order, as (node or None for a barrier, text, locked, shown). Equations, special
    hyphens, symbols, tabs and tracked revisions are barriers: a match never crosses or enters them."""
    out = []
    for el in paragraph_el.iter(qn("w:t"), *_BARRIERS):
        ancestors = list(el.iterancestors())
        if next(a for a in ancestors if a.tag == qn("w:p")) is not paragraph_el:
            continue  # text box: its own paragraph
        if el.tag == qn("w:t") and not any(a.tag in _REVISIONS for a in ancestors):
            locked = el in in_field or any(a.tag == qn("w:fldSimple") for a in ancestors) or _bound(el)
            out.append((el, el.text or "", locked, el.text or ""))
        elif el.tag != qn("w:tab") or el.getparent().tag == qn("w:r"):  # w:tab in w:tabs is a setting, not text
            out.append((None, "\x00", False, el.text or "" if el.tag == qn("w:t") else " "))
    return out


def attached(old, before, after):
    """True when a match of `old` between `before` and `after` is only a piece of a longer word or number."""
    if not old:
        return False
    head = old[0].isalnum() and before[-1:].isalnum() or old[0].isdigit() and re.search(r"\d[.,]$", before)
    tail = old[-1].isalnum() and after[:1].isalnum() or old[-1].isdigit() and re.match(r"[.,]\d", after)
    return bool(head or tail)


def occurrences(text, old, partial=False):
    """Start positions of `old` in `text`, skipping pieces of longer words or numbers unless partial."""
    at, out = text.find(old), []
    while old and at >= 0:
        if partial or not attached(old, text[:at], text[at + len(old):]):
            out.append(at)
        at = text.find(old, at + len(old))
    return out


def context(text, start, length, new=None):
    shown = text[start:start + length] + (f" -> {new}" if new is not None else "")
    return f"...{text[max(start - 30, 0):start]}[{shown}]{text[start + length:start + length + 30]}..."


def elsewhere(doc, old, skip=(), partial=False):
    """Where `old` still appears outside the paragraphs that can be edited: notes, comments, charts, diagrams,
    alternative text, link targets, document properties. `skip` = XML roots already handled."""
    from lxml import etree
    found = []
    for part in doc.part.package.iter_parts():
        name = str(part.partname).lstrip("/")
        for rel in part.rels.values():
            if rel.is_external and old in rel.target_ref:
                found.append(f"{name}: link target {rel.target_ref}")
        element = getattr(part, "_element", None)
        if element is None:
            if not name.lower().endswith(".xml") or "/glossary/" in name:
                continue
            element = etree.fromstring(part.blob, etree.XMLParser(resolve_entities=False, no_network=True))
        for el in element.iter("{*}docPr"):
            for key in ("descr", "title"):
                if occurrences(el.get(key) or "", old, partial):
                    found.append(f"{name}: alternative text")
        blocks = {}
        for el in element.iter("{*}t", "{*}v", "{*}title", "{*}subject", "{*}description", "{*}keywords"):
            if any(a in skip for a in (el, *el.iterancestors())):
                continue
            owner = next((a for a in el.iterancestors() if a.tag.endswith("}p")), el)
            blocks.setdefault(owner, []).append(el.text or "")
        for pieces in blocks.values():
            text = "".join(pieces)
            found += [f"{name}: {context(text, at, len(old))}" for at in occurrences(text, old, partial)]
    return found


def _write(t, text):
    """Put text in a w:t; line breaks and tabs become w:br and w:tab after it (Word shows a raw newline as a space)."""
    last = t
    for i, piece in enumerate(re.split(r"(\r\n|\n|\t)", text)):
        if i % 2:
            mark = t.makeelement(qn("w:tab" if piece == "\t" else "w:br"), {})
            last.addnext(mark)
            last = mark
            continue
        node = t
        if i:
            node = t.makeelement(t.tag, {})
            last.addnext(node)
            last = node
        node.text = piece
        node.set(qn("xml:space"), "preserve")


def _drop_breaks(element, in_field=frozenset()):
    """Tabs and line breaks are part of the text being rewritten (page breaks are not)."""
    for el in list(element.iter(qn("w:tab"), qn("w:br"), qn("w:cr"))):
        run = el.getparent()
        # only this paragraph's (or run's) own: a text box anchored in it has paragraphs of its own
        owner = run if element.tag == qn("w:r") else next((a for a in el.iterancestors() if a.tag == qn("w:p")), None)
        if owner is not element:
            continue
        if run.tag == qn("w:r") and el.get(qn("w:type")) in (None, "textWrapping") and el not in in_field \
                and run not in in_field and not any(a.tag == qn("w:fldSimple") for a in el.iterancestors()):
            run.remove(el)


def _splice(nodes, start, end, new):
    pos = 0
    for node, text, *_ in nodes:
        a, b = pos, pos + len(text)
        pos = b
        if node is None or b <= start or a >= end:
            continue
        head = text[:max(start - a, 0)]
        tail = text[end - a:] if end < b else ""
        _write(node, head + (new if a <= start else "") + tail)


class Replaced(int):
    """Number of replacements; .left = occurrences of the old text that were not changed, and where."""
    left = ()


def _control_filled(t):
    """Writing into a control that shows its placeholder: Word must no longer treat the text as one."""
    for a in t.iterancestors(qn("w:sdt")):
        for flag in a.findall(f"{qn('w:sdtPr')}/{qn('w:showingPlcHdr')}"):
            flag.getparent().remove(flag)


def _first_copy(p):
    """For a paragraph in the fallback branch of an alternative-content block, the same paragraph in the first branch."""
    mc = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
    fallback = next((a for a in p.iterancestors() if a.tag == mc + "Fallback"), None)
    if fallback is None:
        return None
    mine = list(fallback.iter(qn("w:p")))
    theirs = [q for branch in fallback.getparent().findall(mc + "Choice") for q in branch.iter(qn("w:p"))]
    return theirs[mine.index(p)] if len(mine) == len(theirs) else None


def replace_text(doc, old, new, count=0, partial=False):
    """Replace visible text in body, tables, headers and footers, keeping runs: formatting, footnote references,
    drawings, fields and hyperlinks survive (the new text takes the format of the first character replaced).
    A match that is part of a longer word or number is left alone (partial=True to force). Text in field results,
    property-bound content controls and tracked changes is not edited. Prints every change and everything left
    behind; returns the number of replacements, with the leftovers in `.left` (check it)."""
    roots = [doc.element.body]
    for s in doc.sections:
        for name in ("header", "footer", "first_page_header", "first_page_footer", "even_page_header",
                     "even_page_footer"):
            part = getattr(s, name)
            if not part.is_linked_to_previous and part._element not in roots:
                roots.append(part._element)
    done, left, made = 0, [], {}
    for root in roots:
        in_field = _field_content(root)
        for p in root.iter(qn("w:p")):
            if not old:
                break
            original = _first_copy(p)  # Word writes a text box twice: the copy follows, without being counted
            nodes = _text_nodes(p, in_field)
            shown = "".join(x[3] for x in nodes)
            if original is None:
                left += [f"attached to a longer word or number: {context(shown, at, len(old))}"
                         for at in occurrences(shown, old, True) if at not in occurrences(shown, old, partial)]
            total, here, at = len(occurrences(shown, old, partial)), 0, 0
            while not (count and done >= count) if original is None else here < made.get(original, 0):
                nodes = _text_nodes(p, in_field)
                text = "".join(x[1] for x in nodes)
                start = text.find(old, at)
                if start < 0:
                    break
                end, pos, locked, touched = start + len(old), 0, False, []
                before, after = "", ""
                for node, piece, is_locked, visible in nodes:
                    a, b = pos, pos + len(piece)
                    pos = b
                    if b <= start:
                        before += visible if node is None else piece
                    elif a >= end:
                        after += visible if node is None else piece
                    else:
                        before += piece[:max(start - a, 0)]
                        after += piece[max(end - a, 0):]
                        locked |= is_locked
                        touched.append(node)
                if locked or (not partial and attached(old, before, after)):
                    at = start + 1
                    continue
                if original is None:
                    print(f"changed: {context(before + old + after, len(before), len(old), new)}")
                _splice(nodes, start, end, new)
                for node in touched:
                    _control_filled(node)
                done, here, at = done + (original is None), here + 1, start + len(new)
            made[p] = here
            if original is None and not count and total > here:
                left.append(f"not editable here (field, bound control or tracked change): {shown[:80]!r}")
    if old:
        left += elsewhere(doc, old, roots, partial)
    for line in left:
        print(f"NOT changed: {line}")
    result = Replaced(done)
    result.left = left
    return result


def set_text(paragraph, text):
    """Rewrite a paragraph (or one run) keeping everything that is not text. Use instead of `.text = `, which deletes
    drawings, footnote references and fields. Refuses a paragraph with tracked changes."""
    element = paragraph._element
    if any(a.tag in _REVISIONS for a in (*element.iter(), *element.iterancestors())):
        raise ValueError("the paragraph holds tracked changes: use track.py, or accept/reject them first")
    in_field = _field_content(element.getroottree().getroot())
    if element.tag == qn("w:r"):
        own = element.findall(qn("w:t"))
        if _bound(element):
            raise ValueError("this text is bound to a document property: change the property")
        if not own:
            own = [element.makeelement(qn("w:t"), {})]
            element.append(own[0])
        _drop_breaks(element)
        for extra in own[1:]:
            _write(extra, "")
        _write(own[0], text)
        _control_filled(own[0])
        return
    all_nodes = [x for x in _text_nodes(element, in_field) if x[0] is not None]
    nodes = [x for x in all_nodes if not x[2]]
    if any(_bound(x[0]) for x in all_nodes):
        raise ValueError("the paragraph holds text bound to a document property: change the property")
    if not nodes:
        paragraph.add_run(text)
        return
    _drop_breaks(element, in_field)
    for i, (node, *_) in reversed(list(enumerate(nodes))):
        _write(node, text if i == 0 else "")
        _control_filled(node)


# ---------------------------------------------------------------- charts

def _chart_font(size):
    from PIL import ImageFont
    for name in ("calibri.ttf", "Carlito-Regular.ttf", "DejaVuSans.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def _wrap(draw, text, font, width):
    lines = [""]
    for word in str(text).split():
        trial = f"{lines[-1]} {word}".strip()
        if draw.textlength(trial, font=font) <= width or not lines[-1]:
            lines[-1] = trial
        else:
            lines.append(word)
    return lines[:3]


def bar_chart(path, labels, values, theme_colours=None, width_mm=150, height_mm=65, fmt=lambda v: num(v, 0)):
    """Single-series column chart as PNG (Pillow): theme colour, value labels, Calibri, no clutter. Negative bars use
    the negative colour and keep their sign. Insert it with add_image(doc, path, width_mm, alt, caption=...)."""
    from PIL import Image, ImageDraw

    if not values or len(labels) != len(values):
        raise ValueError("bar_chart needs as many labels as values, at least one")
    t = theme_colours or THEMES["istituzionale"]
    dpi, over = 220, 3  # drawn 3 times larger, then reduced: smooth edges
    width, height = (round(mm / 25.4 * dpi) for mm in (width_mm, height_mm))
    image = Image.new("RGB", (width * over, height * over), "white")
    draw = ImageDraw.Draw(image)

    def px(points):
        return round(points / 72 * dpi * over)

    slot = width * over / len(values)
    size = 10.0
    while size > 7 and max(draw.textlength(fmt(v), font=_chart_font(px(size))) for v in values) > slot * 0.95:
        size -= 0.5
    font = _chart_font(px(size))
    line = px(size * 1.2)
    names = [_wrap(draw, label, font, slot * 0.95) for label in labels]
    names_height = line * max(len(n) for n in names) + px(5)
    top, bottom = max(0, max(values)), min(0, min(values))
    above = line + px(3)
    below = line + px(3) if bottom < 0 else 0
    plot = height * over - above - below - names_height
    scale = plot / ((top - bottom) or 1)
    zero = above + top * scale
    for i, (value, name) in enumerate(zip(values, names)):
        x = slot * (i + 0.5)
        half = min(slot * 0.3, px(28))
        end = zero - value * scale
        if value:
            draw.rectangle([x - half, min(zero, end), x + half, max(zero, end)],
                           fill="#" + (t["negative"] if value < 0 else t["primary"]))
        draw.text((x, end + px(2) if value < 0 else end - px(2)), fmt(value), font=font, fill="#" + t["text"],
                  anchor="ma" if value < 0 else "md")
        for n, text in enumerate(name):
            draw.text((x, height * over - names_height + px(5) + n * line), text, font=font, fill="#" + t["muted"],
                      anchor="ma")
    draw.line([(0, zero), (width * over, zero)], fill="#" + t["muted"], width=max(1, px(0.8)))
    image.resize((width, height), Image.LANCZOS).save(str(path), "PNG", dpi=(dpi, dpi))
    return path


def update_chart(doc, index, categories, series):
    """New data for a native Word chart (0 = first), keeping its formatting. `series` = one list of numbers per
    existing series. Updates the cached values and, with openpyxl, the embedded workbook; returns a warning or ''."""
    from docx.oxml import parse_xml
    from lxml import etree

    ids = doc.element.body.xpath(".//*[local-name()='chart']/@r:id")
    part = doc.part.related_parts[ids[index]]
    root = parse_xml(part.blob) if not hasattr(part, "_element") else part._element
    all_series = root.xpath(".//*[local-name()='ser']")
    if len(series) != len(all_series) or any(len(v) != len(categories) for v in series):
        raise ValueError(f"chart has {len(all_series)} series: give that many lists of {len(categories)} values")
    cells = {}

    def fill(ser, tag, values):
        ref = ser.xpath(f"./*[local-name()='{tag}']/*[local-name()='strRef' or local-name()='numRef']")
        if not ref:
            raise ValueError(f"chart series has no referenced '{tag}' data")
        formula = ref[0].xpath("./*[local-name()='f']")[0]
        match = re.fullmatch(r"(.*)!\$?([A-Z]+)\$?(\d+)(?::\$?([A-Z]+)\$?(\d+))?", formula.text)
        if match:
            sheet, col, row = match[1], match[2], int(match[3])
            if match[4] and match[4] != col:
                raise ValueError("data laid out in rows: edit the chart in Word")
            formula.text = f"{sheet}!${col}${row}:${col}${row + len(values) - 1}"
            for i, value in enumerate(values):
                cells[(sheet.strip("'"), f"{col}{row + i}")] = value
        cache = ref[0].xpath("./*[local-name()='strCache' or local-name()='numCache']")[0]
        ns = cache.tag.split("}")[0] + "}"
        for old in cache.findall(ns + "pt"):
            cache.remove(old)
        cache.find(ns + "ptCount").set("val", str(len(values)))
        at = list(cache).index(cache.find(ns + "ptCount")) + 1
        for i, value in enumerate(values):
            pt = etree.Element(ns + "pt", idx=str(i))
            etree.SubElement(pt, ns + "v").text = str(value)
            cache.insert(at + i, pt)

    for ser, values in zip(all_series, series):
        fill(ser, "cat", categories)
        fill(ser, "val", values)
    if not hasattr(part, "_element"):
        part._blob = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
    book = next((r.target_part for r in part.rels.values() if r.reltype.endswith("/package")), None)
    try:
        import openpyxl
        workbook = openpyxl.load_workbook(io.BytesIO(book.blob))
        for (sheet, ref), value in cells.items():
            workbook[sheet][ref] = value
        buf = io.BytesIO()
        workbook.save(buf)
        book._blob = buf.getvalue()
    except (ImportError, AttributeError, KeyError):
        return "embedded workbook not updated: 'Edit data' in Word would bring the old values back"
    return ""
