#!/usr/bin/env python3
"""PDF toolbox on pypdf (BSD) and pdfplumber (MIT). Never overwrites the input.

  python pdftool.py merge OUT IN1 IN2 ...           OUT comes FIRST
  python pdftool.py ocr IN OUT [--lang ita]          searchable copy of a scan (needs Tesseract)
  python pdftool.py split IN OUTDIR [--every N | --ranges "1-3,5"] [--attachments]
  python pdftool.py pages IN OUT "3,1,5-7"          extract / reorder (1-based, "end" allowed)
  python pdftool.py rotate IN OUT "1-2" 90          pages, degrees (multiple of 90)
  python pdftool.py crop IN OUT --margins L,T,R,B   millimetres to cut from every page
  python pdftool.py stamp IN OUT [--watermark T] [--header T] [--footer "Pagina {n} di {N}"] [--texts F.json]
  python pdftool.py render IN OUTDIR [--pages "1-3"] [--dpi 80] [--grid]   PNG previews (pypdfium2); grid in mm
  python pdftool.py overlay IN OUT spec.json        write on a form without fields; see references/forms.md
  python pdftool.py compress IN OUT [--quality 70]
  python pdftool.py decrypt IN OUT --password-env VAR     only with the password the user gave
  python pdftool.py encrypt IN OUT --password-env VAR
  python pdftool.py text IN [--layout] [--pages "1-3"] [--out F.txt]
  python pdftool.py tables IN OUTDIR [--xlsx]       one CSV per table (or one workbook)
  python pdftool.py images IN OUTDIR
  python pdftool.py fields IN
  python pdftool.py fill IN OUT values.json [--flatten]
  python pdftool.py flatten IN OUT
  python pdftool.py diff A B                         exit 1 different, 2 not verified equal

fill/flatten wrap and shrink long text (down to 7 pt); what still does not fit is reported and the exit code is 2.

No existing file is replaced without --force. Passwords: --ask-password (a window where the user types it) or
--password-env. Changing a protected PDF needs its owner password, and the copy is not protected.

A digitally signed PDF is never rewritten: any change breaks the signature. Add --allow-break-signature only when the
user knows the signed copy will no longer validate (the original stays untouched).
"""
import argparse
import contextlib
import csv
import difflib
import hashlib
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

APPROVED = set()  # the only programs this process may start: the ones find_program resolved


def find_program(name, known, documents=()):
    """Never by bare name: known install places, then PATH without the current folder, relative or empty entries
    and the document's own folder (Windows would otherwise run a program planted next to the file)."""
    here = Path.cwd().resolve()
    avoid = [Path(d).resolve() for d in documents]
    found = next((Path(p) for p in known if Path(p).is_file()), None)
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        if found:
            break
        if not entry or not os.path.isabs(entry):
            continue
        folder = Path(entry).resolve()
        if folder == here or any(folder == d or d in folder.parents for d in avoid):
            continue
        candidate = folder / (name + (".exe" if os.name == "nt" else ""))
        if candidate.is_file():
            found = candidate
    if found:
        APPROVED.add(str(found))
    return str(found) if found else None


def launch_guard(event, args):
    """pypdf (jbig2dec), Pillow (gs, djpeg) and pdfplumber (gs) start helpers by name: only approved paths run."""
    if event == "subprocess.Popen":
        command = args[0] or args[1]
        first = command if isinstance(command, str) else str(command[0])
        if any(first == p or first.startswith((p + " ", f'"{p}"')) for p in APPROVED):
            return
    elif event not in ("os.system", "os.startfile", "os.spawn", "os.posix_spawn", "os.exec"):
        return
    raise PermissionError("starting an external program is not allowed here")


def lock_down():
    """Before any library is imported: Windows also looks for programs in the current folder."""
    os.environ["NoDefaultCurrentDirectoryInExePath"] = "1"
    documents = [Path(a).resolve().parent for a in sys.argv[1:] if os.path.isfile(a)]
    shutil.which = lambda name, *_, **__: find_program(Path(name).stem, [], documents)
    sys.addaudithook(launch_guard)


# only when one of our scripts is running: a program importing this module keeps its own rules
if Path(sys.argv[0] or ".").resolve().parent == Path(__file__).resolve().parent:
    lock_down()

import pypdf


def check_pypdf(version):
    if tuple(int(x) for x in re.findall(r"\d+", version)[:2]) < (7, 2):
        sys.exit(f"error: pypdf {version} is too old: 7.2 or later is required (security fix). "
                 'Ask the user before upgrading: pip install "pypdf>=7.2"')


check_pypdf(pypdf.__version__)

from pypdf import PasswordType, PdfReader, PdfWriter, Transformation
from pypdf.generic import (ArrayObject, ByteStringObject, ContentStream, DecodedStreamObject, DictionaryObject,
                           FloatObject, NameObject, NullObject, RectangleObject, TextStringObject,
                           create_string_object)

MM = 72 / 25.4
FORCE = False  # set by --force


def die(msg):
    sys.exit(f"error: {msg}")


def parse_pages(spec, total):
    """'3,1,5-7,end' -> zero-based indexes, order kept."""
    out = []
    for part in spec.split(","):
        part = part.strip().lower()
        if not part:
            continue
        a, _, b = part.partition("-")
        try:
            lo = total if a == "end" else int(a)
            hi = lo if not _ else (total if b == "end" else int(b))
        except ValueError:
            die(f"bad page range {part!r}: write it like 1,3,5-7 or 3-end")
        if not (1 <= lo <= total and 1 <= hi <= total):
            die(f"page out of range in {spec!r} (the file has {total} pages)")
        out += list(range(lo - 1, hi)) if lo <= hi else list(range(lo - 1, hi - 2, -1))
    return out


def array(owner, key):
    """owner[key] as a list, also when the PDF stores it as an indirect reference; [] when absent."""
    value = owner.get(key)
    return [] if value is None else value.get_object()


def signatures(reader):
    """Names of signature fields that carry a signature, plus a DocMDP certification if any."""
    found = []
    root = reader.trailer["/Root"]
    form = root.get("/AcroForm")
    if form is not None:
        # fields nest through /Kids and inherit /FT from the parent
        todo = [(ref, "", None) for ref in array(form.get_object(), "/Fields")]
        seen = set()
        while todo:
            ref, parent, kind = todo.pop(0)
            field = ref.get_object()
            if id(field) in seen:
                continue
            seen.add(id(field))
            name = ".".join(str(x) for x in (parent, field.get("/T")) if x)
            kind = field.get("/FT", kind)
            if kind == "/Sig" and field.get("/V") is not None:
                found.append(name or "signature")
            todo += [(kid, name, kind) for kid in array(field, "/Kids")]
    for page in reader.pages:  # a widget can be signed without being listed in /AcroForm/Fields
        for ref in array(page, "/Annots"):
            annot = ref.get_object()
            if isinstance(annot, dict) and inherited(annot, "/FT") == "/Sig" and inherited(annot, "/V") is not None:
                name = full_name(annot) or "signature"
                if name not in found:
                    found.append(name)
    if "/Perms" in root and "/DocMDP" in root["/Perms"] and not found:
        found.append("DocMDP")
    return found


def check_kind(path):
    """Every command opens its input through here: the type is read from the bytes, not from the name."""
    from describe import sniff
    if not Path(path).is_file():
        die(f"file not found: {path}")
    kind, hint = sniff(str(path))
    if kind == "p7m":
        die(f"{path} is a signed envelope (.p7m), not a PDF ({hint}): rewriting it would drop the signature. "
            "Extract it only with the user's ok (references/italia.md)")
    if kind != "pdf":
        die(f"{path} is not a PDF: it looks like {kind} ({hint})")


def plain_text(value):
    """A field value stored as a stream or as undecodable bytes, as text."""
    data = value.get_data() if hasattr(value, "get_data") else bytes(value)
    text = create_string_object(data)
    return text if isinstance(text, TextStringObject) else TextStringObject(data.decode("latin-1"))


def clean_forms(reader):
    """Fix the form tree once, so that nothing downstream meets a null entry ("NullObject" on the page) or a value
    stored as a stream ("{}" on the page): a null is an absent entry, a stream is its decoded text."""
    root = reader.trailer["/Root"]
    todo = [root]
    if "/AcroForm" in root:
        if isinstance(root["/AcroForm"], NullObject):
            del root["/AcroForm"]
        else:
            todo.append(root["/AcroForm"])
    for page in reader.pages:
        todo.append(page)
    seen = []
    ids = set()
    while todo:
        node = todo.pop()
        if not isinstance(node, dict) or id(node) in ids:
            continue
        ids.add(id(node))
        seen.append(node)  # keeps the object alive, so its id stays its own
        for key in list(node):
            if node is root:
                break
            value = node[key]
            if isinstance(value, NullObject):
                del node[key]
                continue
            if isinstance(value, list) and key in ("/Annots", "/Fields", "/Kids", "/V", "/DV", "/Opt", "/CO"):
                for i in range(len(value) - 1, -1, -1):
                    if isinstance(value[i].get_object(), NullObject):
                        del value[i]
                if key in ("/Annots", "/Fields", "/Kids"):
                    todo += [item.get_object() for item in value]
                elif key in ("/V", "/DV"):
                    for i, item in enumerate(value):
                        if hasattr(item.get_object(), "get_data") or isinstance(item, ByteStringObject):
                            value[i] = plain_text(item.get_object())
            elif key in ("/V", "/DV") and (hasattr(value, "get_data") or isinstance(value, ByteStringObject)):
                node[NameObject(key)] = plain_text(value)
            elif key in ("/Parent", "/Resources", "/Font"):  # "/XObject null" is an absent entry too
                todo.append(value)
            elif key == "/XObject" and isinstance(value, dict) and not hasattr(value, "get_data"):
                todo.append(value)
                todo += [item.get_object() for item in value.values()]


def open_pdf(path, password=None, writing=False, allow_break=False):
    check_kind(path)
    reader = PdfReader(path)
    if reader.is_encrypted:
        kind = reader.decrypt(password or "")
        if not kind:
            die(f"{path} is password protected: use --ask-password (the user types it in a window)")
        if writing:
            if kind != PasswordType.OWNER_PASSWORD:
                die(f"{path} is protected against changes: it takes the owner (permissions) password "
                    "(--ask-password); a changed copy would drop the protection")
            print(f"WARNING: {path} is protected, the new file is NOT (use `encrypt` to protect it)", file=sys.stderr)
    clean_forms(reader)
    sigs = signatures(reader)
    if writing and sigs and not allow_break:
        die(f"{path} is digitally signed ({', '.join(sigs)}): changing it breaks the signature. "
            "Work on a copy only if the user accepts that (--allow-break-signature).")
    return reader


def ask_password(prompt):
    """A window on the user's screen: the password never goes through the chat or the command line."""
    try:
        import tkinter
        from tkinter import simpledialog
        root = tkinter.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        root.after(75000, root.destroy)  # nobody there: give up instead of hanging
        value = simpledialog.askstring("PDF", prompt, show="*", parent=root)
        root.destroy()
    except Exception:  # no tkinter, no desktop, or the window timed out
        value = None
    if not value:
        die("no password entered (window closed or not available): ask the user to run this command in their own "
            "terminal, or to set the variable for --password-env themselves")
    return value


def secret(args):
    if getattr(args, "password_env", None):
        return os.environ.get(args.password_env)
    if not getattr(args, "ask_password", False):
        return None
    if not getattr(args, "password", None):
        args.password = ask_password("Password del PDF")
        if getattr(args, "cmd", "") == "encrypt" and ask_password("Ripeti la password") != args.password:
            die("the two passwords differ")
    return args.password


def free(*paths):
    """Refuse to replace a file that is already there."""
    for path in paths:
        if Path(path).exists() and not FORCE:
            die(f"{path} already exists: choose a new name (--force only if the user asked to replace it)")


def save(writer, out, *inputs):
    if any(Path(out).resolve() == Path(source).resolve() for source in inputs):
        die("output must differ from the input")
    free(out)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    with open(out, "wb") as fh:
        writer.write(fh)
    print(f"written {out} ({len(writer.pages)} pages, {Path(out).stat().st_size / 1024:.0f} KB)")


def keep_layers(writer, readers):
    """Optional content (layers): without the catalog entry, hidden layers would show up."""
    found = [r.trailer["/Root"]["/OCProperties"].clone(writer) for r in readers
             if "/OCProperties" in r.trailer["/Root"]]
    if not found:
        return
    if len(found) == 1:
        writer._root_object[NameObject("/OCProperties")] = found[0]
        return
    groups, merged = ArrayObject(), {k: ArrayObject() for k in ("/OFF", "/Order", "/Locked", "/RBGroups", "/AS")}
    for props in found:
        own, view = array(props, "/OCGs"), props["/D"]
        groups.extend(own)
        hidden = [g for g in own if g not in array(view, "/ON")] if view.get("/BaseState") == "/OFF" \
            else array(view, "/OFF")
        merged["/OFF"].extend(hidden)
        merged["/Order"].extend(array(view, "/Order") or own)
        for key in ("/Locked", "/RBGroups", "/AS"):
            merged[key].extend(array(view, key))
    view = DictionaryObject({NameObject(k): v for k, v in merged.items() if v})
    writer._root_object[NameObject("/OCProperties")] = DictionaryObject({NameObject("/OCGs"): groups,
                                                                         NameObject("/D"): view})


def from_reader(reader, indexes, attachments=True):
    """A subset of the pages, keeping their form fields and bookmarks, plus the attachments."""
    writer = PdfWriter()
    indexes = list(indexes)
    if len(set(indexes)) == len(indexes):
        writer.append(reader, pages=indexes)
    else:  # a repeated page: append() would leave one of the copies without its links and fields
        for i in indexes:
            writer.add_page(reader.pages[i])
    for name, contents in reader.attachments.items() if attachments else ():
        for data in contents:
            writer.add_attachment(name, data)
    keep_layers(writer, [reader])
    if reader.metadata:
        writer.add_metadata({k: v for k, v in reader.metadata.items() if isinstance(v, str)})
    if "/Lang" in reader.trailer["/Root"]:
        writer._root_object[NameObject("/Lang")] = reader.trailer["/Root"]["/Lang"]
    return writer


def cmd_merge(a):
    writer = PdfWriter()
    names, attached, readers = set(), [], []
    for k, path in enumerate(a.inputs, 1):
        reader = open_pdf(path, secret(a), True, a.allow_break_signature)
        fields = set(field_list(reader))
        if names & fields:  # same names would share one value: group them under a prefix
            reader.add_form_topname(f"doc{k}")
            print(f"note: {path} has field names already used: now doc{k}.<name>", file=sys.stderr)
        names |= fields
        if k == 1:
            if reader.metadata:
                writer.add_metadata({key: v for key, v in reader.metadata.items() if isinstance(v, str)})
            if "/Lang" in reader.trailer["/Root"]:
                writer._root_object[NameObject("/Lang")] = reader.trailer["/Root"]["/Lang"]
        writer.append(reader)
        readers.append(reader)
        for name, contents in reader.attachments.items():
            attached += [(name, data) for data in contents]
    used = []
    for name, data in attached:
        new, n = name, 1
        while any(new == u and data != d for u, d in used):
            n += 1
            new = f"{Path(name).stem}_{n}{Path(name).suffix}"
        if (new, data) not in used:
            used.append((new, data))
            writer.add_attachment(new, data)
    keep_layers(writer, readers)
    save(writer, a.out, *a.inputs)


def cmd_split(a):
    reader = open_pdf(a.input, secret(a), True, a.allow_break_signature)
    n = len(reader.pages)
    if a.ranges:
        groups = [parse_pages(r, n) for r in a.ranges.split(";" if ";" in a.ranges else ",")]
    else:
        step = 1 if a.every is None else a.every
        if step < 1:
            die("--every takes 1 or more")
        groups = [list(range(i, min(i + step, n))) for i in range(0, n, step)]
    if not groups or not all(groups):
        die("a range is empty: nothing written")
    stem, targets = Path(a.input).stem, []
    for g in groups:
        base, k = f"{stem}_p{g[0] + 1}-{g[-1] + 1}", 2
        target = Path(a.outdir) / f"{base}.pdf"
        while target in targets:  # "1-4" and "1,3,4" share first and last page
            target, k = Path(a.outdir) / f"{base}_{k}.pdf", k + 1
        targets.append(target)
    free(*targets)
    if reader.attachments and not a.attachments:
        print(f"WARNING: attachments not copied into the parts: {', '.join(reader.attachments)} "
              "(--attachments puts all of them in every part)", file=sys.stderr)
    for g, target in zip(groups, targets):
        save(from_reader(reader, g, a.attachments), target, a.input)


def cmd_pages(a):
    reader = open_pdf(a.input, secret(a), True, a.allow_break_signature)
    save(from_reader(reader, parse_pages(a.spec, len(reader.pages))), a.out, a.input)


def cmd_rotate(a):
    if a.degrees % 90:
        die("degrees must be a multiple of 90")
    reader = open_pdf(a.input, secret(a), True, a.allow_break_signature)
    writer = PdfWriter(clone_from=reader)
    for i in parse_pages(a.spec, len(reader.pages)):
        writer.pages[i].rotate(a.degrees)
    save(writer, a.out, a.input)


def cmd_crop(a):
    shown = [float(x) * MM for x in a.margins.split(",")]
    if len(shown) != 4 or min(shown) < 0:
        die("--margins takes four millimetre values, 0 or more: left,top,right,bottom")
    reader = open_pdf(a.input, secret(a), True, a.allow_break_signature)
    writer = PdfWriter(clone_from=reader)
    for page in writer.pages:
        box = page.cropbox  # what is visible now: starting from the mediabox would bring cut content back
        k = page.rotation % 360 // 90  # margins are given as the page is seen
        left, top, right, bottom = shown[k:] + shown[:k]
        new = RectangleObject([box.left + left, box.bottom + bottom, box.right - right, box.top - top])
        if new.width <= 0 or new.height <= 0:
            die("the margins leave nothing of the page")
        page.cropbox = new
        page.mediabox = new
    save(writer, a.out, a.input)
    print("note: cropping only hides: the content outside is still in the file")


def seen(page):
    """(width, height) of the page as shown, and the transform from those coordinates to the page's own."""
    box, rot = page.cropbox, page.rotation % 360
    w, h = float(box.width), float(box.height)
    tx, ty = {90: (w, 0), 180: (w, h), 270: (0, h)}.get(rot, (0, 0))
    turn = Transformation().rotate(rot).translate(tx + float(box.left), ty + float(box.bottom))
    return ((h, w) if rot in (90, 270) else (w, h)), turn


def baselines(page, turn):
    """Heights (as shown) of the text already on the page."""
    a, b, c, d, e, f = turn.ctm
    det = a * d - b * c
    found = []

    def visit(text, cm, tm, *_):
        if text.strip():
            x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4]
            y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
            found.append((a * (y - f) - b * (x - e)) / det)

    page.extract_text(visitor_text=visit)
    return found


def drawn(width, height, font, paint):
    """One-page PDF painted with reportlab."""
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(width, height), initialFontName=font)
    paint(c)
    c.save()
    buf.seek(0)
    return PdfReader(buf).pages[0]


def cmd_stamp(a):
    from make_pdf import bold_of, missing_glyphs, register
    font = register("Arial")  # embedded, so the stamp prints the same everywhere
    if a.texts:  # from a file: quotes survive any shell
        given = json.loads(Path(a.texts).read_text(encoding="utf-8-sig"), parse_float=str)
        if set(given) - {"watermark", "header", "footer"}:
            die("--texts takes only watermark, header, footer")
        for key, value in given.items():
            if not printable(value):
                die(f"--texts: {key} takes text or a number: nothing written")
            setattr(a, key, str(value))
    if not (a.watermark or a.header or a.footer):
        die("nothing to stamp: give --watermark, --header, --footer or --texts")
    bad = missing_glyphs(f"{a.watermark or ''}{a.header or ''}{a.footer or ''}", font)
    if bad:
        die(f"the font cannot draw {bad}: nothing written")
    reader = open_pdf(a.input, secret(a), True, a.allow_break_signature)
    writer = PdfWriter(clone_from=reader)
    total = len(writer.pages)
    for n, page in enumerate(writer.pages, 1):
        (w, h), turn = seen(page)
        used = baselines(page, turn)
        lines = []
        for text, spots in ((a.header, [h - 10 * MM, h - 6 * MM, h - 15 * MM]),
                            (a.footer and a.footer.replace("{n}", str(n)).replace("{N}", str(total)),
                             [10 * MM, 5.5 * MM, 15 * MM])):
            if text:  # do not print over a header or footer already there
                free = [y for y in spots if all(abs(y - u) > 11 for u in used)]
                if not free:
                    print(f"warning: page {n}: no free band, check {text!r} on the preview", file=sys.stderr)
                lines.append((text, (free or spots)[0]))

        def paint(c):
            for text, y in lines:
                c.setFillGray(0.3)
                c.setFont(font, 9)
                c.drawCentredString(w / 2, y, text)
            if a.watermark:  # light and see-through: drawn over, so white page backgrounds cannot hide it
                face = bold_of(font)
                size = min(130, 0.7 * math.hypot(w, h) / c.stringWidth(a.watermark, face, 1))
                c.setFillGray(0.45)
                c.setFillAlpha(0.16)
                c.setFont(face, size)
                c.translate(w / 2, h / 2)
                c.rotate(math.degrees(math.atan2(h, w)))
                c.drawCentredString(0, -size * 0.35, a.watermark)

        page.merge_transformed_page(drawn(w, h, font, paint), turn)
    save(writer, a.out, a.input)


def cmd_compress(a):
    reader = open_pdf(a.input, secret(a), True, a.allow_break_signature)
    writer = PdfWriter(clone_from=reader)
    for page in writer.pages:
        page.compress_content_streams()
        try:
            for img in page.images:
                img.replace(img.image, quality=a.quality)  # needs Pillow
        except Exception as exc:  # inline/odd images: leave them as they are
            print(f"note: some images not recompressed ({exc.__class__.__name__})", file=sys.stderr)
    writer.compress_identical_objects()  # defaults: argument names changed in pypdf 7
    save(writer, a.out, a.input)
    before, after = Path(a.input).stat().st_size, Path(a.out).stat().st_size
    print(f"{before / 1024:.0f} KB -> {after / 1024:.0f} KB" + ("  (no gain: keep the original)" if after >= before else ""))


def cmd_decrypt(a):
    pw = secret(a)
    if not pw:
        die("password missing: use --ask-password (or --password-env NAME)")
    check_kind(a.input)
    reader = PdfReader(a.input)
    if not reader.is_encrypted:
        die("the file is not encrypted")
    if not reader.decrypt(pw):
        die("wrong password")
    reader = open_pdf(a.input, pw, True, a.allow_break_signature)  # owner password and signature rules as elsewhere
    save(PdfWriter(clone_from=reader), a.out, a.input)


def cmd_encrypt(a):
    pw = secret(a)
    if not pw:
        die("password missing: use --ask-password (or --password-env NAME)")
    writer = PdfWriter(clone_from=open_pdf(a.input, None, True, a.allow_break_signature))
    writer.encrypt(pw, algorithm="AES-256")  # needs `pip install cryptography`
    save(writer, a.out, a.input)


def need_plumber():
    try:
        import pdfplumber
    except ImportError:
        die("pdfplumber is missing: pip install pdfplumber")
    return pdfplumber


def pages_text(path, password=None, layout=False, spec=None):
    pdfplumber = need_plumber()
    with pdfplumber.open(path, password=password) as pdf:
        idx = parse_pages(spec, len(pdf.pages)) if spec else range(len(pdf.pages))
        return [(i + 1, pdf.pages[i].extract_text(layout=layout) or "") for i in idx]


def is_scan(page, text, reader, i):
    """pdfplumber page: are words likely inside pictures? No text, or pictures covering much of the page with
    horizontal lines of text over only a sliver of them (a fax header, a protocol stamp, a note in the margin),
    however long that text is. An OCR layer or a page printed over a background has text on much more of it."""
    if len(text.strip()) < 20:
        return bool(page.images) or len(page.curves) > 20
    if len(page.curves) > 200 and len(text.strip()) < 100:  # words converted to outlines
        return True
    boxes = [(max(m["x0"], 0), max(m["top"], 0), min(m["x1"], page.width), min(m["bottom"], page.height))
             for m in page.images]
    boxes = [(x0, y0, x1, y1) for x0, y0, x1, y1 in boxes if x1 > x0 and y1 > y0]
    if sum((x1 - x0) * (y1 - y0) for x0, y0, x1, y1 in boxes) < 0.4 * page.width * page.height:
        return False
    covered = sum((c["x1"] - c["x0"]) * (c["bottom"] - c["top"]) for c in page.chars if c["upright"]
                  and any(x0 <= (c["x0"] + c["x1"]) / 2 <= x1 and y0 <= (c["top"] + c["bottom"]) / 2 <= y1
                          for x0, y0, x1, y1 in boxes))
    if covered > 0.08 * sum((x1 - x0) * (y1 - y0) for x0, y0, x1, y1 in boxes):
        return False
    content = reader.pages[i].get_contents()
    hidden = content is not None and re.search(rb"(?<![\d.])3\s+Tr\b", content.get_data())
    return not (hidden and covered)


def unreadable(text):
    """Glyphs of a font without a Unicode map come out as (cid:N): those are not words."""
    return "(cid:" in text and bool(re.search(r"\(cid:\d+\)", text))


def invented_fonts(resources, seen=None):
    """A simple font without a Unicode map whose glyph names mean nothing: its letters are guesses."""
    from pdfminer.encodingdb import name2unicode
    seen = set() if seen is None else seen
    resources = resources.get_object() if resources is not None else {}
    for ref in resources.get("/Font", {}).values():
        font = ref.get_object()
        encoding = font.get("/Encoding")
        encoding = encoding.get_object() if encoding is not None else None
        if font.get("/Subtype") == "/Type0" or "/ToUnicode" in font or not isinstance(encoding, dict):
            continue
        for name in encoding.get("/Differences", []):
            if isinstance(name, str) and name != "/.notdef":
                try:
                    name2unicode(name[1:])
                except (KeyError, ValueError):
                    return True
    for ref in resources.get("/XObject", {}).values():
        form = ref.get_object()
        if form.get("/Subtype") == "/Form" and id(form) not in seen:
            seen.add(id(form))
            if invented_fonts(form.get("/Resources"), seen):
                return True
    return False


def garbled_text(text, page):
    """pypdf page and its extracted text: can the words be trusted?"""
    return unreadable(text) or bool(text.strip()) and invented_fonts(page.get("/Resources"))


def scanned_pages(path, password, reader):
    """0-based pages whose words are (mostly) pictures."""
    try:
        import pdfplumber
    except ImportError:
        return [i for i, p in enumerate(reader.pages) if p.images and len((p.extract_text() or "").strip()) < 20]
    with pdfplumber.open(path, password=password) as pdf:
        return [i for i, page in enumerate(pdf.pages) if is_scan(page, page.extract_text() or "", reader, i)]


def extras(page):
    """What a page says outside its content stream: field values, comments, links."""
    lines = []
    for ref in array(page, "/Annots"):
        annot = ref.get_object()
        kind = str(annot.get("/Subtype", "")).lstrip("/")
        if kind == "Widget":
            value = inherited(annot, "/V")
            if inherited(annot, "/FT") == "/Sig":
                value = "signed" if value is not None else ""
            if isinstance(value, dict):
                value = "(not text: damaged value)"
            lines.append(f"[field {full_name(annot)}] = {'' if value is None else value}")
        elif kind == "Link":
            uri = annot.get("/A", {}).get("/URI")
            if uri:
                lines.append(f"[link] {uri}")
        else:
            look = annot.get("/AP", {}).get("/N")
            look = look.get_object() if look is not None else None
            mark = hashlib.sha256(look.get_data()).hexdigest()[:8] if hasattr(look, "get_data") else ""
            lines.append(f"[{kind}] {annot.get('/Contents', '')} {mark}".rstrip())
    return lines


def loose_fields(reader):
    """Values of fields that have no box on any page."""
    shown = set(widgets_by_name(reader))
    return [f"[field {name}] = {f.get('/V')}" for name, f in field_list(reader).items()
            if name not in shown and f.get("/V") is not None]


def cmd_text(a):
    reader = open_pdf(a.input, secret(a))
    pages, unread = [], []
    with need_plumber().open(a.input, password=secret(a)) as pdf:  # one pass over the pages
        for i in parse_pages(a.pages, len(pdf.pages)) if a.pages else range(len(pdf.pages)):
            page = pdf.pages[i]
            text = page.extract_text(layout=a.layout) or ""
            pages.append((i + 1, text))
            if is_scan(page, text, reader, i):
                unread.append(i + 1)
    blocks = [f"--- page {n} ---\n" + "\n".join([text, *extras(reader.pages[n - 1])]) for n, text in pages]
    result = "\n".join(blocks + loose_fields(reader))
    if a.out:
        if Path(a.out).resolve() == Path(a.input).resolve():
            die("output must differ from the input")
        free(a.out)
        Path(a.out).write_text(result + "\n", encoding="utf-8-sig")  # BOM: PowerShell 5.1 reads the accents
        print(f"written {a.out}")
    else:
        print(result)
    garbled = [n for n, text in pages if garbled_text(text, reader.pages[n - 1])]
    if unread:
        print(f"WARNING: pages {unread} are (or contain) pictures: their words are NOT in this text (use `ocr`)",
              file=sys.stderr)
    if garbled:
        print(f"WARNING: testo non leggibile on pages {garbled}: their fonts have no Unicode map, so the letters and "
              "(cid:N) codes are not reliable. Look at them with `render`, or ask for the source file", file=sys.stderr)
    xfa = has_xfa(reader)
    if xfa:
        print("WARNING: XFA form: what the viewer shows comes from XFA data that is not in this text", file=sys.stderr)
    if unread or garbled or xfa:
        sys.exit(2)


def no_formula(cell):
    """CSV cell that Excel will not run: text starting like a formula gets a quote, numbers stay."""
    text = "" if cell is None else str(cell)
    if text[:1] in ("=", "+", "-", "@", "\t", "\r") and not re.fullmatch(r"[+-]?\s*(€\s*)?\d[\d.,\s]*(€|%)?", text):
        return "'" + text
    return text


def lost_rows(page, found, extracted):
    """True if the page has rows of a table that did not end up in the cells of `found`, or rows run together."""
    for rows in extracted:  # no lines between the rows: one cell per column holds them all
        for row in rows:
            stacked = [c for c in row if c and sum(
                2 * sum(ch.isdigit() for ch in part) > len(part.replace(" ", "")) for part in c.split("\n")) > 1]
            if len(stacked) > 1:
                return True
    cells = [c for table in found for c in table.cells]

    def read(w):
        x, y = (w["x0"] + w["x1"]) / 2, (w["top"] + w["bottom"]) / 2
        return any(x0 <= x <= x1 and top <= y <= bottom for x0, top, x1, bottom in cells)

    lines = []
    for w in sorted((w for w in page.extract_words() if w["upright"]), key=lambda w: (w["top"], w["x0"])):
        if lines and abs(w["top"] - lines[-1][0]["top"]) <= 3:
            lines[-1].append(w)
        else:
            lines.append([w])
    before = []  # (top, height, edges) of the rows outside the cells seen so far
    for line in lines:
        line.sort(key=lambda w: w["x0"])
        chunks = [[line[0]]]
        for w in line[1:]:
            last = chunks[-1][-1]
            marker = len(chunks) == 1 and re.fullmatch(r"\d{1,3}[.)]", last["text"])  # numbered list
            if w["x0"] - last["x1"] > w["bottom"] - w["top"] and not marker:
                chunks.append([w])
            else:
                chunks[-1].append(w)
        loose = [c for c in chunks if len(" ".join(w["text"] for w in c)) <= 30
                 and any(any(ch.isdigit() for ch in w["text"]) and not read(w) for w in c)]
        if len(chunks) < 2 or not loose:
            continue
        top, height = line[0]["top"], line[0]["bottom"] - line[0]["top"]
        # two columns without a ruled line or fill nearby are a label and its value (a cover), not a table
        if len(chunks) == 2 and not any(abs(e["top"] - top) <= 3 * height and e["width"] > 50
                                        and e["x0"] < line[-1]["x1"] and e["x1"] > line[0]["x0"]
                                        for e in page.horizontal_edges):
            continue
        edges = [(c[0]["x0"], (c[0]["x0"] + c[-1]["x1"]) / 2, c[-1]["x1"]) for c in loose]
        for table in found:  # one row just above or below a table
            x0, above, x1, below = table.bbox
            if x0 - 3 <= line[0]["x0"] and line[-1]["x1"] <= x1 + 3 \
                    and (0 <= top - below <= 1.5 * height or 0 <= above - line[0]["bottom"] <= 1.5 * height):
                return True
        for other_top, other_height, other in before:  # two rows sharing a column
            if top - other_top <= 5 * max(height, other_height) \
                    and any(abs(u - v) <= 2 for e in edges for o in other for u, v in zip(e, o)):
                return True
        before.append((top, height, edges))
    return False


def rows_outside(page, found):
    """Lines of text set in columns that are in no extracted cell: maybe a table without ruling lines, maybe not."""
    cells = [c for table in found for c in table.cells]
    lines = []
    for w in sorted((w for w in page.extract_words() if w["upright"]), key=lambda w: (w["top"], w["x0"])):
        x, y = (w["x0"] + w["x1"]) / 2, (w["top"] + w["bottom"]) / 2
        if any(x0 <= x <= x1 and top <= y <= bottom for x0, top, x1, bottom in cells):
            continue
        if lines and abs(w["top"] - lines[-1][0]["top"]) <= 3:
            lines[-1].append(w)
        else:
            lines.append([w])
    rows = []
    for line in lines:
        line.sort(key=lambda w: w["x0"])
        if any(b["x0"] - a["x1"] > b["bottom"] - b["top"] for a, b in zip(line, line[1:])):
            rows.append(" ".join(w["text"] for w in line))
    return rows


def cmd_tables(a):
    pdfplumber = need_plumber()
    open_pdf(a.input, secret(a))
    out = Path(a.outdir)
    out.mkdir(parents=True, exist_ok=True)
    tables, lost, outside = [], [], []
    with pdfplumber.open(a.input, password=secret(a)) as pdf:
        for p in pdf.pages:
            found = p.find_tables()
            extracted = [t.extract() for t in found]
            tables += [(p.page_number, k, t) for k, t in enumerate(extracted, 1)]
            outside += [(p.page_number, row) for row in rows_outside(p, found)]
            if lost_rows(p, found, extracted):
                lost.append(p.page_number)
    if not tables:
        if lost:
            print(f"WARNING: no tables extracted, but pages {lost} have rows that look like a table (no ruling lines "
                  "around them): read them with text --layout", file=sys.stderr)
            sys.exit(2)
        die("no tables found (scanned PDF? or a table drawn without ruling lines: try text --layout)")
    print("NOTE: only tables drawn with lines are extracted. "
          + (f"{len(outside)} rows set in columns are NOT in the files (pages {sorted({n for n, _ in outside})}), e.g. "
             + "; ".join(f"p{n} «{row[:60]}»" for n, row in outside[:3]) + ". Compare with text --layout"
             if outside else "No other rows set in columns were found"))
    free(*([out / "tables.xlsx"] if a.xlsx else [out / f"p{pg}_t{k}.csv" for pg, k, _ in tables]))
    if a.xlsx:
        from openpyxl import Workbook
        wb = Workbook()
        wb.remove(wb.active)
        for pg, k, t in tables:
            ws = wb.create_sheet(f"p{pg}_t{k}")
            for row in t:
                ws.append([c if c is None else str(c) for c in row])
                for cell in ws[ws.max_row]:
                    if cell.data_type == "f":  # text from a PDF is never a formula
                        cell.data_type = "s"
        wb.save(out / "tables.xlsx")
        print(f"written {out / 'tables.xlsx'} ({len(tables)} tables)")
        return warn_scans(a, tables, lost)
    for pg, k, t in tables:
        path = out / f"p{pg}_t{k}.csv"
        with open(path, "w", newline="", encoding="utf-8-sig") as fh:  # BOM: Excel opens accents correctly
            csv.writer(fh, delimiter=";").writerows([[no_formula(c) for c in row] for row in t])
        print(f"written {path}")
    warn_scans(a, tables, lost)


def warn_scans(a, tables, lost):
    if lost:
        print(f"WARNING: pages {lost} have table rows that are missing from the output or run together (no ruling "
              "lines around them): check them with text --layout", file=sys.stderr)
    unread = [i + 1 for i in scanned_pages(a.input, secret(a), open_pdf(a.input, secret(a)))]
    if unread:
        print(f"WARNING: pages {unread} are pictures: tables in them were NOT extracted", file=sys.stderr)
    reader = open_pdf(a.input, secret(a))
    garbled = sorted({pg for pg, _, t in tables
                      if garbled_text(" ".join(str(c) for row in t for c in row), reader.pages[pg - 1])})
    if garbled:
        print(f"WARNING: testo non leggibile in the tables of pages {garbled}: fonts without a Unicode map",
              file=sys.stderr)
    if unread or garbled or lost:
        sys.exit(2)


def cmd_images(a):
    reader = open_pdf(a.input, secret(a))
    out = Path(a.outdir)
    out.mkdir(parents=True, exist_ok=True)
    files = []
    used = set()
    failed = []
    for n, page in enumerate(reader.pages, 1):
        try:
            found = [(img.name, img.data) for img in page.images]  # decoding happens here
        except Exception as exc:
            failed.append(f"page {n}: images cannot be decoded ({exc.__class__.__name__}: {str(exc)[:80]}); "
                          "JBIG2 needs jbig2dec installed. `render` shows the page")
            continue
        for original, data in found:
            # the name comes from the PDF: no separators, drive letters or characters Windows rejects
            clean = Path(re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", original).rstrip(" ."))
            stem, suffix = f"p{n}_{clean.stem[:100]}", clean.suffix[:10]
            name, k = stem + suffix, 1
            while name.casefold() in used:
                k += 1
                name = f"{stem}_{k}{suffix}"
            used.add(name.casefold())
            files.append((out / name, data))
    free(*(path for path, _ in files))
    for path, data in files:
        path.write_bytes(data)
    print(f"{len(files)} images in {out}")
    report(failed)


def has_xfa(reader):
    form = reader.trailer["/Root"].get("/AcroForm")
    return form is not None and "/XFA" in form.get_object()


def refuse_xfa(reader):
    if has_xfa(reader):
        die("XFA form (Adobe LiveCycle): viewers show the XFA data, not the fields or text written here, so the "
            "result would look empty. Fill it in Adobe Acrobat Reader, or ask for a standard PDF form")


def field_list(reader):
    widgets_by_name(reader)  # a looping /Parent chain stops here with a message, not inside pypdf
    return reader.get_fields() or {}


def resolved(value):
    value = value.get_object() if hasattr(value, "get_object") else value
    return [resolved(v) for v in value] if isinstance(value, list) else value


def cmd_fields(a):
    fields = field_list(open_pdf(a.input, secret(a)))
    if not fields:
        print("no form fields (not a fillable form: overlay text with `stamp`-like coordinates instead)")
    for name, f in fields.items():
        print(f"{name!r}\ttype={f.get('/FT')}\tvalue={f.get('/V')!r}\toptions={resolved(f.get('/_States_', ''))}")


def ancestors(widget):
    """The widget and its /Parent chain; a damaged file can make it loop."""
    node, seen = widget, []
    while node is not None:
        if any(node is other for other in seen) or len(seen) >= 32:
            die("damaged form: the /Parent chain of a field loops or is over 32 levels deep; nothing can be done "
                "with its fields, ask for the file again")
        seen.append(node)
        yield node
        node = node["/Parent"] if "/Parent" in node else None


def inherited(widget, key, default=None):
    return next((node[key] for node in ancestors(widget) if key in node), default)


def full_name(widget):
    return ".".join(reversed([str(node["/T"]) for node in ancestors(widget) if "/T" in node]))


def options_of(widget):
    """[(export value, label)] of a list field; /Opt items and their parts may be indirect objects."""
    found = []
    for item in inherited(widget, "/Opt", []):
        item = item.get_object()
        if isinstance(item, list):
            found.append((str(item[0].get_object()), str(item[1].get_object())))
        else:
            found.append((str(item), str(item)))
    return found


def fit(text, width, height, font, size, multiline, smallest=7):
    """(size, lines, characters left out): wrap and shrink until the text fits the box."""
    from reportlab.pdfbase.pdfmetrics import stringWidth
    size = max(size, smallest)
    while True:
        if multiline:
            lines = []
            for paragraph in text.splitlines() or [""]:
                line = ""
                for word in paragraph.split(" "):
                    trial = f"{line} {word}" if line else word
                    if stringWidth(trial, font, size) <= width:
                        line = trial
                        continue
                    if line:
                        lines.append(line)
                    while stringWidth(word, font, size) > width and len(word) > 1:  # a word longer than the box
                        cut = next(i for i in range(len(word) - 1, 0, -1)
                                   if i == 1 or stringWidth(word[:i], font, size) <= width)
                        lines.append(word[:cut])
                        word = word[cut:]
                    line = word
                lines.append(line)
            ok = len(lines) * size * 1.15 <= height + size * 0.2
        else:
            lines = [" ".join(text.splitlines())]
            ok = stringWidth(lines[0], font, size) <= width
        if ok:
            return size, lines, 0
        if size <= smallest:
            break
        size = max(smallest, size - 0.5)
    keep = max(1, int((height + size * 0.2) / (size * 1.15))) if multiline else 1
    lost = sum(len(x) for x in lines[keep:])
    lines = lines[:keep]
    last = lines[-1]
    while last and stringWidth(last + "…", font, size) > width:
        last, lost = last[:-1], lost + 1
    lines[-1] = last + "…"
    return size, lines, max(lost, 1)


def paint_text(c, font, value, w, h, size, flags, align, comb):
    """Draw a field value in a w x h box; returns the characters left out."""
    multiline = bool(flags & 1 << 12) or "\n" in value
    if comb:
        size = size or min(12, h * 0.65)
        c.setFont(font, size)
        for i, ch in enumerate(value[:comb]):
            c.drawCentredString((i + 0.5) * w / comb, (h - size * 0.7) / 2, ch)
        return max(0, len(value) - comb)
    size = size or (11 if multiline else min(12, h * 0.65))
    size, lines, lost = fit(value, w - 4, h - 2, font, size, multiline)
    c.setFont(font, size)
    y = h - 2 - size * 0.85 if multiline else (h - size * 0.7) / 2
    for line in lines:
        if align == 1:
            c.drawCentredString(w / 2, y, line)
        elif align == 2:
            c.drawRightString(w - 2, y, line)
        else:
            c.drawString(2, y, line)
        y -= size * 1.15
    return lost


def text_appearances(writer, values, only=None):
    """Our own drawing (embedded font, wrapped) for the text and list fields in `values`; returns what did not fit."""
    from reportlab.pdfgen import canvas

    from make_pdf import missing_glyphs, register
    font = register("Arial")
    form = writer._root_object["/AcroForm"]
    buf = io.BytesIO()
    c = canvas.Canvas(buf, initialFontName=font)
    done, problems = [], []
    for page in writer.pages:
        for ref in array(page, "/Annots"):
            widget = ref.get_object()
            kind = inherited(widget, "/FT")
            name = full_name(widget)
            if widget.get("/Subtype") != "/Widget" or kind not in ("/Tx", "/Ch") or name not in values:
                continue
            if only is not None and id(widget) not in only:
                continue
            value = values[name]
            options = dict(options_of(widget))
            value = "\n".join(options.get(str(v), str(v)) for v in value) if isinstance(value, list) \
                else options.get(str(value), str(value))
            value = value.replace("\r\n", "\n").replace("\r", "\n")
            flags = int(inherited(widget, "/Ff", 0))
            if kind == "/Tx" and flags & 1 << 13:
                value = "*" * len(value)
            x0, y0, x1, y1 = (float(v) for v in widget["/Rect"])
            w, h = abs(x1 - x0), abs(y1 - y0)
            mk = widget.get("/MK", {})
            rot = int(mk.get("/R", 0)) % 360
            if rot in (90, 270):
                w, h = h, w
            da = str(inherited(widget, "/DA", form.get("/DA", "")))
            size = re.search(r"([\d.]+)\s+Tf", da)
            size = float(size.group(1)) if size else 0
            c.setPageSize((w, h))
            border = widget.get("/BS", {})
            line = float(border.get("/W", 1))
            for key, fill in (("/BG", True), ("/BC", False)):
                color = [float(v) for v in mk.get(key, [])]
                if len(color) not in (1, 3):
                    continue
                color = color * 3 if len(color) == 1 else color
                if fill:
                    c.setFillColorRGB(*color)
                    c.rect(0, 0, w, h, stroke=0, fill=1)
                elif line:
                    c.setStrokeColorRGB(*color)
                    c.setLineWidth(line)
                    if border.get("/S") == "/U":
                        c.line(0, line / 2, w, line / 2)
                    else:
                        c.rect(line / 2, line / 2, w - line, h - line, stroke=1, fill=0)
            color = re.search(r"([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+rg", da)
            c.setFillColorRGB(*(float(v) for v in color.groups())) if color else c.setFillGray(0)
            comb = int(inherited(widget, "/MaxLen", 0)) if kind == "/Tx" and flags & 1 << 24 else 0
            lost = paint_text(c, font, value, w, h, size, flags if kind == "/Tx" else 0,
                              int(inherited(widget, "/Q", 0)), comb)
            if lost:
                problems.append(f"field {name!r}: {lost} characters do not fit even at 7 pt: shorten the text")
            bad = missing_glyphs(value, font)
            if bad:
                problems.append(f"field {name!r}: the font cannot draw {bad}")
            c.showPage()
            done.append((widget, w, h, rot))
    if not done:
        return problems
    c.save()
    buf.seek(0)
    for (widget, w, h, rot), source in zip(done, PdfReader(buf).pages):  # one document: fonts are shared
        look = DecodedStreamObject()
        content = source.get_contents()
        look.set_data(content.get_data() if content is not None else b"")
        turn = {90: (0, 1, -1, 0), 180: (-1, 0, 0, -1), 270: (0, -1, 1, 0)}.get(rot, (1, 0, 0, 1))
        look.update({NameObject("/Type"): NameObject("/XObject"), NameObject("/Subtype"): NameObject("/Form"),
                     NameObject("/BBox"): RectangleObject([0, 0, w, h]),
                     NameObject("/Matrix"): ArrayObject([FloatObject(v) for v in (*turn, 0, 0)]),
                     NameObject("/Resources"): source["/Resources"].clone(writer)})
        widget[NameObject("/AP")] = DictionaryObject({NameObject("/N"): writer._add_object(look)})
    return problems


def report(problems):
    for p in problems:
        print(f"WARNING: {p}", file=sys.stderr)
    if problems:
        sys.exit(2)


def widgets_by_name(doc):
    """{full field name: widgets on the pages}; works for nested fields and fields shown in several places."""
    found = {}
    for page in doc.pages:
        for ref in array(page, "/Annots"):
            widget = ref.get_object()
            if widget.get("/Subtype") == "/Widget":
                found.setdefault(full_name(widget), []).append(widget)
    return found


def field_of(widget):
    node = widget
    for node in ancestors(widget):
        if "/T" in node:
            break
    return node


def states(widget):
    normal = widget.get("/AP", {}).get("/N")
    normal = normal.get_object() if normal is not None else {}
    return [] if "/BBox" in normal else [str(k) for k in normal if k != "/Off"]


def pdf_value(kind, value):
    if kind == "/Btn":
        return NameObject("/" + str(value).lstrip("/"))  # "Yes" and "/Yes" both work
    if isinstance(value, list):
        return ArrayObject([TextStringObject(str(v)) for v in value])
    return TextStringObject(str(value))


def set_values(writer, values):
    found = widgets_by_name(writer)
    for name, value in values.items():
        for widget in found.get(name, []):
            kind = inherited(widget, "/FT")
            new = pdf_value(kind, value)
            field = field_of(widget)
            field[NameObject("/V")] = new
            for stale in ("/RV", "/I"):  # viewers would show these instead of the new value
                if stale in field:
                    del field[stale]
            if kind == "/Btn":
                widget[NameObject("/AS")] = new if new in states(widget) else NameObject("/Off")


def not_filled(doc, values):
    """Requested fields that would not show the requested value."""
    found, bad = widgets_by_name(doc), []
    for name, value in values.items():
        shown = [w for w in found.get(name, []) if not int(w.get("/F", 0)) & (2 | 32)]
        kind = inherited(shown[0], "/FT") if shown else None
        new = pdf_value(kind, value) if shown else None
        ok = bool(shown) and all(inherited(w, "/V") == new for w in shown)
        if ok and kind == "/Btn":
            ok = new == "/Off" or any(w.get("/AS") == new for w in shown)
        elif ok and kind in ("/Tx", "/Ch"):
            ok = all("/AP" in w for w in shown)
        if not ok:
            bad.append(name)
    return bad


def check_filled(doc, values):
    bad = not_filled(doc, values)
    if bad:
        die(f"these fields did not take the value, nothing written: {', '.join(sorted(bad))} "
            "(hidden, without a box on any page, or a group of fields: list them with `fields`)")


def printable(value):
    """Text, or a finite number: anything else would be printed as "None" or as Python code."""
    return isinstance(value, str) or (type(value) is int) or (type(value) is float and math.isfinite(value))


def check_types(values):
    if not isinstance(values, dict):
        die('the values file must be an object {"field name": value}: nothing written')
    for name, value in values.items():
        if not all(printable(v) for v in (value if isinstance(value, list) else [value])):
            die(f"field {name!r} takes text or a number (a list of them for a multiple choice; \"Yes\" or \"Off\" "
                f"for a box), not {json.dumps(value, ensure_ascii=False)[:60]}: nothing written")


def check_allowed(found, values):
    """Refuse what a viewer would not let the user type; choices given by label become their export value."""
    for name, value in values.items():
        if name not in found:
            continue
        widget = found[name][0]
        kind, flags = inherited(widget, "/FT"), int(inherited(widget, "/Ff", 0))
        if flags & 1:
            die(f"field {name!r} is read-only: nothing written")
        if kind == "/Sig":
            die(f"field {name!r} is a signature: the user signs it")
        if isinstance(value, list) and kind != "/Ch":
            die(f"field {name!r} takes one value, not a list: nothing written")
        limit = inherited(widget, "/MaxLen")
        if kind == "/Tx" and limit and len(str(value)) > int(limit):
            die(f"field {name!r} takes at most {limit} characters, got {len(str(value))}: nothing written")
        if kind == "/Ch":
            options = options_of(widget)
            labels = {label: export for export, label in options}
            exports = [export for export, _ in options]
            many = value if isinstance(value, list) else [value]
            if isinstance(value, list) and not flags & 1 << 21:
                die(f"field {name!r} takes one choice only")
            many = [v if str(v) in exports else labels.get(str(v), v) for v in many]
            editable = flags & 1 << 17 and flags & 1 << 18
            unknown = [v for v in many if str(v) not in exports and str(v) != ""]
            if unknown and not editable:
                die(f"field {name!r} has no choice {unknown}: it takes {[label for _, label in options]}")
            values[name] = many if isinstance(value, list) else many[0]


def not_recalculated(reader, values):
    """Fields a script would compute (totals): nothing here runs it."""
    form = reader.trailer["/Root"].get("/AcroForm")
    order = array(form.get_object(), "/CO") if form is not None else []
    names = {full_name(ref.get_object()) for ref in order}
    for name, group in widgets_by_name(reader).items():
        action = inherited(group[0], "/AA")
        if action is not None and "/C" in action:
            names.add(name)
    return sorted(names - set(values))


def cmd_fill(a):
    # decimals stay as typed: 3.10 is not rewritten as 3.1
    values = json.loads(Path(a.values).read_text(encoding="utf-8-sig"), parse_float=str)
    check_types(values)
    reader = open_pdf(a.input, secret(a), True, a.allow_break_signature)
    refuse_xfa(reader)
    found = widgets_by_name(reader)
    if not found and not field_list(reader):
        die("the PDF has no form fields (see references/forms.md: overlay)")
    unknown = set(values) - set(found) - set(field_list(reader))
    if unknown:
        die(f"unknown fields: {sorted(unknown)} (list them with `fields`)")
    for name, value in values.items():  # an unknown state would tick nothing
        if name in found and inherited(found[name][0], "/FT") == "/Btn":
            allowed = sorted({s for w in found[name] for s in states(w)})
            if "/" + str(value).lstrip("/") not in [*allowed, "/Off"]:
                die(f"field {name!r} takes {allowed} or /Off, not {value!r}")
    check_allowed(found, values)
    stale = not_recalculated(reader, values)
    writer = PdfWriter(clone_from=reader)
    if a.flatten:
        problems = flatten_writer(writer, values)
    else:
        set_values(writer, values)
        problems = text_appearances(writer, values)
        written = io.BytesIO()
        writer.write(written)
        again = PdfReader(written)  # read back what is really in the file
        if again.is_encrypted:
            again.decrypt("")
        check_filled(again, values)
    if stale:
        problems.append(f"calculated fields were NOT recalculated and may be wrong: {', '.join(stale)} "
                        "(give their values too, or let the user open the form in Acrobat)")
    save(writer, a.out, a.input, a.values)
    report(problems)


def appearance_text(look):
    """Words drawn by one appearance stream; None when they cannot be read."""
    try:
        probe = PdfWriter()
        page = probe.add_blank_page(2000, 2000)
        copy = look.clone(probe)
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/XObject"): DictionaryObject(
            {NameObject("/F"): copy.indirect_reference or probe._add_object(copy)})})
        content = DecodedStreamObject()
        content.set_data(b"q /F Do Q")
        page[NameObject("/Contents")] = probe._add_object(content)
        buf = io.BytesIO()
        probe.write(buf)
        return PdfReader(buf).pages[0].extract_text() or ""
    except Exception:
        return None


def current_look(widget):
    """The appearance a viewer shows now, or None."""
    look = widget.get("/AP", {}).get("/N")
    look = look.get_object() if look is not None else None
    if look is not None and "/BBox" not in look:  # checkbox / radio: one drawing per state
        look = look.get(widget.get("/AS", "/Off"))
        look = look.get_object() if look is not None else None
    return look


def lacks_drawing(widget):
    """A text or choice field whose value no viewer can show without drawing it now."""
    look = current_look(widget)
    if look is None:
        return True
    # an empty box left by the program that wrote the value counts as no drawing
    return appearance_text(look) == "" and b" Do" not in look.get_data()


def same_formatted(value, shown):
    """True if `shown` is `value` written another way: 0.22 as 22,00%, 7800 as 7.800,00 EUR."""
    plain = "".join(ch for ch in value if ch.isalnum()).lower()
    if plain and plain in "".join(ch for ch in shown if ch.isalnum()).lower():
        return True
    digits = "".join(re.findall(r"[0-9.,-]", shown)).strip(".,")
    for text, point in ((digits.replace(".", "").replace(",", "."), ","), (digits.replace(",", ""), ".")):
        try:
            number, wanted = float(text), float(value.replace(",", "."))
        except ValueError:
            continue
        if "(" in shown and number > 0:
            number = -number
        decimals = len(digits.rsplit(point, 1)[1]) if point in digits else 0
        if abs(number - wanted * (100 if "%" in shown else 1)) <= 0.5 * 10 ** -decimals:
            return True
    return False


def flatten_writer(writer, values=None):
    """Burn every field into the page content and drop the widgets. Fields filled now or without a drawing are
    drawn; every other field keeps exactly what it shows."""
    form = writer._root_object.get("/AcroForm")
    values = values or {}
    problems, kept = [], {}
    if form is not None:
        need = bool(form.get_object().get("/NeedAppearances"))
        todo, only = dict(values), set()
        for name, group in widgets_by_name(writer).items():
            value = inherited(group[0], "/V")
            for w in group:
                if name in values:
                    only.add(id(w))
                    continue
                if int(w.get("/F", 0)) & (2 | 32):
                    continue
                kind = inherited(w, "/FT")
                drawable = kind in ("/Tx", "/Ch") and value not in (None, "")
                if drawable and lacks_drawing(w):
                    if isinstance(value, dict):
                        die(f"field {name!r} has a value that is not text and no drawing: nothing written")
                    if "/F" in (inherited(w, "/AA") or {}):
                        problems.append(f"field {name!r} had no drawing: its value {str(value)[:40]!r} is written "
                                        "without the field's format, check it")
                    todo[name] = value
                    only.add(id(w))
                    continue
                look = current_look(w)
                if look is None:
                    continue
                shown = appearance_text(look)
                if drawable and shown and not unreadable(shown) and not int(inherited(w, "/Ff", 0)) & (1 << 13):
                    wanted = dict(options_of(w))
                    wanted = [wanted.get(str(v), str(v)) for v in (value if isinstance(value, list) else [value])]
                    squeeze = "".join(shown.split())
                    if not all("".join(v.split()) in squeeze for v in wanted):
                        formatted = "/F" in (inherited(w, "/AA") or {})
                        # NeedAppearances: viewers redraw from the value, unless a format script decides what is shown
                        if need and not formatted and not isinstance(value, dict):
                            todo[name] = value
                            only.add(id(w))
                            continue
                        if not (formatted and all(same_formatted(v, shown) for v in wanted)):
                            problems.append(f"field {name!r} shows {shown.strip()[:40]!r} while its value is "
                                            f"{str(value)[:40]!r}: what it shows was kept, check it")
                kept[id(w)] = (name, shown, w)
        set_values(writer, values)
        lost = []
        for name, group in widgets_by_name(writer).items():  # buttons ticked before this run
            value = inherited(group[0], "/V")
            shown = [w for w in group if not int(w.get("/F", 0)) & (2 | 32)]
            if inherited(group[0], "/FT") != "/Btn" or value in (None, "/Off") or not shown:
                continue
            for w in shown:
                if "/AS" not in w and value in states(w):
                    w[NameObject("/AS")] = NameObject(value)
            if not any("/AP" in w and (w.get("/AS") == value or value not in states(w)) for w in shown):
                if any(value in states(w) for w in shown):
                    if name not in values:
                        problems.append(f"field {name!r} shows unticked while its value is {value}: kept as shown")
                else:
                    lost.append(name)
        if lost:
            die(f"ticked boxes without a drawing would disappear: {', '.join(lost)}; nothing written")
        if todo:
            problems += text_appearances(writer, todo, only)
    check_filled(writer, values)  # before the widgets are gone
    burned = {}
    for page in writer.pages:
        burned.update(burn_widgets(writer, page))
    for ref, (name, shown, _) in kept.items():  # an untouched field must read exactly as before
        if ref not in burned or appearance_text(burned[ref]) != shown:
            die(f"flattening would change what field {name!r} shows: nothing written")
    if form is not None:
        del writer._root_object["/AcroForm"]
    return problems


def burn_widgets(writer, page):
    """Draw each widget's current appearance in the page content (ISO 32000 12.5.5), then remove the widget."""
    keep, ops, drawn_looks = ArrayObject(), [], {}
    resources = DictionaryObject(page.get("/Resources", DictionaryObject()).get_object())
    xobjects = DictionaryObject(resources.get("/XObject", DictionaryObject()).get_object())
    for ref in array(page, "/Annots"):
        widget = ref.get_object()
        if widget.get("/Subtype") != "/Widget":
            keep.append(ref)
            continue
        look = current_look(widget)
        if look is None or int(widget.get("/F", 0)) & (2 | 32):  # nothing to show, or hidden
            continue
        drawn_looks[id(widget)] = look
        x0, y0, x1, y1 = (float(v) for v in look["/BBox"])
        a, b, c, d, e, f = (float(v) for v in look.get("/Matrix", [1, 0, 0, 1, 0, 0]))
        xs = [a * x + c * y + e for x in (x0, x1) for y in (y0, y1)]
        ys = [b * x + d * y + f for x in (x0, x1) for y in (y0, y1)]
        rx0, ry0, rx1, ry1 = (float(v) for v in widget["/Rect"])
        sx = abs(rx1 - rx0) / ((max(xs) - min(xs)) or 1)
        sy = abs(ry1 - ry0) / ((max(ys) - min(ys)) or 1)
        name = f"/Flat{len(ops)}"
        while name in xobjects:
            name += "x"
        look[NameObject("/Type")] = NameObject("/XObject")
        look[NameObject("/Subtype")] = NameObject("/Form")
        xobjects[NameObject(name)] = look.indirect_reference or writer._add_object(look)
        ops.append(f"q {sx:.5f} 0 0 {sy:.5f} {min(rx0, rx1) - min(xs) * sx:.3f} {min(ry0, ry1) - min(ys) * sy:.3f} cm "
                   f"{name} Do Q\n")
    if "/Annots" not in page:
        return drawn_looks
    page[NameObject("/Annots")] = keep
    if ops:
        resources[NameObject("/XObject")] = xobjects
        page[NameObject("/Resources")] = resources
        old = page.get_contents()
        content = ContentStream(None, writer)
        content.set_data(b"q\n" + (old.get_data() if old is not None else b"") + b"\nQ\n" + "".join(ops).encode())
        page.replace_contents(content)
    return drawn_looks


def cmd_flatten(a):
    reader = open_pdf(a.input, secret(a), True, a.allow_break_signature)
    refuse_xfa(reader)
    writer = PdfWriter(clone_from=reader)
    problems = flatten_writer(writer)
    save(writer, a.out, a.input)
    report(problems)


def cmd_render(a):
    try:
        import pypdfium2 as pdfium
    except ImportError:
        die("pypdfium2 is missing (pip install pypdfium2): without it, tell the user there was no visual check")
    from PIL import ImageDraw
    out = Path(a.outdir)
    marker = out / ".pdf-preview"  # our own preview folder: its pages can be drawn again
    mine = marker.exists() or not out.exists() or not any(out.iterdir())
    out.mkdir(parents=True, exist_ok=True)
    open_pdf(a.input, secret(a))
    pdf = pdfium.PdfDocument(a.input, password=secret(a))
    if pdf.get_formtype():
        pdf.init_forms()  # or the form fields are not drawn
    wanted = parse_pages(a.pages, len(pdf)) if a.pages else range(len(pdf))
    names = [f"page{i + 1:03d}.png" for i in wanted]
    if mine:  # the marker lists what we drew: only those files are ever removed
        for old in marker.read_text().split() if marker.exists() else []:
            if re.fullmatch(r"page\d{3,}\.png", old) and old not in names:
                (out / old).unlink(missing_ok=True)
        marker.write_text("\n".join(names))
    else:
        free(*(out / name for name in names))
        others = sorted({p.name for p in out.glob("page*.png")} - set(names))
        if others:
            print(f"note: older PNGs are also in this folder, not from this run: {', '.join(others)}", file=sys.stderr)
    for i in wanted:
        image = pdf[i].render(scale=a.dpi / 72, may_draw_forms=True).to_pil().convert("RGB")
        if a.grid:  # millimetres from the top left corner: the coordinates `overlay` takes
            d, step = ImageDraw.Draw(image), a.dpi / 25.4
            for mm_x in range(0, int(image.width / step) + 1, 10):
                d.line([(mm_x * step, 0), (mm_x * step, image.height)], fill=(255, 120, 120) if mm_x % 50 == 0 else (255, 200, 200))
                d.text((mm_x * step + 2, 2), str(mm_x), fill=(200, 0, 0))
            for mm_y in range(10, int(image.height / step) + 1, 10):
                d.line([(0, mm_y * step), (image.width, mm_y * step)], fill=(255, 120, 120) if mm_y % 50 == 0 else (255, 200, 200))
                d.text((2, mm_y * step + 1), str(mm_y), fill=(200, 0, 0))
        path = out / f"page{i + 1:03d}.png"
        image.save(path)
        print(f"written {path}")


def overlay_spec(spec):
    """A wrong key or type would silently write nothing (or an X): refuse it."""
    if not isinstance(spec, list) or not spec or not all(isinstance(item, dict) for item in spec):
        die('the spec is a list of boxes: [{"x": 40, "y": 52, "text": "Rossi"}]: nothing written')
    for n, item in enumerate(spec, 1):
        unknown = set(item) - {"page", "x", "y", "w", "h", "size", "comb", "text", "check"}
        if unknown:
            die(f"box {n}: unknown keys {sorted(unknown)} (page, x, y, w, h, size, comb, text, check): nothing written")
        if "x" not in item or "y" not in item or not ("text" in item or "check" in item):
            die(f"box {n} needs x, y and text or check: nothing written")
        if not isinstance(item.get("check", False), bool):
            die(f"box {n}: check takes true or false, not {item['check']!r}: nothing written")
        if not printable(item.get("text", "")):
            die(f"box {n}: text takes text or a number, not {item.get('text')!r}: nothing written")
        for key in ("page", "x", "y", "w", "h", "size", "comb"):
            if key not in item:
                continue
            value = item[key]
            try:
                number = float(value)
                if isinstance(value, bool) or not math.isfinite(number) or \
                        key in ("page", "comb") and number != int(number):
                    raise ValueError
            except (TypeError, ValueError):
                die(f"box {n}: {key} takes a number, not {value!r}: nothing written")
            item[key] = int(number) if key in ("page", "comb") else number
    return spec


def cmd_overlay(a):
    """spec: [{"page": 1, "x": 40, "y": 52, "w": 80, "h": 6, "text": "Rossi"}, {..., "check": true}] in mm."""
    from make_pdf import missing_glyphs, register
    font = register("Arial")
    spec = overlay_spec(json.loads(Path(a.spec).read_text(encoding="utf-8-sig"), parse_float=str))
    reader = open_pdf(a.input, secret(a), True, a.allow_break_signature)
    refuse_xfa(reader)
    writer = PdfWriter(clone_from=reader)
    problems = []
    if any(not 1 <= item.get("page", 1) <= len(writer.pages) for item in spec):
        die(f"page out of range in the spec (the file has {len(writer.pages)} pages)")
    for n, page in enumerate(writer.pages, 1):
        items = [item for item in spec if item.get("page", 1) == n]
        if not items:
            continue
        (w, h), turn = seen(page)

        def paint(c):
            for item in items:
                x, top, bw, bh = item["x"] * MM, item["y"] * MM, item.get("w", 60) * MM, item.get("h", 6) * MM
                if x < 0 or top < 0 or x + bw > w + 1 or top + bh > h + 1:
                    problems.append(f"page {n}: box at x={item['x']} y={item['y']} goes off the page")
                c.saveState()
                c.translate(x, h - top - bh)
                c.setFillColorRGB(0.05, 0.1, 0.35)
                value = "X" if item.get("check") else str(item.get("text", ""))
                size = item.get("size", min(12, bh * 0.8) if item.get("check") else 10)
                flags = 1 << 12 if bh > size * 2.2 else 0
                lost = paint_text(c, font, value, bw, bh, size, flags, 1 if item.get("check") else 0, item.get("comb", 0))
                if lost:
                    problems.append(f"page {n}: {value[:30]!r}: {lost} characters do not fit")
                if missing_glyphs(value, font):
                    problems.append(f"page {n}: the font cannot draw {missing_glyphs(value, font)}")
                c.restoreState()

        page.merge_transformed_page(drawn(w, h, font, paint), turn)
    save(writer, a.out, a.input, a.spec)
    report(problems)


def find_tesseract(documents=()):
    known = [Path(os.environ[v]) / sub / "tesseract.exe" for v, sub in
             (("ProgramFiles", "Tesseract-OCR"), ("ProgramFiles(x86)", "Tesseract-OCR"),
              ("LOCALAPPDATA", "Programs/Tesseract-OCR")) if os.environ.get(v)]
    known += [Path(p) for p in ("/usr/bin/tesseract", "/usr/local/bin/tesseract", "/opt/homebrew/bin/tesseract")
              if os.name != "nt"]
    return find_program("tesseract", known, documents)


def tesseract(*args, documents=()):
    exe = find_tesseract(documents)
    if not exe:
        die("Tesseract (OCR) is not installed, so a scan cannot be made searchable. With the user's ok: "
            "winget install UB-Mannheim.TesseractOCR (with the Italian data); or ask for the original file")
    try:
        r = subprocess.run([exe, *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=75, cwd=tempfile.gettempdir())
    except (OSError, subprocess.SubprocessError) as exc:
        die(f"Tesseract cannot run here ({exc.__class__.__name__}): external programs may not be allowed; "
            "ask the user to run this command where they are")
    if r.returncode:
        die(f"Tesseract failed: {r.stderr.strip()[:300]}")
    return r.stdout + r.stderr


def cmd_ocr(a):
    documents = [Path(a.input).resolve().parent]
    installed = tesseract("--list-langs", documents=documents).split()
    missing = [x for x in a.lang.split("+") if x not in installed]
    if missing:
        die(f"Tesseract has no language data for {', '.join(missing)}: add it (ita.traineddata) or pass --lang")
    reader = open_pdf(a.input, secret(a), True, a.allow_break_signature)
    writer = PdfWriter(clone_from=reader)
    scanned = sorted({i for i, p in enumerate(reader.pages) if len((p.extract_text() or "").strip()) < 20}
                     | set(scanned_pages(a.input, secret(a), reader)))
    if not scanned:
        die("every page already has a text layer: nothing to recognise")
    try:
        import pypdfium2 as pdfium
    except ImportError:
        die("pypdfium2 is missing (pip install pypdfium2)")
    images = pdfium.PdfDocument(a.input, password=secret(a))
    silent = []
    with tempfile.TemporaryDirectory() as tmp:
        for i in scanned:
            png, base = Path(tmp) / f"{i}.png", Path(tmp) / f"ocr{i}"
            images[i].render(scale=300 / 72).to_pil().save(png)
            tesseract(str(png), str(base), "-l", a.lang, "--dpi", "300", "-c", "textonly_pdf=1", "pdf",
                      documents=documents)
            layer = PdfReader(io.BytesIO(Path(f"{base}.pdf").read_bytes())).pages[0]
            if not (layer.extract_text() or "").strip():
                silent.append(i + 1)
            page = writer.pages[i]
            (w, h), turn = seen(page)
            fit_page = Transformation().scale(w / float(layer.mediabox.width), h / float(layer.mediabox.height))
            page.merge_transformed_page(layer, fit_page.transform(turn))  # invisible text over the scan
    images.close()
    save(writer, a.out, a.input)
    print(f"OCR on pages {', '.join(str(i + 1) for i in scanned)}: the text is approximate, check numbers, codes, "
          "tax IDs and IBANs")
    if silent:
        print(f"WARNING: nothing was recognised on pages {silent}: they are still not searchable", file=sys.stderr)
        sys.exit(2)


def fingerprint(value, pages, memo, open_refs=()):
    """Digest of a PDF object and everything under it: equal digests mean nothing differs, whatever the object
    numbers or the Flate compression. Page references count as the page number."""
    ref = getattr(value, "indirect_reference", None) or (value if hasattr(value, "idnum") else None)
    key = (ref.idnum, ref.generation) if ref is not None else None
    if key in memo:
        return memo[key]
    if key is not None and key in open_refs:
        return f"loop {len(open_refs) - open_refs.index(key)}".encode()
    if len(open_refs) > 60:
        raise RecursionError
    value = value.get_object() if value is not None else None
    inside = (*open_refs, key)
    h = hashlib.sha256(type(value).__name__.encode())
    if isinstance(value, dict):
        if value.get("/Type") in ("/Page", "/Pages", "/Catalog") and open_refs:
            return f"page {pages.get(key)}".encode()
        skip = ()
        if hasattr(value, "get_data"):
            skip = ("/Length", "/LastModified", "/PieceInfo", "/Metadata", "/StructParent", "/StructParents")
            filters = value.get("/Filter")
            filters = filters if isinstance(filters, list) else [filters] if filters else []
            if all(f == "/FlateDecode" for f in filters):  # other filters: the stored bytes (no external decoder)
                h.update(value.get_data())
                skip += ("/Filter", "/DecodeParms")
            else:
                h.update(value._data)
        for name in sorted(value):
            if name not in skip:
                h.update(name.encode("utf-8", "replace") + b"\0" + fingerprint(value.raw_get(name), pages, memo, inside))
    elif isinstance(value, list):
        for item in value:
            h.update(fingerprint(item, pages, memo, inside))
    else:
        h.update(repr(value).encode("utf-8", "replace"))
    if key is not None:
        memo[key] = h.digest()
    return h.digest()


def page_print(page, pages, memo):
    """Everything that makes a page look as it does: boxes, content, resources, annotations and their drawings."""
    def part(owner, skip):
        return b"".join(k.encode("utf-8", "replace") + fingerprint(owner.raw_get(k), pages, memo)
                        for k in sorted(owner) if k not in skip)

    parts = [part(page, ("/Parent", "/Annots", "/Type", "/StructParents", "/Metadata", "/PieceInfo",
                         "/LastModified", "/B", "/Tabs"))]
    for ref in array(page, "/Annots"):
        annot = ref.get_object()
        parts.append(b"annot" + part(annot, ("/P", "/Parent", "/M", "/NM", "/CreationDate", "/StructParent", "/Popup")))
        parts += [b"field" + part(node, ("/P", "/Parent", "/Kids", "/M", "/NM", "/StructParent", "/Popup"))
                  for node in list(ancestors(annot))[1:]]
    return b"".join(parts)


def settings_print(reader, pages, memo):
    """Document-wide things that change what a page shows: layers, form defaults, named destinations."""
    root = reader.trailer["/Root"]
    found = [(k, root.raw_get(k)) for k in ("/OCProperties", "/Dests") if k in root]
    if "/Names" in root and "/Dests" in root["/Names"]:
        found.append(("/Names", root["/Names"].raw_get("/Dests")))
    if "/AcroForm" in root:
        form = root["/AcroForm"]
        found += [(k, form.raw_get(k)) for k in ("/DA", "/DR", "/Q", "/NeedAppearances") if k in form]
    return b"".join(k.encode() + fingerprint(v, pages, memo) for k, v in found)


def graphics(page, numbers, memo):
    """pypdf-independent digests of what is drawn besides the words: pictures, line drawings (pdfplumber page)."""
    def spot(o):
        return tuple(round(float(o[k])) for k in ("x0", "top", "x1", "bottom"))

    pictures = sorted((spot(m), hashlib.sha256(m["stream"].rawdata or b"").hexdigest()) for m in page.images)
    drawing = sorted(repr((o["object_type"], spot(o), o.get("stroking_color"), o.get("non_stroking_color"),
                           o.get("fill"), o.get("stroke"))) for o in [*page.lines, *page.rects, *page.curves])
    return {"pictures": pictures, "line drawings": drawing}


def paints(resources, numbers, memo, seen):
    """Digests of what changes how things are painted: fill patterns, shadings, masks."""
    found = []
    resources = resources.get_object() if resources is not None else {}
    for key in ("/Pattern", "/Shading"):
        entries = resources.get(key)
        entries = entries.get_object() if entries is not None else {}
        found += [fingerprint(entries.raw_get(name), numbers, memo) for name in entries]
    for key in ("/ExtGState", "/XObject"):
        entries = resources.get(key)
        entries = entries.get_object() if entries is not None else {}
        for ref in entries.values():
            item = ref.get_object()
            if item is None or id(item) in seen:
                continue
            seen.add(id(item))
            found += [fingerprint(item.raw_get(k), numbers, memo) for k in ("/SMask", "/Mask") if k in item]
            if item.get("/Subtype") == "/Form":
                found += paints(item.get("/Resources"), numbers, memo, seen)
    return sorted(found)


def annotations(page, numbers, memo):
    """Comments, stamps and form boxes as they are drawn."""
    found = []
    for ref in array(page, "/Annots"):
        annot = ref.get_object()
        if annot.get("/Subtype") == "/Link":
            continue
        found.append(b"".join(fingerprint(annot.raw_get(k), numbers, memo)
                              for k in ("/Subtype", "/Rect", "/AP", "/AS") if k in annot))
    return found


def comparable(path, password):
    reader = open_pdf(path, password)
    numbers = {(p.indirect_reference.idnum, p.indirect_reference.generation): i for i, p in enumerate(reader.pages)}
    memo, pages = {}, []
    with need_plumber().open(path, password=password) as pdf:
        for drawn_page, page in zip(pdf.pages, reader.pages):
            text = drawn_page.extract_text() or ""
            try:
                look = page_print(page, numbers, memo)
            except Exception:
                look = None  # could not be read: never counts as equal
            try:
                parts = {**graphics(drawn_page, numbers, memo), "annotations": annotations(page, numbers, memo),
                         "masks or fill patterns": paints(page.get("/Resources"), numbers, memo, set())}
            except Exception:
                parts = None
            pages.append({"lines": text.splitlines() + extras(page), "bare": not text.strip(), "look": look,
                          "parts": parts, "garbled": garbled_text(text, page)})
    attached = [f"[attachment] {name} {hashlib.sha256(data).hexdigest()[:8]}"
                for name, contents in reader.attachments.items() for data in contents]
    try:
        settings = settings_print(reader, numbers, memo)
    except Exception:
        settings = None
    return pages, loose_fields(reader) + sorted(attached), settings, has_xfa(reader)


def align(a, b):
    """[(index in A or None, index in B or None)]: an added or removed page does not shift all the following ones."""
    n, m = len(a), len(b)
    if n * m > 250_000:
        return [(i if i < n else None, i if i < m else None) for i in range(max(n, m))]

    def alike(x, y):
        same = x["look"] is not None and x["look"] == y["look"]
        return 0.01 + 2 * same + difflib.SequenceMatcher(None, x["lines"], y["lines"]).ratio() * bool(x["lines"])

    score = [[0.0] * (m + 1) for _ in range(n + 1)]
    pair = [[0.0] * m for _ in range(n)]
    for i in range(n):
        for j in range(m):
            pair[i][j] = score[i][j] + alike(a[i], b[j])
            score[i + 1][j + 1] = max(pair[i][j], score[i][j + 1], score[i + 1][j])
    out, i, j = [], n, m
    while i or j:
        if i and j and score[i][j] == pair[i - 1][j - 1]:
            i, j = i - 1, j - 1
            out.append((i, j))
        elif i and score[i][j] == score[i - 1][j]:
            i -= 1
            out.append((i, None))
        else:
            j -= 1
            out.append((None, j))
    return out[::-1]


def cmd_diff(a):
    (pa, da, sa, xa), (pb, db, sb, xb) = comparable(a.a, secret(a)), comparable(a.b, secret(a))
    changed, unchecked, reasons = len(pa) != len(pb), [], {}
    for i, j in align(pa, pb):
        if i is None or j is None:
            name, side = (f"B p{j + 1}", pb[j]) if i is None else (f"A p{i + 1}", pa[i])
            changed = True
            print(f"page {name}: {'added (not in A)' if i is None else 'removed (not in B)'}")
            print("\n".join(("+" if i is None else "-") + line for line in side["lines"]))
            continue
        x, y = pa[i], pb[j]
        where = f"page {i + 1}" if i == j else f"page A{i + 1}/B{j + 1}"
        d = list(difflib.unified_diff(x["lines"], y["lines"], f"A p{i + 1}", f"B p{j + 1}", lineterm="", n=0))
        if d:
            changed = True
            print("\n".join(d))
        if x["look"] is not None and x["look"] == y["look"]:
            continue
        differ = [k for k in x["parts"] if x["parts"][k] != y["parts"][k]] \
            if x["parts"] is not None and y["parts"] is not None else ["pictures, drawing (unreadable)"]
        what = f"{' and '.join(differ)} differ" if differ else \
            "same pictures, line drawings and annotations; colours, fonts or layout not compared"
        if x["bare"] or y["bare"]:
            reason = ("no text, only drawing or picture: cannot be compared (OCR needed for words; render both and "
                      f"look): {what}")
        elif x["garbled"] or y["garbled"]:
            reason = f"testo non leggibile (fonts without a Unicode map): {what}"
        else:
            reason = f"{what}: render both and look"
        reasons.setdefault(reason, []).append(where.removeprefix("page "))
    unchecked = [f"page{'s' if len(at) > 1 else ''} {', '.join(at)}: {reason}" for reason, at in reasons.items()]
    if sa is None or sa != sb:
        unchecked.append("document settings (layers, form defaults, link targets) differ")
    if xa or xb:
        unchecked.append("XFA form: its XFA data is not compared")
    d = list(difflib.unified_diff(da, db, "A file", "B file", lineterm="", n=0))
    if d:
        changed = True
        print("\n".join(d))
    for line in unchecked:
        print(f"NOT COMPARED, {line}")
    if changed:
        print(f"\npages: A={len(pa)} B={len(pb)}")
        sys.exit(1)
    if unchecked:
        print("no difference in what could be read, but the files are NOT verified as equal")
        sys.exit(2)
    print("no differences: text, field values, comments, attachments and everything that draws the pages are "
          "identical (title, metadata and bookmarks are not compared)")


@contextlib.contextmanager
def clear_errors():
    try:
        yield
    except FileNotFoundError as exc:
        die(f"file not found: {exc.filename or exc}")
    except json.JSONDecodeError as exc:
        die(f"that is not valid JSON ({exc})")
    except Exception as exc:
        die(f"{exc.__class__.__name__}: {str(exc)[:200]} (is the input damaged, or not what it claims to be?)")


def build():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, fn, *positional, **opts):
        s = sub.add_parser(name)
        for pos in positional:
            s.add_argument(pos[0], **(pos[1] if len(pos) > 1 else {}))
        s.add_argument("--password-env", help="name of an environment variable holding the PDF password")
        s.add_argument("--ask-password", action="store_true", help="the user types the password in a window")
        s.add_argument("--force", action="store_true", help="replace existing output files")
        s.add_argument("--allow-break-signature", action="store_true")
        for flag, kw in opts.items():
            s.add_argument("--" + flag.replace("_", "-"), **kw)
        s.set_defaults(fn=fn)

    add("merge", cmd_merge, ("out",), ("inputs", {"nargs": "+"}))
    add("split", cmd_split, ("input",), ("outdir",), every=dict(type=int), ranges=dict(),
        attachments=dict(action="store_true"))
    add("pages", cmd_pages, ("input",), ("out",), ("spec",))
    add("rotate", cmd_rotate, ("input",), ("out",), ("spec",), ("degrees", {"type": int}))
    add("crop", cmd_crop, ("input",), ("out",), margins=dict(required=True))
    add("stamp", cmd_stamp, ("input",), ("out",), watermark=dict(), header=dict(), footer=dict(), texts=dict())
    add("render", cmd_render, ("input",), ("outdir",), pages=dict(), dpi=dict(type=int, default=80),
        grid=dict(action="store_true"))
    add("ocr", cmd_ocr, ("input",), ("out",), lang=dict(default="ita"))
    add("overlay", cmd_overlay, ("input",), ("out",), ("spec",))
    add("compress", cmd_compress, ("input",), ("out",), quality=dict(type=int, default=70))
    add("decrypt", cmd_decrypt, ("input",), ("out",))
    add("encrypt", cmd_encrypt, ("input",), ("out",))
    add("text", cmd_text, ("input",), layout=dict(action="store_true"), pages=dict(), out=dict())
    add("tables", cmd_tables, ("input",), ("outdir",), xlsx=dict(action="store_true"))
    add("images", cmd_images, ("input",), ("outdir",))
    add("fields", cmd_fields, ("input",))
    add("fill", cmd_fill, ("input",), ("out",), ("values",), flatten=dict(action="store_true"))
    add("flatten", cmd_flatten, ("input",), ("out",))
    add("diff", cmd_diff, ("a",), ("b",))
    return p


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # Windows console code page would mangle accents
    sys.path.insert(0, str(Path(__file__).parent))
    args = build().parse_args()
    FORCE = args.force
    with clear_errors():
        args.fn(args)
