#!/usr/bin/env python3
"""Describe a PDF (or tell what a look-alike file really is) before touching it.

  python describe.py FILE [--password-env VAR] [--check]

Prints pages and sizes, metadata, encryption, digital signatures, form fields, images, whether each page has a text
layer (no text = scanned: OCR needed) and which OCR tools are installed. --check exits 1 on a signed, protected or
scanned file, or on a file that is not a PDF.
"""
import argparse
import base64
import os
import re
import shutil
import sys
from pathlib import Path


def sniff(path):
    """Return ('pdf', None) or (kind, hint) for files that are not PDFs even when named like one."""
    head = Path(path).read_bytes()[:4096]
    if path.lower().endswith(".p7m") or head[:2] in (b"\x30\x82", b"\x30\x80") or re.match(rb"\s*MI[IH][A-Za-z0-9+/]", head):
        raw = Path(path).read_bytes()
        if head[:2] not in (b"\x30\x82", b"\x30\x80"):  # base64 (PEM-less) variant
            try:
                raw = base64.b64decode(b"".join(raw.split()), validate=False)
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--password-env")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    problems = []

    kind, hint = sniff(a.file)
    if kind != "pdf":
        print(f"NOT A PDF: looks like {kind} ({hint}). See references/italia.md.")
        sys.exit(1)

    from pypdf import PdfReader
    reader = PdfReader(a.file)
    if reader.is_encrypted:
        pw = os.environ.get(a.password_env) if a.password_env else None
        if not reader.decrypt(pw or ""):
            print("== encrypted: password required (ask the user; pass it with --password-env VAR)")
            sys.exit(1)
        print("== encrypted: opened with the given password")
    print(f"== {len(reader.pages)} pages, PDF {reader.pdf_header[5:]}, {Path(a.file).stat().st_size / 1024:.0f} KB")
    for k, v in (reader.metadata or {}).items():
        print(f"   {k}: {v}")
    size = {}
    for p in reader.pages:
        key = f"{float(p.mediabox.width) * 25.4 / 72:.0f}x{float(p.mediabox.height) * 25.4 / 72:.0f} mm rot{p.get('/Rotate', 0)}"
        size[key] = size.get(key, 0) + 1
    print("== page sizes:", ", ".join(f"{k} x{n}" for k, n in size.items()))

    from pdftool import signatures
    sigs = signatures(reader)
    if sigs:
        print(f"== DIGITALLY SIGNED ({', '.join(sigs)}): do not modify, any change invalidates the signature")
        problems.append("signed")
    fields = reader.get_fields() or {}
    print(f"== form fields: {len(fields)}" + (" -> " + ", ".join(list(fields)[:12]) if fields else ""))

    empty, images = [], 0
    for i, p in enumerate(reader.pages, 1):
        text = (p.extract_text() or "").strip()
        if len(text) < 20:
            empty.append(i)
        try:
            images += len(p.images)
        except Exception:
            pass
    print(f"== images: {images}; pages without text layer: {empty if empty else 'none'}")
    if empty:
        scanned = len(empty) == len(reader.pages)
        tess = shutil.which("tesseract")
        print(f"   {'SCANNED PDF' if scanned else 'some pages are images'}: no text to extract without OCR. "
              f"tesseract: {tess or 'not installed'}; ocrmypdf: {shutil.which('ocrmypdf') or 'not installed'}")
        problems.append("no text layer")
    if a.check and problems:
        sys.exit(1)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # Windows console code page would mangle accents
    sys.path.insert(0, str(Path(__file__).parent))
    main()
