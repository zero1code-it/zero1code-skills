#!/usr/bin/env python3
"""Describe a .docx and, with --check, list problems that make a document look unfinished.

  python describe.py FILE.docx [--check] [--against ORIGINAL.docx]

Prints page setup, outline, tables, images, headers/footers, comments and tracked changes. --check exits with 1
when it finds placeholders, runs of empty paragraphs, skipped heading levels, images without alt text, tables
without a repeating header row, a TOC title styled as heading, typed bullets, unreadable text colours, signature
blocks that can split from their text, a cover with header and page number, or a damaged package (broken
relationships, missing content types, duplicate ids, orphan comments). --against also reports what the original had
and this file lost (images, notes, comments, bookmarks, fields, tables, headings, whole paragraphs of text).
"""
import argparse
import difflib
import re
import posixpath
import sys
import zipfile
from collections import Counter

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Emu
from lxml import etree

IMAGE_NAME = re.compile(r"\.(png|jpe?g|gif|bmp|tiff?|svg|emf|wmf|webp)$", re.I)  # python-docx fills alt text with the file name
FAKE_BULLET = re.compile(r"^\s*[•·‣▪●]\s*\S")
TOC_TITLE = re.compile(r"\s*(sommario|indice|table of contents|contents)\s*", re.I)
PLACEHOLDER = re.compile(
    r"\{\{|\}\}|lorem ipsum|\bTODO\b|\bXXX\b|\bTBD\b|\bXX[/.]XX[/.](?:\d{4}|XXXX)\b|<<[^<>]{1,40}>>|"
    r"\[\s*(?:\u25cf|\u2022|\u2026|\.{3}|(?:inserire|indicare|completare|da completare|nome|data|titolo|importo|indirizzo|"
    r"name|date|title|amount|insert)\b[^\]]*)\s*\]", re.I)
BLANK = re.compile(r"_{4,}")
TO_SIGN = re.compile(r"firm|sign|luogo|\bdata\b|\bdate\b|timbro", re.I)  # blanks meant to be filled by hand


def _shown(p):
    """Text of the paragraph as it reads with the tracked changes accepted (.text skips insertions)."""
    return "".join(t.text or "" for t in p._p.xpath(".//w:t"))


def _style_name(p):
    return p.style.name if p.style is not None else "(none)"  # a file may declare no default style


def heading_level(paragraph):
    name = paragraph.style.name if paragraph.style is not None else ""
    match = re.fullmatch(r"(?:Heading|Titolo) ?(\d)", name, re.I)
    return int(match.group(1)) if match else None


def _all_text(p):
    """What the file holds in the paragraph, tracked insertions and deletions included (.text skips them)."""
    return "".join(t.text or "" for t in p._p.xpath(".//w:t | .//w:delText"))


def describe(doc):
    print("== page setup")
    for i, s in enumerate(doc.sections):
        # a section may leave size and margins out: Word then uses Letter with 1 inch margins
        w, h, left, right, top, bottom = (Emu(value if value is not None else default).mm for value, default in (
            (s.page_width, 7772400), (s.page_height, 10058400), (s.left_margin, 914400), (s.right_margin, 914400),
            (s.top_margin, 914400), (s.bottom_margin, 914400)))
        print(f"section {i}: {w:.0f}x{h:.0f} mm, margins L{left:.0f} R{right:.0f} T{top:.0f} B{bottom:.0f}, "
              f"{'landscape' if w > h else 'portrait'}")
        for label, part in (("header", s.header), ("footer", s.footer)):
            text = " | ".join(p.text for p in part.paragraphs if p.text.strip())
            fields = len(part._element.xpath(".//w:instrText | .//w:fldSimple"))
            if text or fields:
                print(f"  {label}: {text!r}{f' (+{fields} field)' if fields else ''}")
    print("== outline")
    for p in doc.paragraphs:
        level = heading_level(p)
        if level is not None and _shown(p).strip():
            print(f"{'  ' * (level - 1)}H{level} {_shown(p).strip()[:90]}")
    styles = Counter(_style_name(p) for p in doc.paragraphs if _shown(p).strip())
    print("== styles in use:", ", ".join(f"{n} x{c}" for n, c in styles.most_common(8)))
    print(f"== paragraphs: {len(doc.paragraphs)}, tables: {len(doc.tables)}, images: {len(doc.inline_shapes)}")
    for i, t in enumerate(doc.tables):
        head = " | ".join(c.text.strip()[:18] for c in t.rows[0].cells) if t.rows else ""
        print(f"table {i}: {len(t.rows)}x{len(t.columns)} style={t.style.name if t.style is not None else None} first row: {head}")
    comments = list(doc.comments)
    print(f"== comments: {len(comments)}")
    for c in comments:
        print(f"  {c.author}: {c.text[:100]}")
    body = doc.element
    ins, dele = body.xpath(".//w:ins"), body.xpath(".//w:del")
    authors = Counter(e.get(qn("w:author")) for e in ins + dele)
    print(f"== tracked changes: {len(ins)} insertions, {len(dele)} deletions {dict(authors) if authors else ''}")
    instr = list(body.xpath(".//w:instrText"))
    for s in doc.sections:
        for part in (s.header, s.footer):
            instr += part._element.xpath(".//w:instrText")
    fields = [t.text.strip().split()[0] for t in instr if t.text and t.text.strip()]
    print("== fields:", dict(Counter(fields)) if fields else "none")


def _is_layout(table):
    """Tables that declare no header row (w:tblLook firstRow="0"): cover data, signatures."""
    return bool(table._tbl.tblPr.xpath("./w:tblLook[@w:firstRow='0']"))


def _fill_of(element):
    """Background behind an element: paragraph shading, else cell shading, else white."""
    for node in (element, *element.iterancestors()):
        for tag in ("pPr", "tcPr"):
            fill = node.xpath(f"./w:{tag}/w:shd/@w:fill")
            if fill and re.fullmatch(r"[0-9A-Fa-f]{6}", fill[0]):
                return fill[0]
    return "FFFFFF"


def _contrast(a, b):
    def lum(h):
        c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def layout_problems(doc):
    problems = []
    body = doc.element.body
    has_toc = any((t.text or "").strip().startswith("TOC") for t in body.iter(qn("w:instrText")))
    for i, p in enumerate(doc.paragraphs):
        if has_toc and heading_level(p) and TOC_TITLE.fullmatch(p.text):
            problems.append(f"paragraph {i}: TOC title {p.text.strip()!r} is a heading, so the TOC lists itself "
                            "(use add_toc(doc, title=...))")
        if FAKE_BULLET.match(p.text):
            problems.append(f"paragraph {i}: typed bullet, not a list: {p.text.strip()[:50]!r}")
    for run in body.iter(qn("w:r")):
        rgb = run.xpath("./w:rPr/w:color/@w:val")
        text = "".join(t.text or "" for t in run.findall(qn("w:t"))).strip()
        if rgb and text and re.fullmatch(r"[0-9A-Fa-f]{6}", rgb[0]):
            ratio = _contrast(rgb[0], _fill_of(run))
            if ratio < 3:  # below the large-text minimum: unreadable whatever the size
                problems.append(f"low contrast {ratio:.1f}:1 (#{rgb[0]}): {text[:50]!r}")
    for i, t in enumerate(doc.tables):
        cells = [c.text.strip().lower() for row in t.rows for c in row.cells]
        if any(re.search(r"^\s*(firma|signature)\b", c, re.M) for c in cells):
            previous = t._tbl.getprevious()
            if previous is not None and previous.tag == qn("w:p") and not previous.xpath("./w:pPr/w:keepNext"):
                problems.append(f"table {i}: signature block can end up alone on a page (use signature_block, or "
                                "keep_with_next on the text before it)")
        caption = t._tbl.tblPr.xpath("./w:tblCaption/@w:val")
        if caption == ["Dati di copertina"] and not doc.sections[0].different_first_page_header_footer:
            problems.append("cover page shows header/page number (set different_first_page_header_footer)")
    return problems


def check(doc):
    problems = []
    empty_run = 0
    last_level = 0
    for i, p in enumerate(doc.paragraphs):
        if not _all_text(p).strip() and not p._p.xpath(".//w:drawing | .//w:br[@w:type='page'] | .//w:sectPr"):
            empty_run += 1
            if empty_run == 3:
                problems.append(f"paragraph {i}: 3+ empty paragraphs in a row (use spacing or a page break, not blank lines)")
        else:
            empty_run = 0
        level = heading_level(p)
        if level is not None and _shown(p).strip():
            if last_level and level > last_level + 1:
                problems.append(f"paragraph {i}: heading jumps from H{last_level} to H{level}: {_shown(p).strip()[:50]!r}")
            last_level = level
    for i, t in enumerate(doc.tables):
        if t.rows and not _is_layout(t) and not t.rows[0]._tr.xpath("./w:trPr/w:tblHeader"):
            problems.append(f"table {i}: first row is not marked as a repeating header")
    pictures = list(doc.element.xpath(".//wp:docPr"))
    for i, s in enumerate(doc.sections):
        for label in ("header", "footer", "first_page_header", "first_page_footer", "even_page_header",
                      "even_page_footer"):
            part = getattr(s, label)
            if part.is_linked_to_previous:  # nothing of its own here
                continue
            pictures += part._element.xpath(".//wp:docPr")
    for i, doc_pr in enumerate(pictures):
        descr = (doc_pr.get("descr") or "").strip()
        if not descr or IMAGE_NAME.search(descr):
            problems.append(f"image {i}: no alt text (set docPr descr)")
    return problems + layout_problems(doc)


def _xml(data):
    return etree.fromstring(data, etree.XMLParser(resolve_entities=False, no_network=True))


def texts(path, deleted=False):
    """(part, text) of every paragraph anywhere: body, tables, text boxes, controls, notes, charts, diagrams,
    alternative text. Comments are left out."""
    tags = {"t", "v"} | ({"delText"} if deleted else set())
    out = []
    with zipfile.ZipFile(path) as package:
        for name in sorted(package.namelist()):
            if not name.lower().startswith("word/") or not name.lower().endswith(".xml") \
                    or "comments" in name.lower() or "/glossary/" in name.lower():
                continue
            blocks = {}
            for el in _xml(package.read(name)).iter():
                tag = el.tag.rsplit("}", 1)[-1] if isinstance(el.tag, str) else ""
                if tag == "docPr":
                    out += [(name, el.get(k)) for k in ("descr", "title") if el.get(k)]
                elif tag in tags and el.text:
                    owner = next((a for a in el.iterancestors() if str(a.tag).endswith("}p")), el)
                    blocks.setdefault(owner, []).append(el.text)
            out += [(name, "".join(pieces)) for pieces in blocks.values()]
    return out


def placeholders(path):
    problems = []
    for name, text in texts(path):
        if PLACEHOLDER.search(text) or BLANK.search(text) and not TO_SIGN.search(text):
            problems.append(f"{name}: placeholder text left in: {text.strip()[:70]!r}")
    with zipfile.ZipFile(path) as package:
        for name in package.namelist():
            if name.lower().startswith("word/") and name.lower().endswith(".xml"):
                for flag in _xml(package.read(name)).iter(qn("w:showingPlcHdr")):
                    control = flag.getparent().getparent()
                    shown = "".join(t.text or "" for t in control.iter(qn("w:t")))
                    problems.append(f"{name}: content control still shows its placeholder: {shown[:70]!r}")
    return problems


def gone_texts(path, original):
    """Paragraphs of the original that are nowhere in the file, not even in a reworded form (tracked deletions
    are still in the file)."""
    now = [t.strip() for _, t in texts(path, deleted=True) if t.strip()]
    left, gone = Counter(now), []
    for name, text in texts(original, deleted=True):
        text = text.strip()
        if not text:
            continue
        if left[text]:
            left[text] -= 1
        else:
            gone.append((name, text))
    spare = list((left).elements())
    out = []
    for name, text in gone:
        close = difflib.get_close_matches(text, spare, 1, 0.6)
        if close:
            spare.remove(close[0])
        else:
            out.append(f"text of the original no longer there ({name}): {text[:80]!r}")
    return out


def package_problems(path):
    """Damage that makes Word complain or repair: what python-docx would not tell."""
    problems = []
    with zipfile.ZipFile(path) as package:
        names = set(package.namelist())
        types = _xml(package.read("[Content_Types].xml"))
        defaults = {e.get("Extension", "").lower() for e in types if e.tag.endswith("Default")}
        overrides = {e.get("PartName", "").lstrip("/") for e in types if e.tag.endswith("Override")}
        for name in sorted(names):
            if not name.endswith("/") and name != "[Content_Types].xml" and name not in overrides \
                    and name.rsplit(".", 1)[-1].lower() not in defaults:
                problems.append(f"package: no content type for {name}")
            if not name.lower().endswith(".rels"):
                continue
            base = posixpath.dirname(posixpath.dirname(name))
            for rel in _xml(package.read(name)):
                target = rel.get("Target", "")
                if rel.get("TargetMode", "").lower() == "external" or target.startswith("#"):
                    continue
                full = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join(base, target))
                if full not in names:
                    problems.append(f"package: broken relationship in {name}: {target}")
        ids = {"bookmark": Counter(), "drawing": Counter()}
        anchors, comments = set(), []
        for name in names:
            if name.lower().startswith("word/") and name.lower().endswith(".xml"):
                root = _xml(package.read(name))
                if name == "word/comments.xml":
                    comments = [e.get(qn("w:id")) for e in root.findall(qn("w:comment"))]
                    continue
                ids["bookmark"].update(e.get(qn("w:id")) for e in root.iter(qn("w:bookmarkStart")))
                ids["drawing"].update(e.get("id") for e in root.iter(qn("wp:docPr")))
                anchors.update(e.get(qn("w:id")) for e in root.iter(qn("w:commentReference")))
    for kind, counts in ids.items():
        for value, count in counts.items():
            if count > 1:
                problems.append(f"duplicate {kind} id {value} ({count} times)")
    for value, count in Counter(comments).items():
        if count > 1:
            problems.append(f"duplicate comment id {value}")
    problems += [f"orphan comment {i}: not anchored in the text" for i in sorted(set(comments) - anchors)]
    problems += [f"comment reference {i} without its comment" for i in sorted(anchors - set(comments))]
    return problems


def inventory(path):
    """What a document holds that an edit must not lose."""
    found = Counter()
    with zipfile.ZipFile(path) as package:
        for name in package.namelist():
            if name.startswith("word/media/"):
                found["image files"] += 1
            if not (name.startswith("word/") and name.endswith(".xml")):
                continue
            for el in _xml(package.read(name)).iter():
                tag = el.tag.rsplit("}", 1)[-1] if isinstance(el.tag, str) else ""
                label = {"drawing": "drawings", "footnoteReference": "footnote references",
                         "endnoteReference": "endnote references", "commentReference": "comments",
                         "bookmarkStart": "bookmarks", "hyperlink": "hyperlinks", "tbl": "tables",
                         "sectPr": "sections"}.get(tag)
                if label:
                    found[label] += 1
                elif tag == "fldSimple" or tag == "fldChar" and el.get(qn("w:fldCharType")) == "begin":
                    found["fields"] += 1
                elif tag == "pStyle" and str(el.get(qn("w:val"))).lower().startswith(("heading", "titolo")):
                    found["headings"] += 1
    return found


def lost(path, original):
    now, before = inventory(path), inventory(original)
    return [f"lost compared with the original: {label} {before[label]} -> {now[label]}"
            for label in before if now[label] < before[label]]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--against", metavar="ORIGINAL", help="also report what the original had and FILE lost")
    args = ap.parse_args()
    with zipfile.ZipFile(args.file) as package:
        if any(n.lower().startswith("_xmlsignatures/") for n in package.namelist()):
            print("== DIGITALLY SIGNED: any change to the file breaks the signature; ask before editing")
    broken = package_problems(args.file)
    try:
        doc = Document(args.file)
    except Exception as error:  # a damaged package: say what is wrong instead of a traceback
        sys.exit("\n".join([f"cannot open: {error}", *broken]))
    describe(doc)
    if args.check or args.against:
        problems = check(doc) + placeholders(args.file) + broken
        if args.against:
            problems += lost(args.file, args.against) + gone_texts(args.file, args.against)
        print(f"== check: {len(problems)} problem(s)")
        for line in problems:
            print("  -", line)
        sys.exit(1 if problems else 0)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # Windows console code page would mangle accents
    main()
