#!/usr/bin/env python3
"""Create a fillable A4 form (AcroForm) from a JSON spec: labelled, aligned fields, tab order = spec order.

  python make_form.py SPEC.json OUT.pdf [--theme verde] [--brand "#RRGGBB"]

{"title": "...", "org": "...", "intro": "...", "theme": "istituzionale",
 "sections": [{"title": "Dati", "fields": [
    {"name": "cognome", "label": "Cognome", "half": true, "required": true},
    {"name": "note", "label": "Note", "type": "multiline", "lines": 5},
    {"name": "turno", "label": "Turno", "type": "choice", "options": ["Mattino", "Pomeriggio"]},
    {"name": "contratto", "label": "Contratto", "type": "radio", "options": ["Determinato", "Indeterminato"]},
    {"name": "privacy", "label": "Ho letto l'informativa", "type": "checkbox"}]}],
 "signatures": ["Firma del richiedente", "Firma del responsabile"]}
"""
import argparse
import io
import json
import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas

from make_pdf import THEMES, Theme, bold_of, register

W, H = A4
LEFT, WIDTH, BOTTOM = 20 * mm, W - 40 * mm, 20 * mm


def layout(spec, out, font, theme, total):
    c = canvas.Canvas(out, pagesize=A4, initialFontName=font, lang=spec.get("lang", "it-IT"))
    c.setTitle(spec.get("title", "Modulo"))
    c.setAuthor(spec.get("org", ""))
    c.setViewerPreference("DisplayDocTitle", "true")
    bold, form, names = bold_of(font), c.acroForm, set()
    edge = colors.HexColor("#7B8794")
    box = dict(borderColor=edge, fillColor=colors.white, textColor=theme.text, forceBorder=True, borderWidth=0.8)
    y, page = H - 20 * mm, 1

    def text(s, x, yy, size=10, face=font, color=theme.text, width=WIDTH):
        c.setFont(face, size)
        c.setFillColor(color)
        for line in simpleSplit(s, face, size, width):
            c.drawString(x, yy, line)
            yy -= size * 1.3
        return yy

    def foot():
        c.setFont(font, 8.5)
        c.setFillColor(theme.muted)
        c.drawRightString(W - LEFT, 11 * mm, f"Pagina {page} di {total or page}")
        c.drawString(LEFT, 11 * mm, spec.get("org", ""))

    def room(height):
        nonlocal y, page
        if y - height < BOTTOM:
            foot()
            c.showPage()
            page += 1
            y = H - 22 * mm

    c.bookmarkPage("top")
    c.addOutlineEntry(spec.get("title", "Modulo"), "top")
    y = text(spec.get("title", "Modulo"), LEFT, y - 6, 18, bold, theme.primary) - 2
    if spec.get("intro"):
        y = text(spec["intro"], LEFT, y, 10, color=theme.muted) - 2
    fields = [f for s in spec["sections"] for f in s["fields"]]
    if any(f.get("required") for f in fields):
        y = text("* campo obbligatorio", LEFT, y, 8.5, color=theme.muted)

    def radio_rows(options, width):
        """Options left to right, going to a new line when the box ends."""
        rows, used = [[]], 0
        for option in options:
            size = 34 + pdfmetrics.stringWidth(str(option), font, 9.5)
            if size - 17 > width:
                sys.exit(f"error: radio option too long, use type choice or shorten it: {option!r}")
            if rows[-1] and used + size - 17 > width:
                rows.append([])
                used = 0
            rows[-1].append((str(option), used))
            used += size
        return rows

    def height_of(f, width):
        label = len(simpleSplit(f["label"] + " *", font, 9.5, width - (18 if f.get("type") == "checkbox" else 0)))
        kind = f.get("type", "text")
        if kind == "checkbox":
            return max(label * 12.4, 14) + 10
        body = 14 * f.get("lines", 4) + 8 if kind == "multiline" else 20
        if kind == "radio":
            body = 16 * len(radio_rows(f["options"], width)) - 2
        return label * 12.4 + body + 14

    def widget(f, x, top, width):
        name, kind, label = f["name"], f.get("type", "text"), f["label"] + (" *" if f.get("required") else "")
        if kind == "radio":  # square boxes (reportlab draws round ones badly): say it is a single choice
            label += " (una sola scelta)"
        if name in names:
            sys.exit(f"error: duplicate field name {name!r}")
        names.add(name)
        flags = "required" if f.get("required") else ""
        common = dict(name=name, tooltip=f["label"])
        if kind == "checkbox":
            form.checkbox(x=x, y=top - 12, size=12, fieldFlags=flags, **common, **box)
            text(label, x + 18, top - 9.5, 9.5, width=width - 18)
            return
        yy = text(label, x, top - 9, 9.5, width=width) + 5
        if kind in ("text", "date", "multiline"):
            high = 14 * f.get("lines", 4) + 8 if kind == "multiline" else 20
            if kind == "multiline":
                flags += " multiline"
            form.textfield(x=x, y=yy - high, width=width, height=high, fontSize=10, fieldFlags=flags.strip(),
                           maxlen=f.get("maxlen", 4000 if kind == "multiline" else 200), **common, **box)
        elif kind == "choice":
            options = [" ", *f["options"]]
            form.choice(x=x, y=yy - 20, width=width, height=20, options=options, value=" ", fontSize=10,
                        fieldFlags=("combo " + flags).strip(), **common, **box)
        elif kind == "radio":
            for row, options in enumerate(radio_rows(f["options"], width)):
                for option, offset in options:
                    form.radio(value=option, selected=False, x=x + offset, y=yy - 13 - row * 16, size=12,
                               fieldFlags="radio noToggleToOff", shape="square", buttonStyle="circle", **common, **box)
                    text(option, x + offset + 17, yy - 10.5 - row * 16, 9.5)
        else:
            sys.exit(f"error: unknown field type {kind!r}")

    for n, section in enumerate(spec["sections"]):
        rows, row = [], []
        for f in section["fields"]:
            if f.get("half"):
                row.append(f)
                if len(row) == 2:
                    rows.append(row)
                    row = []
            else:
                rows += [row, [f]] if row else [[f]]
                row = []
        rows += [row] if row else []
        widths = [[(WIDTH - 8 * mm) / 2 if f.get("half") else WIDTH for f in r] for r in rows]
        heights = [max(height_of(f, w) for f, w in zip(r, ws)) for r, ws in zip(rows, widths)]
        room(30 + (heights[0] if heights else 0))  # a section title is never left alone
        if section.get("title"):
            y -= 14
            c.bookmarkPage(f"s{n}")
            c.addOutlineEntry(section["title"], f"s{n}", 1)
            y = text(section["title"], LEFT, y, 12, bold, theme.primary) + 4
        for r, ws, height in zip(rows, widths, heights):
            room(height)
            for k, (f, w) in enumerate(zip(r, ws)):
                widget(f, LEFT + k * (w + 8 * mm), y, w)
            y -= height
    sigs = spec.get("signatures", [])
    if sigs:
        room(30 * mm * ((len(sigs) + 1) // 2))
        for k, label in enumerate(sigs):
            x = LEFT + (k % 2) * (WIDTH / 2 + 4 * mm)
            text(label, x, y - 14, 9.5, color=theme.muted)
            c.setStrokeColor(theme.text)
            c.line(x, y - 48, x + WIDTH / 2 - 4 * mm, y - 48)
            if k % 2:
                y -= 30 * mm
    foot()
    c.showPage()
    c.save()
    return page


def check_keys(spec):
    """A misspelt key would be dropped without a word ("requried", "option")."""
    def known(item, keys, where):
        if not isinstance(item, dict) or set(item) - set(keys.split()):
            extra = sorted(set(item) - set(keys.split())) if isinstance(item, dict) else item
            sys.exit(f"error: {where}: unknown keys {extra} (known: {keys}): nothing written")

    known(spec, "title org intro theme brand lang font sections signatures", "spec")
    for section in spec.get("sections", []):
        known(section, "title fields", "section")
        for f in section.get("fields", []):
            known(f, "name label type half required options lines maxlen", "field")
            if not f.get("name") or not f.get("label"):
                sys.exit(f"error: every field needs name and label: {f}: nothing written")
            if f.get("type") in ("choice", "radio") and not isinstance(f.get("options"), list):
                sys.exit(f"error: field {f['name']!r} needs a list of options: nothing written")
    if not spec.get("sections"):
        sys.exit("error: the spec needs sections with fields: nothing written")


def build(spec, out, theme=None, brand=None):
    check_keys(spec)
    font = register(spec.get("font", "Arial"))
    t = Theme(theme or spec.get("theme", "istituzionale"), brand or spec.get("brand"))
    total = layout(spec, io.BytesIO(), font, t, 0)
    layout(spec, str(out), font, t, total)
    print(f"written {out} ({total} pages)")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec"); ap.add_argument("out")
    ap.add_argument("--theme", choices=list(THEMES)); ap.add_argument("--brand")
    ap.add_argument("--force", action="store_true", help="replace an existing output file")
    a = ap.parse_args()
    if Path(a.spec).resolve() == Path(a.out).resolve():
        sys.exit("error: output must differ from the input")
    if Path(a.out).exists() and not a.force:
        sys.exit(f"error: {a.out} already exists: choose a new name (--force only if the user asked to replace it)")
    try:
        build(json.loads(Path(a.spec).read_text(encoding="utf-8-sig")), a.out, a.theme, a.brand)
    except FileNotFoundError:
        sys.exit(f"error: file not found: {a.spec}")
    except Exception as exc:
        sys.exit(f"error: {exc.__class__.__name__}: {str(exc)[:200]} (check the spec)")
