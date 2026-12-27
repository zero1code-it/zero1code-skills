#!/usr/bin/env python3
"""Render a presentation to PDF and PNG pages so the layout can be checked by eye.

  python render.py FILE [--out DIR] [--dpi 80] [--pages 1,3] [--montage] [--engine auto|office|libreoffice]
  python render.py TEMPLATE --layouts          # one labelled thumbnail per layout, to choose by looking

Uses Microsoft PowerPoint through COM on Windows when installed (no pip package needed), otherwise LibreOffice
(soffice) with `pip install pypdfium2 pillow` for the PNGs.

The file is never opened directly: a temporary copy is, with every external link (except hyperlinks) pointed at a
path that does not exist, so opening it sends nothing to the network. PowerPoint runs without window, macros or
alerts, for at most 75 seconds, and is closed only if this script started it and nobody else is using it. Nothing is
overwritten except files an earlier render of this script made in the same folder.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
import zlib
from pathlib import Path

SOFFICE_PATHS = (
    r"C:\Program Files\LibreOffice\program\soffice.exe",
    r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
    "/Applications/LibreOffice.app/Contents/MacOS/soffice",
)
TIMEOUT = 75          # seconds, for the whole conversion
PER_SHEET = 6         # pages on one contact sheet
MANIFEST = ".render-files"
REMOTE = re.compile(r"^\s*(https?:|ftp:|file:|\\\\|//)", re.I)


def find_program(name, known=(), avoid=()):
    """Installed program by absolute path: the known places, then PATH without the current folder, relative entries
    and the folders in `avoid` (a downloaded document can sit next to a planted executable)."""
    for path in known:
        if os.path.isabs(path) and os.path.isfile(path):
            return path
    def real_path(folder):
        return os.path.normcase(os.path.realpath(folder))

    current = real_path(os.getcwd())
    banned = [real_path(str(folder)) for folder in avoid]
    file = name + ".exe" if sys.platform == "win32" else name
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        entry = entry.strip('"')
        if not os.path.isabs(entry):
            continue
        real = real_path(entry)
        if real == current or any(real == folder or real.startswith(folder.rstrip(os.sep) + os.sep) for folder in banned):
            continue
        found = os.path.join(entry, file)
        if os.path.isfile(found):
            return found
    return None


def find_soffice(avoid=()):
    return (find_program("soffice", SOFFICE_PATHS, avoid) or find_program("libreoffice", (), avoid))


def powershell():
    path = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0",
                        "powershell.exe")
    return path if os.path.isfile(path) else None


def only_links(package, source, rid, parser) -> bool:
    """A hyperlink relationship is left alone only if nothing but clickable links uses it (an image could)."""
    from lxml import etree
    if source is None:
        return False
    try:
        root = etree.fromstring(package.read(source), parser)
    except etree.XMLSyntaxError:
        return False
    return all(node.tag.split("}")[-1].startswith("hlink") for node in root.iter(etree.Element)
               if rid in node.attrib.values())


def is_svg(name: str, data: bytes) -> bool:
    if data.startswith(b"\x1f\x8b"):                       # gzip: .svgz, but also compressed metafiles (.emz, .wmz)
        try:
            data = zlib.decompressobj(31).decompress(data, 5_000_000)
        except zlib.error:
            return name.endswith((".svg", ".svgz"))
    return name.endswith((".svg", ".svgz")) \
        or re.search(rb"<(?:[A-Za-z_][\w.-]*:)?svg[\s/>]", data.replace(b"\0", b"")) is not None


# the only CSS functions a self-contained picture needs; url() only towards a #fragment
_CSS = {"url", "rgb", "rgba", "hsl", "hsla", "matrix", "translate", "scale", "rotate", "skewx", "skewy", "calc"}
_CSS_ATTRS = ("style", "fill", "stroke", "filter", "mask", "clip-path", "marker", "marker-start", "marker-mid",
              "marker-end", "cursor", "color", "stop-color", "flood-color", "lighting-color")


def _local_css(value: str) -> bool:
    value = re.sub(r"/\*.*?\*/", "", value, flags=re.S).lower()
    return "@" not in value and "\\" not in value and set(re.findall(r"([a-z-]+)\s*\(", value)) <= _CSS \
        and not re.search(r"url\(\s*[\"']?(?![\"'\s]*#)", value)


def self_contained(data: bytes, svg: bool, parser) -> bool:
    """SVG/VML that is surely local: plain UTF-8, no DTD, no stylesheet, only #fragment and embedded raster links."""
    from lxml import etree
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return False
    declared = re.match(r"\s*<\?xml[^>]*?encoding\s*=\s*[\"']([^\"']+)", text)
    if (declared and declared.group(1).lower() != "utf-8") or "<!DOCTYPE" in text or "<!ENTITY" in text \
            or "\x00" in text or re.search(r"<\?(?!xml\s)", text):
        return False
    try:
        root = etree.fromstring(data, parser)
    except etree.XMLSyntaxError:
        return False
    for node in root.iter(etree.Element):
        space, _, tag = node.tag.rpartition("}")
        drawn = space in ("", "{http://www.w3.org/2000/svg") or not svg      # editor metadata is not rendered
        if tag.lower() == "style" and not _local_css("".join(node.itertext())):     # text split by children too
            return False
        for key, value in node.attrib.items():
            name = key.split("}")[-1].lower()
            low = value.strip().lower()
            if name == "base" or name in ("href", "src") \
                    and not re.match(r"#|data:image/(png|jpe?g|gif);base64,", low):
                return False
            if (name in _CSS_ATTRS or "url(" in low) and not _local_css(value):
                return False
            if drawn and name != "schemalocation" and re.search(r"(https?|ftp|file):|^//|\\\\", low):
                return False
    return True


def safe_copy(src: Path, dst: Path) -> int:
    """Copy of the package that cannot reach outside; returns how many links were neutralised."""
    from lxml import etree
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    blocked = (dst.parent / "blocked-link").as_uri()
    count = 0
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zout:
        names = {n.lower(): n for n in zin.namelist()}
        for item in zin.infolist():
            data = zin.read(item)
            name = item.filename.lower()
            if name.endswith(".rels"):
                root = etree.fromstring(data, parser)
                folder, _, leaf = name.rpartition("_rels/")
                source = names.get(folder + leaf[:-5])
                for rel in root:
                    outside = rel.get("TargetMode") == "External" or REMOTE.match(rel.get("Target", ""))
                    if outside and not (rel.get("Type", "").endswith("/hyperlink")
                                        and only_links(zin, source, rel.get("Id"), parser)):
                        rel.set("Target", blocked)
                        rel.set("TargetMode", "External")
                        count += 1
                data = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
            else:
                svg = is_svg(name, data)                  # by content: the extension can say anything
                if (svg or name.endswith(".vml")) and not self_contained(data, svg, parser):
                    data = b'<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"/>' if svg else b"<xml/>"
                    count += 1
            zout.writestr(item.filename, data)      # never the source ZipInfo: writing changes it
    return count


# ---------------------------------------------------------------- Windows: integrity level and process control
def low_integrity() -> bool:
    """True inside a sandbox (integrity below medium): Office started from there hangs."""
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes
    advapi, kernel = ctypes.WinDLL("advapi32"), ctypes.WinDLL("kernel32")
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    advapi.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
    advapi.GetTokenInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
                                           ctypes.POINTER(wintypes.DWORD)]
    advapi.GetSidSubAuthorityCount.restype = ctypes.POINTER(ctypes.c_ubyte)
    advapi.GetSidSubAuthorityCount.argtypes = [ctypes.c_void_p]
    advapi.GetSidSubAuthority.restype = ctypes.POINTER(wintypes.DWORD)
    advapi.GetSidSubAuthority.argtypes = [ctypes.c_void_p, wintypes.DWORD]
    token, size = wintypes.HANDLE(), wintypes.DWORD()
    if not advapi.OpenProcessToken(kernel.GetCurrentProcess(), 0x0008, ctypes.byref(token)):
        return False
    buffer = ctypes.create_string_buffer(256)
    if not advapi.GetTokenInformation(token, 25, buffer, len(buffer), ctypes.byref(size)):
        return False
    sid = ctypes.c_void_p.from_buffer(buffer).value
    last = advapi.GetSidSubAuthorityCount(sid)[0] - 1
    return advapi.GetSidSubAuthority(sid, last)[0] < 0x2000


class Job:
    """Windows job object: the processes added die with this one, however it ends, until release()."""

    def __init__(self):
        self.handle = None
        if sys.platform != "win32":
            return
        import ctypes
        from ctypes import wintypes
        self.ctypes = ctypes
        self.kernel = kernel = ctypes.WinDLL("kernel32")
        kernel.CreateJobObjectW.restype = kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        kernel.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        self.handle = kernel.CreateJobObjectW(None, None)
        self._limit(0x2000)          # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE

    def _limit(self, flags):
        ctypes = self.ctypes

        class Basic(ctypes.Structure):
            _fields_ = [("process_time", ctypes.c_int64), ("job_time", ctypes.c_int64), ("flags", ctypes.c_uint32),
                        ("min_set", ctypes.c_size_t), ("max_set", ctypes.c_size_t), ("active", ctypes.c_uint32),
                        ("affinity", ctypes.c_size_t), ("priority", ctypes.c_uint32), ("scheduling", ctypes.c_uint32)]

        class Extended(ctypes.Structure):
            _fields_ = [("basic", Basic), ("io", ctypes.c_uint64 * 6), ("memory", ctypes.c_size_t * 4)]

        info = Extended()
        info.basic.flags = flags
        self.kernel.SetInformationJobObject(self.handle, 9, ctypes.byref(info), ctypes.sizeof(info))

    def add(self, pid):
        if self.handle:
            process = self.kernel.OpenProcess(0x0101, False, pid)          # terminate + set quota
            if process:
                self.kernel.AssignProcessToJobObject(self.handle, process)
                self.kernel.CloseHandle(process)

    def release(self):
        """Somebody else is using one of the processes: never kill them."""
        if self.handle:
            self._limit(0)
            self.kernel.CloseHandle(self.handle)
            self.handle = None

    def kill(self):
        if self.handle:
            self.kernel.TerminateJobObject(self.handle, 1)


def has_user_window(pid) -> bool:
    """A visible PowerPoint frame: we open without window, so it is something the user opened."""
    import ctypes
    from ctypes import wintypes
    user = ctypes.WinDLL("user32")
    found = []
    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def visit(window, _):
        owner = wintypes.DWORD()
        user.GetWindowThreadProcessId(wintypes.HWND(window), ctypes.byref(owner))
        if owner.value == pid and user.IsWindowVisible(wintypes.HWND(window)):
            name = ctypes.create_unicode_buffer(64)
            user.GetClassNameW(wintypes.HWND(window), name, 64)
            if name.value == "PPTFrameClass":
                found.append(window)
        return True

    user.EnumWindows(proc(visit), 0)
    return bool(found)


# Paths travel in environment variables: nothing is concatenated into the command.
OFFICE_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$before = @(Get-Process POWERPNT -ErrorAction SilentlyContinue | ForEach-Object Id)
try { $app = New-Object -ComObject PowerPoint.Application } catch { exit 3 }
if ($before.Count -eq 0) {
  Get-Process POWERPNT -ErrorAction SilentlyContinue | Where-Object { $before -notcontains $_.Id } |
    ForEach-Object { [Console]::Out.WriteLine("PID $($_.Id)") }
  [Console]::Out.Flush()
}
$security = $app.AutomationSecurity; $alerts = $app.DisplayAlerts; $deck = $null
try {
  $app.AutomationSecurity = 3   # macros disabled; only affects files opened by code
  if ($before.Count -eq 0) { $app.DisplayAlerts = 1 }   # ppAlertsNone, never on the user's own session
  $deck = $app.Presentations.Open($env:Z1_SRC, -1, 0, 0)   # read-only, not untitled, no window
  $deck.SaveAs($env:Z1_PDF, 32)
  $width = [int]($deck.PageSetup.SlideWidth * [double]$env:Z1_DPI / 72)
  $height = [int]($deck.PageSetup.SlideHeight * [double]$env:Z1_DPI / 72)
  foreach ($slide in $deck.Slides) {
    $slide.Export((Join-Path $env:Z1_OUT ('{0}-{1:D2}.png' -f $env:Z1_STEM, $slide.SlideIndex)), 'PNG', $width, $height)
  }
} finally {
  try { if ($deck) { $deck.Close() } } catch {}
  $app.AutomationSecurity = $security
  if ($before.Count -eq 0) {
    $app.DisplayAlerts = $alerts
    if ($app.Presentations.Count -eq 0) { $app.Quit() }
    else { $app.Visible = -1; [Console]::Out.WriteLine('KEEP') }   # the user's documents: leave everything to them
  }
  [void][Runtime.InteropServices.Marshal]::ReleaseComObject($app)
}
"""


def office_render(src: Path, work: Path, dpi: int, timeout: int = TIMEOUT):
    """(pdf, pngs) made by PowerPoint in `work`, or None when it is not available on this machine."""
    if sys.platform != "win32" or not powershell():
        return None
    pdf = work / (src.stem + ".pdf")
    env = dict(os.environ, Z1_SRC=str(src), Z1_PDF=str(pdf), Z1_OUT=str(work), Z1_STEM=src.stem, Z1_DPI=str(dpi))
    job = Job()
    process = subprocess.Popen([powershell(), "-NoProfile", "-NonInteractive", "-Command", "-"], env=env,
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                               errors="replace")
    job.add(process.pid)
    out, err, pids = [], [], []

    def read_out():
        for line in process.stdout:
            out.append(line.strip())
            if line.startswith("PID "):
                pids.append(int(line[4:]))
                job.add(pids[-1])
            elif line.strip() == "KEEP":
                job.release()

    readers = [threading.Thread(target=read_out, daemon=True),
               threading.Thread(target=lambda: err.append(process.stderr.read()), daemon=True)]
    for reader in readers:
        reader.start()
    # "-Command -" runs stdin line by line: hand the whole script over as one block
    process.stdin.write("& {" + OFFICE_SCRIPT + "}\n\nexit $LASTEXITCODE\n")
    process.stdin.close()
    deadline = time.monotonic() + timeout
    while process.poll() is None:
        if any(has_user_window(pid) for pid in pids):
            job.release()                      # the user opened something in our instance
        if time.monotonic() > deadline:
            job.kill()                         # only what this run started; nothing if released
            process.kill()
            sys.exit(f"PowerPoint did not answer within {timeout} s (a dialog may be blocking it)")
        time.sleep(0.2)
    for reader in readers:
        reader.join(5)
    images = sorted(work.glob(glob_escape(src.stem) + "-[0-9][0-9]*.png"))
    errors = "".join(err).strip()
    if not pdf.exists() or not images:
        if not pids and not errors:
            return None
        sys.exit(f"PowerPoint could not render the file: {errors[:500]}")
    return pdf, images


def glob_escape(text):
    import glob
    return glob.escape(text)


def to_pdf(src: Path, outdir: Path, avoid=()) -> Path:
    soffice = find_soffice(avoid)
    if soffice is None:
        sys.exit("Cannot render: neither Microsoft PowerPoint nor LibreOffice (soffice) is available. Use the app's "
                 "rendering tool if it has one; otherwise tell the user the layout was checked only by script.")
    profile = Path(tempfile.mkdtemp(prefix="lo-profile-"))  # private profile: no clash with a running LibreOffice
    cmd = [soffice, f"-env:UserInstallation={profile.as_uri()}", "--headless", "--convert-to", "pdf", "--outdir",
           str(outdir), str(src)]
    job = Job()
    process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace")
    job.add(process.pid)
    try:
        output = "".join(process.communicate(timeout=TIMEOUT))
    except subprocess.TimeoutExpired:
        job.kill()
        process.kill()
        sys.exit(f"LibreOffice did not finish within {TIMEOUT} s")
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    pdf = outdir / (src.stem + ".pdf")
    if not pdf.exists():
        sys.exit(f"conversion failed: {output}")
    return pdf


def to_pngs(pdf: Path, outdir: Path, dpi: int) -> list:
    try:
        import pypdfium2 as pdfium
    except ImportError:
        sys.exit("run `pip install pypdfium2 pillow` to get PNG pages from the LibreOffice PDF")
    document = pdfium.PdfDocument(str(pdf))
    out = []
    for index in range(len(document)):
        path = outdir / f"{pdf.stem}-{index + 1:02d}.png"
        document[index].render(scale=dpi / 72).to_pil().save(path)
        out.append(path)
    document.close()
    return out


def montage(images: list, outdir: Path, name: str) -> list:
    """Contact sheets of at most PER_SHEET pages each."""
    from PIL import Image
    sheets = []
    for start in range(0, len(images), PER_SHEET):
        tiles = [Image.open(p) for p in images[start:start + PER_SHEET]]
        cols = 3 if len(tiles) > 4 else 2 if len(tiles) > 1 else 1
        w, h = max(t.width for t in tiles), max(t.height for t in tiles)
        sheet = Image.new("RGB", (cols * w, -(-len(tiles) // cols) * h), "white")
        for i, tile in enumerate(tiles):
            sheet.paste(tile, ((i % cols) * w, (i // cols) * h))
        number = start // PER_SHEET + 1
        sheets.append(outdir / f"{name}-montage{'' if number == 1 else f'-{number}'}.png")
        sheet.save(sheets[-1])
    return sheets


def publish(files: list, out: Path, stem: str) -> None:
    """Move the pictures made in the temporary folder into `out`, overwriting only what an earlier run made there."""
    manifest = out / MANIFEST
    ours = set(manifest.read_text(encoding="utf-8").splitlines()) if manifest.is_file() else set()
    for file in files:
        if (out / file.name).exists() and file.name not in ours:
            sys.exit(f"not overwriting {out / file.name}: render.py did not make it. Choose another --out folder.")
    out.mkdir(parents=True, exist_ok=True)
    stale = re.compile(re.escape(stem) + r"(\.pdf|-\d{2,}\.png|-montage(-\d+)?\.png)")
    for name in [n for n in ours if stale.fullmatch(n)]:          # never mix pictures of an earlier render
        (out / name).unlink(missing_ok=True)
        ours.discard(name)
    for file in files:
        shutil.move(str(file), str(out / file.name))
        ours.add(file.name)
    manifest.write_text("\n".join(sorted(ours)), encoding="utf-8")


def layout_deck(template: Path, dst: Path):
    """Copy of the template plus one slide per layout, every placeholder carrying its name; returns (names, first)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from pptx import Presentation

    from helpers import _as_presentation, _new_slide
    prs = Presentation(_as_presentation(template))
    first = len(prs.slides) + 1
    names = []
    for layout in prs.slide_layouts:
        slide = _new_slide(prs, layout)
        for holder in slide.placeholders:
            if holder.has_text_frame:
                kind = holder.element.ph.get("type")
                holder.text_frame.text = layout.name if kind in ("title", "ctrTitle") else holder.name
        names.append(layout.name)
    prs.save(dst)
    return names, first


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", type=Path)
    ap.add_argument("--out", type=Path, default=None, help="output folder (default: next to the file, in <name>-render)")
    ap.add_argument("--dpi", type=int, default=80)
    ap.add_argument("--pages", default="", help="comma-separated 1-based pages (default: all)")
    ap.add_argument("--montage", action="store_true", help=f"also write contact sheets, {PER_SHEET} pages each")
    ap.add_argument("--layouts", action="store_true", help="show each layout of a template instead of its slides")
    ap.add_argument("--engine", choices=("auto", "office", "libreoffice"), default="auto")
    args = ap.parse_args()
    src = args.file.resolve()
    if not src.is_file():
        sys.exit(f"file not found: {src} (rendering needs PowerPoint or LibreOffice and an existing file)")
    if not zipfile.is_zipfile(src):
        sys.exit(f"not a .pptx/.potx package: {src}")
    stem = src.stem + ("-layouts" if args.layouts else "")
    out = (args.out or src.with_name(stem + "-render")).resolve()
    pages = {int(p) for p in args.pages.split(",") if p.strip()}
    with tempfile.TemporaryDirectory(prefix="render-", ignore_cleanup_errors=True) as folder:
        work = Path(folder).resolve()
        source = work / "in" / (stem + src.suffix.lower())
        source.parent.mkdir()
        first, names = 1, []
        if args.layouts:
            built = work / "layouts.pptx"
            names, first = layout_deck(src, built)
            source = source.with_suffix(".pptx")
            blocked = safe_copy(built, source)
        else:
            blocked = safe_copy(src, source)
        if blocked:
            print(f"note: {blocked} external link(s) neutralised in the temporary copy (nothing is fetched)")
        done = None
        if args.engine in ("auto", "office"):
            if low_integrity():
                print("note: sandboxed process, not starting PowerPoint: use the app's rendering tool or run this "
                      "again with the user's permission", file=sys.stderr)
            else:
                done = office_render(source, work, args.dpi)
        if done:
            pdf, images = done
        elif args.engine == "office":
            sys.exit("Microsoft PowerPoint is not available")
        else:
            pdf = to_pdf(source, work, avoid=(src.parent,))
            images = to_pngs(pdf, work, args.dpi)
            with zipfile.ZipFile(source) as package:
                slides = sum(bool(re.fullmatch(r"ppt/slides/[^/]+\.xml", n)) for n in package.namelist())
            if len(images) != slides:
                print(f"note: {slides} slides but {len(images)} pages (LibreOffice leaves hidden slides out): page "
                      "numbers are not slide numbers", file=sys.stderr)
        numbers = {path: int(path.stem.rsplit("-", 1)[1]) for path in images}
        images = [p for p in images if numbers[p] >= first and (not pages or numbers[p] - first + 1 in pages)]
        sheets = montage(images, work, stem) if (args.montage or args.layouts) and images else []
        made = ([] if args.layouts else [pdf]) + images + sheets
        publish(made, out, stem)
    for file in made:
        kind = "pdf" if file.suffix == ".pdf" else "montage" if file in sheets else "png"
        label = f"  (layout: {names[numbers[file] - first]})" if names and kind == "png" else ""
        print(f"{kind}: {out / file.name}{label}")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # Windows console code page would mangle accents
    main()
