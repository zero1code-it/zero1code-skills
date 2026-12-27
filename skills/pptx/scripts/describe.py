#!/usr/bin/env python3
"""Describe a .pptx and, with --check, list problems that make a deck look unfinished.

  python describe.py FILE.pptx [--check] [--original IN.pptx]
  python describe.py --libs                  # are the libraries there?

Per slide: layout, title, every shape with position (inches), type and text excerpt, notes. --check exits with 1 on:
shapes outside the slide, empty placeholders, slides without a title or nearly empty, text that probably overflows its
box, text boxes overlapping each other or a picture/chart/table, text smaller than 12 pt (footers excluded), contrast
under 4.5:1 (3:1 for large text), pictures without alt text, more than 120 words, repeated titles, and chart defects
(white negative bars, rainbow single series, labels crossing negative bars, truncated value axis, too many slices).
Sizes and colours are the effective ones (run, paragraph, layout, master). Overflow is an estimate: confirm with
render.py. --original lists what the edit removed or changed: texts, chart values, diagrams, embedded objects, media,
comments, and any other part of the package. Unfilled placeholders ({{..}}, [●], ____, <<..>>, XX/XX/2026) are searched in the whole file. Exit 2:
no problem found but something (SmartArt, embedded objects, chart types or content this script does not read) was
not checked.
"""
import argparse
import difflib
import hashlib
import io
import math
import posixpath
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path

try:
    import PIL
    import pptx
    from lxml import etree
    from pptx import Presentation
    from pptx.opc.constants import RELATIONSHIP_TYPE as RT
    from pptx.enum.shapes import MSO_SHAPE_TYPE, PP_PLACEHOLDER
    from pptx.oxml.ns import qn
    from pptx.util import Emu
except ImportError as error:
    sys.exit(f"{error}: pip install python-pptx pillow")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import _as_presentation  # noqa: E402

MIN_PT = 12
IMAGE_NAME = re.compile(r"\.(png|jpe?g|gif|bmp|tiff?|svg|emf|wmf|webp)$", re.I)  # python-pptx fills alt text with the file name


def has_alt(descr):
    return bool(descr.strip()) and not IMAGE_NAME.search(descr.strip())
MAX_WORDS = 120


def is_picture(shape):
    return shape._element.tag == qn("p:pic")          # also a picture dropped into a placeholder


def inches(value):
    return Emu(value).inches if value is not None else 0.0


def walk(shapes, sx=1.0, sy=1.0, dx=0.0, dy=0.0):
    """Every shape with its (left, top, width, height) on the slide: a group has its own coordinate system."""
    for shape in shapes:
        box = tuple(None if v is None else round(v * scale + shift) for v, scale, shift in
                    ((shape.left, sx, dx), (shape.top, sy, dy), (shape.width, sx, 0), (shape.height, sy, 0)))
        yield shape, box
        if shape._element.tag == qn("p:grpSp"):   # shape_type raises on shapes python-pptx does not know
            x = shape._element.grpSpPr.xfrm
            if x is None or x.chOff is None or x.chExt is None or x.off is None or x.ext is None:
                yield from walk(shape.shapes, sx, sy, dx, dy)
                continue
            gx = x.ext.cx / x.chExt.cx if x.chExt.cx else 1
            gy = x.ext.cy / x.chExt.cy if x.chExt.cy else 1
            yield from walk(shape.shapes, sx * gx, sy * gy,
                            dx + sx * (x.off.x - x.chOff.x * gx), dy + sy * (x.off.y - x.chOff.y * gy))


def frames_of(shape):
    """Text frames of a shape: its own, or one per table cell."""
    if getattr(shape, "has_table", False) and shape.has_table:
        return [cell.text_frame for row in shape.table.rows for cell in row.cells]
    return [shape.text_frame] if getattr(shape, "has_text_frame", False) and shape.has_text_frame else []


def text_of(shape):
    return " | ".join(f.text for f in frames_of(shape) if f.text)


# ---------------------------------------------------------------- effective formatting (run -> ... -> master)
def _chain(shape, slide):
    """Elements whose lstStyle / txStyles apply to the text of `shape`, nearest first."""
    out = []
    own = shape._element.find(qn("p:txBody"))
    if own is not None:
        out.append(own.find(qn("a:lstStyle")))
    master = slide.slide_layout.slide_master
    if shape.is_placeholder:
        ph = shape.element.ph
        kind, idx = ph.get("type", "obj"), ph.idx
        for holder in slide.slide_layout.placeholders:
            if holder.placeholder_format.idx == idx:
                out.append(holder._element.find(qn("p:txBody") + "/" + qn("a:lstStyle")))
        base = "title" if kind in ("title", "ctrTitle") else "body" if kind in ("body", "obj", "subTitle") else kind
        for holder in master.placeholders:
            if holder.element.ph.get("type", "obj") == base:
                out.append(holder._element.find(qn("p:txBody") + "/" + qn("a:lstStyle")))
        styles = master.element.find(qn("p:txStyles"))
        if styles is not None:
            tag = "p:titleStyle" if base == "title" else "p:bodyStyle" if base == "body" else "p:otherStyle"
            out.append(styles.find(qn(tag)))
    return [e for e in out if e is not None]


def _props(run, paragraph, chain):
    """rPr-like elements for a run, nearest first."""
    found = [run.find(qn("a:rPr")), paragraph._p.find(qn("a:pPr") + "/" + qn("a:defRPr"))]
    level = f"a:lvl{paragraph.level + 1}pPr"
    found += [e.find(qn(level) + "/" + qn("a:defRPr")) for e in chain]
    return [e for e in found if e is not None]


def _first(props, attr):
    return next((p.get(attr) for p in props if p.get(attr) is not None), None)


def runs_of(shape, slide):
    """(paragraph, text, size in pt, bold, props) for every visible run of a text shape."""
    chain = _chain(shape, slide)
    for paragraph in shape.text_frame.paragraphs:
        for run in paragraph.runs:
            if run.text.strip():
                props = _props(run._r, paragraph, chain)
                yield paragraph, run.text, int(_first(props, "sz") or 1800) / 100, _first(props, "b") == "1", props


def text_height(shape, slide, box_width):
    """Estimated height in points of the text of a shape, at its effective sizes."""
    frame = shape.text_frame
    width_pt = inches(box_width) * 72 - inches(frame.margin_left) * 72 - inches(frame.margin_right) * 72
    body = shape._element.find(qn("p:txBody") + "/" + qn("a:bodyPr") + "/" + qn("a:normAutofit"))
    scale = int(body.get("fontScale", "100000")) / 100000 if body is not None else 1.0
    sizes = {}
    for paragraph, _, size, _, _ in runs_of(shape, slide):
        sizes[paragraph._p] = max(size, sizes.get(paragraph._p, 0))
    total = 0.0
    for paragraph in frame.paragraphs:
        size = sizes.get(paragraph._p, min(sizes.values(), default=18)) * scale
        chars = max(1, int(width_pt / (size * 0.48)))
        total += max(1, math.ceil(len(paragraph.text) / chars)) * size * 1.2
    return total


def estimated_overflow(shape, slide, box_width, box_height):
    if not shape.text_frame.text.strip() or box_width is None or box_height is None:
        return False
    if shape.text_frame.word_wrap is False:          # a box that grows sideways: only the slide edge matters
        return False
    frame = shape.text_frame
    room = inches(box_height) * 72 - inches(frame.margin_top) * 72 - inches(frame.margin_bottom) * 72
    # a title running a little past its box is harmless (nothing above, a gap below): report only a real spill
    title = shape.is_placeholder and shape.element.ph.get("type") in ("title", "ctrTitle")
    return text_height(shape, slide, box_width) > room * (1.35 if title else 1.05)


# ---------------------------------------------------------------- colours
def theme_of(slide):
    part = slide.slide_layout.slide_master.part.part_related_by(RT.THEME)
    scheme = etree.fromstring(part.blob).find(qn("a:themeElements") + "/" + qn("a:clrScheme"))
    colours = {}
    for child in scheme:
        value = child[0]
        colours[child.tag.split("}")[1]] = value.get("val") if value.tag == qn("a:srgbClr") else value.get("lastClr")
    mapping = {"tx1": "dk1", "bg1": "lt1", "tx2": "dk2", "bg2": "lt2"}
    master = slide.slide_layout.slide_master.element.find(qn("p:clrMap"))
    if master is not None:
        mapping.update(master.attrib)
    for source in (slide.slide_layout, slide):               # an override replaces the master's map
        override = source._element.find(qn("p:clrMapOvr") + "/" + qn("a:overrideClrMapping"))
        if override is not None:
            mapping.update(override.attrib)
    base = dict(colours)
    colours.update({alias: base.get(name) for alias, name in mapping.items()})
    return colours


def colour_of(fill_parent, theme):
    """Hex of the solidFill child of an element, or None when it cannot be told."""
    fill = fill_parent.find(qn("a:solidFill")) if fill_parent is not None else None
    if fill is None or not len(fill):
        return None
    node = fill[0]
    if node.tag == qn("a:srgbClr"):
        value = node.get("val")
    elif node.tag == qn("a:schemeClr"):
        value = theme.get(node.get("val"))
    else:
        return None
    mods = {m.tag.split("}")[1]: int(m.get("val", "0")) / 100000 for m in node}
    if value is None or set(mods) - {"lumMod", "lumOff"}:
        return None
    if mods:          # close enough for contrast: scale towards black, shift towards white
        value = "".join(f"{min(255, round(int(value[i:i + 2], 16) * mods.get('lumMod', 1) + 255 * mods.get('lumOff', 0))):02X}"
                        for i in (0, 2, 4))
    return value


def contrast(a, b):
    def lum(h):
        c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        c = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def _inside(box, x, y):
    return None not in box and box[0] <= x <= box[0] + box[2] and box[1] <= y <= box[1] + box[3]


def backdrop(slide, shape, box, below, theme):
    """Colour behind the text of `shape`: its own fill, the topmost filled shape under it, or the background."""
    own = colour_of(shape._element.find(qn("p:spPr")), theme)
    if own:
        return own
    if shape.is_placeholder and shape._element.find(qn("p:spPr") + "/" + qn("a:noFill")) is None:
        for holder in slide.slide_layout.placeholders:
            if holder.placeholder_format.idx == shape.placeholder_format.idx:
                inherited = colour_of(holder._element.find(qn("p:spPr")), theme)
                if inherited:
                    return inherited
    x, y = box[0] + box[2] / 2, box[1] + box[3] / 2
    layers = [(s, b) for s, b in below]
    for source in (slide.slide_layout, slide.slide_layout.slide_master):
        layers = [(s, (s.left, s.top, s.width, s.height)) for s in source.shapes if not s.is_placeholder] + layers
    for other, area in reversed(layers):
        if _inside(area, x, y):
            if is_picture(other):
                return None
            colour = colour_of(other._element.find(qn("p:spPr")), theme)
            if colour:
                return colour
    for source in (slide, slide.slide_layout, slide.slide_layout.slide_master):
        background = source._element.find(qn("p:cSld") + "/" + qn("p:bg"))
        if background is not None:
            return colour_of(background.find(qn("p:bgPr")), theme)
    return theme.get("bg1")


def low_contrast(slide, shape, box, below, theme):
    """Worst (ratio, needed) among the runs, when below the minimum."""
    if None in box:
        return None
    behind = backdrop(slide, shape, box, below, theme)
    if behind is None:
        return None
    style = shape._element.find(qn("p:style") + "/" + qn("a:fontRef"))
    worst = None
    for _, _, size, bold, props in runs_of(shape, slide):
        colour = next((c for c in (colour_of(p, theme) for p in props) if c), None)
        if colour is None and not shape.is_placeholder:
            if style is not None and len(style) and style[0].tag == qn("a:schemeClr"):
                colour = theme.get(style[0].get("val"))
            else:
                colour = theme.get("tx1")
        if colour is None:
            continue
        needed = 3.0 if size >= 18 or (bold and size >= 14) else 4.5
        ratio = contrast(colour, behind)
        if ratio < needed - 0.05 and (worst is None or ratio < worst[0]):
            worst = (ratio, needed)
    return worst


def chart_defects(shape):
    chart = shape.chart
    try:
        readable = list(chart.plots)
    except (ValueError, NotImplementedError, KeyError, IndexError):
        readable = []
    if not readable:
        raise ValueError("chart type not handled")
    if not any(v is not None for plot in chart.plots for s in plot.series for v in s.values):
        return ["no data"]
    try:
        kind = chart.chart_type.name
        series = [(s, [v for v in s.values if v is not None]) for s in chart.plots[0].series]
    except (ValueError, NotImplementedError, KeyError, IndexError):
        raise ValueError("chart type not handled") from None
    out = []
    values = [v for _, vs in series for v in vs]
    bars = "COLUMN" in kind or "BAR" in kind
    if bars and len(chart.plots[0].series) == 1:
        vary = chart.plots[0]._element.find(qn("c:varyColors"))
        if vary is None or vary.get("val") != "0":
            out.append("one colour per bar in a single series (set vary_by_categories = False)")
    if bars and values and min(values) < 0:
        for one, _ in series:
            flags = [one._element.find(qn("c:invertIfNegative"))]
            flags += [p.find(qn("c:invertIfNegative")) for p in one._element.findall(qn("c:dPt"))]
            if any(f is None or f.get("val", "1") != "0" for f in flags):
                out.append("negative bars are drawn inverted (invisible): set invert_if_negative = False")
                break
        low = chart._chartSpace.find(".//" + qn("c:catAx") + "/" + qn("c:tickLblPos"))
        if low is None or low.get("val") != "low":
            out.append("category labels cross the negative bars: set tick_label_position = LOW")
    if bars and values and min(values) > 0 and "STACKED_100" not in kind:
        try:
            floor = chart.value_axis.minimum_scale
        except (ValueError, IndexError):
            floor = 0
        if (floor is not None and floor > 0) or (floor is None and min(values) > max(values) * 5 / 6):
            out.append("bar axis does not start at zero: set value_axis.minimum_scale = 0")
    if ("PIE" in kind or "DOUGHNUT" in kind) and len(values) > 6:
        out.append(f"{len(values)} slices: group the small ones, at most 6")
    if len(series) > 6:
        out.append(f"{len(series)} series: too many to tell apart, keep at most 5")
    return out


def overlaps(items, slide):
    """Pairs of (text box | picture | chart | table) that cover each other; a box holding only fill does not count."""
    solid = []
    for shape, (left, top, w, h) in items:
        if None in (left, top, w, h) or shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            continue
        if getattr(shape, "has_text_frame", False) and shape.has_text_frame:
            if not shape.text_frame.text.strip():
                continue
            # only the height the text really uses, placed where the anchor puts it
            used = min(h, int(text_height(shape, slide, w) * 12700))
            anchor = shape.text_frame.vertical_anchor
            name = anchor.name if anchor is not None else ""
            if shape.is_placeholder and anchor is None and shape.element.ph.get("type") in ("title", "ctrTitle"):
                name = "BOTTOM"
            offset = h - used if name == "BOTTOM" else (h - used) // 2 if name == "MIDDLE" else 0
            solid.append((shape, (left, top + offset, w, used)))
        elif is_picture(shape) or getattr(shape, "has_chart", False) and shape.has_chart \
                or getattr(shape, "has_table", False) and shape.has_table:
            solid.append((shape, (left, top, w, h)))
    for i, (a, (ax, ay, aw, ah)) in enumerate(solid):
        for b, (bx, by, bw, bh) in solid[i + 1:]:
            shared = max(0, min(ax + aw, bx + bw) - max(ax, bx)) * max(0, min(ay + ah, by + bh) - max(ay, by))
            if shared > 0.15 * max(1, min(aw * ah, bw * bh)):
                yield a.name, b.name


# what a template leaves to be filled
MARKER = re.compile(r"\{\{[^{}]*\}\}|<<[^<>]{1,60}>>|\[\s*[●•…_]+\s*\]|_{4,}|\bXX[/.\-]XX[/.\-](?:XXXX|XX|\d{4}|\d{2})"
                    r"|\[(?:INSERIRE|INSERT|DA COMPLETARE|NOME|DATA|IMPORTO|CLIENTE|TODO|TBD)\b[^\]]*\]")


def _xlsx_strings(blob):
    with zipfile.ZipFile(io.BytesIO(blob)) as book:
        if "xl/sharedStrings.xml" not in book.namelist():
            return []
        return [n.text or "" for n in etree.fromstring(book.read("xl/sharedStrings.xml")).iter("{*}t")]


def package_texts(source, unreadable=None):
    """(part, text) for every piece of text in the file: paragraphs of slides, notes, layouts, SmartArt and comments,
    chart strings and data, alternative text, document properties and external link addresses. Parts that cannot be
    read are added to `unreadable`."""
    unreadable = [] if unreadable is None else unreadable
    with zipfile.ZipFile(source) as package:
        for name in sorted(package.namelist()):
            low = name.lower()
            try:
                if low.endswith(".rels"):
                    for rel in etree.fromstring(package.read(name)):
                        if rel.get("TargetMode") == "External":
                            yield name, rel.get("Target", "")
                    continue
                if low.startswith("ppt/embeddings/") and low.endswith((".xlsx", ".xlsm")):   # the data behind a chart
                    for text in _xlsx_strings(package.read(name)):
                        yield name, text
                    continue
                if not low.endswith(".xml") or not low.startswith(("ppt/", "docprops/")):
                    continue
                root = etree.fromstring(package.read(name))
            except (zipfile.BadZipFile, etree.XMLSyntaxError, KeyError, NotImplementedError, RuntimeError):
                unreadable.append(name)
                continue
            if low.startswith(("ppt/slidelayouts/", "ppt/slidemasters/", "ppt/notesmasters/", "ppt/handoutmasters/")):
                for shape in [sp for sp in root.iter(qn("p:sp")) if sp.find(".//" + qn("p:ph")) is not None]:
                    shape.getparent().remove(shape)            # prompt text of placeholders is never shown
            for paragraph in root.iter(qn("a:p")):
                yield name, "".join(t.text or "" for t in paragraph.iter(qn("a:t")))
            for node in root.iter(etree.Element):
                tag = node.tag.split("}")[-1]
                if tag in ("v", "text", "title", "lpstr", "lpwstr", "Company", "Manager") and not len(node) and node.text:
                    yield name, node.text
                for attr in ("descr", "title"):
                    if node.get(attr):
                        yield name, node.get(attr)


def unfilled(path, unreadable=None):
    found = {}
    for part, text in package_texts(path, unreadable):
        for match in MARKER.finditer(text):
            found.setdefault((part, match.group()), 0)
            found[(part, match.group())] += 1
    return [f"{part}: placeholder {marker!r} not filled ({count}x)" for (part, marker), count in found.items()]


CHECKED_SHAPES = {qn(t) for t in ("p:sp", "p:pic", "p:cxnSp", "p:grpSp", "p:graphicFrame", "p:nvGrpSpPr", "p:grpSpPr",
                                  "p:extLst")}


def not_checked(prs):
    """What --check cannot look into."""
    out = []
    for number, slide in enumerate(prs.slides, start=1):
        at = f"slide {number}"
        for node in slide.shapes._spTree.iter():
            if node.getparent() is not None and node.getparent().tag in (qn("p:spTree"), qn("p:grpSp")) \
                    and node.tag not in CHECKED_SHAPES:
                out.append(f"{at}: content of type '{str(node.tag).split('}')[-1]}' (equation, ink, newer chart...)")
        for frame in slide.shapes._spTree.iter(qn("p:graphicFrame")):
            data = frame.find(qn("a:graphic") + "/" + qn("a:graphicData"))
            kind = data.get("uri", "").rsplit("/", 1)[-1] if data is not None else ""
            name = frame.find(".//" + qn("p:cNvPr")).get("name")
            if kind == "diagram":
                out.append(f"{at}: the layout of SmartArt '{name}'")
            elif kind == "ole":
                out.append(f"{at}: the content of the embedded object '{name}'")
            elif kind not in ("chart", "table"):
                out.append(f"{at}: the object '{name}' ({kind or 'unknown'})")
    return out


def notes_text(slide):
    frame = slide.notes_slide.notes_text_frame if slide.has_notes_slide else None
    return frame.text.strip() if frame is not None else ""


def _paragraphs(body):
    """Text of each paragraph of a txBody; fields (slide number, date) change by themselves and are left out."""
    out = []
    for paragraph in body.findall(qn("a:p")):
        out.append("".join(c.findtext(qn("a:t"), "") if c.tag == qn("a:r") else " " if c.tag == qn("a:br") else ""
                           for c in paragraph))
    return out


def _links(slide, element, slide_ids):
    out = []
    for node in element.iter(qn("a:hlinkClick"), qn("a:hlinkHover"), qn("a:hlinkMouseOver")):
        rid, target = node.get(qn("r:id")), ""
        if rid:
            rel = slide.part.rels[rid] if rid in slide.part.rels else None
            if rel is not None:
                target = rel.target_ref if rel.is_external else f"slide {slide_ids.get(rel.target_part, '?')}"
        out.append((node.tag.split("}")[1], node.get("action", ""), target))
    return out


def _shapes(slide, slide_ids):
    """{(shape id, n): what the shape holds}."""
    out, seen = {}, Counter()
    for shape, box in walk(slide.shapes):
        element = shape._element
        props = element.find("./*/" + qn("p:cNvPr"))
        number = props.get("id") if props is not None else "?"
        seen[number] += 1
        group = element.tag == qn("p:grpSp")
        body = element.find(qn("p:txBody"))
        picture = []
        for blip in (element.iter(qn("a:blip")) if not group else ()):
            rid = blip.get(qn("r:embed"))
            if rid in slide.part.rels and not slide.part.rels[rid].is_external:
                picture.append(hashlib.sha256(slide.part.rels[rid].target_part.blob).hexdigest())
        fitted = body is not None and body.find(qn("a:bodyPr") + "/" + qn("a:spAutoFit")) is not None
        table = element.find(".//" + qn("a:tbl")) if element.tag == qn("p:graphicFrame") else None
        out[number, seen[number]] = {
            "name": props.get("name", "") if props is not None else "",
            # PowerPoint recomputes the height of tables and self-sizing boxes: not compared
            "box": box if table is None and not fitted else box[:3],
            "text": _paragraphs(body) if body is not None else [],
            "rows": [tuple("\n".join(_paragraphs(cell.find(qn("a:txBody")))) if cell.find(qn("a:txBody")) is not None
                           else "" for cell in row.findall(qn("a:tc"))) for row in table.findall(qn("a:tr"))]
            if table is not None else [],
            "links": _links(slide, props if group else element, slide_ids),
            "ends": [(n.tag.split("}")[1], n.get("id"), n.get("idx")) for n in element.iter(qn("a:stCxn"), qn("a:endCxn"))]
            if element.tag == qn("p:cxnSp") else [],
            "picture": picture,
            "alt": [(props.get(a) or "").strip() for a in ("descr", "title")] if props is not None else ["", ""],
        }
    return out


def _moved(a, b):
    return any((x is None) != (y is None) or x is not None and abs(x - y) > 18288 for x, y in zip(a, b))   # 0.02 in


def _shape_changes(at, old, new, lost, gone):
    what = f"slide {at}: '{old['name']}'"
    if old["box"] and new["box"] and _moved(old["box"], new["box"]):
        def inch(box):
            return ", ".join(f"{inches(v):.2f}" for v in box)
        gone.append(f"{what} moved or resized: ({inch(old['box'])}) -> ({inch(new['box'])})")
    if old["text"] != new["text"]:
        if len(new["text"]) < len(old["text"]) and any(t.strip() for t in old["text"]):
            lost.append(f"slide {at}: a text box or some of its paragraphs removed: "
                        f"{' / '.join(t for t in old['text'] if t not in new['text'])[:80]!r}")
        for tag, i, j, k, l in difflib.SequenceMatcher(None, old["text"], new["text"], autojunk=False).get_opcodes():
            if tag in ("replace", "delete"):
                after = " / ".join(new["text"][k:l])
                gone += [f"{what}: {line!r} -> {after!r}" for line in old["text"][i:j] if line.strip()]
    if old["rows"] != new["rows"] and Counter(old["rows"]) == Counter(new["rows"]):
        left = list(enumerate(old["rows"], start=1))
        order = [left.pop(next(n for n, (_, row) in enumerate(left) if row == wanted))[0] for wanted in new["rows"]]
        gone.append(f"{what}: rows reordered, now in this order of the original rows: {order}")
    elif old["rows"] != new["rows"]:
        for tag, i, j, k, l in difflib.SequenceMatcher(None, old["rows"], new["rows"], autojunk=False).get_opcodes():
            if tag == "replace" and j - i == l - k:
                for offset in range(j - i):
                    a, b = old["rows"][i + offset], new["rows"][k + offset]
                    for column in range(max(len(a), len(b))):
                        was = a[column] if column < len(a) else ""
                        now = b[column] if column < len(b) else ""
                        if was != now:
                            gone.append(f"{what} row {i + offset + 1} column {column + 1}: {was!r} -> {now!r}")
            elif tag in ("replace", "delete"):
                gone += [f"{what} row {n + 1} {old['rows'][n]} -> {new['rows'][k:l]}" for n in range(i, j)]
    missing = Counter(old["links"]) - Counter(new["links"])
    if missing:
        shown = ", ".join(target or action for _, action, target in missing)
        if len(new["links"]) < len(old["links"]):
            lost.append(f"slide {at}: link removed from '{old['name']}': {shown}")
        else:
            gone.append(f"{what}: link changed, was {shown}")
    if old["ends"] != new["ends"]:
        gone.append(f"{what}: connector ends changed")
    for label, was, is_now in zip(("alternative text", "alternative title"), old["alt"], new["alt"]):
        if was and not is_now:
            lost.append(f"slide {at}: {label} removed from '{old['name']}': {was[:80]!r}")
        elif was != is_now:
            gone.append(f"{what} {label}: {was[:80]!r} -> {is_now[:80]!r}")
    if old["picture"] != new["picture"]:
        gone.append(f"{what}: picture changed")


def text_changes(before, after):
    """(lost, gone): what disappeared, and every other difference of text, place, link or order, shape by shape."""
    lost, gone = [], []
    now = {s.slide_id: (n, s) for n, s in enumerate(after.slides, start=1)}
    ids = [{s.part: s.slide_id for s in deck.slides} for deck in (before, after)]
    order = [s.slide_id for s in before.slides if s.slide_id in now]
    kept = [i for i in now if i in set(order)]
    if order != kept:
        place = {sid: n for n, sid in enumerate((s.slide_id for s in before.slides), start=1)}
        gone.append(f"slide order changed: now {[place[i] for i in kept]} (numbers of the original)")
    for number, slide in enumerate(before.slides, start=1):
        at, current = now.get(slide.slide_id, (None, None))
        old = _shapes(slide, ids[0])
        if current is None:
            gone += [f"slide {number}: {t!r}" for s in old.values() for t in s["text"] + [c for r in s["rows"] for c in r]
                     if t.strip()]
            continue
        new = _shapes(current, ids[1])
        for key, shape in old.items():
            if key in new:
                _shape_changes(at, shape, new[key], lost, gone)
                continue
            texts = " / ".join(shape["text"] + [c for r in shape["rows"] for c in r]).strip(" /")
            lost.append(f"slide {at}: shape '{shape['name']}' removed" + (f": {texts[:80]!r}" if texts else ""))
        was, is_now = notes_text(slide), notes_text(current)
        if was != is_now:
            if not is_now:
                lost.append(f"slide {at}: speaker notes removed")
            gone.append(f"slide {at} notes: {was[:80]!r} -> {is_now[:80]!r}")
    return lost, gone


def _number(text):
    try:
        return f"{float(text):.12g}"
    except (TypeError, ValueError):
        return text or ""


def chart_values(slide):
    """(series, categories, values) of every chart of the slide, as cached in the chart XML."""
    out = []
    for rel in slide.part.rels.values():
        if not rel.is_external and rel.reltype.endswith("/chart"):
            for one in etree.fromstring(rel.target_part.blob).iter(qn("c:ser")):
                out.append(tuple(tuple(_number(v.text) for v in node.iter(qn("c:v"))) if node is not None else ()
                                 for node in (one.find(qn("c:" + tag)) for tag in ("tx", "cat", "val", "yVal"))))
    return sorted(out)


def chart_titles(slide):
    """Title of every chart of the slide: its text, "(automatic)", or "" when the chart shows none."""
    out = []
    for rel in slide.part.rels.values():
        if not rel.is_external and rel.reltype.endswith("/chart"):
            title = etree.fromstring(rel.target_part.blob).find(qn("c:chart") + "/" + qn("c:title"))
            out.append("" if title is None else
                       "".join(t.text or "" for t in title.iter(qn("a:t"), qn("c:v"))) or "(automatic)")
    return sorted(out)


def alternate_content(slide):
    return [n for n in slide._element.cSld.iter() if str(n.tag).endswith("}AlternateContent")]


def _meaning(node):
    """Elements, attributes and text of an XML tree, without namespace prefixes or declarations."""
    return [(n.tag, sorted(n.attrib.items()), (n.text or "").strip()) for n in node.iter(etree.Element)]


def content_changes(before, after):
    """Chart values and AlternateContent that differ, slide by slide."""
    out = []
    now = {s.slide_id: (n, s) for n, s in enumerate(after.slides, start=1)}
    for number, slide in enumerate(before.slides, start=1):
        if slide.slide_id not in now:
            continue
        at, current = now[slide.slide_id]
        was, is_now = chart_titles(slide), chart_titles(current)
        if was != is_now:
            out.append(f"slide {at}: chart title changed from {was} to {is_now} ('' = not shown)")
        old, new = chart_values(slide), chart_values(current)
        if old != new:
            def short(data):
                return "; ".join(f"{' '.join(t)}: {', '.join(v or y)}" for t, _, v, y in data)[:100]
            out.append(f"slide {at}: chart data changed from [{short(old)}] to [{short(new)}]")
        if [_meaning(n) for n in alternate_content(slide)] != [_meaning(n) for n in alternate_content(current)]:
            out.append(f"slide {at}: AlternateContent (equation, ink, newer chart...) changed")
    return out


# written by PowerPoint for itself, or rebuilt at every save: not content
_HOUSEKEEPING = ("docprops/", "[content_types]", "ppt/slides/", "ppt/notesslides/", "ppt/presentation.xml",
                 "ppt/viewprops", "ppt/presprops", "ppt/tablestyles", "ppt/printersettings/", "ppt/changesinfos/",
                 "ppt/revisioninfo", "ppt/charts/style", "ppt/charts/colors")   # chart editor gallery


def _digest(name, data):
    """What a part says, not how it was written: texts and values of XML and workbooks, bytes of the rest."""
    low = name.lower()
    try:
        if low.endswith((".xlsx", ".xlsm")):
            with zipfile.ZipFile(io.BytesIO(data)) as book:
                strings = _xlsx_strings(data)
                sheets = []
                for sheet in sorted(n for n in book.namelist() if n.lower().startswith("xl/worksheets/")
                                    and n.lower().endswith(".xml")):
                    cells = []
                    for cell in etree.fromstring(book.read(sheet)).iter("{*}c"):
                        value = cell.findtext("{*}v")
                        if cell.get("t") == "s" and value is not None:
                            value = strings[int(value)]
                        value = value if value is not None else "".join(t.text or "" for t in cell.iter("{*}t"))
                        formula = cell.findtext("{*}f") or ""
                        if value or formula:
                            cells.append((cell.get("r"), _number(value), formula))
                    sheets.append(cells)
            data = repr(sorted(sheets)).encode()
        elif low.endswith((".xml", ".vml")):
            root = etree.fromstring(data)
            if "master" in low or "layout" in low:             # prompt text of placeholders is never shown
                for shape in [sp for sp in root.iter(qn("p:sp")) if sp.find(".//" + qn("p:ph")) is not None]:
                    shape.getparent().remove(shape)
            said = []
            for node in root.iter(etree.Element):
                tag = node.tag.split("}")[-1]
                if low.startswith("ppt/theme/"):
                    said += [(tag, node.get(a)) for a in ("val", "lastClr", "typeface")
                             if node.get(a) and tag in ("srgbClr", "sysClr", "latin")]
                elif tag != "f" and node.text and node.text.strip() and node.getparent() is not None \
                        and node.getparent().tag != qn("a:fld"):
                    said.append((tag, _number(node.text.strip())))
            data = repr(said).encode()
    except (zipfile.BadZipFile, etree.XMLSyntaxError, KeyError, ValueError, IndexError, RuntimeError,
            NotImplementedError):
        pass                                                   # unreadable: compare the bytes
    return hashlib.sha256(data).hexdigest()


def _parts(path):
    """{name: digest} of the parts not read as slides and notes."""
    with zipfile.ZipFile(path) as package:
        # the look of the speaker notes and handout pages: PowerPoint replaces it with its own, only presence counts
        aside = set()
        for name in package.namelist():
            if re.fullmatch(r"(?i)ppt/(notes|handout)masters/_rels/.+\.rels", name):
                aside |= {posixpath.basename(r.get("Target", "")).lower()
                          for r in etree.fromstring(package.read(name)) if r.get("Type", "").endswith("/theme")}
        return {name: "" if name.lower().startswith("ppt/theme/") and posixpath.basename(name).lower() in aside
                else _digest(name, package.read(name)) for name in package.namelist()
                if not name.lower().endswith((".rels", "/")) and not name.lower().startswith(_HOUSEKEEPING)}


def _kind(name):
    """Family of a part, whatever PowerPoint calls the file at the next save."""
    folder, _, leaf = name.lower().rpartition("/")
    stem, _, extension = leaf.rpartition(".")
    if folder.endswith(("embeddings", "media")):
        return f"{folder}/*.{extension}"
    return f"{folder}/{re.sub(r'[0-9]+', '', stem)}.{extension}"


def part_changes(before, after):
    """(lost, changed) among the parts of the two files."""
    old, new = _parts(before), _parts(after)

    def contents(parts):                   # how many parts of each kind say what; identical pictures can be stored once
        pairs = [(_kind(n), d) for n, d in parts.items()]
        return Counter(set(p for p in pairs if "/media/" in p[0])) + Counter(p for p in pairs if "/media/" not in p[0])

    had, has = contents(old), contents(new)
    now = Counter()
    for (kind, _), count in has.items():
        now[kind] += count
    then = Counter()
    for (kind, _), count in had.items():
        then[kind] += count
    lost = [f"package: {count - now[kind]} part(s) like {kind} of the original are gone"
            for kind, count in then.items() if count > now[kind]]
    missing, changed = had - has, []
    for name, digest in sorted(old.items()):
        if missing[_kind(name), digest] > 0:
            missing[_kind(name), digest] -= 1
            changed.append(f"part {name}: its content is not in the new file")
    return lost, changed


def signed(path):
    with zipfile.ZipFile(path) as package:
        return any(n.lower().startswith("_xmlsignatures/") for n in package.namelist())


def package_problems(path):
    """Broken relationships, parts without content type, slides no longer listed: read from the zip itself."""
    problems = []
    with zipfile.ZipFile(path) as package:
        names = set(package.namelist())
        twice = Counter(n.lower() for n in package.namelist())
        problems += [f"package: {n} is stored {c} times under the same name: PowerPoint cannot open the file and one "
                     "content is lost" for n, c in twice.items() if c > 1]
        types = etree.fromstring(package.read("[Content_Types].xml"))
        defaults = {e.get("Extension", "").lower() for e in types if e.tag.endswith("}Default")}
        overrides = {e.get("PartName", "").lstrip("/") for e in types if e.tag.endswith("}Override")}
        for name in sorted(names):
            if not name.endswith("/") and name != "[Content_Types].xml" and name not in overrides \
                    and name.rsplit(".", 1)[-1].lower() not in defaults:
                problems.append(f"package: no content type for {name}")
        shown = set()
        charts = {}
        for name in sorted(n for n in names if n.lower().endswith(".rels")):
            folder = posixpath.dirname(posixpath.dirname(name))
            source = posixpath.join(folder, posixpath.basename(name)[:-5])
            listed = None
            if source == "ppt/presentation.xml":
                listed = {e.get(qn("r:id")) for e in etree.fromstring(package.read(source)).iter(qn("p:sldId"))}
            for rel in etree.fromstring(package.read(name)):
                if rel.get("TargetMode") == "External":
                    continue
                target = rel.get("Target", "").split("#")[0]
                part = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join(folder, target))
                if target and target != "NULL" and part not in names:
                    problems.append(f"package: broken relationship in {source or 'the package'} -> {target}")
                if source.startswith("ppt/slides/") and rel.get("Type", "").endswith(("/chart", "/chartEx")):
                    charts.setdefault(part, set()).add(source)
                if listed is not None and rel.get("Id") in listed:
                    shown.add(part)
        problems += [f"package: {part} is shared by {len(users)} slides ({', '.join(sorted(users))}): PowerPoint cannot "
                     "open such a file" for part, users in sorted(charts.items()) if len(users) > 1]
        for name in sorted(names):
            if re.fullmatch(r"ppt/slides/[^/]+\.xml", name) and name not in shown:
                problems.append(f"package: {name} is not in the slide list but its text is still in the file")
    return problems


def _inventory(slide):
    shapes = [s for s, _ in walk(slide.shapes)]
    xml = slide._element
    rels = Counter(rel.reltype.rsplit("/", 1)[-1] for rel in slide.part.rels.values())
    frames = [d.get("uri", "") for d in slide.shapes._spTree.iter(qn("a:graphicData"))]
    charts = [etree.fromstring(rel.target_part.blob) for rel in slide.part.rels.values()
              if not rel.is_external and rel.reltype.endswith("/chart")]
    return {
        "pictures": sum(is_picture(s) for s in shapes),
        "charts": rels["chart"] + rels["chartEx"],
        "chart series": sum(len(list(c.iter(qn("c:ser")))) for c in charts),
        "tables": sum(uri.endswith("/table") for uri in frames),
        "table rows": len(list(slide.shapes._spTree.iter(qn("a:tr")))),
        "SmartArt": rels["diagramData"],
        "embedded objects": rels["oleObject"] + rels["package"],
        "media": rels["video"] + rels["audio"] + rels["media"],
        "comments": rels["comments"],
        "alternate content": len(alternate_content(slide)),
        "speaker notes": int(bool(notes_text(slide))),
        "transition": int(bool(xml.findall(".//" + qn("p:transition")))),
        "animations": int(xml.find(qn("p:timing")) is not None),
        "hidden state": int(xml.get("show") == "0"),
    }


def compare(before, after):
    """What the edit lost, slide by slide (slides are matched by their id)."""
    problems = []
    if _moved((before.slide_width, before.slide_height), (after.slide_width, after.slide_height)):
        problems.append("the slide size changed")
    now = {s.slide_id: (n, s) for n, s in enumerate(after.slides, start=1)}
    for number, slide in enumerate(before.slides, start=1):
        if slide.slide_id not in now:
            title = slide.shapes.title.text if slide.shapes.title is not None else ""
            problems.append(f"slide {number} of the original is gone: {title!r}")
            continue
        at, current = now[slide.slide_id]
        old, new = _inventory(slide), _inventory(current)
        for key, value in old.items():
            if new[key] < value or (key == "hidden state" and new[key] != value):
                problems.append(f"slide {at}: {key} lost ({value} in the original, {new[key]} now)")
    return problems


def describe(prs):
    print(f"== deck: {len(prs.slides)} slide(s), {inches(prs.slide_width):.2f} x {inches(prs.slide_height):.2f} in")
    for number, slide in enumerate(prs.slides, start=1):
        title = slide.shapes.title.text if slide.shapes.title is not None else None
        notes = notes_text(slide)
        print(f"-- slide {number} [{slide.slide_layout.name}] title={title!r} notes={'yes' if notes else 'no'}")
        for shape, (left, top, w, h) in walk(slide.shapes):
            try:
                kind = str(shape.shape_type).split(".")[-1].split(" ")[0] if shape.shape_type else "?"
            except (NotImplementedError, ValueError):
                kind = "?"
            excerpt = text_of(shape).replace("\n", " / ")[:60]
            print(f"   {shape.name[:24]:24} {kind:14} ({inches(left):.1f},{inches(top):.1f}) "
                  f"{inches(w):.1f}x{inches(h):.1f} {excerpt}")


NOT_A_PACKAGE = ("cannot read {}: not a .pptx/.potx file (missing, password protected or an old .ppt). Ask for an "
                 "unprotected .pptx")


FURNITURE = (PP_PLACEHOLDER.SLIDE_NUMBER, PP_PLACEHOLDER.DATE, PP_PLACEHOLDER.FOOTER)


def check(prs, skipped=None):
    """Problems found; what could not be examined is added to `skipped`."""
    problems = []
    skipped = [] if skipped is None else skipped
    width, height = prs.slide_width, prs.slide_height
    titles = Counter()
    for number, slide in enumerate(prs.slides, start=1):
        at = f"slide {number}"
        title = slide.shapes.title.text.strip() if slide.shapes.title is not None else ""
        if not title:
            problems.append(f"{at}: no title (needed for navigation and accessibility)")
        else:
            titles[title] += 1
        words, body_words, filled = 0, 0, 0.0
        # a diagram, an embedded object, a newer chart: something to look at, even if not examined here
        graphics = bool(alternate_content(slide)) or slide.shapes._spTree.find(".//" + qn("p:graphicFrame")) is not None
        try:
            theme = theme_of(slide)
        except Exception as error:                      # any odd theme: say so, do not stop
            theme = {}
            skipped.append(f"{at}: colours and contrast, theme not readable ({type(error).__name__})")
        items = list(walk(slide.shapes))

        def examine(index, shape, box):
            nonlocal words, body_words, filled, graphics, problems
            left, top, w, h = box
            furniture = shape.is_placeholder and shape.placeholder_format.type in FURNITURE
            is_title = shape.is_placeholder and shape.placeholder_format.type in (PP_PLACEHOLDER.TITLE,
                                                                                 PP_PLACEHOLDER.CENTER_TITLE)
            if left is not None and w is not None:
                if left < 0 or top < 0 or left + w > width + 12700 or top + h > height + 12700:
                    problems.append(f"{at}: '{shape.name}' extends beyond the slide")
            if shape.is_placeholder and getattr(shape, "has_text_frame", False) and shape.has_text_frame \
                    and not shape.text_frame.text.strip() and not furniture:
                problems.append(f"{at}: empty placeholder '{shape.name}' (fill it or delete it)")
            if is_picture(shape) or getattr(shape, "has_chart", False) and shape.has_chart \
                    or getattr(shape, "has_table", False) and shape.has_table:
                graphics = True
            if shape._element.tag == qn("p:cxnSp"):          # a drawn diagram, e.g. a timeline
                graphics = True
            elif shape.shape_type == MSO_SHAPE_TYPE.AUTO_SHAPE and w and h \
                    and colour_of(shape._element.find(qn("p:spPr")), theme):
                filled += w * h
            if getattr(shape, "has_chart", False) and shape.has_chart:
                problems += [f"{at}: chart '{shape.name}': {d}" for d in chart_defects(shape)]
            if furniture:
                return
            frames = frames_of(shape)
            if frames:
                count = sum(len(f.text.split()) for f in frames)
                words += count
                body_words += 0 if is_title else count
            small = set()
            if getattr(shape, "has_text_frame", False) and shape.has_text_frame and shape.text_frame.text.strip():
                if estimated_overflow(shape, slide, w, h):
                    problems.append(f"{at}: text in '{shape.name}' probably overflows its box")
                small = {size for _, _, size, _, _ in runs_of(shape, slide) if size < MIN_PT}
                worst = low_contrast(slide, shape, box, items[:index], theme)
                if worst:
                    problems.append(f"{at}: low contrast in '{shape.name}' ({worst[0]:.1f}:1, needs {worst[1]}:1)")
                if not is_title and w and h:
                    filled += min(h, text_height(shape, slide, w) * 12700) * w
            elif frames:
                small = {r.font.size.pt for f in frames for p in f.paragraphs for r in p.runs
                         if r.font.size is not None and r.font.size.pt < MIN_PT and r.text.strip()}
            if small:
                problems.append(f"{at}: '{shape.name}' uses text smaller than {MIN_PT} pt ({sorted(small)})")
            if is_picture(shape) and not has_alt(shape._element.nvPicPr.cNvPr.get("descr") or ""):
                problems.append(f"{at}: picture '{shape.name}' has no alt text")
        for index, (shape, box) in enumerate(items):
            try:
                examine(index, shape, box)
            except Exception as error:                  # content this script does not handle
                skipped.append(f"{at}: '{shape.name}' ({type(error).__name__}: {str(error)[:80]})")
        try:
            problems += [f"{at}: '{first}' and '{second}' overlap" for first, second in overlaps(items, slide)]
        except Exception as error:
            skipped.append(f"{at}: overlaps ({type(error).__name__})")
        kind = slide.slide_layout._element.get("type")
        quiet = kind in ("title", "secHead", "blank") or slide.slide_layout.name in ("Citazione", "Chiusura")
        if not quiet and not graphics and body_words < 12 and filled < 0.08 * width * height:
            problems.append(f"{at}: nearly empty (add content, a visual, or merge it with another slide)")
        if words > MAX_WORDS:
            problems.append(f"{at}: {words} words (over {MAX_WORDS}); split the slide or move detail to the notes")
    for text, count in titles.items():
        if count > 1:
            problems.append(f"title repeated on {count} slides: {text!r}")
    return problems


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", nargs="?")
    ap.add_argument("--libs", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--original", help="the file before the edit: report what was lost (implies --check)")
    args = ap.parse_args()
    if args.libs:
        print(f"python-pptx {pptx.__version__}, pillow {PIL.__version__}")
        return
    if not args.file:
        ap.error("give a file")
    for path in filter(None, (args.file, args.original)):
        if not zipfile.is_zipfile(path):
            sys.exit(NOT_A_PACKAGE.format(path))
    broken = package_problems(args.file)
    if signed(args.file):
        print("note: the file is digitally signed; any change invalidates the signature")
    try:
        prs = Presentation(_as_presentation(args.file))
    except Exception:
        print("\n".join(broken))
        raise
    describe(prs)
    if args.check or args.original:
        skipped = []
        unreadable = []
        problems = broken + check(prs, skipped) + unfilled(args.file, unreadable)
        if args.original:
            before = Presentation(_as_presentation(args.original))
            lost, gone = text_changes(before, prs)
            lost_parts, changed = part_changes(args.original, args.file)
            problems += compare(before, prs) + lost + lost_parts
            gone += content_changes(before, prs) + changed
            if gone:
                print(f"== {len(gone)} thing(s) of the original changed or gone: make sure each was meant")
                for line in gone:
                    print("  *", line)
        print(f"== check: {len(problems)} problem(s)")
        for line in problems:
            print("  -", line)
        skipped = not_checked(prs) + skipped + [f"{name}: unreadable (protected or damaged)" for name in unreadable]
        if skipped:
            print(f"== NOT checked ({len(skipped)}): look at these in the render")
            for line in skipped:
                print("  ?", line)
        sys.exit(1 if problems else 2 if skipped else 0)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # Windows console code page would mangle accents
    main()
