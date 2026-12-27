#!/usr/bin/env python3
"""Tracked changes without Office.

  python revisions.py accept IN.docx OUT.docx        clean copy with every change accepted
  python revisions.py reject IN.docx OUT.docx        clean copy as it was before the changes
  python revisions.py verify ORIGINAL.docx NEW.docx  list what was changed without tracking it (exit 1 if anything)

accept/reject cover insertions, deletions, moves, formatting changes, paragraph marks and table rows, in every part.
A revision type they do not handle (cell insertion/deletion/merge and others) makes them refuse and name it.
verify undoes only the revisions that NEW added and then compares the whole XML of every part and the bytes of every
other file, so revisions that were already there must be unchanged. Ignored: revision-session ids, spell-check and
page-break hints, view settings, document statistics, the thumbnail; comments may be added, not changed or removed.
Strict OOXML files are refused.
"""
import argparse
import copy
import difflib
import os
import posixpath
import sys
import zipfile
from collections import Counter

from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
PARSER = etree.XMLParser(resolve_entities=False, no_network=True)
WRAPPERS = ("ins", "del", "moveFrom", "moveTo")
PROPERTIES = ("rPr", "pPr", "sectPr", "tblPr", "trPr", "tcPr", "tblGrid", "tblPrEx")
RANGES = ("moveFromRangeStart", "moveFromRangeEnd", "moveToRangeStart", "moveToRangeEnd")
UNSUPPORTED = ("cellIns", "cellDel", "cellMerge", "numberingChange", "conflictIns", "conflictDel")


def w(tag):
    return f"{{{W}}}{tag}"


def local(el):
    return el.tag.rsplit("}", 1)[-1] if isinstance(el.tag, str) else ""


STRICT = "http://purl.oclc.org/ooxml/"
W14 = "http://schemas.microsoft.com/office/word/2010/wordml"
W15 = "http://schemas.microsoft.com/office/word/2012/wordml"


def read_xml(data):
    """The tree of an XML part (whatever its name), None for anything else."""
    if not data.lstrip(b"\xef\xbb\xbf\xff\xfe\x00 \t\r\n").startswith(b"<"):
        return None
    try:
        return etree.fromstring(data, PARSER)
    except etree.XMLSyntaxError:
        return None


def load(path):
    """{part name: (bytes, tree or None)} of a transitional Word package; raises when it cannot be handled."""
    with zipfile.ZipFile(path) as package:
        names = package.namelist()
        if len(set(n.lower() for n in names)) != len(names):
            raise ValueError(f"{path}: two parts with the same name")
        parts = {n: (data := package.read(n), read_xml(data)) for n in names if not n.endswith("/")}
    for name, (_, root) in parts.items():
        if root is not None and any(u.startswith(STRICT) for u in root.nsmap.values()):
            raise ValueError(f"{path}: Strict Open XML is not handled ({name}): save it as a normal .docx in Word")
    main = next((t for t, kind in relations(parts, "").values() if kind.endswith("/officeDocument")), None)
    root = parts.get(main, (b"", None))[1]
    if root is None or root.tag != w("document"):
        raise ValueError(f"{path}: no Word main document found")
    return parts


def relations(parts, source):
    """{Id: (target part or URL, type)} of one part ("" = the package)."""
    folder, name = posixpath.split(source)
    wanted = posixpath.join(folder, "_rels", name + ".rels").lower()
    root = next((root for n, (_, root) in parts.items() if n.lower() == wanted), None)
    out = {}
    for rel in root if root is not None else ():
        target = rel.get("Target", "")
        if rel.get("TargetMode", "").lower() != "external":
            target = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join(folder, target))
        out[rel.get("Id")] = (target, rel.get("Type", ""))
    return out


def unsupported(root):
    found = set()
    for el in root.iter():
        name = local(el)
        if name in UNSUPPORTED or name.startswith("customXml") and "Range" in name:
            found.add(name)
        elif name.endswith("Change") and name[:-6] not in PROPERTIES:
            found.add(name)
        elif name in WRAPPERS and el.tag == w(name):
            parent = el.getparent()
            if local(parent) == "rPr" and local(parent.getparent()) != "pPr":
                found.add(f"{name} inside {local(parent.getparent())}")
    return found


def _drop(el):
    el.getparent().remove(el)


def _unwrap(el):
    for child in list(el):
        el.addprevious(child)
    _drop(el)


def resolve(root, accept, only=lambda el: True):
    """Accept or reject the revisions of one XML tree for which only(element) is true."""
    gone = ("del", "moveFrom") if accept else ("ins", "moveTo")
    marks, rows = [], []
    chosen = [el for el in root.iter(*[w(n) for n in WRAPPERS]) if only(el)]
    for el in chosen:
        parent = el.getparent()
        if local(parent) == "rPr":  # paragraph mark
            if local(el) in gone:
                marks.append(parent.getparent().getparent())
            _drop(el)
        elif local(parent) == "trPr":
            if local(el) in gone:
                rows.append(parent.getparent())
            _drop(el)
    inline = [el for el in chosen if el.getparent() is not None and local(el.getparent()) not in ("rPr", "trPr")]
    for el in reversed(inline):  # inner before outer
        if not accept and local(el) not in gone:
            for old, new in (("delText", "t"), ("delInstrText", "instrText")):
                for text in el.iter(w(old)):
                    text.tag = w(new)
        if local(el) in gone:
            _drop(el)
        else:
            _unwrap(el)
    for el in [r for r in root.iter(*[w(n) for n in RANGES]) if only(r)]:
        _drop(el)
    for kind in PROPERTIES:
        for change in [c for c in root.iter(w(kind + "Change")) if only(c)]:
            current = change.getparent()
            _drop(change)
            if accept:
                continue
            old = change.find(w(kind))
            if kind == "tblGrid" and old is None:
                old = change
            # what a property change does not record stays as it is
            keep = {"pPr": ("rPr", "sectPr"), "sectPr": ("headerReference", "footerReference")}.get(kind, ())
            kept = [c for c in current if local(c) in keep]
            for child in list(current):
                current.remove(child)
            restored = list(old) if old is not None else []
            if kind == "sectPr":
                current.extend(kept + restored)
            else:
                current.extend(restored + kept)
    for paragraph in marks:
        _join(paragraph)
    for row in rows:
        table = row.getparent()
        _drop(row)
        if table.find(w("tr")) is None:
            _drop(table)


def _join(paragraph):
    """A paragraph whose mark disappears flows into the following one."""
    parent = paragraph.getparent()
    if parent is None:
        return
    content = [c for c in paragraph if c.tag != w("pPr")]
    following = paragraph.getnext()
    while following is not None and local(following).startswith(("bookmark", "comment", "perm", "proofErr")):
        following = following.getnext()
    ends_section = paragraph.find(f"{w('pPr')}/{w('sectPr')}") is not None
    if ends_section and (following is None or following.tag != w("p")):
        return
    if following is not None and following.tag == w("tbl") and content:
        following = next(following.iter(w("p")))  # as Word: the text moves into the first cell
        parent_of_paragraph, parent = parent, following.getparent()
        at = 1 if following.find(w("pPr")) is not None else 0
        for offset, child in enumerate(content):
            following.insert(at + offset, child)
        parent_of_paragraph.remove(paragraph)
    elif following is not None and following.tag == w("p"):
        at = 1 if following.find(w("pPr")) is not None else 0
        for offset, child in enumerate(content):
            following.insert(at + offset, child)
        parent.remove(paragraph)
    elif not any(local(c) in ("r", "hyperlink", "sdt", "fldSimple") for c in content):
        if len(parent.findall(w("p"))) > 1:  # a cell or body needs at least one paragraph
            parent.remove(paragraph)


def signed(names):
    return any(n.startswith("_xmlsignatures/") for n in names)


def rewrite(src, dst, accept, allow_signed=False):
    if os.path.exists(dst):
        raise ValueError(f"{dst} already exists: the output must be a new file")
    parts = load(src)
    if signed(n.lower() for n in parts) and not allow_signed:
        raise ValueError("the file is digitally signed and an edit breaks the signature (--allow-signed to accept)")
    problems = set()
    for _, root in parts.values():
        if root is not None:
            problems |= unsupported(root)
    if problems:
        raise ValueError(f"revision types not handled: {', '.join(sorted(problems))}. Nothing written: "
                         "accept or reject them in Word")
    with zipfile.ZipFile(dst, "x", zipfile.ZIP_DEFLATED) as zout:
        for name, (data, root) in parts.items():
            if root is not None:
                before = etree.tostring(root)
                resolve(root, accept)
                if etree.tostring(root) != before:
                    data = etree.tostring(root.getroottree(), xml_declaration=True, encoding="UTF-8", standalone=True)
            zout.writestr(name, data)


# ---------------------------------------------------------------- verify

# differences that change nothing the reader or Word's behaviour depends on
NOISE = {"lastRenderedPageBreak", "proofErr", "commentRangeStart", "commentRangeEnd", "rsids", "proofState",
         "trackRevisions", "revisionView", "zoom"}
STATISTICS = {"TotalTime", "Pages", "Words", "Characters", "Lines", "Paragraphs", "CharactersWithSpaces", "Application",
              "AppVersion", "TitlesOfParts", "HeadingPairs", "modified", "lastModifiedBy", "revision", "lastPrinted"}
TEXT = (w("t"), w("delText"), w("instrText"), w("delInstrText"))
COMMENT_PARTS = ("comments", "commentsExtended", "commentsIds", "commentsExtensible", "people")


def _signature(el):
    parent = el.getparent()
    return (el.tag, el.get(w("id")), el.get(w("author")), el.get(w("date")),
            parent.tag if parent is not None else None)


def _is_revision(el):
    return el.tag in {w(n) for n in (*WRAPPERS, *RANGES)} or el.tag in {w(k + "Change") for k in PROPERTIES}


def _merge_wrappers(root):
    """Two adjacent pieces of one revision (an edit made inside it splits it) become one again."""
    for el in list(root.iter(*[w(n) for n in WRAPPERS])):
        previous = el.getprevious()
        if len(el) and previous is not None and previous.tag == el.tag and len(previous) \
                and dict(previous.attrib) == dict(el.attrib):
            previous.extend(list(el))
            el.getparent().remove(el)


def _word(tag_or_key):
    return tag_or_key.startswith((f"{{{W}}}", "{http://schemas.microsoft.com/office/word/"))


COMMENT_MARKS = {w(n) for n in ("commentRangeStart", "commentRangeEnd", "commentReference")}
PROPERTY_ROOTS = ("{http://schemas.openxmlformats.org/officeDocument/2006/extended-properties}Properties",
                  "{http://schemas.openxmlformats.org/package/2006/metadata/core-properties}coreProperties")


def _normalise(root, comments=frozenset()):
    """Remove noise and join the runs that editing split, so equal documents give equal trees. Names count as noise
    only where they are Word's own (custom XML may use the same ones for data); `comments` = ids whose anchors must
    not move."""
    statistics = STATISTICS if root.tag in PROPERTY_ROOTS else ()
    for el in list(root.iter()):
        if not isinstance(el.tag, str):
            el.getparent().remove(el)
            continue
        name = local(el)
        if el.tag in COMMENT_MARKS:
            if el.get(w("id")) not in comments:
                el.getparent().remove(el)
        elif _word(el.tag) and name in NOISE or name in statistics \
                or el.tag == w("bookmarkStart") and el.get(w("name")) == "_GoBack":
            el.getparent().remove(el)
        else:
            for key in list(el.attrib):
                attr = key.rsplit("}", 1)[-1]
                if _word(key) and (attr.startswith("rsid") or attr in ("paraId", "textId")) or attr == "Ignorable":
                    del el.attrib[key]
    for el in root.iter(*TEXT):
        space = "{http://www.w3.org/XML/1998/namespace}space"
        if el.attrib.pop(space, None) != "preserve":
            el.text = (el.text or "").strip(" \t\r\n")
    for el in reversed(list(root.iter(w("rPr"), w("pPr"), w("trPr")))):  # inner before outer
        if not len(el) and not el.attrib:
            el.getparent().remove(el)
    _merge_wrappers(root)
    for parent in [e for e in root.iter() if e.find(w("r")) is not None]:
        previous = None
        for child in list(parent):
            if child.tag != w("r"):
                previous = None
                continue
            if not [c for c in child if c.tag != w("rPr")]:
                parent.remove(child)
            elif previous is not None and _key(previous.find(w("rPr"))) == _key(child.find(w("rPr"))) \
                    and previous.attrib == child.attrib:
                previous.extend([c for c in child if c.tag != w("rPr")])
                parent.remove(child)
            else:
                previous = child
    for run in root.iter(w("r")):
        previous = None
        for child in list(run):
            if previous is not None and child.tag == previous.tag and child.tag in TEXT:
                previous.text = (previous.text or "") + (child.text or "")
                run.remove(child)
            else:
                previous = child
        for child in list(run):
            if child.tag in TEXT and not child.text:
                run.remove(child)
    return root


def _key(el):
    """Canonical text of a tree: tags, attributes and leaf text; namespace prefixes do not count."""
    if el is None:
        return ""
    attrs = "".join(f" {k}={v!r}" for k, v in sorted(el.attrib.items()))
    # mixed content (custom XML) keeps the text around the children; Word's own indentation is blank
    inner = "".join(map(_key, el)) if len(el) else repr(el.text or "")
    if len(el):
        inner += repr([t for t in (el.text, *(c.tail for c in el)) if t and t.strip()])
    return f"<{el.tag}{attrs}>{inner}</>"


def _blocks(root):
    """(paragraph keys, their visible text, key of everything around the paragraphs)."""
    paragraphs = [p for p in root.iter(w("p")) if not any(a.tag == w("p") for a in p.iterancestors())]
    keys = [_key(p) for p in paragraphs]
    texts = ["".join(t.text or "" for t in p.iter(*TEXT)) for p in paragraphs]
    for p in paragraphs:
        p.clear()
    return keys, texts, _key(root)


def _comments(parts):
    """Counter of (id, author, whole content, resolved) for every comment."""
    done = {el.get(f"{{{W15}}}paraId"): el.get(f"{{{W15}}}done", "0") for _, root in parts.values()
            if root is not None for el in root.iter(f"{{{W15}}}commentEx")}
    out = Counter()
    for _, root in parts.values():
        if root is not None and root.tag == w("comments"):
            for c in root.findall(w("comment")):
                paragraphs = c.findall(w("p"))
                state = done.get(paragraphs[-1].get(f"{{{W14}}}paraId"), "0") if paragraphs else "0"
                body = _normalise(copy.deepcopy(c))
                out[(c.get(w("id")), c.get(w("author")), "".join(map(_key, body)), state,
                     "".join(t.text or "" for t in c.iter(w("t"))))] += 1
    return out


def _skipped(name, parts):
    root = parts.get(name, (b"", None))[1]
    comments = root is not None and _word(root.tag) and local(root) in (*COMMENT_PARTS, "commentsEx")
    return (comments or name == "[Content_Types].xml" or name.lower().startswith("docprops/thumbnail")
            or name.lower().endswith(".rels"))


def _links(parts):
    """{part: relationships} without those that only serve comments."""
    out = {}
    for source in ["", *parts]:
        found = Counter((t, k) for t, k in relations(parts, source).values()  # ids are renumbered on save
                        if k.rsplit("/", 1)[-1] not in (*COMMENT_PARTS, "thumbnail"))
        if found:
            out[source] = found
    return out


def _resolve_ids(root, links):
    """r:id, r:embed and the like become the target they point to."""
    for el in root.iter():
        for key, value in el.attrib.items():
            if key.startswith("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"):
                el.set(key, links.get(value, (value,))[0])


def _types(parts):
    root = parts["[Content_Types].xml"][1]
    defaults = {e.get("Extension", "").lower(): e.get("ContentType") for e in root if local(e) == "Default"}
    out = {e.get("PartName", "").lstrip("/"): e.get("ContentType") for e in root if local(e) == "Override"}
    return {n: out.get(n, defaults.get(n.rsplit(".", 1)[-1].lower())) for n in parts}


def verify(original, new):
    """Every difference that rejecting the newly added revisions does not undo."""
    a, b = load(original), load(new)
    found = []
    before = _comments(a)
    found += [f"comment removed or changed: {key[1]}: {key[4][:80]!r}" for key in before - _comments(b)]
    anchored = frozenset(key[0] for key in before)
    types_a, types_b = _types(a), _types(b)
    links_a, links_b = _links(a), _links(b)
    for source in sorted(set(links_a) | set(links_b)):
        if links_a.get(source) != links_b.get(source):
            x, y = links_a.get(source, Counter()), links_b.get(source, Counter())
            found.append(f"{source or 'package'}: links changed: {sorted({t for t, _ in (x - y) + (y - x)})}")
    for name in sorted(set(a) | set(b)):
        if _skipped(name, a if name in a else b):
            continue
        if name not in a or name not in b:
            found.append(f"{name}: part {'removed' if name in a else 'added'}")
            continue
        (data_a, root_a), (data_b, root_b) = a[name], b[name]
        if types_a[name] != types_b[name]:
            found.append(f"{name}: content type changed")
        if root_a is None or root_b is None:
            if data_a != data_b:
                found.append(f"{name}: file changed")
            continue
        root_a, root_b = copy.deepcopy(root_a), copy.deepcopy(root_b)
        _resolve_ids(root_a, relations(a, name))
        _resolve_ids(root_b, relations(b, name))
        # cutting a run copies the revision it carries: every copy of an existing revision is an existing one, and the
        # comparison below still sees a copy that changes anything
        existing = {_signature(e) for e in root_a.iter() if isinstance(e.tag, str) and _is_revision(e)}
        current = [e for e in root_b.iter() if isinstance(e.tag, str) and _is_revision(e)]
        added = {e for e in current if _signature(e) not in existing}
        found += [f"{name}: existing tracked change removed: {tag.rsplit('}', 1)[-1]} by {author}"
                  for tag, _, author, _, _ in sorted(existing - {_signature(e) for e in current}, key=repr)]
        resolve(root_b, accept=False, only=added.__contains__)
        keys_a, texts_a, frame_a = _blocks(_normalise(root_a, anchored))
        keys_b, texts_b, frame_b = _blocks(_normalise(root_b, anchored))
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, keys_a, keys_b, autojunk=False).get_opcodes():
            if op == "equal":
                continue
            before, after = " / ".join(texts_a[i1:i2]), " / ".join(texts_b[j1:j2])
            what = "formatting or markup" if before == after else op
            found.append(f"{name} paragraph {j1 + 1}: {what}: {before[:80]!r} -> {after[:80]!r}")
        if frame_a != frame_b:
            found.append(f"{name}: content or settings outside the paragraphs changed")
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["accept", "reject", "verify"])
    ap.add_argument("first")
    ap.add_argument("second")
    ap.add_argument("--allow-signed", action="store_true", help="accept that a signed file loses its signature")
    args = ap.parse_args()
    try:
        if args.command == "verify":
            found = verify(args.first, args.second)
            print(f"{len(found)} untracked change(s)")
            for line in found:
                print("  -", line)
            if not found:
                print("compared: all parts (not: revision-session ids, proofing hints, statistics, thumbnail); "
                      "added comments are not tracked changes")
            sys.exit(1 if found else 0)
        rewrite(args.first, args.second, args.command == "accept", args.allow_signed)
    except (ValueError, OSError, zipfile.BadZipFile, etree.XMLSyntaxError) as error:
        sys.exit(f"error: {error}")
    print(f"written: {args.second}")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # Windows console code page would mangle accents
    main()
