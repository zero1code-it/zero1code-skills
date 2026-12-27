#!/usr/bin/env python3
"""Add or change a cell comment (note), without Office. Only the comment parts of the file are written: formulas and
their saved values, charts, validations, pictures and everything else stay byte for byte.

  python comment.py FILE.xlsx --sheet S --cell B4 --text "Da verificare" --out NEW.xlsx [--author Nome]
  ... --append | --replace       when the cell already has a comment
  ... --text-file note.txt       long or multi-line text

Refused for signed or password-protected files and for a cell with a threaded comment. The original is never
overwritten. Exit code 2 when refused.
"""
import argparse
import posixpath
import re
import sys
import zipfile
from html import unescape
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

from pkg import relationships, sheet_parts, signed

MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
RELS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
TAG = re.compile(r"""<(/?)([\w.:-]+)((?:"[^"]*"|'[^']*'|[^'">])*?)(/?)>""")
# what comes after <legacyDrawing> in a worksheet
AFTER = {"legacyDrawingHF", "picture", "oleObjects", "controls", "webPublishItems", "tableParts", "extLst"}
SHAPETYPE = ('<v:shapetype id="_x0000_t202" coordsize="21600,21600" o:spt="202" path="m,l,21600r21600,l21600,xe">'
             '<v:stroke joinstyle="miter"/><v:path gradientshapeok="t" o:connecttype="rect"/></v:shapetype>')
SHAPE = ('<v:shape id="_x0000_s{id}" type="#_x0000_t202" style="position:absolute;margin-left:60pt;margin-top:2pt;'
         'width:195pt;height:82pt;z-index:1;visibility:hidden" fillcolor="#ffffe1" o:insetmode="auto">'
         '<v:fill color2="#ffffe1"/><v:shadow on="t" color="black" obscured="t"/><v:path o:connecttype="none"/>'
         '<v:textbox style="mso-direction-alt:auto"><div style="text-align:left"></div></v:textbox>'
         '<x:ClientData ObjectType="Note"><x:MoveWithCells/><x:SizeWithCells/><x:Anchor>{anchor}</x:Anchor>'
         '<x:AutoFill>False</x:AutoFill><x:Row>{row}</x:Row><x:Column>{column}</x:Column></x:ClientData></v:shape>')


def fail(message):
    print(message, file=sys.stderr)
    sys.exit(2)


def position(ref):
    """(row, column) of "B4", or None."""
    m = re.fullmatch(r"\$?([A-Z]{1,3})\$?([1-9]\d{0,6})", ref.upper())
    if not m:
        return None
    column = 0
    for letter in m.group(1):
        column = column * 26 + ord(letter) - 64
    return (int(m.group(2)), column) if column <= 16384 and int(m.group(2)) <= 1048576 else None


def rich(text):
    text = re.sub(r"_(?=x[0-9A-Fa-f]{4}_)", "_x005F_", text.replace("\r\n", "\n"))  # not an escape code of Excel
    return f'<r><t xml:space="preserve">{escape(text)}</t></r>'


def plain(body):
    return unescape("".join(re.findall(r"<(?:\w+:)?t(?:\s[^>]*)?>(.*?)</(?:\w+:)?t>", body, re.S)))


def edit_comments(xml, ref, text, author, append, replace):
    """The comments part with the note on `ref` added or changed; (xml, is new)."""
    prefix = re.search(r"<(\w+:)?comments\b", xml).group(1) or ""
    body = lambda runs: re.sub(r"<(/?)(r|t)\b", rf"<\1{prefix}\2", runs)
    for found in re.finditer(rf"<{prefix}comment\b[^>]*?\bref=\"([^\"]+)\"[^>]*>.*?</{prefix}comment>", xml, re.S):
        if position(found.group(1)) != position(ref):
            continue
        old = found.group(0)
        if not (append or replace):
            fail(f"{ref} already has a comment ({plain(old)[:60]!r}): say --append or --replace")
        start = re.search(rf"<{prefix}text\s*(/?)>", old)
        end = old.rfind(f"</{prefix}text>")
        kept = old[start.end():end] if append and not start.group(1) else ""
        new = (old[:start.start()] + f"<{prefix}text>" + kept + body(rich(("\n" if append and kept else "") + text))
               + f"</{prefix}text>" + old[end + len(prefix) + 7 if end >= 0 else start.end():])
        return xml[:found.start()] + new + xml[found.end():], False
    authors = re.findall(rf"<{prefix}author(?:\s*/>|>(.*?)</{prefix}author>)", xml, re.S)
    names = [unescape(a) for a in authors]
    if author not in names:
        xml = re.sub(rf"<{prefix}authors\s*/>", f"<{prefix}authors></{prefix}authors>", xml)
        xml = xml.replace(f"</{prefix}authors>", f"<{prefix}author>{escape(author)}</{prefix}author></{prefix}authors>")
        names.append(author)
    note = (f'<{prefix}comment ref="{ref}" authorId="{names.index(author)}"><{prefix}text>{body(rich(text))}'
            f'</{prefix}text></{prefix}comment>')
    xml = re.sub(rf"<{prefix}commentList\s*/>", f"<{prefix}commentList></{prefix}commentList>", xml)
    later = next((m for m in re.finditer(rf"<{prefix}comment\b[^>]*?\bref=\"([^\"]+)\"", xml)
                  if position(m.group(1)) > position(ref)), None)
    at = later.start() if later else xml.index(f"</{prefix}commentList>")
    return xml[:at] + note + xml[at:], True


def insert_legacy(xml, rid):
    """<legacyDrawing> in its place among the children of the worksheet."""
    prefix = re.search(r"<(\w+:)?worksheet\b", xml).group(1) or ""
    element = f'<{prefix}legacyDrawing xmlns:r="{RELS}" r:id="{rid}"/>'
    depth, tags = 0, list(TAG.finditer(xml))
    for i, tag in enumerate(tags):
        closing, name, empty = tag.group(1), tag.group(2).split(":")[-1], tag.group(4)
        if closing:
            depth -= 1
            if not depth:  # end of the worksheet
                return xml[:tag.start()] + element + xml[tag.start():]
            continue
        if depth == 1:
            inner = name
            if name == "AlternateContent":  # controls and embedded objects come wrapped
                inner = next((t.group(2).split(":")[-1] for t in tags[i + 1:]
                              if t.group(2).split(":")[-1] not in ("Choice", "Fallback")), "")
            if inner in AFTER:
                return xml[:tag.start()] + element + xml[tag.start():]
        depth += not empty
    fail("the sheet cannot be read: add the comment in Excel instead")


def add_shape(vml, row, column, used_ids, used_blocks):
    """The note box in a VML drawing (a new one when `vml` is None)."""
    if vml is None:
        block = next(k for k in range(1, 4000) if k not in used_blocks)
        vml = ('<xml xmlns:v="urn:schemas-microsoft-com:vml" xmlns:o="urn:schemas-microsoft-com:office:office" '
               'xmlns:x="urn:schemas-microsoft-com:office:excel"><o:shapelayout v:ext="edit">'
               f'<o:idmap v:ext="edit" data="{block}"/></o:shapelayout></xml>')
        shape_id = block * 1024 + 1
    else:
        here = [int(n) for n in re.findall(r"_x0000_s(\d+)", vml)]
        blocks = re.findall(r"<o:idmap\b[^>]*data=\"(\d+)", vml)
        shape_id = max(here) + 1 if here else int(blocks[0] if blocks else 1) * 1024 + 1
    while shape_id in used_ids:
        shape_id += 1
    for name, namespace in (("v", "urn:schemas-microsoft-com:vml"), ("o", "urn:schemas-microsoft-com:office:office"),
                            ("x", "urn:schemas-microsoft-com:office:excel")):
        if f"xmlns:{name}=" not in vml:
            vml = vml.replace("<xml", f'<xml xmlns:{name}="{namespace}"', 1)
    shape = SHAPE.format(id=shape_id, row=row - 1, column=column - 1,
                         anchor=f"{column}, 15, {max(row - 2, 0)}, 10, {column + 3}, 15, {row + 3}, 4")
    if 'id="_x0000_t202"' not in vml:
        shape = SHAPETYPE + shape
    end = vml.rindex("</xml>")
    return vml[:end] + shape + vml[end:]


def free(names, pattern):
    return next(pattern.format(n) for n in range(1, 10000) if pattern.format(n).lower() not in names)


def add_comment(source, out, sheet, ref, text, author, append, replace):
    changed = {}
    with zipfile.ZipFile(source) as z:
        names = {n.lower() for n in z.namelist()}

        def read(part):
            try:
                return z.read(part).decode("utf-8-sig")
            except UnicodeDecodeError:
                fail(f"{part} is not UTF-8: add the comment in Excel instead")

        parts = sheet_parts(z)
        sheet = next((n for n in parts if n.casefold() == sheet.casefold()), None)
        if not sheet:
            fail("no sheet with that name: the workbook has " + ", ".join(map(repr, parts)))
        part = parts[sheet]
        if re.search(r"<(?:\w+:)?chartsheet\b", read(part)):
            fail(f"{sheet!r} is a chart sheet: it has no cells to comment")
        row, column = position(ref)
        for first, last in re.findall(r"<(?:\w+:)?mergeCell\b[^>]*?\bref=\"([A-Z]+\d+):([A-Z]+\d+)\"", read(part)):
            (r1, c1), (r2, c2) = position(first), position(last)
            if r1 <= row <= r2 and c1 <= column <= c2 and (row, column) != (r1, c1):
                fail(f"{ref} is inside the merged cells {first}:{last}: comment {first}")
        linked = relationships(z, part)
        by_type = {kind: target for kind, target in linked.values()}
        if "threadedComment" in by_type:
            for found in re.findall(r"<(?:\w+:)?threadedComment\b[^>]*?\bref=\"([^\"]+)\"",
                                    read(by_type["threadedComment"])):
                if position(found) == position(ref):
                    fail(f"{ref} has a threaded comment: reply to it in Excel")
        types = read("[Content_Types].xml")
        rels_name = posixpath.join(posixpath.dirname(part), "_rels", posixpath.basename(part) + ".rels")
        rels = read(rels_name) if rels_name.lower() in names else (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships '
            'xmlns="http://schemas.openxmlformats.org/package/2006/relationships"></Relationships>')

        def link(kind, target):
            nonlocal rels
            rid = free({f"rid{i}".lower() for i in linked}
                       | {i.lower() for i in re.findall(r"\bId=\"([^\"]+)\"", rels)}, "rId{}")
            rels = re.sub(r"<((?:\w+:)?)Relationships\b([^>]*?)/>", r"<\1Relationships\2></\1Relationships>", rels)
            end = re.search(r"</(\w+:)?Relationships>", rels)
            prefix = end.group(1) or ""
            rels = (rels[:end.start()] + f'<{prefix}Relationship Id="{rid}" Type="{RELS}/{kind}" '
                    f'Target={quoteattr("/" + target)}/>' + rels[end.start():])
            changed[rels_name] = rels
            return rid

        def declare(name, content_type, extension=False):
            nonlocal types
            end = types.rindex("</Types>")
            if extension:
                if re.search(r"Extension=\"vml\"", types, re.I):
                    return
                entry = f'<Default Extension="{name}" ContentType="{content_type}"/>'
            else:
                entry = f'<Override PartName="/{name}" ContentType="{content_type}"/>'
            types = types[:end] + entry + types[end:]
            changed["[Content_Types].xml"] = types

        comments = by_type.get("comments")
        if comments:
            xml = read(comments)
        else:
            comments = free(names, "xl/comments/comment{}.xml")
            xml = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<comments xmlns="{MAIN}">'
                   '<authors></authors><commentList></commentList></comments>')
            link("comments", comments)
            declare(comments, "application/vnd.openxmlformats-officedocument.spreadsheetml.comments+xml")
        changed[comments], new = edit_comments(xml, ref, text, author, append, replace)
        if new:
            # the sheet's notes drawing is the one <legacyDrawing> names: header pictures use another one
            sheet_xml = read(part)
            named = re.search(r"<(?:\w+:)?legacyDrawing\b[^>]*?\b\w+:id=\"([^\"]+)\"", sheet_xml)
            drawing = linked.get(named.group(1), (None, None))[1] if named else None
            others = [read(n) for n in z.namelist() if n.lower().endswith(".vml") and n != drawing]
            used_ids = {int(i) for v in others for i in re.findall(r"_x0000_s(\d+)", v)}
            used_blocks = {int(i) // 1024 for i in used_ids} | {
                int(i) for v in others for data in re.findall(r"<o:idmap\b[^>]*data=\"([\d,\s]+)", v)
                for i in re.findall(r"\d+", data)}
            vml = read(drawing) if drawing else None
            if not drawing:
                drawing = free(names, "xl/drawings/vmlDrawing{}.vml")
                rid = link("vmlDrawing", drawing)
                changed[part] = insert_legacy(sheet_xml, rid)
                declare("vml", "application/vnd.openxmlformats-officedocument.vmlDrawing", extension=True)
            changed[drawing] = add_shape(vml, row, column, used_ids, used_blocks)
        if out.suffix.lower() in (".xlsx", ".xlsm") and "template" in types:
            types = re.sub(r"spreadsheetml\.template\.main", "spreadsheetml.sheet.main", types)
            types = types.replace("ms-excel.template.macroEnabled", "ms-excel.sheet.macroEnabled")
            changed["[Content_Types].xml"] = types
        temp = out.with_name(f".zero1-{out.name}")
        try:
            with zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as new_zip:
                for info in z.infolist():
                    data = changed.pop(info.filename, None)
                    new_zip.writestr(info, z.read(info.filename) if data is None else data.encode("utf-8"))
                for name, data in changed.items():
                    new_zip.writestr(name, data.encode("utf-8"))
            temp.rename(out)
        finally:
            temp.unlink(missing_ok=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", type=Path)
    ap.add_argument("--sheet", required=True)
    ap.add_argument("--cell", required=True)
    ap.add_argument("--text", default="")
    ap.add_argument("--text-file", type=Path)
    ap.add_argument("--author", default="Assistente")
    ap.add_argument("--out", type=Path, required=True)
    how = ap.add_mutually_exclusive_group()
    how.add_argument("--append", action="store_true")
    how.add_argument("--replace", action="store_true")
    ap.add_argument("--allow-signed", action="store_true")
    args = ap.parse_args()
    macros = args.file.suffix.lower() in (".xlsm", ".xltm")
    text = args.text_file.read_text(encoding="utf-8-sig") if args.text_file else args.text
    text = re.sub(r"[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]", "", text)
    if not text.strip():
        fail("give --text or --text-file")
    if args.out.exists() or args.out.suffix.lower() != (".xlsm" if macros else ".xlsx"):
        fail(f"--out must be a new {'.xlsm' if macros else '.xlsx'} file")
    cell = args.cell.upper().replace("$", "")
    if not position(cell):
        fail(f"--cell must be one cell, like B4, not {args.cell!r}")
    if not zipfile.is_zipfile(args.file):
        fail("not an .xlsx/.xlsm file, or protected by a password")
    if signed(args.file) and not args.allow_signed:
        fail("the file is digitally signed: a changed copy loses the signature (--allow-signed)")
    add_comment(args.file, args.out, args.sheet, cell, text, args.author, args.append, args.replace)
    print(f"comment on {args.sheet}!{cell} saved in {args.out}")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # Windows console code page would mangle accents
    main()
