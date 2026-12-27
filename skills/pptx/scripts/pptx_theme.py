"""Writes a real theme into the default python-pptx template: theme colours and fonts, master text styles, and eleven
composed layouts with real placeholders, so that slides added later in PowerPoint keep the same style."""
from xml.sax.saxutils import escape

from lxml import etree
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn
from pptx.util import Inches

#                 primary   accent    light     text      muted     negative  positive
THEMES = {
    "istituzionale": ("1F3A5F", "C2701C", "EEF2F7", "1F2933", "5B6770", "B5473C", "2E7D5B"),
    "verde":         ("2D5F3F", "B7791F", "EEF4EE", "1F2A24", "5A675F", "B5473C", "2D7A5F"),
    "grafite":       ("2B2F36", "0F766E", "F1F3F4", "22262B", "5F666E", "B5473C", "2E7D5B"),
    "bordeaux":      ("6B2737", "9A6B1F", "F7F0F1", "2B2023", "6B5C60", "A63D2F", "2E7D5B"),
}
SCHEME_PREFIX = "zero1"   # name of our colour scheme: tells our decks from the user's


def contrast(a, b):
    def lum(h):
        c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        c = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def readable(colour, against="FFFFFF", ratio=4.5):
    """`colour`, darkened as little as needed to reach `ratio` against `against`."""
    colour = colour.lstrip("#").upper()
    while contrast(colour, against) < ratio:
        colour = "".join(f"{int(int(colour[i:i + 2], 16) * 0.93):02X}" for i in (0, 2, 4))
    return colour


def theme_colors(theme="istituzionale", brand=None):
    if theme not in THEMES:
        raise ValueError(f"unknown theme {theme!r}: {', '.join(THEMES)}")
    primary, accent, light, text, muted, negative, positive = THEMES[theme]
    if brand:
        brand = brand.lstrip("#").upper()
        primary = readable(brand, light)
        if primary != brand:
            print(f"note: brand colour #{brand} is too light for text; darkened to #{primary}")
    return dict(primary=primary, accent=accent, light=light, text=text, muted=muted, negative=negative,
                positive=positive)


# ---------------------------------------------------------------- XML pieces
def _emu(v):
    return int(Inches(v))


def _fill(scheme):
    return f'<a:solidFill><a:schemeClr val="{scheme}"/></a:solidFill>'


def _xfrm(box):
    x, y, w, h = box
    return f'<a:xfrm><a:off x="{_emu(x)}" y="{_emu(y)}"/><a:ext cx="{_emu(w)}" cy="{_emu(h)}"/></a:xfrm>'


def level(n, size, color="tx1", bold=False, align="l", bullet=None, font="mn", italic=False, space=8,
          bullet_color="accent2", indent=0.32):
    """One list level. `bullet` is a character, "num" for automatic numbering or None."""
    mar = indent * n if bullet else 0.0
    if bullet == "num":
        bu = f'<a:buClr><a:schemeClr val="{bullet_color}"/></a:buClr><a:buFont typeface="+mn-lt"/><a:buAutoNum type="arabicPeriod"/>'
        mar = 0.55
    elif bullet:
        bu = f'<a:buClr><a:schemeClr val="{bullet_color}"/></a:buClr><a:buFont typeface="Arial"/><a:buChar char="{bullet}"/>'
    else:
        bu = "<a:buNone/>"
    hang = (0.55 if bullet == "num" else indent) if bullet else 0.0
    return (f'<a:lvl{n}pPr marL="{_emu(mar)}" indent="{-_emu(hang)}" algn="{align}">'
            f'<a:lnSpc><a:spcPct val="100000"/></a:lnSpc><a:spcBef><a:spcPts val="{space * 100}"/></a:spcBef>{bu}'
            f'<a:defRPr sz="{int(size * 100)}" b="{int(bold)}" i="{int(italic)}">{_fill(color)}'
            f'<a:latin typeface="+{font}-lt"/></a:defRPr></a:lvl{n}pPr>')


def _ph(i, name, kind, idx, box, levels="", anchor="t", autofit=True, fill=None, pad=0.0):
    attrs = (f' type="{kind}"' if kind else "") + (f' idx="{idx}"' if idx is not None else "")
    fit = "<a:normAutofit/>" if autofit else ""
    lst = f"<a:lstStyle>{levels}</a:lstStyle>"
    body = (f'<p:txBody><a:bodyPr wrap="square" lIns="{_emu(pad)}" tIns="{_emu(max(pad / 2, 0.05))}" rIns="{_emu(pad)}" bIns="45720" anchor="{anchor}">{fit}'
            f'</a:bodyPr>{lst}<a:p><a:endParaRPr lang="it-IT"/></a:p></p:txBody>')
    if kind == "pic":
        body = f'<p:txBody><a:bodyPr/>{lst}<a:p><a:endParaRPr lang="it-IT"/></a:p></p:txBody>'
    if kind == "sldNum":
        body = body.replace('<a:endParaRPr lang="it-IT"/>',
                            '<a:fld id="{B6F15528-21DE-4FAA-801E-634DDDAF4B2B}" type="slidenum"><a:rPr lang="it-IT"/><a:t>‹#›</a:t></a:fld>')
    # without a geometry a picture placeholder has no outline and PowerPoint draws nothing
    geometry = '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>' if kind == "pic" or fill else ""
    geometry += _fill(fill) if fill else ""
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{i}" name="{escape(name)}"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr>'
            f'<p:nvPr><p:ph{attrs}/></p:nvPr></p:nvSpPr><p:spPr>{_xfrm(box)}{geometry}</p:spPr>{body}</p:sp>')


def _rect(i, box, scheme):
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{i}" name="Fondo {i}"/><p:cNvSpPr/><p:nvPr userDrawn="1"/></p:nvSpPr>'
            f'<p:spPr>{_xfrm(box)}<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>{_fill(scheme)}<a:ln><a:noFill/></a:ln>'
            '</p:spPr></p:sp>')


def _csld(name, shapes, bg=None):
    bg_xml = f'<p:bg><p:bgPr>{_fill(bg)}<a:effectLst/></p:bgPr></p:bg>' if bg else ""
    return parse_xml(f'<p:cSld {nsdecls("p", "a", "r")} name="{escape(name)}">{bg_xml}<p:spTree><p:nvGrpSpPr>'
                     '<p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/>'
                     + "".join(shapes) + '</p:spTree></p:cSld>')


def _replace_csld(element, csld):
    element.replace(element.find(qn("p:cSld")), csld)


def _footers(color="accent5", num_x=11.13, footer_w=8.0, start=20, num_w=1.5):
    small = lambda align: level(1, 11, color, align=align, space=0)
    return [_ph(start, "Piè di pagina", "ftr", 11, (0.7, 6.95, footer_w, 0.35), small("l"), "ctr", False),
            _ph(start + 1, "Numero diapositiva", "sldNum", 12, (num_x, 6.95, num_w, 0.35), small("r"), "ctr", False)]


TITLE = (0.7, 0.35, 11.93, 1.25)
BODY = (0.7, 1.9, 11.93, 4.8)


def _layouts():
    """(layout type, name, background, shapes) in the order of the default template."""
    title = lambda box=TITLE, **kw: _ph(2, "Titolo", "title", None, box, anchor="b", **kw)
    body_levels = level(1, 20, bullet="•", space=12) + level(2, 17, bullet="–", space=4) + level(3, 15, bullet="•", space=2)
    body = lambda i, idx, box, lv=body_levels, anchor="t", name="Contenuto": _ph(i, name, None, idx, box, lv, anchor)
    pale = level(1, 30, "bg1", bold=True, font="mj")
    return [
        ("title", "Copertina", "tx2", [
            _ph(2, "Titolo", "ctrTitle", None, (0.9, 1.75, 11.5, 2.45),
                level(1, 44, "bg1", bold=True, font="mj", space=0), "b"),
            _ph(3, "Sottotitolo", "subTitle", 1, (0.9, 4.45, 11.5, 1.3), level(1, 20, "bg2"))]),
        ("obj", "Titolo e contenuto", None, [title(), body(3, 1, BODY), *_footers()]),
        ("secHead", "Separatore di sezione", "bg2", [
            _rect(9, (0, 0, 0.35, 7.5), "tx2"),
            _ph(2, "Titolo", "title", None, (1.2, 1.8, 11.0, 2.2), level(1, 40, "tx2", bold=True, font="mj", space=0), "b"),
            body(3, 1, (1.2, 4.2, 11.0, 1.4), level(1, 20, "accent5"), name="Testo"), *_footers()]),
        ("twoObj", "Due contenuti", None, [
            title(), body(3, 1, (0.7, 1.9, 5.75, 4.8)), body(4, 2, (6.88, 1.9, 5.75, 4.8)), *_footers()]),
        ("twoTxTwoObj", "Confronto", None, [
            title(),
            *[_ph(n, name, None, idx, (x, 1.9, 5.75, 0.8), level(1, 20, "bg1", bold=True, space=0), "ctr",
                  fill=band, pad=0.25)
              for n, name, idx, x, band in ((3, "Intestazione sinistra", 1, 0.7, "accent5"),
                                            (5, "Intestazione destra", 3, 6.88, "tx2"))],
            *[_ph(n, name, None, idx, (x, 2.7, 5.75, 4.0), body_levels, fill="bg2", pad=0.25)
              for n, name, idx, x in ((4, "Contenuto sinistro", 2, 0.7), (6, "Contenuto destro", 4, 6.88))],
            *_footers()]),
        ("titleOnly", "Solo titolo", None, [title(), *_footers()]),
        ("blank", "Vuota", None, _footers()),
        ("objTx", "Punti e numero in evidenza", None, [
            _rect(9, (8.23, 1.9, 4.4, 4.8), "tx2"), title(), body(3, 1, (0.7, 1.9, 7.1, 4.8), anchor="ctr"),
            body(4, 2, (8.45, 2.1, 3.96, 4.4),
                 level(1, 60, "bg1", bold=True, align="ctr", space=0) + level(2, 18, "bg2", align="ctr"),
                 "ctr", "Numero in evidenza"), *_footers()]),
        ("picTx", "Immagine con testo", None, [
            title((0.7, 0.35, 6.0, 1.55)), _ph(3, "Immagine", "pic", 1, (7.2, 0, 6.133, 7.5)),
            body(4, 2, (0.7, 2.15, 6.0, 4.55), name="Testo"), *_footers(num_x=6.2, footer_w=5.4, num_w=0.5)]),
        ("cust", "Citazione", "bg2", [
            _rect(9, (1.0, 1.7, 0.09, 2.9), "accent2"),
            _ph(2, "Citazione", "title", None, (1.45, 1.3, 10.6, 3.6),
                level(1, 32, "tx2", italic=True, font="mj", space=0), "ctr"),
            body(3, 1, (1.45, 5.15, 10.6, 0.8), level(1, 18, "accent5"), name="Autore"), *_footers()]),
        ("cust", "Chiusura", "tx2", [
            _ph(2, "Titolo", "title", None, (0.9, 0.55, 11.5, 1.6), pale.replace('sz="3000"', 'sz="3600"'), "b"),
            body(3, 1, (0.9, 2.55, 11.5, 3.4), level(1, 24, "bg1", bullet="num", space=18, bullet_color="bg2"),
                 anchor="ctr", name="Richieste"),
            body(4, 13, (0.9, 6.15, 11.5, 0.6), level(1, 16, "bg2"), name="Contatto"),
            ]),
    ]


def apply_theme(prs, theme="istituzionale", brand=None, lang="it-IT"):
    """Rewrite theme, master and layouts of the DEFAULT python-pptx template. Not for user templates."""
    c = theme_colors(theme, brand)
    part = prs.slide_master.part.part_related_by(RT.THEME)
    root = etree.fromstring(part.blob)
    elements = root.find(qn("a:themeElements"))
    hexes = dict(dk1=c["text"], lt1="FFFFFF", dk2=c["primary"], lt2=c["light"], accent1=c["primary"],
                 accent2=c["accent"], accent3=c["positive"], accent4=c["negative"], accent5=c["muted"],
                 accent6="8595AB" if theme == "istituzionale" and not brand else _tint(c["primary"], 0.45),
                 hlink=c["primary"], folHlink=c["muted"])
    colours = "".join(f'<a:{k}><a:srgbClr val="{v}"/></a:{k}>' for k, v in hexes.items())
    elements.replace(elements.find(qn("a:clrScheme")),
                     parse_xml(f'<a:clrScheme {nsdecls("a")} name="{SCHEME_PREFIX} {theme}">{colours}</a:clrScheme>'))
    fonts = elements.find(qn("a:fontScheme"))
    for tag, face in (("a:majorFont", "Cambria"), ("a:minorFont", "Calibri")):
        fonts.find(qn(tag)).find(qn("a:latin")).attrib.clear()
        fonts.find(qn(tag)).find(qn("a:latin")).set("typeface", face)
    part._blob = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)

    master = prs.slide_master
    title_lv = level(1, 30, "tx2", bold=True, font="mj", space=0)
    body_lv = level(1, 20, bullet="•", space=12) + level(2, 17, bullet="–", space=4) + level(3, 15, bullet="•", space=2)
    _replace_csld(master._element, _csld("zero1", [
        _ph(2, "Titolo", "title", None, TITLE, anchor="b"), _ph(3, "Testo", "body", 1, BODY),
        *_footers()], bg="bg1"))
    styles = master._element.find(qn("p:txStyles"))
    for tag, levels in (("p:titleStyle", title_lv), ("p:bodyStyle", body_lv)):
        styles.replace(styles.find(qn(tag)), parse_xml(f'<{tag} {nsdecls("p", "a")}>{levels}</{tag}>'))

    for layout, (kind, name, bg, shapes) in zip(prs.slide_layouts, _layouts()):
        layout._element.set("type", kind)
        layout._element.set("preserve", "1")
        _replace_csld(layout._element, _csld(name, shapes, bg))
    for node in prs.part._element.iter(qn("a:defRPr")):
        node.set("lang", lang)


def _tint(hex_colour, amount):
    return "".join(f"{round(int(hex_colour[i:i + 2], 16) + (255 - int(hex_colour[i:i + 2], 16)) * amount):02X}"
                   for i in (0, 2, 4))


def is_ours(prs):
    return f'name="{SCHEME_PREFIX} '.encode() in prs.slide_master.part.part_related_by(RT.THEME).blob
