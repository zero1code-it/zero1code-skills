#!/usr/bin/env python3
"""Describe a PDF (or tell what a look-alike file really is) before touching it.

  python describe.py FILE [--password-env VAR] [--check]

Prints pages and sizes, metadata, encryption, digital signatures, form fields, images, whether each page has a text
layer (no text = scanned: OCR needed) and which OCR tools are installed. --check also looks for layout defects
(overlapping text, text off the page, blank pages, cut field values) and exits 1 on those, on a signed, protected or
scanned file, or on a file that is not a PDF.
"""
import argparse
import base64
import os
import re
import sys
from pathlib import Path


def sniff(path):
    """Return ('pdf', None) or (kind, hint) for files that are not PDFs even when named like one."""
    if not Path(path).is_file():
        sys.exit(f"error: file not found: {path}")
    head = Path(path).read_bytes()[:4096]
    start = head.lstrip(b"\xef\xbb\xbf \t\r\n")
    der = head[:1] == b"\x30" and head[1:2] in (b"\x80", b"\x81", b"\x82", b"\x83", b"\x84")
    pem = start.startswith(b"-----BEGIN") and b"PRIVATE KEY" not in start[:80] and b"CERTIFICATE" not in start[:80]
    if not start.startswith(b"%PDF-") and (der or pem or re.match(rb"MI[A-P][A-Za-z0-9+/]", start)
                                           or str(path).lower().endswith(".p7m")):
        raw = Path(path).read_bytes()
        if not der:  # base64, with or without BEGIN/END lines
            try:
                raw = base64.b64decode(b"".join(x.strip() for x in raw.splitlines() if not x.startswith(b"-----")),
                                       validate=False)
            except ValueError:
                pass
        hint = "contains a PDF inside" if b"%PDF-" in raw else "payload not recognised (XML, image, other)"
        return "p7m", hint
    if b"%PDF-" in head[:1024]:
        return "pdf", None
    if head.lstrip()[:5] == b"<?xml":
        text = head.decode("utf-8", "ignore")
        return ("daticert" if "postacert" in text.lower() or "<postacert" in text else "xml"), "XML text, not a PDF"
    return "unknown", "not a PDF"


def layout_defects(path, reader, password):
    """What a rendered page would show as wrong and can be found in the file: overlaps, text off the page,
    blank pages, field values cut off."""
    found = []
    try:
        import pdfplumber
    except ImportError:
        found.append("layout NOT checked: pdfplumber is missing")
        return found
    with pdfplumber.open(path, password=password) as pdf:
        for n, page in enumerate(pdf.pages, 1):
            if not (page.chars or page.images or page.rects or page.lines or page.curves or page.annots):
                found.append(f"page {n} is blank")
                continue
            off = [c for c in page.chars if c["text"].strip() and
                   (c["x0"] < -1 or c["x1"] > page.width + 1 or c["top"] < -1 or c["bottom"] > page.height + 1)]
            if off:
                found.append(f"page {n}: text outside the page ({''.join(c['text'] for c in off[:20])!r})")
            upright = page.filter(lambda o: o.get("object_type") != "char" or
                                  (o.get("upright") and abs(o["matrix"][1]) < 0.01))  # skips watermarks
            words = sorted(upright.extract_words(), key=lambda w: w["top"])
            hits = []
            for i, a in enumerate(words):
                for b in words[i + 1:]:
                    if b["top"] >= a["bottom"]:
                        break
                    x = min(a["x1"], b["x1"]) - max(a["x0"], b["x0"])
                    y = min(a["bottom"], b["bottom"]) - b["top"]
                    small = min((w["x1"] - w["x0"]) * (w["bottom"] - w["top"]) for w in (a, b))
                    if x > 1 and y > 0 and x * y > 0.25 * small:
                        hits.append(f"{a['text']!r} over {b['text']!r}")
            if hits:
                found.append(f"page {n}: overlapping text ({', '.join(hits[:3])})")
    from pdftool import array, fit, full_name, inherited
    for n, page in enumerate(reader.pages, 1):
        for ref in array(page, "/Annots"):
            w = ref.get_object()
            value = inherited(w, "/V")
            if w.get("/Subtype") != "/Widget" or inherited(w, "/FT") != "/Tx" or not value:
                continue
            x0, y0, x1, y1 = (float(v) for v in w["/Rect"])
            multiline = bool(int(inherited(w, "/Ff", 0)) & 1 << 12)
            if fit(str(value), abs(x1 - x0) - 4, abs(y1 - y0) - 2, "Helvetica", 7, multiline)[2]:
                found.append(f"page {n}: field {full_name(w)!r} is too small for its value")
    return found


def unembedded_fonts(reader):
    names = set()
    for page in reader.pages:
        resources = page.get("/Resources", {})
        fonts = resources.get("/Font", {})
        for ref in (fonts.get_object() if hasattr(fonts, "get_object") else fonts).values():
            font = ref.get_object()
            if font.get("/Subtype") == "/Type3":
                continue
            if "/DescendantFonts" in font:
                font = font["/DescendantFonts"][0].get_object()
            descriptor = font.get("/FontDescriptor", {})
            if not any(k in descriptor for k in ("/FontFile", "/FontFile2", "/FontFile3")):
                names.add(str(font.get("/BaseFont", "?")).lstrip("/"))
    return sorted(names)


def libraries():
    """Which libraries are there. Found by file, never imported: run by path, the current folder is not searched."""
    from importlib import metadata, util
    ok = True
    for module, package, optional in (("pypdf", "pypdf", False), ("pdfplumber", "pdfplumber", False),
                                      ("reportlab", "reportlab", False), ("pypdfium2", "pypdfium2", False),
                                      ("PIL", "pillow", False), ("cryptography", "cryptography", True)):
        version = metadata.version(package) if util.find_spec(module) else None
        note = ""
        if module == "pypdf" and version and tuple(int(x) for x in re.findall(r"\d+", version)[:2]) < (7, 2):
            note = "  TOO OLD: 7.2 or later is required"
        if module == "cryptography" and not version:
            note = "  (needed only for AES)"
        ok = ok and (optional or bool(version) and not note)
        print(f"{package}: {version or 'MISSING'}{note}")
    sys.exit(0 if ok else 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file", nargs="?")
    ap.add_argument("--libs", action="store_true", help="list the libraries the scripts need")
    ap.add_argument("--password-env")
    ap.add_argument("--ask-password", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    problems = []
    if a.libs:
        libraries()
    if not a.file:
        ap.error("give a file, or --libs")

    kind, hint = sniff(a.file)
    if kind != "pdf":
        print(f"NOT A PDF: looks like {kind} ({hint}). See references/italia.md.")
        sys.exit(1)

    from pdftool import (ask_password, clean_forms, field_list, find_tesseract, garbled_text, has_xfa,  # also
                         need_plumber, scanned_pages, signatures)  # checks pypdf and blocks helper programs
    from pypdf import PdfReader
    reader = PdfReader(a.file)
    if reader.is_encrypted:
        pw = os.environ.get(a.password_env) if a.password_env else None
        if a.ask_password:
            pw = a.password = ask_password("Password del PDF")
        if not reader.decrypt(pw or ""):
            print("== encrypted: password required (--ask-password: the user types it in a window)")
            sys.exit(1)
        print("== encrypted: opened with the given password")
    clean_forms(reader)
    print(f"== {len(reader.pages)} pages, PDF {reader.pdf_header[5:]}, {Path(a.file).stat().st_size / 1024:.0f} KB")
    for k, v in (reader.metadata or {}).items():
        print(f"   {k}: {v}")
    size = {}
    for p in reader.pages:
        key = f"{float(p.mediabox.width) * 25.4 / 72:.0f}x{float(p.mediabox.height) * 25.4 / 72:.0f} mm rot{p.get('/Rotate', 0)}"
        size[key] = size.get(key, 0) + 1
    print("== page sizes:", ", ".join(f"{k} x{n}" for k, n in size.items()))

    sigs = signatures(reader)
    if sigs:
        print(f"== DIGITALLY SIGNED ({', '.join(sigs)}): do not modify, any change invalidates the signature")
        problems.append("signed")
    if has_xfa(reader):
        print("== XFA FORM (Adobe LiveCycle): cannot be filled or written over here; use Adobe Acrobat Reader")
        problems.append("XFA")
    fields = field_list(reader)
    print(f"== form fields: {len(fields)}" + (" -> " + ", ".join(list(fields)[:12]) if fields else ""))

    empty, images, unread = [], 0, []
    for i, p in enumerate(reader.pages, 1):
        text = (p.extract_text() or "").strip()
        if len(text) < 20:
            empty.append(i)
        try:
            images += len(p.images)
        except Exception:
            unread.append(i)
    password = getattr(a, "password", None) or (os.environ.get(a.password_env) if a.password_env else None)
    empty = sorted(set(empty) | {i + 1 for i in scanned_pages(a.file, password, reader)})
    with need_plumber().open(a.file, password=password) as pdf:
        garbled = [i for i, page in enumerate(pdf.pages, 1)
                   if garbled_text(page.extract_text() or "", reader.pages[i - 1])]
    empty = [i for i in empty if i not in garbled]  # they have text, not a picture of it
    if garbled:
        print(f"== testo non leggibile on pages {garbled}: fonts without a Unicode map; look with `render` or ask "
              "for the source file")
    if unread:
        print(f"== images NOT readable on pages {unread}")
        problems.append("unreadable images")
    print(f"== images: {images}; pages without text layer: {empty if empty else 'none'}")
    if empty:
        scanned = len(empty) == len(reader.pages)
        tess = find_tesseract([Path(a.file).resolve().parent])
        print(f"   {'SCANNED PDF' if scanned else 'some pages are images'}: no text to extract without OCR. "
              f"tesseract: {tess or 'not installed'}; searchable copy: pdftool.py ocr IN OUT")
        problems.append("no text layer")
    loose = unembedded_fonts(reader)
    if loose:
        print(f"== fonts not embedded (may print differently elsewhere): {', '.join(loose)}")
    root = reader.trailer["/Root"]
    print(f"== title: {'yes' if reader.metadata and reader.metadata.title else 'MISSING'}; language: "
          f"{root.get('/Lang', 'MISSING')}; bookmarks: {'yes' if reader.outline else 'none'}; tagged: "
          f"{'yes' if '/StructTreeRoot' in root else 'no (not PDF/UA)'}")
    if a.check:
        for line in layout_defects(a.file, reader, password):
            print(f"== CHECK: {line}")
            problems.append(line)
    if a.check and problems or garbled:
        sys.exit(1)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # Windows console code page would mangle accents
    sys.path.insert(0, str(Path(__file__).parent))
    try:
        main()
    except Exception as exc:
        sys.exit(f"error: {exc.__class__.__name__}: {str(exc)[:200]} (is the file damaged?)")
