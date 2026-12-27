"""The package filter of excel.py, render.py and recalc.py: what Excel or LibreOffice is allowed to open.

Every part must be of a known content type and every XML part must be readable (UTF-8, or UTF-16 with BOM): what
cannot be read or recognised is refused, never skipped. Formulas are read as Office reads them (the whole text of the
element), and any address outside plain text and clickable hyperlinks is refused.
"""
import codecs
import posixpath
import re
import zipfile
from pathlib import Path
from urllib.parse import unquote
from xml.etree import ElementTree
from xml.sax.saxutils import quoteattr

from refs import ONLINE, Refused, outside_call

OLE = b"\xd0\xcf\x11\xe0"  # encrypted (or pre-2007) Office file

_OOXML = "application/vnd.openxmlformats-officedocument."
_PACKAGE = "application/vnd.openxmlformats-package."
_SHEET = _OOXML + "spreadsheetml."
_SS, _MS, _EX = _SHEET, "application/vnd.ms-office.", "application/vnd.ms-excel."
_DS = _PACKAGE + "digital-signature-"
_EMBEDDED = [_OOXML + n for n in ("oleObject", "spreadsheetml.sheet", "wordprocessingml.document",
                                  "presentationml.presentation")] + [
    "application/msword", "application/vnd.ms-excel", "application/vnd.ms-powerpoint", "application/pdf",
    "application/octet-stream", _EX + "sheet.macroEnabled.12", _EX + "sheet.binary.macroEnabled.12",
    "application/vnd.ms-word.document.macroEnabled.12"]
# {last word of the relationship type: content types a part reached that way may declare}; "image/" = any image
REL = {k.lower(): [t.lower() for t in v] for k, v in {
    "officeDocument": [_SS + "sheet.main+xml", _SS + "template.main+xml"]
    + [_EX + n + ".macroEnabled.main+xml" for n in ("sheet", "template", "addin")],
    **{n: [_SS + n + "+xml"] for n in (
        "worksheet", "chartsheet", "dialogsheet", "sharedStrings", "styles", "table", "tableSingleCells", "comments",
        "pivotTable", "pivotCacheDefinition", "pivotCacheRecords", "calcChain", "externalLink", "sheetMetadata",
        "volatileDependencies", "revisionHeaders", "revisionLog", "userNames", "connections", "queryTable")},
    **{n: [_OOXML + n + "+xml"] for n in ("theme", "themeOverride", "drawing")},
    "usernames": [_SS + "userNames+xml"],
    "chart": [_OOXML + "drawingml.chart+xml"], "chartUserShapes": [_OOXML + "drawingml.chartshapes+xml"],
    "chartEx": [_MS + "chartex+xml"], "chartStyle": [_MS + "chartstyle+xml"],
    "chartColorStyle": [_MS + "chartcolorstyle+xml"],
    "diagramData": [_OOXML + "drawingml.diagramData+xml"], "diagramLayout": [_OOXML + "drawingml.diagramLayout+xml"],
    "diagramQuickStyle": [_OOXML + "drawingml.diagramStyle+xml"],
    "diagramColors": [_OOXML + "drawingml.diagramColors+xml"], "diagramDrawing": [_MS + "drawingml.diagramDrawing+xml"],
    "vmlDrawing": [_OOXML + "vmlDrawing"],
    "threadedComment": [_EX + "threadedcomments+xml"], "person": [_EX + "person+xml"],
    "slicer": [_EX + "slicer+xml"], "slicerCache": [_EX + "slicerCache+xml"], "timeline": [_EX + "Timeline+xml"],
    "timelineCacheDefinition": [_EX + "TimelineCache+xml"], "namedSheetView": [_EX + "namedsheetviews+xml"],
    "rdRichValue": [_EX + "rdrichvalue+xml"], "rdRichValueStructure": [_EX + "rdrichvaluestructure+xml"],
    "rdRichValueTypes": [_EX + "rdrichvaluetypes+xml"], "rdArray": [_EX + "rdarray+xml"],
    "richValueRel": [_EX + "richvaluerel+xml"], "FeaturePropertyBag": [_EX + "featurepropertybag+xml"],
    "documenttasks": [_EX + "documenttasks+xml"], "classificationlabels": [_MS + "classificationlabels+xml"],
    "core-properties": [_PACKAGE + "core-properties+xml"],
    "extended-properties": [_OOXML + "extended-properties+xml"],
    "custom-properties": [_OOXML + "custom-properties+xml"],
    "customXml": ["application/xml", "application/inkml+xml"],
    "customXmlProps": [_OOXML + "customXmlProperties+xml"],
    "extensibility": ["application/xml"], "userCustomization": ["application/xml"], "xmlMaps": ["application/xml"],
    "control": [_MS + "activeX+xml"], "activeXControlBinary": [_MS + "activeX"],
    "ctrlProp": [_EX + "controlproperties+xml"],
    "oleObject": _EMBEDDED, "package": _EMBEDDED,
    "printerSettings": [_OOXML + "spreadsheetml.printerSettings"],
    "customProperty": [_OOXML + "spreadsheetml.customProperty"],
    "workbookmetadata": ["application/binary"],  # Google Sheets exports
    "vbaProject": [_MS + "vbaProject"],
    **{n: [_MS + "vbaProjectSignature", _MS + "vbaProjectSignatureAgile", _MS + "vbaProjectSignatureV3"]
       for n in ("vbaProjectSignature", "vbaProjectSignatureAgile", "vbaProjectSignatureV3")},
    "image": ["image/"], "hdphoto": ["image/"], "thumbnail": ["image/"], "model3d": ["model/gltf-binary"],
    "origin": [_PACKAGE + "digital-signature-origin"], "signature": [_DS + "xmlsignature+xml"],
    "certificate": [_DS + "certificate"],
}.items()}
# web add-in panes: left out of the copy that is opened; a saved copy would lose them, so writing is refused
STRIP = {_MS + "webextension+xml", _MS + "webextensiontaskpanes+xml"}
# an XML map (e.g. the schema of the Italian e-invoice): left out of a preview copy, kept as it is when saving
XML_MAP = {"xmlmaps", "tablesinglecells"}
PROPERTIES = {"core-properties", "extended-properties", "custom-properties"}

FORMULA_TAGS = {"f", "formula", "formula1", "formula2", "definedName", "calculatedColumnFormula", "totalsRowFormula",
                "FmlaLink", "FmlaRange", "FmlaMacro", "FmlaPict", "FmlaGroup", "FmlaTxbx"}
FORMULA_ATTRS = {"formula", "refersto", "textlink", "cellrange", "fmlarange", "fmlalink", "fmlamacro", "fmlagroup",
                 "fmlatxbx", "linkedcell", "listfillrange"}
DATA_TAGS = {"ddeLink", "oleLink", "connection", "connections", "webPr", "dbPr", "queryTable", "webPublishItem"}
# places that only hold text a person reads: an address there is just text
TEXT_TAGS = {"t", "v", "author", "oddHeader", "oddFooter", "evenHeader", "evenFooter", "firstHeader", "firstFooter"}
TEXT_ATTRS = {"prompt", "error", "prompttitle", "errortitle", "name", "title", "descr", "tooltip", "display",
              "caption", "formatcode", "text", "comment"}
CLICKABLE = {"hyperlink", "hlinkClick", "hlinkHover"}
ADDRESS = re.compile(r"[a-z][a-z0-9+.-]*://|\b(?:https?|ftp|file|smb|ms-[a-z]+):|^\s*[\\/]{2}|\\\\[\w.?@-]+\\", re.I)
NAMESPACES = ("http://schemas.openxmlformats.org/", "http://schemas.microsoft.com/", "http://purl.oclc.org/",
              "http://purl.org/", "http://www.w3.org/")


OUTSIDE = re.compile(r"(?<![\w.])(?:_xl\w+\.)*(?:" + "|".join(map(re.escape, sorted(ONLINE))) + r")\(", re.I)


def local(tag):
    return tag.rsplit("}", 1)[-1]


def read_xml(data, vml=False):
    """The root of an XML part, or ValueError when it is not plain UTF-8 / UTF-16-with-BOM XML."""
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        text = data.decode("utf-16")
    else:
        text = data.decode("utf-8-sig")
    declared = re.match(r"""\s*<\?xml[^>]*?encoding\s*=\s*["']([^"']+)""", text)
    if declared and declared.group(1).lower() not in ("utf-8", "utf-16", "us-ascii", "ascii"):
        raise ValueError("unexpected encoding")
    if "<!DOCTYPE" in text or "\0" in text or not text.lstrip().startswith("<"):
        raise ValueError("not plain XML")
    text = re.sub(r"^\s*<\?xml.*?\?>", "", text, flags=re.S)
    if vml:  # Excel writes <br> without closing it in some VML text boxes: the one repair allowed
        text = re.sub(r"<br\s*>", "<br/>", text)
    try:
        return ElementTree.fromstring(text.encode("utf-8"))
    except (ElementTree.ParseError, LookupError) as error:
        raise ValueError(str(error))


def content_types(z):
    """{part name: declared content type}; "" for a part without one."""
    by_name, by_ext = {}, {}
    for name in z.namelist():
        if name.lower() == "[content_types].xml":
            for node in read_xml(z.read(name)):
                if local(node.tag) == "Override":
                    by_name[node.get("PartName", "").lstrip("/").lower()] = node.get("ContentType", "")
                else:
                    by_ext[node.get("Extension", "").lower()] = node.get("ContentType", "")
    return {n: by_name.get(n.lower()) or by_ext.get(n.rsplit(".", 1)[-1].lower(), "") for n in z.namelist()}


def is_image(data):
    """A picture or font told by its first bytes."""
    return data.startswith((b"\x89PNG", b"\xff\xd8\xff", b"GIF8", b"BM", b"II*\0", b"MM\0*", b"II\xbc", b"\0\0\1\0",
                            b"\xd7\xcd\xc6\x9a", b"\1\0\t\0", b"\2\0\t\0", b"\x1f\x8b", b"wOF", b"\0\1\0\0", b"OTTO")) \
        or (data.startswith(b"\1\0\0\0") and data[40:44] == b" EMF") or data[8:12] == b"WEBP"


def looks_xml(data):
    return data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE, codecs.BOM_UTF32_BE, b"<\0", b"\0<", b"\0\0",
                            b"Lo\xa7\x94")) or data.removeprefix(codecs.BOM_UTF8).lstrip().startswith(b"<")


def rels_of(part):
    folder, name = posixpath.split(part)
    return posixpath.join(folder, "_rels", name + ".rels")


def walk(z, types):
    """The parts reached by relationships from the root: ({name: {(relationship, from the root)}}, {rels part: root},
    problems). A part nothing reaches is not part of the workbook."""
    names = {n.lower(): n for n in z.namelist()}
    reached, links, found = {}, {}, []
    queue = [""]
    for source in queue:
        rels = names.get(rels_of(source).lower())
        if not rels:
            continue
        try:
            links[rels] = root = read_xml(z.read(rels))
        except (ValueError, UnicodeError):
            found.append(f"{rels}, which cannot be read")
            continue
        for rel in root:
            target = rel.get("Target", "")
            if rel.get("TargetMode", "").lower() == "external":
                continue
            if ADDRESS.search(target):
                found.append(f"{rels}: an address as an internal part ({target[:60]})")
            target = rel_target(rels, target)
            name = names.get(target.lower()) or names.get(unquote(target).lower())
            if not name:
                continue
            if name.lower().endswith(".rels") or name.lower() == "[content_types].xml":
                found.append(f"{rels}: a link to {name}")
                continue
            if name not in reached:
                reached[name] = set()
                if types.get(name, "").lower() not in STRIP:
                    queue.append(name)
            reached[name].add((rel.get("Type", "").rsplit("/", 1)[-1].lower(), source == ""))
    return reached, links, found


def rel_target(rels_part, target):
    folder = posixpath.dirname(posixpath.dirname(rels_part))
    return posixpath.normpath(target.lstrip("/") if target.startswith("/") else posixpath.join(folder, target))


def relationships(z, part):
    """{rId: (type's last word, target part)} of a part."""
    folder, name = posixpath.split(part)
    file = posixpath.join(folder, "_rels", name + ".rels")
    if file not in z.namelist():
        return {}
    return {r.get("Id"): (r.get("Type", "").rsplit("/", 1)[-1], rel_target(file, r.get("Target", "")))
            for r in read_xml(z.read(file)) if r.get("TargetMode", "").lower() != "external"}


def sheet_parts(z):
    """{sheet name: part name}."""
    try:
        targets = relationships(z, "xl/workbook.xml")
        book = read_xml(z.read("xl/workbook.xml"))
    except (KeyError, ValueError):
        return {}
    out = {}
    for node in book.iter():
        if local(node.tag) == "sheet":
            rid = next((v for k, v in node.attrib.items() if local(k) == "id"), None)
            if rid in targets:
                out[node.get("name")] = targets[rid][1]
    return out


def _bad_value(text):
    """An address or an online function in a value that is not a formula element."""
    if ADDRESS.search(text) and not text.startswith(NAMESPACES):
        return "an address: " + text[:60]
    if OUTSIDE.search(text) or "_xleta." in text.lower():
        return "a function that reaches outside: " + text[:60]
    return None


def _check_part(name, root, kind, names, where):
    """What in one XML part would reach outside."""
    found, cell = [], ""
    vml = "vmldrawing" in kind
    text_tags = TEXT_TAGS | {"text"} if "threadedcomments" in kind else TEXT_TAGS
    pivot = "pivot" in kind
    stack = [(root, False)]
    while stack:
        node, clickable = stack.pop()
        tag = local(node.tag)
        if tag == "c" and node.get("r"):
            cell = node.get("r")
        if tag in DATA_TAGS:
            found.append(f"data connection, DDE link or publish item ({tag} in {name})")
        if tag == "oleObject" and node.get("link"):
            found.append(f"a linked object ({name})")
        clickable = clickable or tag in CLICKABLE
        children = list(node)
        if tag in FORMULA_TAGS and not (vml and tag in ("f", "formulas", "formula")):
            # x14 keeps the formula in <xm:f> inside <formula1>; anything else inside a formula is not Excel's
            if children and (tag == "f" or any(local(c.tag) != "f" for c in children) or (node.text or "").strip()):
                found.append(f"a formula with foreign elements inside ({where or name} {cell})")
        if tag in FORMULA_TAGS:
            text = "".join(node.itertext())
            if text and (call := outside_call(text, names)):
                at = f"{where}!{cell}" if where else f"{node.get('name') or cell or tag} in {name}"
                found.append(f"{at} ({call})")
        elif node.text and tag not in text_tags and (bad := _bad_value(node.text)):
            found.append(f"{name}: {bad}")
        for child in children:
            if child.tail and child.tail.strip() and tag not in text_tags and (bad := _bad_value(child.tail)):
                found.append(f"{name}: {bad}")
        for key, value in node.attrib.items():
            attr = local(key).lower()
            if attr in FORMULA_ATTRS or (tag == "cfvo" and attr == "val"):
                if value and (call := outside_call(value, names)):
                    found.append(f"{name}: {attr} ({call})")
            elif vml:  # a drawing loads addresses from many attributes: none may hold one
                if (ADDRESS.search(value) and not value.startswith(NAMESPACES)) \
                        or re.search(r"url\(\s*['\"]?\s*(?:[a-z][a-z0-9+.-]+:|[\\/]{2})", value, re.I):
                    found.append(f"a drawing that loads {value[:60]} ({name})")
            elif clickable or attr in TEXT_ATTRS or (pivot and attr == "v") \
                    or (tag in ("filter", "customFilter") and attr == "val") or (tag == "absPath" and attr == "url"):
                continue
            elif bad := _bad_value(value):
                found.append(f"{name}: {bad}")
        stack.extend((c, clickable) for c in reversed(children))
    return found


def scan_package(z, editing=False):
    """([what would reach outside or cannot be checked], {rels part: root}, {part to keep: content type},
    web panes left out)."""
    names_list = z.namelist()
    if len({n.lower() for n in names_list}) != len(names_list) or any("\\" in n for n in names_list):
        return ["a package with repeated or odd part names"], {}, {}, set()
    try:
        types = content_types(z)
    except ValueError:
        return ["a content type list that cannot be read"], {}, {}, set()
    reached, links, found = walk(z, types)
    roots, keep, strip = [], {}, set()
    for name, how in reached.items():
        declared = types.get(name, "")
        kind, rels = declared.lower(), {r for r, _ in how}
        if kind in STRIP or (not editing and rels <= XML_MAP and kind in (t for r in rels for t in REL[r])):
            strip.add(name)
            continue
        if "macrosheet" in kind or any("macrosheet" in r for r in rels):
            found.append(f"old-style macro sheet {name}")
            continue
        if wrong := [r for r in rels if not any(kind == t or (t == "image/" and kind.startswith(t))
                                                for t in REL.get(r, ()))]:
            found.append(f"a part whose kind does not match its link, or unknown ({name}: {wrong[0]} declared "
                         f"{declared or 'without content type'})")
            continue
        keep[name] = declared
        data = z.read(name)
        xml_kind = kind.endswith("+xml") or kind == "application/xml" or "vmldrawing" in kind
        if not xml_kind and (is_image(data) or not looks_xml(data)):
            if kind.startswith("image/") and not is_image(data):
                found.append(f"a picture that is not one ({name})")
            continue
        try:
            root = read_xml(data, vml="vmldrawing" in kind)
        except (ValueError, UnicodeError):
            found.append(f"{name}, which cannot be read")
            continue
        roots.append((name, root, kind))
    names = _lambda_names([n for _, root, _ in roots for n in root.iter() if local(n.tag) == "definedName"])
    sheets = {part: title for title, part in sheet_parts(z).items()}
    for name, root, kind in roots:
        # document properties and custom XML data are never acted upon by Excel
        how = reached[name]
        if all(r in PROPERTIES and from_root for r, from_root in how) \
                or {r for r, _ in how} <= {"customxml", "customxmlprops"}:
            continue
        if "xmlmaps" in {r for r, _ in how}:  # its addresses are namespace names; what would load data is not
            for node in root.iter():
                if local(node.tag) == "DataBinding" or any(
                        local(k).lower().endswith(("schemalocation", "schemaref")) and ADDRESS.search(v)
                        for k, v in node.attrib.items()):
                    found.append(f"an XML map bound to data or to a remote schema ({name})")
            continue
        found += _check_part(name, root, kind, names, sheets.get(name))
    return found, links, keep, strip


def _lambda_names(nodes):
    """Names that may be called like a function: a LAMBDA, or another name for one. Any other name that looks like a
    function must not excuse it."""
    formulas = {n.get("name", "").lower(): "".join(n.itertext()).strip().lstrip("=") for n in nodes}
    found = set()
    while True:
        more = {name for name, f in formulas.items() if name not in found
                and (re.match(r"(?:_xlfn\.)?LAMBDA\s*\(", f, re.I) or f.lower() in found)}
        if not more:
            return found
        found |= more


def _xml_bytes(root, namespace):
    ElementTree.register_namespace("", namespace)
    return ElementTree.tostring(root, xml_declaration=True, encoding="UTF-8")


def safe_copy(source, folder, editing=False):
    """Copy the workbook for Excel/LibreOffice to open: outside links point nowhere, web panes are left out. Raises
    Refused for what would execute something outside or cannot be checked, and (when the result is saved) for files
    that the copy would change."""
    source, target = Path(source), Path(folder) / Path(source).name
    with open(source, "rb") as fh:
        head = fh.read(4)
    if head == OLE:
        raise Refused(f"{source.name} needs a password (or is an old .xls): save it without protection, as .xlsx")
    if not zipfile.is_zipfile(source):
        raise Refused(f"{source.name} is not an .xlsx/.xlsm package, so it cannot be checked before opening it")
    with zipfile.ZipFile(source) as z:
        try:
            unsafe, links, keep, strip = scan_package(z, editing)
        except (zipfile.BadZipFile, RuntimeError, NotImplementedError, ValueError) as error:
            raise Refused(f"{source.name} cannot be checked ({error})")
        if unsafe:
            raise Refused("refused, not opened: these could reach outside the workbook (functions outside the known "
                          "local ones count too): " + ", ".join(unsafe[:10]))
        panes = {s for s in strip if content_types(z)[s].lower() in STRIP}
        if editing and strip:
            raise Refused("the file has web add-in panes, which a saved copy would lose: remove them in Excel first")
        gone = {s.lower() for s in strip}
        maps = bool(strip - panes)
        nowhere = (Path(folder) / "missing-link").resolve().as_uri()
        cut = []
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as out:
            # the content type list is written anew, from what was checked
            overrides = "".join(f"<Override PartName={quoteattr('/' + n)} ContentType={quoteattr(t)}/>"
                                for n, t in keep.items())
            out.writestr("[Content_Types].xml", (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Types xmlns="http://schemas.openxmlformats.'
                'org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-'
                f'package.relationships+xml"/>{overrides}</Types>').encode("utf-8"))
            for info in z.infolist():
                name = info.filename
                if name in links:
                    owner = re.sub(r"_rels/|\.rels$", "", name)
                    if owner.lower() in gone:
                        continue
                    data, changed = z.read(name), False
                    for rel in list(links[name]):
                        if rel.get("TargetMode", "").lower() == "external":
                            if not rel.get("Type", "").endswith("/hyperlink"):
                                rel.set("Target", nowhere)
                                cut.append(name)
                                changed = True
                        elif rel_target(name, rel.get("Target", "")).lower() in gone:
                            links[name].remove(rel)
                            changed = True
                    if changed:
                        data = _xml_bytes(links[name], "http://schemas.openxmlformats.org/package/2006/relationships")
                elif name in keep:
                    data = z.read(name)
                    if keep[name].lower().endswith("main+xml"):  # the folder Excel notes down when it saves
                        data = re.sub(rb"<(?:\w+:)?absPath\b[^>]*/>", b"", data)
                    if maps and keep[name].lower().endswith("table+xml"):  # the columns mapped to the removed map
                        data = re.sub(rb"<(?:\w+:)?xmlColumnPr\b[^>]*?(?:/>|>.*?</(?:\w+:)?xmlColumnPr>)", b"", data,
                                      flags=re.S)
                        data = re.sub(rb"""\s(?:tableType=["']xml["']|connectionId=["']\d+["'])""", b"", data)
                else:
                    continue
                out.writestr(info, data)
    if cut and editing:
        raise Refused("the file links to other files or pictures outside it: saving a copy would break those links. "
                      "Remove or embed them in Excel first")
    if cut:
        print("note: links to other files were cut in the temporary copy: formulas that use them may show errors "
              "here that the file does not have")
    if strip:
        print("note: web add-in panes or XML maps were left out of the temporary copy")
    return target


def has_threaded_comments(path):
    with open(path, "rb") as fh:
        if fh.read(2) != b"PK":
            return False
    with zipfile.ZipFile(path) as z:
        return any(n.startswith("xl/threadedComments/") for n in z.namelist())


def signed(path):
    with open(path, "rb") as fh:
        if fh.read(2) != b"PK":
            return False
    with zipfile.ZipFile(path) as z:
        return any(n.startswith("_xmlsignatures/") for n in z.namelist())


def extras(path):
    """What Excel's object model does not tell quickly, read from a file that passed the filter: list validations
    {sheet: [formula]}, pivot sources [(name, sheet, ref or None)], sparkline sources {sheet: [formula]}."""
    validations, sparklines, pivots = {}, {}, []
    with zipfile.ZipFile(path) as z:
        for sheet, part in sheet_parts(z).items():
            if part not in z.namelist():
                continue
            for node in read_xml(z.read(part)).iter():
                tag = local(node.tag)
                if tag in ("formula1", "formula2"):
                    validations.setdefault(sheet, []).append("=" + "".join(node.itertext()))
                elif tag == "sparkline":
                    sparklines.setdefault(sheet, []).extend(
                        "=" + "".join(c.itertext()) for c in node if local(c.tag) == "f")
        for name in z.namelist():
            if re.match(r"xl/pivotCache/pivotCacheDefinition\d*\.xml$", name):
                for node in read_xml(z.read(name)).iter():
                    if local(node.tag) == "worksheetSource":
                        pivots.append((node.get("name") or posixpath.basename(name), node.get("sheet"),
                                       node.get("ref")))
    return {"validations": validations, "sparklines": sparklines, "pivots": pivots}
