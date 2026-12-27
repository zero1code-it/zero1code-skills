#!/usr/bin/env python3
"""Word comments: on a phrase, replies, resolved.

  python comments.py IN.docx OUT.docx --author "Name" add "phrase in the text" "comment"
  python comments.py IN.docx OUT.docx --author "Name" reply ID "answer"
  python comments.py IN.docx OUT.docx resolve ID
  python comments.py IN.docx list

`add` anchors on the first occurrence in the body (--all: every one), never inside a longer word or number.
--phrase-file / --text-file read the anchor or the comment text from a UTF-8 file (for text with double quotes).
OUT must be a new file.
"""
import argparse
import copy
import os
import random
import sys
import zipfile
from pathlib import Path

from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.opc.packuri import PackURI
from docx.opc.part import Part
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn
from docx.text.run import Run
from lxml import etree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import occurrences  # noqa: E402

W14 = "http://schemas.microsoft.com/office/word/2010/wordml"
W15 = "http://schemas.microsoft.com/office/word/2012/wordml"
MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
EXTENDED_REL = "http://schemas.microsoft.com/office/2011/relationships/commentsExtended"
EXTENDED_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.commentsExtended+xml"


def _text(run):
    out = []
    for child in run:
        if child.tag == qn("w:t"):
            out.append(child.text or "")
        elif child.tag != qn("w:rPr"):
            out.append("\t" if child.tag == qn("w:tab") else "\ufffc")
    return "".join(out)


def _runs(p):
    """Visible runs of a paragraph in reading order, also inside hyperlinks, controls and insertions."""
    out = []
    for run in p.iter(qn("w:r")):
        chain = list(run.iterancestors())
        if next(a for a in chain if a.tag == qn("w:p")) is p and not any(
                a.tag in (qn("w:del"), qn("w:moveFrom")) for a in chain):
            out.append(run)
    return out


def _split(run, offset):
    """Cut a run before character `offset`; returns (head, tail). Only runs made of text are cut."""
    pieces = [c for c in run if c.tag != qn("w:rPr")]
    second = OxmlElement("w:r")
    rpr = run.find(qn("w:rPr"))
    if rpr is not None:
        second.append(copy.deepcopy(rpr))
    at = 0
    for child in pieces:
        length = len(child.text or "") if child.tag == qn("w:t") else 1
        if at >= offset:
            second.append(child)
        elif at + length > offset:
            tail = copy.deepcopy(child)
            tail.text = child.text[offset - at:]
            child.text = child.text[:offset - at]
            for t in (child, tail):
                t.set(qn("xml:space"), "preserve")
            second.append(tail)
        at += length
    run.addnext(second)
    return run, second


def _anchor(p, phrase, start_at=0):
    """(first run, last run, end offset) covering exactly `phrase`, splitting runs; None when not found."""
    runs = _runs(p)
    text = "".join(_text(r) for r in runs)
    start = next((at for at in occurrences(text, phrase) if at >= start_at), -1)
    if start < 0:
        return None
    end, at, first, last = start + len(phrase), 0, None, None
    for run in runs:
        length = len(_text(run))
        a, b = at, at + length
        at = b
        if b <= start or a >= end or not length:
            continue
        if end < b:
            run, _ = _split(run, end - a)
        if a < start:
            _, run = _split(run, start - a)
        first = run if first is None else first
        last = run
    return first, last, end


def add(doc, phrase, comment, author, every=False):
    """Comment on `phrase`; returns how many comments were added."""
    done = 0
    for hint in list(doc.element.body.iter(qn("w:lastRenderedPageBreak"))):
        hint.getparent().remove(hint)  # a layout hint of Word, not text: it writes it again
    for p in list(doc.element.body.iter(qn("w:p"))):
        at = 0
        while found := _anchor(p, phrase, at):
            first, last, at = found
            parent = doc.paragraphs[0] if doc.paragraphs else doc
            doc.add_comment(runs=[Run(first, parent), Run(last, parent)], text=comment, author=author,
                            initials="".join(word[0] for word in author.split())[:3])
            done += 1
            if not every:
                return done
    return done


def _extended(doc):
    """The commentsExtended tree (parents and resolved state) and the function that stores it back."""
    try:
        part = doc.part.part_related_by(EXTENDED_REL)
        root = etree.fromstring(part.blob)
    except KeyError:
        root = etree.Element(f"{{{W15}}}commentsEx", nsmap={"w15": W15, "mc": MC})
        root.set(f"{{{MC}}}Ignorable", "w15")
        part = Part(PackURI("/word/commentsExtended.xml"), EXTENDED_TYPE, b"", doc.part.package)
        doc.part.relate_to(part, EXTENDED_REL)

    def store():
        part._blob = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)

    return root, store


def _comment_element(doc, comment_id):
    for element in doc.part.part_related_by(RT.COMMENTS).element:
        if element.get(qn("w:id")) == str(comment_id):
            return element
    raise ValueError(f"no comment with id {comment_id}")


def _entry(root, comment_element):
    """The commentEx of a comment, giving its last paragraph a paraId when it has none."""
    paragraphs = comment_element.findall(qn("w:p"))
    para_id = paragraphs[-1].get(f"{{{W14}}}paraId")
    if not para_id:
        para_id = f"{random.randrange(1, 0x7FFFFFFF):08X}"
        paragraphs[-1].set(f"{{{W14}}}paraId", para_id)
    for entry in root:
        if entry.get(f"{{{W15}}}paraId") == para_id:
            return entry
    entry = etree.SubElement(root, f"{{{W15}}}commentEx")
    entry.set(f"{{{W15}}}paraId", para_id)
    entry.set(f"{{{W15}}}done", "0")
    return entry


def reply(doc, comment_id, text, author):
    parent = _comment_element(doc, comment_id)
    body = doc.element.body
    start = body.xpath(f".//w:commentRangeStart[@w:id='{int(comment_id)}']")
    ref = body.xpath(f".//w:r[w:commentReference/@w:id='{int(comment_id)}']")
    if not start or not ref:
        raise ValueError(f"comment {comment_id} has no anchor in the body")
    new = doc.comments.add_comment(text=text, author=author, initials="".join(x[0] for x in author.split())[:3])
    nid = str(new.comment_id)
    mark = OxmlElement("w:commentRangeStart")
    mark.set(qn("w:id"), nid)
    start[0].addnext(mark)
    end = OxmlElement("w:commentRangeEnd")
    end.set(qn("w:id"), nid)
    run = parse_xml(f'<w:r xmlns:w="{qn("w:p")[1:-2]}"><w:commentReference w:id="{nid}"/></w:r>')
    ref[0].addnext(end)
    end.addnext(run)
    root, store = _extended(doc)
    parent_id = _entry(root, parent).get(f"{{{W15}}}paraId")
    _entry(root, _comment_element(doc, nid)).set(f"{{{W15}}}paraIdParent", parent_id)
    store()
    return int(nid)


def resolve(doc, comment_id):
    element = _comment_element(doc, comment_id)
    root, store = _extended(doc)
    parent = _entry(root, element).get(f"{{{W15}}}paraIdParent")
    if parent:
        for other in doc.part.part_related_by(RT.COMMENTS).element:
            if other.findall(qn("w:p"))[-1].get(f"{{{W14}}}paraId") == parent:
                raise ValueError(f"comment {comment_id} is a reply and Word only resolves whole threads: "
                                 f"resolve {other.get(qn('w:id'))}")
        raise ValueError(f"comment {comment_id} is a reply: resolve the first comment of its thread")
    _entry(root, element).set(f"{{{W15}}}done", "1")
    store()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("rest", nargs="+", help="OUT add|reply|resolve ...  or  list")
    ap.add_argument("--author", default="")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--phrase-file", help="read the anchor phrase from a UTF-8 file")
    ap.add_argument("--text-file", help="read the comment or reply text from a UTF-8 file")
    ap.add_argument("--allow-signed", action="store_true")
    args = ap.parse_intermixed_args()
    doc = Document(args.src)
    if args.rest == ["list"]:
        for c in doc.comments:
            print(f"{c.comment_id}\t{c.author}\t{c.text}")
        return
    if len(args.rest) < 2 or args.rest[1] not in ("add", "reply", "resolve"):
        ap.error("expected: OUT add|reply|resolve arguments")
    out, command, values = args.rest[0], args.rest[1], list(args.rest[2:])

    def read(path):
        return Path(path).read_text(encoding="utf-8-sig").rstrip("\r\n")

    if args.phrase_file:
        values.insert(0, read(args.phrase_file))
    if args.text_file:
        values.append(read(args.text_file))
    if not values:
        ap.error(f"{command}: missing arguments")
    if command != "resolve" and (len(values) != 2 or not args.author):
        ap.error(f"{command} needs two arguments and --author")
    if os.path.exists(out):
        sys.exit(f"error: {out} already exists: the output must be a new file, nothing was written")
    with zipfile.ZipFile(args.src) as package:
        if not args.allow_signed and any(n.lower().startswith("_xmlsignatures/") for n in package.namelist()):
            sys.exit("error: the file is digitally signed and an edit breaks the signature (--allow-signed to accept)")
    try:
        if command == "add":
            if not add(doc, values[0], values[1], args.author, args.all):
                sys.exit(f"error: {values[0]!r} not found, nothing written")
        elif command == "reply":
            reply(doc, int(values[0]), values[1], args.author)
        else:
            resolve(doc, int(values[0]))
    except (ValueError, KeyError) as error:
        sys.exit(f"error: {error}")
    doc.save(out)
    print(f"written: {out}")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # Windows console code page would mangle accents
    main()
