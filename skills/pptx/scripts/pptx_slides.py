"""Composed slides: each function adds one finished slide from its content only. Colours and fonts come from the deck
theme, text sits in the layout placeholders where a layout offers them, and sizes shrink to fit long text.

Use from a script:  sys.path.insert(0, "<this folder>"); from pptx_slides import *
"""
import importlib.util
import sys
from pathlib import Path

from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(_DIR))
import helpers as h  # noqa: E402
if Path(h.__file__).resolve().parent != _DIR:            # another folder's helpers.py got there first
    _spec = importlib.util.spec_from_file_location("zero1_pptx_helpers_own", _DIR / "helpers.py")
    h = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(h)
globals().update({name: getattr(h, name) for name in h.__all__})
from pptx_theme import is_ours  # noqa: E402

__all__ = h.__all__ + ["cover", "agenda", "section", "points", "comparison", "kpis", "chart_slide", "table_slide",
                       "process", "timeline", "quote", "picture_text", "closing"]

LEFT, TOP, WIDTH, HEIGHT = 0.7, 1.9, 11.93, 4.8      # content area of our layouts, inches
_ROLES = {"cover": ("title", "Copertina"), "content": ("obj", "Titolo e contenuto"),
          "section": ("secHead", "Separatore di sezione"), "compare": ("twoTxTwoObj", "Confronto"),
          "title": ("titleOnly", "Solo titolo"), "highlight": ("objTx", "Punti e numero in evidenza"),
          "picture": ("picTx", "Immagine con testo"), "quote": (None, "Citazione"), "closing": (None, "Chiusura")}
_FALLBACK = {"quote": "title", "closing": "content", "highlight": "content", "section": "title"}


def _layout(prs, role):
    kind, name = _ROLES[role]
    for test in (lambda l: l.name == name, lambda l: kind and l._element.get("type") == kind):
        for layout in prs.slide_layouts:
            if test(layout):
                return layout
    if role in _FALLBACK:
        return _layout(prs, _FALLBACK[role])
    raise ValueError(f"the template has no layout for '{role}': use add_slide() with one of its layouts")


def _area(prs):
    """Box available under the title: ours is fixed, a user template is read from its body placeholder."""
    if not is_ours(prs):
        for layout in prs.slide_layouts:
            if layout._element.get("type") == "obj":
                for holder in layout.placeholders:
                    if holder.placeholder_format.idx == 1 and holder.width:
                        return tuple(Emu(v).inches for v in (holder.left, holder.top, holder.width, holder.height))
        k = Emu(prs.slide_width).inches / 13.333
        return LEFT * k, TOP, WIDTH * k, Emu(prs.slide_height).inches - TOP - 0.8
    return LEFT, TOP, WIDTH, HEIGHT


def _fit(text, width, height, biggest, smallest=14, char_em=0.5):
    """Font size for `text` in a box in inches; refuses text that cannot fit instead of letting it run out."""
    size = estimate_font_size(text, width, height, biggest, smallest, char_em=char_em)
    if size == smallest:
        per_line = max(1, int(width * 72 / (size * char_em)))
        lines = sum(-(-max(1, len(part)) // per_line) for part in text.split("\n"))
        if lines * size * 1.2 > height * 72 * 1.05:
            raise ValueError(f"text too long for its space, shorten it or split the slide: {text[:70]!r}...")
    return size


def _height(text, size, width, char_em=0.5):
    """Estimated height in inches of `text` set at `size` points in a box `width` inches wide."""
    per_line = max(1, int(width * 72 / (size * char_em)))
    return sum(-(-max(1, len(part)) // per_line) for part in text.split("\n")) * size * 1.2 / 72 if text else 0.0


def _common(texts, width, height, biggest, smallest=14, **kwargs):
    """One size for sibling boxes: the one the longest text needs."""
    return min((_fit(t, width, height, biggest, smallest, **kwargs) for t in texts if t), default=biggest)


def _start(prs, role, title, notes, number=True):
    slide = h._new_slide(prs, _layout(prs, role))
    if slide.shapes.title is not None:
        slide.shapes.title.text = title
        holder = slide.shapes.title
        if role in ("content", "title", "highlight", "compare", "picture") and is_ours(prs):
            size = _fit(title, Emu(holder.width).inches, 1.15, 30, 22, 0.52)
            if size < 30:
                holder.text_frame.paragraphs[0].runs[0].font.size = Pt(size)
    if number and not is_ours(prs):       # user's deck: numbers only if its slides already show them
        number = any(p.element.ph.get("type") == "sldNum" for s in list(prs.slides)[:-1] for p in s.placeholders)
    if number or getattr(prs, "_zero1_footer", None) and role not in ("cover", "closing"):
        h.add_footer(prs, slide, getattr(prs, "_zero1_footer", None), number)
    if notes:
        set_notes(slide, notes)
    return slide


def _drop(slide, *keep):
    for holder in list(slide.placeholders):
        kind = holder.element.ph.get("type")
        if holder.placeholder_format.idx not in keep and kind not in ("title", "ctrTitle", "sldNum", "ftr"):
            holder._element.getparent().remove(holder._element)


def _fill_holder(holder, value, width, height, biggest, smallest=14):
    """Text into a placeholder; an explicit size only when the layout's one would not fit."""
    set_text(holder, value)
    joined = value if isinstance(value, str) else "\n".join(v if isinstance(v, str) else v[0] for v in value)
    size = _fit(joined, width, height * 0.85, biggest, smallest)
    if size != 20 or size < biggest:
        for paragraph in holder.text_frame.paragraphs:
            for run in paragraph.runs:
                run.font.size = Pt(size if paragraph.level == 0 else max(smallest, size - 3))


def _box(slide, x, y, w, ht, fill=None, shape=MSO_SHAPE.RECTANGLE, name=None):
    made = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(ht))
    made.line.fill.background()
    made._element.remove(made._element.find(qn("p:style")))      # no default shadow or theme outline
    if fill:
        h._solid(made.fill, fill)
    else:
        made.fill.background()
    if name:
        made.name = name
    return made


def _write(shape, paragraphs, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, margin=0.0):
    """`paragraphs`: (text, size, theme colour, bold, heading font?) tuples, written into the shape."""
    frame = shape.text_frame
    frame.word_wrap = True
    frame.auto_size = MSO_AUTO_SIZE.NONE
    frame.vertical_anchor = anchor
    frame.margin_left = frame.margin_right = Inches(margin)
    frame.margin_top = frame.margin_bottom = Inches(0.04)
    paragraphs = [p for p in paragraphs if p[0]]
    for i, (text, size, color, bold, heading) in enumerate(paragraphs):
        paragraph = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        paragraph.alignment = align
        if i:
            paragraph.space_before = Pt(8)
        run = paragraph.add_run()
        run.font.size, run.font.bold = Pt(size), bold
        h._scheme(run.font.color, color)
        if heading:
            run.font.name = "+mj-lt"
        h._set_run(run, text)
    return shape


def _text(slide, x, y, w, ht, paragraphs, **kwargs):
    return _write(slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(ht)), paragraphs, **kwargs)


def _count(items, low, high, what):
    if not low <= len(items) <= high:
        raise ValueError(f"{what}: {low} to {high} items, got {len(items)}; split the slide")


@h._whole
def cover(prs, title, subtitle="", date="", notes=None):
    words = title.rsplit(" ", 2)
    if len(words) == 3 and len(words[1]) + len(words[2]) <= 12:
        title = f"{words[0]} {words[1]}\u00a0{words[2]}"           # no lone last word on the second line
    slide = _start(prs, "cover", title, notes, number=False)
    holder = slide.shapes.title
    if is_ours(prs):
        holder.left, holder.top, holder.width, holder.height = (Inches(v) for v in (0.9, 1.75, 10.4, 2.45))
        size = _fit(title, 10.2, 2.35, 44, 28, 0.54)
        holder.text_frame.paragraphs[0].runs[0].font.size = Pt(size)
    lines = [t for t in (subtitle, date) if t]
    if lines and 1 in [p.placeholder_format.idx for p in slide.placeholders]:
        _fill_holder(slide.placeholders[1], lines, 11.3, 1.3, 20)
        _drop(slide, 1)
    else:
        _drop(slide)
    return slide


@h._whole
def agenda(prs, items, title="Agenda", notes=None):
    """Numbered rows that share the height; two columns from 6 items."""
    _count(items, 2, 10, "agenda")
    slide = _start(prs, "title", title, notes)
    x, y, w, ht = _area(prs)
    columns = 1 if len(items) <= 5 else 2
    rows = -(-len(items) // columns)
    row_h = min(1.15, ht / rows)
    col_w = (w - 0.5 * (columns - 1)) / columns
    size = _common(items, col_w - 1.15, row_h - 0.12, 26, 16)
    for i, item in enumerate(items):
        cx, cy = x + (i // rows) * (col_w + 0.5), y + (i % rows) * row_h
        chip = min(0.68, row_h - 0.22)
        _write(_box(slide, cx, cy + (row_h - chip) / 2, chip, chip, "ACCENT_1"),
               [(str(i + 1), 18, "BACKGROUND_1", True, False)], align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        _text(slide, cx + 1.0, cy, col_w - 1.0, row_h, [(item, size, "TEXT_1", False, False)], anchor=MSO_ANCHOR.MIDDLE)
        if i % rows < rows - 1 and i < len(items) - 1:
            _box(slide, cx + 1.0, cy + row_h - 0.01, col_w - 1.0, 0.015, "BACKGROUND_2")
    return slide


@h._whole
def section(prs, title, lead="", number=None, notes=None):
    slide = _start(prs, "section", title, notes)
    if number is not None:
        _text(slide, 1.2, 0.6, 3, 1.2, [(f"{number:02d}" if isinstance(number, int) else str(number), 60, "ACCENT_2",
                                          True, False)])
    holders = {p.placeholder_format.idx: p for p in slide.placeholders}
    if lead and 1 in holders:
        _fill_holder(holders[1], lead, 11, 1.4, 20)
        _drop(slide, 1)
    else:
        _drop(slide)
    return slide


@h._whole
def points(prs, title, items, highlight=None, notes=None):
    """2-6 points. With `highlight=(value, caption)`: bullets plus a big number panel. Without: one numbered band per
    point; an item can be (heading, explanation)."""
    if highlight:
        _count(items, 1, 6, "points")
        slide = _start(prs, "highlight", title, notes)
        holders = {p.placeholder_format.idx: p for p in slide.placeholders}
        _fill_holder(holders[1], items, 6.7, 4.7, 24 if len(items) <= 3 else 20, 16)
        value, caption = highlight
        if 2 in holders:
            _fill_holder_number(holders[2], value, caption)
        else:                                            # user template without a number placeholder
            raise ValueError("this template has no layout for a highlighted number: call points() without highlight")
        return slide
    _count(items, 2, 6, "points")
    slide = _start(prs, "title", title, notes)
    x, y, w, ht = _area(prs)
    gap = 0.16
    band = min(1.45, (ht - gap * (len(items) - 1)) / len(items))
    pairs = [(i, "") if isinstance(i, str) else tuple(i) for i in items]
    text_w = w - 1.45
    if any(d for _, d in pairs):
        head = _common([t for t, _ in pairs], text_w, band * 0.45, 22, 16)
        body = _common([d for _, d in pairs], text_w, band * 0.5, 18, 13)
    else:
        head, body = _common([t for t, _ in pairs], text_w, band - 0.15, 24, 16), 0
    top = y + (ht - band * len(items) - gap * (len(items) - 1)) / 2
    for i, (heading, detail) in enumerate(pairs):
        cy = top + i * (band + gap)
        _box(slide, x, cy, w, band, "BACKGROUND_2")
        _write(_box(slide, x, cy, 0.95, band, "ACCENT_1"), [(str(i + 1), 24, "BACKGROUND_1", True, False)],
               align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        _text(slide, x + 1.2, cy, text_w, band,
              [(heading, head, "TEXT_2" if detail else "TEXT_1", bool(detail), False),
               (detail, body or 14, "TEXT_1", False, False)], anchor=MSO_ANCHOR.MIDDLE)
    return slide


def _fill_holder_number(holder, value, caption):
    set_text(holder, [(value, 0), (caption, 1)])
    size = _fit(max(value.split(), key=len) if len(value) > 12 else value, 3.9, 1.6, 60, 28, 0.55)
    holder.text_frame.paragraphs[0].runs[0].font.size = Pt(size)
    _fit(caption, 3.9, 2.2, 18, 14)


@h._whole
def comparison(prs, title, left, right, notes=None):
    """`left` and `right` are (heading, [points]); the right one is the recommended side."""
    slide = _start(prs, "compare", title, notes)
    holders = {p.placeholder_format.idx: p for p in slide.placeholders}
    most = max(len(left[1]), len(right[1]))
    biggest = 24 if most <= 4 else 20
    size = min(_fit("\n".join(side[1]), 4.95, 3.3, biggest, 14) for side in (left, right))
    if is_ours(prs):                                     # panels as tall as their text, block centred
        body = max(_height("\n".join(side[1]), size, 4.9, 0.45) + len(side[1]) * 12 / 72 for side in (left, right)) + 0.2
        body = min(4.0, max(1.9, body))
        top = TOP + (HEIGHT - 0.8 - body) / 2
        for idx, x, y, ht in ((1, 0.7, top, 0.8), (3, 6.88, top, 0.8), (2, 0.7, top + 0.8, body),
                              (4, 6.88, top + 0.8, body)):
            holder = holders[idx]
            holder.left, holder.top, holder.width, holder.height = (Inches(v) for v in (x, y, 5.75, ht))
    for head_idx, body_idx, (heading, items) in ((1, 2, left), (3, 4, right)):
        _count(items, 1, 7, "comparison side")
        _fill_holder(holders[head_idx], heading, 5.25, 0.85, 20)
        set_text(holders[body_idx], list(items))
        if size != 20:
            for paragraph in holders[body_idx].text_frame.paragraphs:
                paragraph.runs[0].font.size = Pt(size)
    return slide


@h._whole
def kpis(prs, title, figures, note="", notes=None):
    """2-5 big numbers, each (value, label) or (value, label, detail)."""
    _count(figures, 2, 5, "kpis")
    slide = _start(prs, "title", title, notes)
    x, y, w, ht = _area(prs)
    # no-break space: "48.600 €" stays on one line
    figures = [(str(f[0]).replace(" ", "\u00a0") if len(str(f[0])) <= 12 else str(f[0]), *f[1:], "")[:3] for f in figures]
    gap = 0.3
    card = (w - gap * (len(figures) - 1)) / len(figures)
    room = ht - (0.75 if note else 0)
    big = min(_fit(v, card - 0.45, 1.25, 72 if len(figures) < 4 else 54, 24, 0.55) for v, _, _ in figures)
    label = _common([f[1] for f in figures], card - 0.4, 0.95, 22 if len(figures) < 4 else 18, 14)
    detail = _common([f[2] for f in figures], card - 0.4, room - 2.6, 16, 13)
    texts = max(_height(c, label, card - 0.4) + (_height(m, detail, card - 0.4) + 0.12 if m else 0)
                for _, c, m in figures)
    height = min(room, max(2.4, 1.75 + texts + 0.35))
    top = y + (room - height) / 2
    for i, (value, caption, more) in enumerate(figures):
        cx = x + i * (card + gap)
        _box(slide, cx, top, card, height, "BACKGROUND_2")
        _text(slide, cx + 0.15, top + 0.3, card - 0.3, 1.35, [(value, big, "TEXT_2", True, False)],
              align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.BOTTOM)
        _text(slide, cx + 0.2, top + 1.75, card - 0.4, height - 1.85,
              [(caption, label, "TEXT_1", True, False), (more, detail, "ACCENT_5", False, False)], align=PP_ALIGN.CENTER)
    if note:
        _text(slide, x, y + ht - 0.55, w, 0.55, [(note, _fit(note, w, 0.55, 16, 12), "ACCENT_5", False, False)],
              anchor=MSO_ANCHOR.BOTTOM)
    return slide


@h._whole
def chart_slide(prs, title, categories, series, kind="column", message=None, unit="", number_format=None, notes=None):
    """Chart under a message title; `kind` column, bar, stacked, line or doughnut; `message` adds a side comment."""
    from pptx.enum.chart import XL_CHART_TYPE as T
    kinds = {"column": T.COLUMN_CLUSTERED, "bar": T.BAR_CLUSTERED, "stacked": T.COLUMN_STACKED,
             "line": T.LINE_MARKERS, "doughnut": T.DOUGHNUT}
    slide = _start(prs, "title", title, notes)
    x, y, w, ht = _area(prs)
    chart_w = w - 3.5 if message else w
    if kind == "doughnut" and not message:
        x, chart_w = x + (chart_w - min(chart_w, 8.0)) / 2, min(chart_w, 8.0)
    if unit:
        _text(slide, x, y - 0.1, chart_w, 0.4, [(unit, 14, "ACCENT_5", False, False)])
    chart = add_bar_chart(slide, categories, series, x, y + 0.35, chart_w, ht - 0.35, kind=kinds[kind],
                          number_format=number_format, alt=h._description(title, categories, series))
    if kind == "bar":
        chart.category_axis.reverse_order = True
    if message:
        px = x + chart_w + 0.3
        _box(slide, px, y + 0.35, 3.2, ht - 0.35, "BACKGROUND_2")
        _box(slide, px, y + 0.35, 0.08, ht - 0.35, "ACCENT_2")
        _text(slide, px + 0.3, y + 0.35, 2.7, ht - 0.35,
              [(message, _fit(message, 2.7, ht - 0.7, 22, 14), "TEXT_1", False, False)], anchor=MSO_ANCHOR.MIDDLE)
    return slide


@h._whole
def table_slide(prs, title, header, rows, align_right=None, emphasize_last=False, note="", col_widths=None, notes=None):
    """Table filling the width; at most 9 rows and 7 columns."""
    _count(rows, 1, 9, "table rows")
    _count(header, 2, 7, "table columns")
    slide = _start(prs, "title", title, notes)
    x, y, w, ht = _area(prs)
    room = ht - (0.6 if note else 0)
    few = len(rows) <= 4
    row_h = min(0.9 if few else 0.68, room / (len(rows) + 1))
    size = 22 if few and len(header) <= 4 else 20 if few and len(header) <= 5 else 18 if len(rows) <= 5 else 15
    weights = col_widths or [max(8, min(34, max(len(str(r[c])) for r in [header, *rows]))) for c in range(len(header))]
    lines = max(-(-len(str(r[c])) // max(1, int((w * weights[c] / sum(weights) - 0.28) * 72 / (size * 0.5))))
                for r in [header, *rows] for c in range(len(header)))
    if lines * size * 1.2 > row_h * 72 and lines * 14 * 1.2 * (len(rows) + 1) > room * 72:
        raise ValueError("table text too long for one slide: shorten the cells or split the table")
    if lines * size * 1.2 > row_h * 72:
        size = 14
    add_table(slide, header, rows, x, y + max(0.0, room - row_h * (len(rows) + 1)) / 2, w, row_height_in=row_h, size_pt=size, align_right=align_right,
              col_widths=weights, emphasize_last=emphasize_last)
    if note:
        _text(slide, x, y + ht - 0.45, w, 0.45, [(note, _fit(note, w, 0.45, 14, 12), "ACCENT_5", False, False)],
              anchor=MSO_ANCHOR.BOTTOM)
    return slide


@h._whole
def process(prs, title, steps, notes=None):
    """2-6 steps in sequence, each a name or (name, explanation)."""
    _count(steps, 2, 6, "process")
    slide = _start(prs, "title", title, notes)
    x, y, w, ht = _area(prs)
    pairs = [(s, "") if isinstance(s, str) else tuple(s) for s in steps]
    gap = 0.12
    step = (w - gap * (len(pairs) - 1)) / len(pairs)
    head = _common([n for n, _ in pairs], step - 0.62, 0.95, 20, 13)
    body = _common([d for _, d in pairs], step - 0.35, ht - 2.35, 20, 13)
    texts = [_height(d, body, step - 0.35) for _, d in pairs if d]
    card = min(ht - 1.45, 0.85 + max(texts)) if texts else 0.0
    band = 1.1 if texts else 1.6
    total = band + (0.2 + card if texts else 0.0)
    y += max(0.0, (ht - total) / 2)
    for i, (name, detail) in enumerate(pairs):
        cx = x + i * (step + gap)
        arrow = MSO_SHAPE.PENTAGON if i == 0 else MSO_SHAPE.CHEVRON
        made = _box(slide, cx, y, step + (0.16 if i < len(pairs) - 1 else 0), band, "ACCENT_1", arrow)
        made.adjustments[0] = 0.3 if texts else 0.22
        _text(slide, cx + (0.38 if i else 0.15), y, step - (0.55 if i else 0.4), band,
              [(name, head, "BACKGROUND_1", True, False)], align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        if detail:
            _box(slide, cx, y + band + 0.2, step - 0.05, card, "BACKGROUND_2")
            _text(slide, cx + 0.15, y + band + 0.3, step - 0.35, card - 0.15,
                  [(f"{i + 1:02d}", 30, "ACCENT_2", True, False), (detail, body, "TEXT_1", False, False)])
    return slide


@h._whole
def timeline(prs, title, events, notes=None):
    """2-6 events (date, name) or (date, name, explanation) along a line."""
    _count(events, 2, 6, "timeline")
    slide = _start(prs, "title", title, notes)
    x, y, w, ht = _area(prs)
    events = [tuple(e) + ("",) * (3 - len(e)) for e in events]
    col = w / len(events)
    when = _common([e[0] for e in events], col - 0.2, 0.75, 26, 16, char_em=0.56)
    head = _common([e[1] for e in events], col - 0.3, 0.9, 20, 14)
    body = _common([e[2] for e in events], col - 0.3, ht - 3.0, 18, 13)
    detailed = any(e[2] for e in events)
    below = [_height(n, head, col - 0.3) + _height(d, body, col - 0.3) for _, n, d in events]
    card = min(ht - 1.85, max(below) + 0.45)
    total = 1.85 + (card if detailed else max(below))
    y += max(0.0, (ht - total) / 2)
    line_y = y + 1.35
    line = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x + col / 2), Inches(line_y),
                                      Inches(x + w - col / 2), Inches(line_y))
    line._element.remove(line._element.find(qn("p:style")))
    h._scheme(line.line.color, "ACCENT_5")
    line.line.width = Pt(2)
    for i, (date, name, detail) in enumerate(events):
        cx = x + i * col
        _box(slide, cx + col / 2 - 0.17, line_y - 0.17, 0.34, 0.34, "ACCENT_2" if i == 0 else "ACCENT_1", MSO_SHAPE.OVAL)
        _text(slide, cx + 0.1, y + 0.15, col - 0.2, 0.85, [(date, when, "TEXT_2", True, False)],
              align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.BOTTOM)
        if detail:
            _box(slide, cx + 0.08, y + 1.75, col - 0.16, card, "BACKGROUND_2")
        _text(slide, cx + 0.15, y + 1.9, col - 0.3, card - 0.2 if detailed else max(below) + 0.1,
              [(name, head, "TEXT_1", True, False), (detail, body, "TEXT_1", False, False)], align=PP_ALIGN.CENTER)
    return slide


@h._whole
def quote(prs, text, attribution="", notes=None):
    slide = _start(prs, "quote", f"«{text.strip('«»\"“” ')}»", notes)
    if is_ours(prs):
        slide.shapes.title.text_frame.paragraphs[0].runs[0].font.size = Pt(_fit(text, 10.4, 3.4, 36, 20, 0.52))
    holders = {p.placeholder_format.idx: p for p in slide.placeholders}
    if attribution and 1 in holders:
        _fill_holder(holders[1], attribution, 10.6, 0.8, 18)
        _drop(slide, 1)
    else:
        _drop(slide)
    return slide


@h._whole
def picture_text(prs, title, picture, alt, items, notes=None):
    """Picture filling one half (cropped to fill, never stretched) with 1-5 points beside it."""
    _count(items, 1, 5, "picture_text")
    slide = _start(prs, "picture", title, notes)
    holders = {p.placeholder_format.idx: p for p in slide.placeholders}
    placed = holders[1].insert_picture(str(picture))
    placed._element.nvPicPr.cNvPr.set("descr", alt)
    _fill_holder(holders[2], list(items), 5.7, 4.5, 24 if len(items) <= 3 else 20)
    return slide


@h._whole
def closing(prs, title, actions, contact="", notes=None):
    """What is asked or happens next (1-5 actions), with an optional contact line."""
    _count(actions, 1, 5, "closing")
    slide = _start(prs, "closing", title, notes, number=False)
    holders = {p.placeholder_format.idx: p for p in slide.placeholders}
    if is_ours(prs):
        slide.shapes.title.text_frame.paragraphs[0].runs[0].font.size = Pt(_fit(title, 11.4, 1.5, 36, 24, 0.55))
    _fill_holder(holders[1], list(actions), 10.8, 3.4, 24, 16)
    if len(actions) <= 3 and sum(map(len, actions)) <= 150:
        for paragraph in holders[1].text_frame.paragraphs:
            paragraph.runs[0].font.size, paragraph.space_before = Pt(32), Pt(30)
    if contact and 13 in holders:
        _fill_holder(holders[13], contact, 11.4, 0.6, 16, 12)
        _drop(slide, 1, 13)
    else:
        _drop(slide, 1)
    return slide
