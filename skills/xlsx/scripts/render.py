#!/usr/bin/env python3
"""Render a workbook to PDF and PNG pages (pypdfium2) so the layout can be checked by eye.

  python render.py FILE [--out DIR] [--dpi 80] [--pages 1,3] [--montage] [--engine auto|excel|libreoffice]

The PDF comes from Microsoft Excel on Windows (excel.py), otherwise from LibreOffice (soffice). The PNGs need
`pip install pypdfium2 pillow`.
"""
import argparse
import atexit
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import excel

SOFFICE_PATHS = (
    r"C:\Program Files\LibreOffice\program\soffice.exe",
    r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
    "/Applications/LibreOffice.app/Contents/MacOS/soffice",
)


def find_soffice(document=None):
    """Known install folders first, then PATH without the current folder, relative entries or the document's folder:
    a program planted next to the file must never run."""
    found = next((p for p in SOFFICE_PATHS if Path(p).is_file()), None)
    if found:
        return found
    banned = [Path.cwd().resolve()] + ([Path(document).resolve().parent] if document else [])
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        folder = Path(entry)
        if not entry or not folder.is_absolute():
            continue
        for name in ("soffice.exe", "libreoffice.exe") if os.name == "nt" else ("soffice", "libreoffice"):
            candidate = folder / name
            if candidate.is_file() and not any(candidate.resolve().is_relative_to(b) for b in banned):
                return str(candidate)
    return None


def to_pdf(src: Path, outdir: Path, engine: str = "auto") -> Path:
    if engine == "excel" or (engine == "auto" and src.suffix.lower() in excel.BOOKS and excel.available()):
        pdf = outdir / (src.stem + ".pdf")
        code, output = excel.run("pdf", src, pdf) if excel.available() else (2, "Excel is not available")
        if pdf.exists():
            if code:
                print(output)  # error cells found while rendering
            return pdf
        if engine == "excel" or find_soffice(src) is None:
            sys.exit(f"Excel could not render the file: {output}")
        print(f"Excel failed, trying LibreOffice: {output}")
    soffice = find_soffice(src)
    if soffice is None:
        sys.exit("Neither Microsoft Excel nor LibreOffice is available: the layout was NOT checked visually, tell the "
                 "user and ask them to open the file.")
    profile = Path(tempfile.mkdtemp(prefix="lo-profile-"))  # private profile: no clash with a running LibreOffice
    atexit.register(shutil.rmtree, profile, True)
    if src.suffix.lower() in excel.BOOKS:
        try:  # outside links cut, files that would reach outside refused
            copies = tempfile.mkdtemp(prefix="render-in-")
            atexit.register(shutil.rmtree, copies, True)  # they hold a copy of the document
            src = excel.safe_copy(src, copies)
        except excel.Refused as reason:
            sys.exit(str(reason))
    cmd = [soffice, f"-env:UserInstallation={profile.as_uri()}", "--headless", "--convert-to", "pdf", "--outdir", str(outdir), str(src)]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=excel.LIMIT)
    pdf = outdir / (src.stem + ".pdf")
    shutil.rmtree(profile, ignore_errors=True)
    if not pdf.exists():
        sys.exit(f"conversion failed: {result.stderr or result.stdout}")
    return pdf


def to_pngs(pdf: Path, outdir: Path, dpi: int, pages: set) -> list:
    try:
        import pypdfium2 as pdfium
    except ImportError:
        sys.exit(f"PDF written to {pdf}; run `pip install pypdfium2 pillow` to get PNG pages as well.")
    document = pdfium.PdfDocument(str(pdf))
    out = []
    for index in range(len(document)):
        if pages and index + 1 not in pages:
            continue
        path = outdir / f"{pdf.stem}-{index + 1:02d}.png"
        document[index].render(scale=dpi / 72).to_pil().save(path)
        out.append(path)
    return out


def montage(images: list, outdir: Path, name: str) -> Path:  # one contact sheet, `name` is its file name
    from PIL import Image
    tiles = [Image.open(p) for p in images]
    cols = 3 if len(tiles) > 4 else 2 if len(tiles) > 1 else 1
    w, h = max(t.width for t in tiles), max(t.height for t in tiles)
    rows = -(-len(tiles) // cols)
    sheet = Image.new("RGB", (cols * w, rows * h), "white")
    for i, tile in enumerate(tiles):
        sheet.paste(tile, ((i % cols) * w + (w - tile.width) // 2, (i // cols) * h))  # portrait pages centred
    path = outdir / name
    sheet.save(path)
    return path


MADE = ".render-files"  # names of the files we wrote in an output folder


def output_folder(source: Path, wanted: Path = None) -> Path:
    """A folder that is new, empty or ours; the pictures of our previous run are removed, nothing else."""
    out = wanted or source.with_name(source.stem + "-render")
    number = 1
    while out.exists() and not (out / MADE).exists() and (not out.is_dir() or any(out.iterdir())):
        if wanted:
            sys.exit(f"{out} is not empty and was not made by render.py: choose a new folder")
        number += 1
        out = source.with_name(f"{source.stem}-render-{number}")
    out.mkdir(parents=True, exist_ok=True)
    if (out / MADE).exists():
        for name in (out / MADE).read_text(encoding="utf-8").splitlines():
            (out / Path(name).name).unlink(missing_ok=True)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", type=Path)
    ap.add_argument("--out", type=Path, default=None, help="output folder (default: next to the file, in <name>-render)")
    ap.add_argument("--dpi", type=int, default=80)
    ap.add_argument("--pages", default="", help="comma-separated 1-based pages (default: all)")
    ap.add_argument("--montage", action="store_true", help="also write one contact sheet with all pages")
    ap.add_argument("--engine", choices=["auto", "excel", "libreoffice"], default="auto")
    args = ap.parse_args()
    if not args.file.is_file():
        sys.exit(f"no such file: {args.file}")
    out = output_folder(args.file, args.out)
    pdf = to_pdf(args.file.resolve(), out, args.engine)
    pages = {int(p) for p in args.pages.split(",") if p.strip()}
    images = to_pngs(pdf, out, args.dpi, pages)
    print(f"pdf: {pdf}")
    for image in images:
        print(f"png: {image}")
    sheets = []
    if args.montage:
        for first in range(0, len(images), 6):  # six pages a sheet keeps them legible
            suffix = f"-{first // 6 + 1}" if first else ""
            sheets.append(montage(images[first:first + 6], out, f"{args.file.stem}-montage{suffix}.png"))
            print(f"montage: {sheets[-1]}")
    (out / MADE).write_text("\n".join(p.name for p in [pdf, *images, *sheets]), encoding="utf-8")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # Windows console code page would mangle accents
    main()
