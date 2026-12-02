#!/usr/bin/env python3
"""PDF toolbox on pypdf (BSD) and pdfplumber (MIT). Never overwrites the input.

  python pdftool.py merge OUT IN1 IN2 ...
  python pdftool.py split IN OUTDIR [--every N | --ranges "1-3,5"]
  python pdftool.py pages IN OUT "3,1,5-7"          extract / reorder (1-based, "end" allowed)
  python pdftool.py rotate IN OUT "1-2" 90          pages, degrees (multiple of 90)
  python pdftool.py crop IN OUT --margins L,T,R,B   millimetres to cut from every page
  python pdftool.py stamp IN OUT [--watermark T] [--header T] [--footer "Pagina {n} di {N}"]
  python pdftool.py compress IN OUT [--quality 70]
  python pdftool.py decrypt IN OUT --password-env VAR     only with the password the user gave
  python pdftool.py encrypt IN OUT --password-env VAR
  python pdftool.py text IN [--layout] [--pages "1-3"]
  python pdftool.py tables IN OUTDIR [--xlsx]       one CSV per table (or one workbook)
  python pdftool.py images IN OUTDIR
  python pdftool.py fields IN
  python pdftool.py fill IN OUT values.json [--flatten]
  python pdftool.py flatten IN OUT
  python pdftool.py diff A B                         text differences per page

A digitally signed PDF is never rewritten: any change breaks the signature. Add --allow-break-signature only when the
user knows the signed copy will no longer validate (the original stays untouched).
"""
import argparse
import csv
import difflib
import io
import json
import os
import sys
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.generic import RectangleObject

MM = 72 / 25.4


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
        lo = total if a == "end" else int(a)
        hi = lo if not _ else (total if b == "end" else int(b))
        if not (1 <= lo <= total and 1 <= hi <= total):
            die(f"page out of range in {spec!r} (the file has {total} pages)")
        out += list(range(lo - 1, hi)) if lo <= hi else list(range(lo - 1, hi - 2, -1))
    return out


def signatures(reader):
    """Names of signature fields that carry a signature, plus a DocMDP certification if any."""
    found = []
    root = reader.trailer["/Root"]
    form = root.get("/AcroForm")
    if form is not None:
        for ref in form.get_object().get("/Fields", []):
            field = ref.get_object()
            if field.get("/FT") == "/Sig" and field.get("/V") is not None:
                found.append(str(field.get("/T", "signature")))
    if "/Perms" in root and "/DocMDP" in root["/Perms"] and not found:
        found.append("DocMDP")
    return found


def open_pdf(path, password=None, writing=False, allow_break=False):
    if not Path(path).is_file():
        die(f"file not found: {path}")
    reader = PdfReader(path)
    if reader.is_encrypted and not reader.decrypt(password or ""):
        die(f"{path} is password protected: ask the user for the password (use --password-env)")
    sigs = signatures(reader)
    if writing and sigs and not allow_break:
        die(f"{path} is digitally signed ({', '.join(sigs)}): changing it breaks the signature. "
            "Work on a copy only if the user accepts that (--allow-break-signature).")
    return reader


def secret(args):
    return os.environ.get(args.password_env) if getattr(args, "password_env", None) else None


def save(writer, out, source=None):
    if source is not None and Path(out).resolve() == Path(source).resolve():
        die("output must differ from the input")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    with open(out, "wb") as fh:
        writer.write(fh)
    print(f"written {out} ({len(writer.pages)} pages, {Path(out).stat().st_size / 1024:.0f} KB)")


def from_reader(reader, indexes=None):
    writer = PdfWriter()
    for i in (range(len(reader.pages)) if indexes is None else indexes):
        writer.add_page(reader.pages[i])
    if reader.metadata:
        writer.add_metadata({k: v for k, v in reader.metadata.items() if isinstance(v, str)})
    return writer


def overlay(width, height, text, where, size=10, angle=0, gray=0.35):
    """One-page PDF with the text on it (reportlab); where = center | top | bottom."""
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(width, height))
    c.setFillGray(gray)
    if where == "center":
        c.setFillGray(0.8)
        c.setFont("Helvetica-Bold", 72 if len(text) < 14 else 48)
        c.translate(width / 2, height / 2)
        c.rotate(angle or 45)
        c.drawCentredString(0, 0, text)
    else:
        c.setFont("Helvetica", size)
        c.drawCentredString(width / 2, height - 14 * MM if where == "top" else 10 * MM, text)
    c.save()
    buf.seek(0)
    return PdfReader(buf).pages[0]


def cmd_merge(a):
    writer = PdfWriter()
    for path in a.inputs:
        writer.append(open_pdf(path, secret(a), True, a.allow_break_signature))
    save(writer, a.out)


def cmd_split(a):
    reader = open_pdf(a.input, secret(a), True, a.allow_break_signature)
    n = len(reader.pages)
    if a.ranges:
        groups = [parse_pages(r, n) for r in a.ranges.split(";")] if ";" in a.ranges else [parse_pages(r, n) for r in a.ranges.split(",")]
    else:
        step = a.every or 1
        groups = [list(range(i, min(i + step, n))) for i in range(0, n, step)]
    stem = Path(a.input).stem
    for g in groups:
        save(from_reader(reader, g), Path(a.outdir) / f"{stem}_p{g[0] + 1}-{g[-1] + 1}.pdf")


def cmd_pages(a):
    reader = open_pdf(a.input, secret(a), True, a.allow_break_signature)
    save(from_reader(reader, parse_pages(a.spec, len(reader.pages))), a.out, a.input)


def cmd_rotate(a):
    if a.degrees % 90:
        die("degrees must be a multiple of 90")
    reader = open_pdf(a.input, secret(a), True, a.allow_break_signature)
    writer = from_reader(reader)
    for i in parse_pages(a.spec, len(reader.pages)):
        writer.pages[i].rotate(a.degrees)
    save(writer, a.out, a.input)


def cmd_crop(a):
    left, top, right, bottom = (float(x) * MM for x in a.margins.split(","))
    reader = open_pdf(a.input, secret(a), True, a.allow_break_signature)
    writer = from_reader(reader)
    for page in writer.pages:
        box = page.mediabox
        new = RectangleObject([box.left + left, box.bottom + bottom, box.right - right, box.top - top])
        page.cropbox = new
        page.mediabox = new
    save(writer, a.out, a.input)


def cmd_stamp(a):
    reader = open_pdf(a.input, secret(a), True, a.allow_break_signature)
    writer = from_reader(reader)
    total = len(writer.pages)
    for n, page in enumerate(writer.pages, 1):
        w, h = float(page.mediabox.width), float(page.mediabox.height)
        for text, where in ((a.watermark, "center"), (a.header, "top"),
                            (a.footer and a.footer.format(n=n, N=total), "bottom")):
            if text:
                page.merge_page(overlay(w, h, text, where))
    save(writer, a.out, a.input)


def cmd_compress(a):
    reader = open_pdf(a.input, secret(a), True, a.allow_break_signature)
    writer = from_reader(reader)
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
        die("password missing: pass --password-env NAME with the password the user provided")
    reader = PdfReader(a.input)
    if not reader.is_encrypted:
        die("the file is not encrypted")
    if not reader.decrypt(pw):
        die("wrong password")
    save(from_reader(reader), a.out, a.input)


def cmd_encrypt(a):
    pw = secret(a)
    if not pw:
        die("password missing: pass --password-env NAME")
    writer = from_reader(open_pdf(a.input, None, True, a.allow_break_signature))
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


def cmd_text(a):
    for n, text in pages_text(a.input, secret(a), a.layout, a.pages):
        print(f"--- page {n} ---\n{text}")


def cmd_tables(a):
    pdfplumber = need_plumber()
    out = Path(a.outdir)
    out.mkdir(parents=True, exist_ok=True)
    tables = []
    with pdfplumber.open(a.input, password=secret(a)) as pdf:
        for p in pdf.pages:
            for k, t in enumerate(p.extract_tables(), 1):
                tables.append((p.page_number, k, t))
    if not tables:
        die("no tables found (scanned PDF? or a table drawn without ruling lines: try text --layout)")
    if a.xlsx:
        from openpyxl import Workbook
        wb = Workbook()
        wb.remove(wb.active)
        for pg, k, t in tables:
            ws = wb.create_sheet(f"p{pg}_t{k}")
            for row in t:
                ws.append([c if c is None else str(c) for c in row])
        wb.save(out / "tables.xlsx")
        print(f"written {out / 'tables.xlsx'} ({len(tables)} tables)")
        return
    for pg, k, t in tables:
        path = out / f"p{pg}_t{k}.csv"
        with open(path, "w", newline="", encoding="utf-8-sig") as fh:  # BOM: Excel opens accents correctly
            csv.writer(fh, delimiter=";").writerows(t)
        print(f"written {path}")


def cmd_images(a):
    reader = open_pdf(a.input, secret(a))
    out = Path(a.outdir)
    out.mkdir(parents=True, exist_ok=True)
    count = 0
    for n, page in enumerate(reader.pages, 1):
        for img in page.images:
            (out / f"p{n}_{img.name}").write_bytes(img.data)
            count += 1
    print(f"{count} images in {out}")


def field_list(reader):
    return reader.get_fields() or {}


def cmd_fields(a):
    fields = field_list(open_pdf(a.input, secret(a)))
    if not fields:
        print("no form fields (not a fillable form: overlay text with `stamp`-like coordinates instead)")
    for name, f in fields.items():
        print(f"{name!r}\ttype={f.get('/FT')}\tvalue={f.get('/V')!r}\toptions={f.get('/_States_', '')}")


def cmd_fill(a):
    values = json.loads(Path(a.values).read_text(encoding="utf-8"))
    reader = open_pdf(a.input, secret(a), True, a.allow_break_signature)
    if not field_list(reader):
        die("the PDF has no form fields")
    unknown = set(values) - set(field_list(reader))
    if unknown:
        die(f"unknown fields: {sorted(unknown)} (list them with `fields`)")
    writer = PdfWriter(clone_from=reader)
    if a.flatten:
        flatten_writer(writer, values)
    else:
        for page in writer.pages:
            writer.update_page_form_field_values(page, values, auto_regenerate=False)
        writer.set_need_appearances_writer(True)  # viewers redraw the values
    save(writer, a.out, a.input)


def flatten_writer(writer, values=None):
    """Burn the filled fields into the page content and drop the widgets (pypdf `flatten=True`)."""
    for page in writer.pages:
        writer.update_page_form_field_values(page, values or {}, auto_regenerate=False, flatten=True)
    if "/AcroForm" in writer._root_object:
        del writer._root_object["/AcroForm"]


def cmd_flatten(a):
    reader = open_pdf(a.input, secret(a), True, a.allow_break_signature)
    writer = PdfWriter(clone_from=reader)
    flatten_writer(writer)
    save(writer, a.out, a.input)


def cmd_diff(a):
    pa, pb = pages_text(a.a, secret(a)), pages_text(a.b, secret(a))
    same = True
    for i in range(max(len(pa), len(pb))):
        la = pa[i][1].splitlines() if i < len(pa) else []
        lb = pb[i][1].splitlines() if i < len(pb) else []
        d = [l for l in difflib.unified_diff(la, lb, f"A p{i + 1}", f"B p{i + 1}", lineterm="", n=0)]
        if d:
            same = False
            print("\n".join(d))
    print("identical text" if same else f"\npages: A={len(pa)} B={len(pb)}")
    sys.exit(0 if same else 1)


def build():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, fn, *positional, **opts):
        s = sub.add_parser(name)
        for pos in positional:
            s.add_argument(pos[0], **(pos[1] if len(pos) > 1 else {}))
        s.add_argument("--password-env", help="name of an environment variable holding the PDF password")
        s.add_argument("--allow-break-signature", action="store_true")
        for flag, kw in opts.items():
            s.add_argument("--" + flag.replace("_", "-"), **kw)
        s.set_defaults(fn=fn)

    add("merge", cmd_merge, ("out",), ("inputs", {"nargs": "+"}))
    add("split", cmd_split, ("input",), ("outdir",), every=dict(type=int), ranges=dict())
    add("pages", cmd_pages, ("input",), ("out",), ("spec",))
    add("rotate", cmd_rotate, ("input",), ("out",), ("spec",), ("degrees", {"type": int}))
    add("crop", cmd_crop, ("input",), ("out",), margins=dict(required=True))
    add("stamp", cmd_stamp, ("input",), ("out",), watermark=dict(), header=dict(), footer=dict())
    add("compress", cmd_compress, ("input",), ("out",), quality=dict(type=int, default=70))
    add("decrypt", cmd_decrypt, ("input",), ("out",))
    add("encrypt", cmd_encrypt, ("input",), ("out",))
    add("text", cmd_text, ("input",), layout=dict(action="store_true"), pages=dict())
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
    args = build().parse_args()
    args.fn(args)
