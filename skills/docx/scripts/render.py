#!/usr/bin/env python3
"""Render a Word file to PDF and PNG pages so the layout can be checked by eye.

  python render.py FILE [--out DIR] [--dpi 80] [--pages 1,3] [--montage] [--revisions] [--engine auto|word|libreoffice]
  python render.py FILE --update-toc OUT.docx     (Word only: fill TOC, page counts and captions in a new copy)

PDF with Microsoft Word on Windows when present (own hidden instance, read-only, macros off), otherwise LibreOffice.
Word and LibreOffice only ever see a temporary copy with external references and outbound fields removed, so opening
a file causes no network request. PNGs need pypdfium2 and pillow.
"""
import argparse
import contextlib
import copy
import glob
import json
import os
import posixpath
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import zipfile
from collections import Counter
from pathlib import Path

from lxml import etree

TIMEOUT = 75  # seconds for one Office run
MARKER = ".z1-render"  # marks a preview folder as ours
SOFFICE_PATHS = (
    r"C:\Program Files\LibreOffice\program\soffice.exe",
    r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
    "/Applications/LibreOffice.app/Contents/MacOS/soffice",
)
# Fields left alive are never handed to Word as written: their code is read with this closed grammar and written again.
# name: (fewest, most arguments, switches without a value, switches that may take one); \* \@ \# are always allowed
NO_ARGUMENTS = (0, 0, "", "")
GRAMMAR = {
    "TOC": (0, 0, "huwxz", "abcdflnopst"), "TOA": (0, 0, "fhp", "bcdegls"), "TC": (1, 1, "n", "fl"),
    "TA": (0, 0, "bi", "clrs"), "XE": (1, 1, "bi", "frty"), "INDEX": (0, 0, "ar", "bcdefghklpsyz"),
    "PAGE": NO_ARGUMENTS, "NUMPAGES": NO_ARGUMENTS, "SECTION": NO_ARGUMENTS, "SECTIONPAGES": NO_ARGUMENTS,
    "NUMWORDS": NO_ARGUMENTS, "NUMCHARS": NO_ARGUMENTS, "FORMTEXT": NO_ARGUMENTS, "FORMCHECKBOX": NO_ARGUMENTS,
    "FORMDROPDOWN": NO_ARGUMENTS, "PAGEREF": (1, 1, "hp", ""), "REF": (1, 1, "fhnprtw", "d"),
    "NOTEREF": (1, 1, "fhp", ""), "STYLEREF": (1, 1, "lnprstw", ""), "SEQ": (1, 2, "chn", "rs"),
    "DATE": (0, 0, "hls", ""), "TIME": (0, 0, "hls", ""), "CREATEDATE": (0, 0, "hls", ""),
    "SAVEDATE": (0, 0, "hls", ""), "PRINTDATE": (0, 0, "hls", ""), "TITLE": (0, 1, "", ""),
    "SUBJECT": (0, 1, "", ""), "AUTHOR": (0, 1, "", ""), "KEYWORDS": (0, 1, "", ""), "COMMENTS": (0, 1, "", ""),
    "DOCPROPERTY": (1, 1, "", ""), "SYMBOL": (1, 1, "ahju", "fs"), "LISTNUM": (0, 1, "", "ls"),
    "MERGEFIELD": (1, 1, "mv", "bf"), "CITATION": (1, 1, "nty", "flmpsv"), "BIBLIOGRAPHY": (0, 0, "", "flm"),
    "MACROBUTTON": (1, 99, "", ""), "GOTOBUTTON": (1, 99, "", ""), "ADVANCE": (0, 0, "", "dulrxy"),
    "SET": (2, 99, "", ""), "QUOTE": (1, 99, "", "")}
# in a preview these would show this computer's user, folders or (relative links) the temporary copy's path: they
# keep the value saved in the file. In a copy to be saved Word must never touch the first three either
PREVIEW_STATIC = {"FILENAME", "USERNAME", "USERINITIALS", "HYPERLINK"}
# anything else (fetching, linking, prompting, computed names, unreadable codes) is flattened to its last result
LOCAL_FIELDS = set(GRAMMAR) | PREVIEW_STATIC | {"=", "IF", "EQ"}
# the fields a table of contents, captions and page counts need: a copy to be saved shows Word these codes only,
# every other field is a numbered placeholder until its own code is put back
# Classic form fields too: without their own code Word throws away the form's w:ffData
FORMS = {"FORMTEXT", "FORMCHECKBOX", "FORMDROPDOWN"}
TOC_NEEDS = {"TOC", "TC", "SEQ", "PAGE", "NUMPAGES", "SECTIONPAGES", "PAGEREF", "REF"} | FORMS
PLACEHOLDER = "z1-field-"
TOKEN = re.compile(r'\s+|"(?:[^"\\]|\\.)*"|\\[*@#!]|\\[A-Za-z]|[^\s"\\]+')
EXPRESSION = re.compile(r"(?:[\w.,;+\-*/^%<>=()!\[\]$€]|\x00\d+\x00)+")
NESTED = re.compile("\x00(\\d+)\x00")


def _keyword(code):
    match = re.match(r"\s*(=|[A-Za-z]+)", code)
    return match.group(1).upper() if match else ""


def _rebuild(code, nested=0):
    """The field code written again from the recognised pieces; None when the grammar does not know it. Nested fields
    stand in `code` as \\x00N\\x00 and are allowed only where Word computes with them (= and IF)."""
    code = re.sub("[\u201c\u201d\u201e]", '"', code)
    name = _keyword(code)
    if name not in LOCAL_FIELDS or nested and name not in ("=", "IF"):
        return None
    rest = code.lstrip()[len(name):]
    if name == "EQ":  # its own notation: nothing in it can name another field
        return None if re.search(r'["{}\x00]', rest) else f" EQ {' '.join(rest.split())} "
    tokens, at = [], 0
    while at < len(rest):
        match = TOKEN.match(rest, at)
        if not match:
            return None
        at = match.end()
        if not match.group().isspace():
            tokens.append(match.group())
    fewest, most, plain, valued = GRAMMAR.get(name, (0, 999, "", ""))
    arguments, index = 0, 0
    while index < len(tokens):
        token, index = tokens[index], index + 1
        if not token.startswith("\\"):
            arguments += 1
            if name == "=" and not EXPRESSION.fullmatch(token):
                return None
            continue
        has_value = index < len(tokens) and not tokens[index].startswith("\\")
        if token[1] in "*@#":
            if not has_value:
                return None
            index += 1
        elif token[1] in valued:
            index += has_value
        elif token[1] not in plain:
            return None
    if not fewest <= arguments <= most:
        return None
    return " " + " ".join([name, *tokens]) + " "


def _field_code(field):
    """_rebuild for a field and the fields inside it: the list of pieces to write (text or nested list), or None."""
    inner = [piece for piece in field["pieces"] if not isinstance(piece, str)]
    numbers = iter(range(len(inner)))
    code = _rebuild("".join(piece if isinstance(piece, str) else f"\x00{next(numbers)}\x00"
                            for piece in field["pieces"]), len(inner))
    if code is None:
        return None
    out = NESTED.split(code)
    for i in range(1, len(out), 2):
        out[i] = _field_code(inner[int(out[i])])
        if out[i] is None:
            return None
    return out


def find_soffice(document: Path = None):
    """Installed locations first, then PATH without the current directory, relative entries or the document's folder:
    a soffice planted next to a third-party file must never run."""
    for path in SOFFICE_PATHS:
        if Path(path).is_file():
            return path
    unsafe = [Path.cwd().resolve()] + ([document.resolve().parent] if document else [])
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        folder = Path(entry)
        if not entry or not folder.is_absolute() or any(folder.resolve().is_relative_to(u) for u in unsafe):
            continue
        for name in ("soffice", "libreoffice"):
            candidate = folder / (name + (".exe" if os.name == "nt" else ""))
            if candidate.is_file() and not any(candidate.resolve().is_relative_to(u) for u in unsafe[1:]):
                return str(candidate)
    return None


def powershell() -> str:
    """Absolute path: by name, Windows would pick a powershell.exe lying in the current directory."""
    return os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0",
                        "powershell.exe")


# ---------------------------------------------------------------- safe copy

def _name(element):
    return element.tag.rsplit("}", 1)[-1] if isinstance(element.tag, str) else ""


def _attr(element, name):
    return next((v for k, v in element.attrib.items() if k.rsplit("}", 1)[-1] == name), "")


def _unwrap(element):
    parent = element.getparent()
    for child in list(element):
        element.addprevious(child)
    parent.remove(element)


# the two namespaces Word reads as its own: an element or attribute of any other one is not what its name suggests
WORD_NS = ("http://schemas.openxmlformats.org/wordprocessingml/2006/main",
           "http://purl.oclc.org/ooxml/wordprocessingml/main")
REVISION_WRAPPERS = ("ins", "del", "moveFrom", "moveTo")
# all that may stand between a field's begin and its separator for the code to be read exactly as Word reads it
CODE_OK = {"r", "instrText", "delInstrText", "fldChar", "bookmarkStart", "bookmarkEnd", "proofErr",
           "commentRangeStart", "commentRangeEnd", "permStart", "permEnd", "lastRenderedPageBreak",
           *REVISION_WRAPPERS}
# in a preview these would show this computer's user, folders or (relative links) the temporary copy's path:
# they keep the value saved in the file
PREVIEW_STATIC = {"FILENAME", "USERNAME", "USERINITIALS", "HYPERLINK"}
WEB = re.compile(r"(https?://|mailto:|tel:)", re.I)
ADDRESS = re.compile(r"\s*(\w[\w+.-]*:|\\\\|//)")


def _parse(data, doctype=False, instructions=False):
    root = etree.fromstring(data, etree.XMLParser(resolve_entities=False, no_network=True, remove_comments=True,
                                                  remove_pis=not instructions))
    if root.getroottree().docinfo.doctype and not doctype:
        raise ValueError("a part declares a document type: not opened")
    return root


def _new_run(ns, tag, **values):
    """A run of our own around one field marker or piece of code: visible whatever the styles say, so that Word reads
    all of it and nothing else."""
    run = etree.Element(f"{{{ns}}}r")
    etree.SubElement(etree.SubElement(run, f"{{{ns}}}rPr"), f"{{{ns}}}vanish").set(f"{{{ns}}}val", "0")
    child = etree.SubElement(run, f"{{{ns}}}{tag}")
    if "text" in values:
        child.text = values["text"]
        child.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    else:
        child.set(f"{{{ns}}}fldCharType", values["step"])
    return run


def _code_runs(ns, pieces, tag):
    runs = []
    for i, piece in enumerate(pieces):
        if i % 2:  # a nested field, without any of its old result
            runs += [_new_run(ns, "fldChar", step="begin"), *_code_runs(ns, piece, tag),
                     _new_run(ns, "fldChar", step="separate"), _new_run(ns, "fldChar", step="end")]
        elif piece:
            runs.append(_new_run(ns, tag, text=piece))
    return runs


def _copy_run(run, children):
    copied = etree.Element(run.tag, attrib=dict(run.attrib), nsmap=run.nsmap)
    rpr = next((c for c in run if _name(c) == "rPr"), None)
    if rpr is not None:
        copied.append(copy.deepcopy(rpr))
    copied.extend(children)
    return copied


def _replace_code(begin, leaves, new):
    """Take `leaves` (all that stood in the code) out of their runs and put the runs `new` right after `begin`.
    Returns the old content as runs, to be put back."""
    old, runs = [], []
    for leaf in leaves:
        run = leaf.getparent()
        if not runs or runs[-1] is not run:
            runs.append(run)
            old.append(_copy_run(run, []))
        old[-1].append(copy.deepcopy(leaf))
    for leaf in leaves:
        leaf.getparent().remove(leaf)
    for run in runs:
        if run.getparent() is not None and all(_name(c) == "rPr" for c in run):
            run.getparent().remove(run)
    run = begin.getparent()
    tail = list(begin.itersiblings())
    if tail:
        run.addnext(_copy_run(run, tail))
    for piece in reversed(new):
        run.addnext(piece)
    return old


class Fields:
    """The codes taken out of a copy that will be saved again."""

    def __init__(self):
        self.saved = {}  # code Word is shown -> [what the file really held]
        self.required = set()  # placeholders that must come back (not those inside another field's result)
        self.number = 0

    def add(self, pieces_or_none, record, outside):
        if pieces_or_none is None:
            code = f' QUOTE "{PLACEHOLDER}{self.number}" '
            self.number += 1
            if outside:
                self.required.add(" ".join(code.split()))
            pieces_or_none = [code]
        self.saved.setdefault(" ".join("".join(pieces_or_none).split()), []).append(record)
        return pieces_or_none


def _clean_fields(root, notes, fields=None):
    """Keep a field only when every piece of it is where Word expects it and the grammar knows its code, which is then
    written again; flatten the others to their last result. `fields`: the copy will be saved again."""
    doomed = []
    allowed = LOCAL_FIELDS - PREVIEW_STATIC if fields is None else LOCAL_FIELDS

    def reject(field, label):
        doomed.extend(field["marks"])
        if label:
            notes.add(label)

    def keep(field, outside):
        begin = field["marks"][0]
        ns = begin.tag[1:].rpartition("}")[0]
        if fields is not None and _keyword(field["text"]) in FORMS:
            return _field_code(field) is not None  # left exactly as written
        placeholder = fields is not None and _keyword(field["text"]) not in TOC_NEEDS
        pieces = None if placeholder else _field_code(field)
        if pieces is None and not placeholder:
            return False
        dirty = begin.get(f"{{{ns}}}dirty")
        leaves = [leaf for leaf in field["region"] if leaf not in field["marks"] or _name(leaf) != "fldChar"]
        if fields is not None:
            record = {"dirty": dirty}
            pieces = fields.add(pieces, record, outside)
        tag = "delInstrText" if "del" in field["wraps"] else "instrText"
        old = _replace_code(begin, leaves, _code_runs(ns, pieces, tag))
        if fields is not None:
            record["runs"] = old
        return True

    def revised(field, outside):
        """A code that was itself edited with tracked changes, in a copy to be saved: Word is shown a placeholder and
        the whole stretch, revisions included, is put back as it was."""
        begin, closing = [m for m in field["marks"] if _name(m) == "fldChar"][:2]
        first, last = begin.getparent(), closing.getparent()
        if first is last or first.getparent() is not last.getparent() or begin.getnext() is not None \
                or any(_name(c) != "rPr" for c in closing.itersiblings(preceding=True)):
            return False
        between, node = [], first.getnext()
        while node is not None and node is not last:
            between.append(node)
            node = node.getnext()
        codes = {"instrText": "", "delInstrText": ""}
        for el in between:
            for part in el.iter():
                if _name(part) in codes:
                    codes[_name(part)] += part.text or ""
                elif _name(part) not in ("r", "rPr", *REVISION_WRAPPERS) \
                        and not any(_name(a) == "rPr" for a in part.iterancestors()):
                    return False
        if node is None or not codes["instrText"] \
                or any(_keyword(c) not in LOCAL_FIELDS - TOC_NEEDS for c in codes.values() if c):
            return False
        ns = begin.tag[1:].rpartition("}")[0]
        record = {"dirty": begin.get(f"{{{ns}}}dirty"), "elements": [copy.deepcopy(el) for el in between]}
        code, = fields.add(None, record, outside)
        for el in between:
            el.getparent().remove(el)
        first.addnext(_new_run(ns, "instrText", text=code))
        return True

    def context(element):
        stack = []  # fields do not cross a text box, a drawing or an alternative-content branch
        walk(element, stack, ())
        for field in stack:
            doomed.extend(field["region"])  # with any field nested in the code, which would be left alive
            reject(field, "field (unclosed)")

    def walk(element, stack, wraps):
        for child in list(element):
            if not isinstance(child.tag, str):
                continue  # an XML instruction or an entity
            namespace, _, name = child.tag[1:].rpartition("}")
            top = stack[-1] if stack else None
            if namespace not in WORD_NS:
                if top and top["open"]:
                    top["broken"] = True
                context(child)
                continue
            if name == "rPr":
                continue
            outer = next((f for f in stack if f["open"]), None)
            if outer and _name(element) == "r":
                outer["region"].append(child)
            if top and top["open"] and name not in CODE_OK:
                top["broken"] = True
                if name in ("t", "delText"):
                    top["marks"].append(child)  # Word reads it as code: it goes with the field
            if name == "fldChar":
                step = child.get(f"{{{namespace}}}fldCharType")
                if step not in ("begin", "separate", "end"):
                    raise ValueError("a field marker cannot be read: the file is not opened")
                if step == "begin":
                    if top and top["open"] and not re.match(r"\s*(=|[A-Za-z]+\s)", top["text"]):
                        top["computed"] = True  # the field name itself is computed
                    stack.append({"marks": [child], "text": "", "pieces": [], "region": [], "open": True,
                                  "broken": _name(element) != "r" or bool(top and top["open"] and wraps != top["wraps"]),
                                  "computed": False, "wraps": wraps})
                    continue
                if not top:
                    doomed.append(child)
                    continue
                top["marks"].append(child)
                # Word leaves these unwrapped even around a tracked field; one wrapped differently may be ignored by it
                top["broken"] |= wraps not in ((), top["wraps"])
                top["open"] = False
                if step == "end":
                    stack.pop()
                    keyword = _keyword(top["text"])
                    parent = stack[-1] if stack and stack[-1]["open"] else None
                    if keyword in allowed and not top["broken"] and not top["computed"]:
                        if parent:
                            parent["pieces"].append(top)  # written again together with its parent
                            continue
                        if keep(top, not stack):
                            continue
                    if fields is not None and not parent and top["broken"] and not top["computed"] \
                            and revised(top, not stack):
                        continue
                    quiet = keyword in PREVIEW_STATIC and keyword not in allowed and not top["broken"]
                    doomed.extend(top["region"])
                    reject(top, None if quiet else f"field {keyword or '(unreadable)'}")
                    if parent:
                        parent["broken"] = True  # what is left of it would be read as part of the outer code
            elif name in ("instrText", "delInstrText"):
                if top and top["open"]:
                    top["marks"].append(child)
                    top["text"] += child.text or ""
                    top["pieces"].append(child.text or "")
                    top["broken"] |= len(child) > 0 or wraps != top["wraps"] \
                        or (name == "delInstrText") != ("del" in wraps)
                else:
                    doomed.append(child)  # code outside a field
            elif name == "txbxContent":
                context(child)
            else:
                walk(child, stack, wraps + (name,) if name in REVISION_WRAPPERS else wraps)

    context(root)
    for el in doomed:
        if el.getparent() is not None:
            el.getparent().remove(el)


def _clean_part(root, notes, fields=None):
    """Drop outbound fields (their last result stays as plain text), imported chunks, mail-merge sources, addresses
    written straight into a drawing and whatever asks Word to update fields by itself."""
    preview = fields is None
    _clean_fields(root, notes, fields)
    allowed = LOCAL_FIELDS - PREVIEW_STATIC if preview else LOCAL_FIELDS
    for el in list(root.iter()):
        kind = _name(el)
        namespace = el.tag[1:].rpartition("}")[0] if kind else ""
        if kind == "fldSimple":
            instr = el.get(f"{{{namespace}}}instr", "")
            keyword = _keyword(instr)
            code = None
            if namespace in WORD_NS and keyword in allowed:
                placeholder = not preview and keyword not in TOC_NEEDS
                code = None if placeholder else _rebuild(instr)
                if placeholder or code is not None:
                    if not preview:
                        record = {"instr": instr, "dirty": el.get(f"{{{namespace}}}dirty")}
                        code = "".join(fields.add(None if placeholder else [code], record, True))
                    el.set(f"{{{namespace}}}instr", code)
                    for data in [c for c in el if _name(c) == "fldData"]:
                        el.remove(data)
            if code is None:
                if not (keyword in PREVIEW_STATIC and keyword not in allowed):
                    notes.add(f"field {keyword or '(unreadable)'}")
                _unwrap(el)
                continue
        if (kind in ("altChunk", "mailMerge", "attachedTemplate") or kind == "updateFields" and namespace in WORD_NS) \
                and el.getparent() is not None:
            label = {"altChunk": "imported chunk", "mailMerge": "mail-merge source",
                     "attachedTemplate": "external template"}.get(kind)
            if label:
                notes.add(label)
            el.getparent().remove(el)
            continue
        if kind == "trackRevisions" and el.getparent() is not None:
            el.getparent().remove(el)  # whatever Word changes must not be signed with this user's name
            continue
        for key, value in el.attrib.items():
            space, _, local = key.rpartition("}")
            linked = local == "src" or local == "href" and "office:office" in key
            if local == "dirty" and space[1:] in WORD_NS:
                del el.attrib[key]
            elif linked and ADDRESS.match(value) and not value.lower().startswith("cid:"):  # cid: stays in the file
                el.set(key, "")
                notes.add("linked picture")
            elif preview and local == "href" and value and not value.lower().startswith(("#", "cid:")):
                el.set(key, "")


def _chunks(package) -> set:
    """Lower-cased names of the parts imported through altChunk."""
    found = set()
    for name in package.namelist():
        folder, mark, _ = name.rpartition("_rels/")
        if mark and name.lower().endswith(".rels"):
            for rel in _parse(package.read(name)):
                if rel.get("Type", "").lower().endswith("/afchunk"):
                    found.add(posixpath.normpath(posixpath.join("/", folder, rel.get("Target", ""))).lstrip("/").lower())
    return found


def safe_copy(src: Path, dst: Path, links: dict = None, fields: Fields = None) -> set:
    """Rebuild a .docx/.docm/.dotx/.dotm without whatever would make the application reach outside the file.
    Returns what was removed. Relative, file and UNC hyperlink targets become tokens (a PDF would resolve them against
    the temporary folder). With `links` (a copy that will be saved again) every target does; targets, and field codes in
    `fields`, are recorded to be restored."""
    notes, preview = set(), links is None
    links = {} if links is None else links
    fields = None if preview else fields or Fields()
    nowhere = "file:///z1-blocked/removed"
    if not zipfile.is_zipfile(src):
        raise ValueError(f"{src.name} is not a .docx package (old .doc, .rtf or damaged): it is not opened")
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zout:
        chunks = _chunks(zin)
        for item in zin.infolist():
            data = zin.read(item)
            lower = item.filename.lower()
            if lower in chunks:
                notes.add("imported chunk")
                continue
            markup = data.lstrip(b"\xef\xbb\xbf\xff\xfe\x00 \t\r\n").startswith(b"<")
            if markup or lower.endswith((".xml", ".rels")) and data:
                svg = lower.endswith(".svg")
                try:  # whatever its name: what cannot be read cannot be checked
                    root = _parse(data, doctype=svg, instructions=lower.startswith("customxml/"))
                except etree.XMLSyntaxError:
                    if not svg:
                        raise ValueError(f"{src.name}: unreadable XML (or nested too deep) in {item.filename}")
                    notes.add("unreadable SVG picture")
                    root = etree.Element("{http://www.w3.org/2000/svg}svg", width="1", height="1")
                dtd = root.getroottree().docinfo.internalDTD
                if svg and dtd is not None and list(dtd.iterentities()):
                    notes.add("unreadable SVG picture")  # without its DOCTYPE the entities would mean nothing
                    root = etree.Element("{http://www.w3.org/2000/svg}svg", width="1", height="1")
                if lower.endswith(".rels"):  # Word ignores the case of part names
                    for rel in list(root):
                        kind = rel.get("Type", "").rsplit("/", 1)[-1]
                        if kind.lower() == "afchunk":
                            root.remove(rel)
                            continue
                        if rel.get("TargetMode", "").lower() != "external":
                            continue
                        if kind == "hyperlink" and preview and WEB.match(rel.get("Target", "")):
                            continue  # clicking is the only thing Word does with it, and the preview PDF keeps it
                        if kind == "hyperlink":
                            token = f"https://z1-link.invalid/{len(links)}"
                            links[token] = rel.get("Target", "")
                            rel.set("Target", token)
                        elif kind == "attachedTemplate":
                            root.remove(rel)
                            notes.add("external template")
                        else:
                            rel.set("Target", nowhere)
                            notes.add(f"external {kind}")
                elif lower == "[content_types].xml":
                    for override in list(root):
                        if override.get("PartName", "").lstrip("/").lower() in chunks:
                            root.remove(override)
                else:
                    _clean_part(root, notes, fields)
                data = etree.tostring(root if svg else root.getroottree(), xml_declaration=True, encoding="UTF-8",
                                      standalone=True)  # an SVG: its root only, any DOCTYPE stays out
            zout.writestr(item, data)
    return notes


def link_targets(path: Path) -> Counter:
    """Every destination a reader can follow: links to outside, anchors and HYPERLINK fields. The TOC's own entries,
    which an update rebuilds, are left out."""
    found = Counter()
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    with zipfile.ZipFile(path) as package:
        parts = {n: etree.fromstring(package.read(n), parser) for n in package.namelist()
                 if n.lower().endswith((".xml", ".rels"))}
    for name, root in parts.items():
        folder, _, base = name.rpartition("/")
        rels = parts.get(f"{folder}/_rels/{base}.rels")
        outside = {} if rels is None else {r.get("Id"): r.get("Target", "") for r in rels
                                           if r.get("TargetMode", "").lower() == "external"}
        for el in root.iter():
            for key, value in el.attrib.items():
                if "/relationships}" in key and value in outside:
                    found[outside[value]] += 1
                elif key.rsplit("}", 1)[-1] == "href":
                    found[value] += 1
            kind = _name(el)
            if kind == "hyperlink" and _attr(el, "anchor") and not _attr(el, "anchor").startswith("_Toc"):
                found["#" + _attr(el, "anchor")] += 1
            code = "".join(t.text or "" for t in el.iter() if _name(t) == "instrText") if kind == "p" \
                else _attr(el, "instr") if kind == "fldSimple" else ""
            for match in re.finditer(r'HYPERLINK\s+(?!\\l\s+"?_Toc)((?:\\l\s+)?(?:"[^"]*"|\S+))', code):
                found["field " + match.group(1)] += 1
    return found


def authors(path: Path) -> set:
    """Every author name the package records (revisions, comments, people)."""
    found = set()
    with zipfile.ZipFile(path) as package:
        for name in package.namelist():
            if name.lower().endswith(".xml"):
                for el in _parse(package.read(name)).iter():
                    found |= {v for k, v in el.attrib.items() if k.rsplit("}", 1)[-1] == "author"}
    return found


def _properties(package) -> dict:
    """{kind: part name} of the document properties, wherever the writing program put them."""
    if "_rels/.rels" not in package.namelist():
        return {}
    kinds = {}
    for rel in _parse(package.read("_rels/.rels")):
        kind = rel.get("Type", "").rsplit("/", 1)[-1]
        if kind in ("core-properties", "extended-properties"):
            kinds[kind] = rel.get("Target", "").lstrip("/")
    return kinds


def _restore_fields(root, fields, used):
    """Put every field's own code back where Word saved the code it was shown."""
    def key(text):
        return " ".join(text.split())

    def take(code):
        queue = fields.saved.get(code)
        if not queue:
            return None
        used.add(code)
        return queue.pop(0) if len(queue) > 1 else queue[0]

    def text_of(record):
        return record.get("instr") or "".join(e.text or "" for el in record.get("runs") or record["elements"]
                                              for e in el.iter()
                                              if _name(e) in ("instrText", "delInstrText"))

    found, stack = [], []
    for el in root.iter():
        kind = _name(el)
        if kind == "fldSimple":
            found.append(el)
        elif kind == "fldChar":
            step = _attr(el, "fldCharType")
            if step == "begin":
                stack.append([el, [], True])
                continue
            if stack and stack[-1][2]:
                stack[-1][2] = False
                found.append(tuple(stack[-1][:2]))
            if stack and step == "end":
                stack.pop()
        elif kind in ("instrText", "delInstrText") and stack and stack[-1][2]:
            stack[-1][1].append(el)
    for field in found:
        simple = not isinstance(field, tuple)
        begin = field if simple else field[0]
        ns = begin.tag[1:].rpartition("}")[0]
        record = take(key(_attr(field, "instr") if simple else "".join(t.text or "" for t in field[1])))
        if record is None:
            continue
        if simple:
            field.set(f"{{{ns}}}instr", text_of(record))
        elif field[1] and "elements" in record:
            run = begin.getparent()
            for leaf in field[1]:
                leaf.getparent().getparent().remove(leaf.getparent())
            for el in reversed(record["elements"]):
                run.addnext(copy.deepcopy(el))
        elif field[1]:
            new = [copy.deepcopy(r) for r in record["runs"]] if "runs" in record else \
                [_new_run(ns, field[1][0].tag.rpartition("}")[2], text=record["instr"])]
            _replace_code(begin, field[1], new)
        if record["dirty"] is not None:
            begin.set(f"{{{ns}}}dirty", record["dirty"])


def restore_links(filled: Path, original: Path, links: dict, private: str, fields: Fields = None):
    """Put the original destinations, field codes (and document properties: Word signs them with the user's name) back
    into the file Word saved, and refuse it unless every link and field matches, no new author appears and nothing
    names the temporary folder."""
    used = set()
    with zipfile.ZipFile(original) as source:
        own = {kind: source.read(name) for kind, name in _properties(source).items() if name in source.namelist()}
    done = filled.with_name("restored.docx")
    with zipfile.ZipFile(filled) as zin, zipfile.ZipFile(done, "w", zipfile.ZIP_DEFLATED) as zout:
        properties = {name: kind for kind, name in _properties(zin).items()}
        for item in zin.infolist():
            data = zin.read(item)
            kind = properties.get(item.filename)
            if item.filename.lower().endswith(".rels"):
                root = _parse(data)
                for rel in root:
                    if rel.get("Target") in links:
                        rel.set("Target", links[rel.get("Target")])
                data = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
            elif fields and item.filename.startswith("word/") and item.filename.endswith(".xml"):
                root = _parse(data)
                _restore_fields(root, fields, used)
                data = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
                if PLACEHOLDER.encode() in data:
                    raise ValueError(f"Word changed a field in {item.filename} that had to stay as it was: nothing "
                                     "delivered. Leave the TOC to be updated in Word.")
            elif kind in own:
                data = own[kind]
            elif kind:
                root = _parse(data)
                for el in root:
                    if _name(el) in ("creator", "lastModifiedBy", "Company", "Manager"):
                        el.text = ""
                data = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
            if private.encode() in data:
                raise ValueError(f"Word wrote the temporary folder into {item.filename}: nothing delivered. "
                                 "Leave the TOC to be updated in Word.")
            zout.writestr(item, data)
    if fields and fields.required - used:
        raise ValueError(f"saving through Word would lose {len(fields.required - used)} field(s): nothing delivered. "
                         "Leave the TOC to be updated in Word.")
    before, after = link_targets(original), link_targets(done)
    if before != after:
        raise ValueError(f"saving through Word would change these links: {sorted((before - after) + (after - before))}. "
                         "Nothing delivered: leave the TOC to be updated in Word.")
    if form_fields(original) != form_fields(done):
        raise ValueError("saving through Word would change the form fields: nothing delivered. "
                         "Leave the TOC to be updated in Word.")
    new = authors(done) - authors(original)
    if new:
        raise ValueError(f"Word signed changes with a new author name ({len(new)}): nothing delivered. "
                         "Leave the TOC to be updated in Word.")
    done.replace(filled)


def form_fields(path: Path) -> Counter:
    """The settings of every classic form field (names, list entries, ticked, default)."""
    found = Counter()
    with zipfile.ZipFile(path) as package:
        for name in package.namelist():
            if name.lower().startswith("word/") and name.lower().endswith(".xml"):
                for el in _parse(package.read(name)).iter():
                    if _name(el) == "ffData":
                        found[tuple((_name(e), tuple(sorted((k.rsplit("}", 1)[-1], v) for k, v in e.attrib.items())))
                                    for e in el.iter())] += 1
    return found


def is_signed(path: Path) -> bool:
    with zipfile.ZipFile(path) as package:
        return any(n.lower().startswith("_xmlsignatures/") for n in package.namelist())


# ---------------------------------------------------------------- processes (Windows)

def _win():
    import ctypes
    from ctypes import wintypes as w

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateJobObjectW.restype = k.OpenProcess.restype = k.GetCurrentProcess.restype = w.HANDLE
    k.CreateJobObjectW.argtypes = [ctypes.c_void_p, w.LPCWSTR]
    k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
    k.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
    k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    k.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
    k.CloseHandle.argtypes = [w.HANDLE]
    return ctypes, w, k


class Job:
    """Windows job object: every process added dies when the job is closed, also if this script is killed."""

    def __init__(self):
        self.handle = None
        self.processes = []
        if os.name == "nt":
            _, _, k = _win()
            self.handle = k.CreateJobObjectW(None, None)
            self._limit(0x2000)  # KILL_ON_JOB_CLOSE

    def _limit(self, flags):
        ctypes, w, k = _win()

        class Basic(ctypes.Structure):
            _fields_ = [("t1", ctypes.c_int64), ("t2", ctypes.c_int64), ("LimitFlags", w.DWORD),
                        ("s1", ctypes.c_size_t), ("s2", ctypes.c_size_t), ("n", w.DWORD), ("a", ctypes.c_size_t),
                        ("p", w.DWORD), ("c", w.DWORD)]

        class Extended(ctypes.Structure):
            _fields_ = [("basic", Basic), ("io", ctypes.c_uint64 * 6), ("m", ctypes.c_size_t * 4)]

        info = Extended()
        info.basic.LimitFlags = flags
        k.SetInformationJobObject(self.handle, 9, ctypes.byref(info), ctypes.sizeof(info))

    def add(self, pid):
        if self.handle:
            _, _, k = _win()
            process = k.OpenProcess(0x0100 | 0x0001 | 0x00100000, False, pid)  # quota, terminate, synchronize
            if process:
                k.AssignProcessToJobObject(self.handle, process)
                self.processes.append(process)

    def close(self, spare=False, grace=0):
        """Close the job. `spare` leaves the processes running; `grace` waits that long for them to quit by themselves."""
        if not self.handle:
            return
        _, _, k = _win()
        if spare:
            self._limit(0)
        for process in self.processes:
            if not spare and grace:
                k.WaitForSingleObject(process, int(grace * 1000))
            k.CloseHandle(process)
        k.CloseHandle(self.handle)
        self.handle = None


def has_visible_window(pid) -> bool:
    """Our Word instance is invisible: a visible window means the user is now using it."""
    ctypes, w, _ = _win()
    user = ctypes.WinDLL("user32")
    found = []
    proto = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    user.IsWindowVisible.argtypes = [w.HWND]
    user.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
    user.GetClassNameW.argtypes = [w.HWND, w.LPWSTR, ctypes.c_int]

    def visit(hwnd, _):
        owner = w.DWORD()
        user.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        name = ctypes.create_unicode_buffer(32)
        user.GetClassNameW(hwnd, name, 32)
        if owner.value == pid and name.value == "OpusApp" and user.IsWindowVisible(hwnd):
            found.append(hwnd)
        return True

    user.EnumWindows(proto(visit), 0)
    return bool(found)


def word_processes() -> dict:
    """pid -> command line of the running WINWORD.EXE processes."""
    ctypes, w, k = _win()

    class Entry(ctypes.Structure):
        _fields_ = [("size", w.DWORD), ("usage", w.DWORD), ("pid", w.DWORD), ("heap", ctypes.c_size_t),
                    ("module", w.DWORD), ("threads", w.DWORD), ("parent", w.DWORD), ("priority", ctypes.c_long),
                    ("flags", w.DWORD), ("name", w.WCHAR * 260)]

    class Text(ctypes.Structure):
        _fields_ = [("length", w.USHORT), ("maximum", w.USHORT), ("buffer", ctypes.c_void_p)]

    k.CreateToolhelp32Snapshot.restype = w.HANDLE
    k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [w.HANDLE, ctypes.POINTER(Entry)]
    nt = ctypes.WinDLL("ntdll")
    nt.NtQueryInformationProcess.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.ULONG, ctypes.c_void_p]
    found, entry = {}, Entry()
    entry.size = ctypes.sizeof(entry)
    snapshot = k.CreateToolhelp32Snapshot(2, 0)
    more = k.Process32FirstW(snapshot, ctypes.byref(entry))
    while more:
        if entry.name.lower() == "winword.exe":
            line = ""
            process = k.OpenProcess(0x1000, False, entry.pid)  # query limited information
            if process:
                buffer = ctypes.create_string_buffer(65536)
                if nt.NtQueryInformationProcess(process, 60, buffer, len(buffer), None) == 0:  # command line
                    text = Text.from_buffer(buffer)
                    line = ctypes.wstring_at(text.buffer, text.length // 2)
                k.CloseHandle(process)
            found[entry.pid] = line
        more = k.Process32NextW(snapshot, ctypes.byref(entry))
    k.CloseHandle(snapshot)
    return found


def _started(pid):
    """When the process started (seconds since 1970), None when it is not running."""
    ctypes, w, k = _win()
    k.GetProcessTimes.argtypes = [w.HANDLE] + [ctypes.POINTER(w.FILETIME)] * 4
    k.GetExitCodeProcess.argtypes = [w.HANDLE, ctypes.POINTER(w.DWORD)]
    process = k.OpenProcess(0x1000, False, pid)
    if not process:
        return None
    times, code = [w.FILETIME() for _ in range(4)], w.DWORD()
    alive = k.GetProcessTimes(process, *map(ctypes.byref, times)) \
        and k.GetExitCodeProcess(process, ctypes.byref(code)) and code.value == 259
    k.CloseHandle(process)
    return (times[0].dwHighDateTime << 32 | times[0].dwLowDateTime) / 1e7 - 11644473600 if alive else None


def started_by_us(before: dict, now: dict) -> list:
    """New Word processes that COM automation launched (not one the user opened)."""
    return [pid for pid, line in now.items()
            if pid not in before and "/automation" in line.lower() and "-embedding" in line.lower()]


def low_integrity() -> bool:
    """True inside a low-integrity sandbox, where Word cannot be automated and hangs."""
    if os.name != "nt":
        return False
    ctypes, w, k = _win()
    adv = ctypes.WinDLL("advapi32", use_last_error=True)
    adv.OpenProcessToken.argtypes = [w.HANDLE, w.DWORD, ctypes.POINTER(w.HANDLE)]
    adv.GetTokenInformation.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD, ctypes.POINTER(w.DWORD)]
    adv.GetSidSubAuthorityCount.restype = ctypes.POINTER(ctypes.c_ubyte)
    adv.GetSidSubAuthorityCount.argtypes = [ctypes.c_void_p]
    adv.GetSidSubAuthority.restype = ctypes.POINTER(w.DWORD)
    adv.GetSidSubAuthority.argtypes = [ctypes.c_void_p, w.DWORD]
    token, size = w.HANDLE(), w.DWORD()
    if not adv.OpenProcessToken(k.GetCurrentProcess(), 0x0008, ctypes.byref(token)):
        return False
    buffer = ctypes.create_string_buffer(256)
    ok = adv.GetTokenInformation(token, 25, buffer, 256, ctypes.byref(size))  # TokenIntegrityLevel
    k.CloseHandle(token)
    if not ok:
        return False
    sid = ctypes.cast(buffer, ctypes.POINTER(ctypes.c_void_p))[0]
    count = adv.GetSidSubAuthorityCount(sid)[0]
    return adv.GetSidSubAuthority(sid, count - 1)[0] < 0x2000


# Paths arrive as environment variables: nothing is ever concatenated into the script. No option that Word keeps is
# changed: visibility, alerts and macro security apply to this instance only.
WORD_PS = r"""
$ErrorActionPreference = 'Stop'
$word = $null; $doc = $null
try {
    $word = New-Object -ComObject Word.Application
    $word.Visible = $false
    $word.DisplayAlerts = 0
    $word.AutomationSecurity = 3
    $probe = $word.Documents.Add()
    Add-Type -Namespace Z1 -Name Win -MemberDefinition '[DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(System.IntPtr h, out uint id);'
    $id = [uint32]0
    [void][Z1.Win]::GetWindowThreadProcessId([IntPtr]$probe.ActiveWindow.Hwnd, [ref]$id)
    Set-Content -LiteralPath $env:Z1_PID -Value $id
    $probe.Close([ref]0)
    # a dummy password makes protected files fail instead of prompting
    $doc = $word.Documents.Open($env:Z1_IN, $false, $true, $false, 'x')
    if ($env:Z1_DOCX) {
        foreach ($toc in $doc.TablesOfContents) { $toc.Update() }
        # only captions (12), page count (26) and page number (33): never fields that read other files
        foreach ($field in $doc.Fields) { if (@(12, 26, 33) -contains $field.Type) { [void]$field.Update() } }
        $doc.SaveAs2($env:Z1_DOCX, 16)
    } elseif ($env:Z1_MARKUP) {
        # item 7 = document with its tracked changes and comments
        $doc.ExportAsFixedFormat($env:Z1_PDF, 17, $false, 0, 0, 1, 1, 7)
    } else {
        $doc.ExportAsFixedFormat($env:Z1_PDF, 17)
    }
} finally {
    if ($doc) { try { $doc.Close([ref]0) } catch {} }
    if ($word) {
        $others = 0
        try { $others = $word.Documents.Count } catch {}
        # a document we did not open belongs to the user: show the window and leave everything to them
        if ($others) { try { $word.Visible = $true } catch {} } else { try { $word.Quit([ref]0) } catch {} }
        [void][Runtime.InteropServices.Marshal]::ReleaseComObject($word)
    }
}
exit 0
"""


def has_word() -> bool:
    if os.name != "nt" or os.environ.get("Z1_NO_WORD"):
        return False
    import winreg
    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"Word.Application\CLSID"))
        return True
    except OSError:
        return False


def word_run(src: Path, pdf: Path = None, docx: Path = None, timeout: int = TIMEOUT, revisions: bool = False):
    """Export `src` (already a safe copy) to PDF, or save it with fields filled, through a private Word instance."""
    with tempfile.TemporaryDirectory(prefix="z1-word-", ignore_cleanup_errors=True) as tmp:
        pid_file, errors = Path(tmp) / "pid", Path(tmp) / "err"
        env = dict(os.environ, Z1_IN=str(src), Z1_PDF=str(pdf or ""), Z1_DOCX=str(docx or ""), Z1_PID=str(pid_file),
                   Z1_MARKUP="1" if revisions else "")
        job, pid, late, stuck = Job(), 0, False, ""
        before = word_processes()
        # if this script is killed before Word reports its id, sweep_words() tells ours from the others with this
        (Path(tmp) / "before").write_text(json.dumps({"owner": os.getpid(), "started": _started(os.getpid()),
                                                      "at": time.time(), "words": list(before)}))
        try:
            with open(errors, "wb") as log:
                worker = subprocess.Popen([powershell(), "-NoProfile", "-NonInteractive", "-Command", WORD_PS],
                                          env=env, stdout=subprocess.DEVNULL, stderr=log, stdin=subprocess.DEVNULL)
                deadline = time.monotonic() + timeout
                while worker.poll() is None and not late:
                    if not pid and pid_file.exists():
                        with contextlib.suppress(OSError, ValueError):
                            pid = int(pid_file.read_text().strip())
                            job.add(pid)
                    late = time.monotonic() > deadline
                    time.sleep(0.05)
                if late:
                    worker.kill()
                    worker.wait()
                    if not pid:  # Word hung before reporting its id: find it by difference
                        new = started_by_us(before, word_processes())
                        if len(new) == 1:
                            pid = new[0]
                            job.add(pid)
                        elif new:
                            stuck = f"; hidden Word processes to check by hand: {new}"
        finally:
            mine = bool(pid) and has_visible_window(pid)
            job.close(spare=mine, grace=0 if late else 15)
        if late:
            raise RuntimeError(f"Word did not answer within {timeout} s on {src.name}"
                               + ("; its window is left open because it is in use" if mine else "") + stuck)
        if worker.returncode or not (pdf or docx).exists():
            message = errors.read_bytes().decode("oem" if os.name == "nt" else "utf-8", "replace")
            raise RuntimeError(f"Word could not process {src.name}: {message.strip()[:600]}")


def to_pdf(src: Path, outdir: Path, original: Path = None) -> Path:
    soffice = find_soffice(original)
    if soffice is None:
        raise RuntimeError("LibreOffice (soffice) not found")
    with tempfile.TemporaryDirectory(prefix="lo-profile-", ignore_cleanup_errors=True) as profile:
        cmd = [soffice, f"-env:UserInstallation={Path(profile).as_uri()}", "--headless", "--convert-to", "pdf",
               "--outdir", str(outdir), str(src)]  # private profile: no clash with a running LibreOffice
        job = Job()
        try:
            worker = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            job.add(worker.pid)
            worker.wait(timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            worker.kill()
            raise RuntimeError(f"LibreOffice did not finish within {TIMEOUT} s")
        finally:
            job.close()
    pdf = outdir / (src.stem + ".pdf")
    if not pdf.exists():
        raise RuntimeError("LibreOffice conversion failed")
    return pdf


# ---------------------------------------------------------------- previews

def sweep_words(window: float = 15):
    """Close the hidden Word left by a render that was killed while starting it. Only when there is no doubt: that
    render is gone, one single invisible automation Word was not running before it and started within `window` seconds
    of it. Otherwise nothing is closed."""
    for folder in Path(tempfile.gettempdir()).glob("z1-word-*"):
        with contextlib.suppress(OSError, ValueError, KeyError, TypeError):
            note = json.loads((folder / "before").read_text())
            if _started(note["owner"]) == note["started"]:
                continue  # still working
            new = [pid for pid in started_by_us(set(note["words"]), word_processes())
                   if 0 <= (_started(pid) or 0) - note["at"] <= window]
            if len(new) == 1 and not has_visible_window(new[0]):
                os.kill(new[0], signal.SIGTERM)
            shutil.rmtree(folder, ignore_errors=True)


def sweep_leftovers(older_than: float = 3600):
    """A killed render leaves its private copy of the document in %TEMP%: remove the old ones (and its Word)."""
    if os.name == "nt":
        sweep_words()
    for left in Path(tempfile.gettempdir()).glob("z1-docx-*"):
        with contextlib.suppress(OSError):
            if time.time() - left.stat().st_mtime > older_than:
                shutil.rmtree(left, ignore_errors=True)


def preview_folder(out: Path, stem: str) -> Path:
    """A new, empty or already-ours folder; old previews of the same file are removed from it."""
    if out.exists() and not (out / MARKER).exists() and (not out.is_dir() or any(out.iterdir())):
        sys.exit(f"{out} already exists and holds other files: choose a new folder with --out")
    out.mkdir(parents=True, exist_ok=True)
    (out / MARKER).touch()
    safe = glob.escape(stem)
    for pattern in (f"{safe}.pdf", f"{safe}-[0-9][0-9].png", f"{safe}-[0-9][0-9][0-9].png", f"{safe}-montage.png",
                    f"{safe}-montage-[0-9].png", f"{safe}-montage-[0-9][0-9].png"):
        for old in out.glob(pattern):
            old.unlink()
    return out


def to_pngs(pdf: Path, outdir: Path, dpi: int, pages: set) -> list:
    try:
        import pypdfium2 as pdfium
    except ImportError:
        sys.exit(f"PDF written to {pdf}; PNG pages need the pypdfium2 and pillow packages.")
    document = pdfium.PdfDocument(str(pdf))
    out = []
    for index in range(len(document)):
        if pages and index + 1 not in pages:
            continue
        path = outdir / f"{pdf.stem}-{index + 1:02d}.png"
        document[index].render(scale=dpi / 72).to_pil().save(path)
        out.append(path)
    document.close()
    return out


def montage(images: list, outdir: Path, name: str, per_sheet: int = 6) -> list:
    """Contact sheets of at most `per_sheet` pages, so each page stays large enough to read."""
    from PIL import Image
    sheets = []
    for n, start in enumerate(range(0, len(images), per_sheet)):
        tiles = [Image.open(p) for p in images[start:start + per_sheet]]
        cols = 3 if len(tiles) > 4 else 2 if len(tiles) > 1 else 1
        w, h = max(t.width for t in tiles), max(t.height for t in tiles)
        rows = -(-len(tiles) // cols)
        sheet = Image.new("RGB", (cols * w + (cols - 1) * 8, rows * h + (rows - 1) * 8), (120, 120, 120))
        for i, tile in enumerate(tiles):
            sheet.paste(tile, ((i % cols) * (w + 8), (i // cols) * (h + 8)))
            tile.close()
        path = outdir / (f"{name}-montage.png" if n == 0 else f"{name}-montage-{n + 1}.png")
        sheet.save(path)
        sheets.append(path)
    return sheets


# settings that follow w:trackRevisions in the schema order
AFTER_TRACKING = set(("doNotTrackMoves doNotTrackFormatting documentProtection autoFormatOverride styleLockTheme "
                      "styleLockQFSet defaultTabStop autoHyphenation consecutiveHyphenLimit hyphenationZone "
                      "doNotHyphenateCaps defaultTableStyle evenAndOddHeaders drawingGridHorizontalSpacing "
                      "drawingGridVerticalSpacing characterSpacingControl compat docVars rsids mathPr themeFontLang "
                      "clrSchemeMapping shapeDefaults decimalSymbol listSeparator").split())
# settings that follow w:updateFields
AFTER_UPDATING = set(("hdrShapeDefaults footnotePr endnotePr compat docVars rsids mathPr attachedSchema themeFontLang "
                      "clrSchemeMapping doNotIncludeSubdocsInStats doNotAutoCompressPictures forceUpgrade captions "
                      "readModeInkLockDown smartTagType schemaLibrary shapeDefaults doNotEmbedSmartTags decimalSymbol "
                      "listSeparator").split())


def update_toc(src: Path, target: Path, allow_signed: bool):
    """Write `target`, a copy of `src` with TOC, captions and page counts filled by Word."""
    if target == src or target.exists():
        sys.exit(f"{target} already exists: --update-toc writes a new copy, choose another name")
    if low_integrity():
        sys.exit(SANDBOX)
    if not has_word():
        sys.exit("Microsoft Word not available: keep the TOC field, call update_fields_on_open(doc) and tell the user "
                 "that the TOC fills in when the document is opened.")
    sweep_leftovers()
    with tempfile.TemporaryDirectory(prefix="z1-docx-", ignore_cleanup_errors=True) as tmp:
        copy_, filled = Path(tmp) / src.name, Path(tmp) / "filled.docx"
        links, fields = {}, Fields()
        notes = safe_copy(src, copy_, links, fields)
        if notes - {"external template"}:
            sys.exit(f"not updated: {src.name} holds {', '.join(sorted(notes))}, which a saved copy would lose. "
                     "Leave the TOC to be updated in Word.")
        if is_signed(src) and not allow_signed:
            sys.exit(f"{src.name} is digitally signed: a changed copy loses the signature (--allow-signed to accept)")
        word_run(copy_, docx=filled)
        from docx import Document
        from docx.oxml.ns import qn
        doc = Document(str(filled))
        settings = doc.settings.element
        before = Document(str(src)).settings.element
        # taken off the working copy: put back in their place in the sequence
        for name, following in (("updateFields", AFTER_UPDATING), ("trackRevisions", AFTER_TRACKING)):
            for flag in settings.findall(qn(f"w:{name}")):
                settings.remove(flag)
            flag = before.find(qn(f"w:{name}"))
            if flag is not None:
                later = next((c for c in settings if c.tag.rsplit("}", 1)[-1] in following), None)
                if later is None:
                    settings.append(flag)
                else:
                    later.addprevious(flag)
        doc.save(str(filled))
        restore_links(filled, src, links, Path(tmp).name, fields)
        with open(target, "xb") as out:
            out.write(filled.read_bytes())
    if notes:
        print("note: the copy no longer refers to the external template")
    print(f"docx: {target}")


SANDBOX = ("This script runs in a low-integrity sandbox, where Office cannot be started: use the app's document "
           "rendering tool, or run it again with the user's permission outside the sandbox.")


def render(src: Path, args):
    sandboxed = low_integrity()
    revisions = getattr(args, "revisions", False)
    word = args.engine != "libreoffice" and not sandboxed and has_word()
    soffice = args.engine != "word" and find_soffice(src) is not None
    if not word and not soffice:
        if sandboxed:
            sys.exit(SANDBOX)
        sys.exit("No renderer available (Microsoft Word or LibreOffice/soffice): the layout cannot be rendered. "
                 "Tell the user it was not checked visually.")
    out = (args.out or src.with_name(src.stem + "-render")).resolve()
    sweep_leftovers()
    with tempfile.TemporaryDirectory(prefix="z1-docx-", ignore_cleanup_errors=True) as tmp:
        copy, work = Path(tmp) / src.name, Path(tmp) / "pdf"
        work.mkdir()
        notes = safe_copy(src, copy)
        if notes:
            print(f"not loaded for safety: {', '.join(sorted(notes))} (the preview may differ there)")
        preview_folder(out, src.stem)
        made = work / (src.stem + ".pdf")
        if word:
            try:
                word_run(copy, pdf=made, revisions=revisions)
            except RuntimeError as error:
                if not soffice:
                    sys.exit(str(error))
                word = False
        if not word:
            if revisions:
                print("note: LibreOffice may show tracked changes differently from Word, or as accepted")
            made = to_pdf(copy, work, src)
        data = made.read_bytes()
        private = Path(tmp).name
        if private.encode() in data or private.encode("utf-16-be") in data:
            sys.exit("the PDF would hold the temporary folder's path (and the user name in it): nothing written")
        pdf = out / made.name
        shutil.move(made, pdf)
    print(f"rendered with: {'Microsoft Word' if word else 'LibreOffice'}")
    pages = {int(p) for p in args.pages.split(",") if p.strip()}
    images = to_pngs(pdf, out, args.dpi, pages)
    print(f"pdf: {pdf}")
    for image in images:
        print(f"png: {image}")
    if args.montage and images:
        for sheet in montage(images, out, src.stem):
            print(f"montage: {sheet}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", type=Path)
    ap.add_argument("--out", type=Path, default=None, help="preview folder, new or ours (default: <name>-render)")
    ap.add_argument("--dpi", type=int, default=80)
    ap.add_argument("--pages", default="", help="comma-separated 1-based pages (default: all)")
    ap.add_argument("--montage", action="store_true", help="also write contact sheets, 6 pages each")
    ap.add_argument("--revisions", action="store_true", help="show tracked changes and comments")
    ap.add_argument("--engine", choices=["auto", "word", "libreoffice"], default="auto")
    ap.add_argument("--update-toc", type=Path, metavar="OUT.docx", help="save a new copy with TOC filled (Word)")
    ap.add_argument("--allow-signed", action="store_true", help="accept that a signed file loses its signature")
    args = ap.parse_args()
    src = args.file.resolve()
    if not src.is_file():
        sys.exit(f"file not found: {src} (rendering needs an existing file and Word or LibreOffice)")
    try:
        if args.update_toc:
            update_toc(src, args.update_toc.resolve(), args.allow_signed)
        else:
            render(src, args)
    except (RuntimeError, ValueError, OSError) as error:
        sys.exit(str(error))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # Windows console code page would mangle accents
    main()
