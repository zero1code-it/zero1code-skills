#!/usr/bin/env python3
"""Edit a .docx with tracked changes, so the author can accept or reject each edit in Word.

  python track.py IN.docx OUT.docx --author "Name" replace "old text" "new text"
  python track.py IN.docx OUT.docx --author "Name" delete "text to remove"
  python track.py IN.docx OUT.docx --author "Name" insert-after "anchor text" "text to add"
  python track.py IN.docx OUT.docx --author "Name" insert-paragraph "anchor text" "new paragraph" [--style NAME]

OUT must be a new file. Text is matched only where it can be edited: hyperlinks, content controls, field results and
other people's revisions are never crossed. Deleting all the text of a paragraph also deletes its paragraph mark.
insert-paragraph adds after the paragraph holding the anchor (one paragraph per line of the text); several such
paragraphs are an error unless --first. A match that is part of a longer word or number ("30 days" in "130 days") is
left alone and reported (--partial forces). --text-file / --new-file read a text from a UTF-8 file: use them when it
holds double quotes (PowerShell 5.1 drops them). What stays in footnotes, comments, charts or alternative text is
listed and the exit code is 1.
Every occurrence in body, headers and footers (tables included) is changed; --first limits it to the first one. Text may span several
runs, tabs and line breaks; the formatting of the first affected run is kept for inserted text. Prints how many places
were changed; exits 1 when nothing matched, or when some occurrences could not be changed and says how many.
"""
import argparse
import copy
import datetime
import itertools
import os
import re
import sys
import zipfile
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml.ns import qn
from lxml import etree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import context, elsewhere, occurrences  # noqa: E402

XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"
# paragraph children that show nothing: text on both sides of them is still contiguous
SILENT = {qn("w:" + n) for n in ("pPr", "bookmarkStart", "bookmarkEnd", "proofErr", "commentRangeStart",
                                  "commentRangeEnd", "permStart", "permEnd")}


def child_text(el):
    """Text a run child stands for; None when it is not text (drawing, field code, page break ...)."""
    if el.tag == qn("w:t"):
        return el.text or ""
    if el.tag == qn("w:tab"):
        return "\t"
    if el.tag == qn("w:cr") or (el.tag == qn("w:br") and el.get(qn("w:type")) in (None, "textWrapping")):
        return "\n"
    return None


def run_text(run):
    """Text of a run made of text, tabs and line breaks; None for any other run (opaque)."""
    pieces = [child_text(k) for k in run if k.tag != qn("w:rPr")]
    return "".join(pieces) if pieces and None not in pieces else None


def isolate(p):
    """Give every tab, break or drawing a run of its own, so that the text around it can be matched and cut.
    Word's page-break rendering hints are dropped: it writes them again."""
    for run in [r for r in p if r.tag == qn("w:r")]:
        hints = run.findall(qn("w:lastRenderedPageBreak"))
        for hint in hints:
            run.remove(hint)
        rpr = run.find(qn("w:rPr"))
        kids = [k for k in run if k.tag != qn("w:rPr")]
        if len(kids) > 1 and any(k.tag != qn("w:t") for k in kids):
            for kid in kids:
                piece = etree.Element(qn("w:r"), attrib=dict(run.attrib), nsmap=run.nsmap)
                if rpr is not None:
                    piece.append(copy.deepcopy(rpr))
                piece.append(kid)
                run.addprevious(piece)
            p.remove(run)
        elif hints and not kids:
            p.remove(run)


def visible_text(p):
    """All the text the reader sees in the paragraph, also where this script cannot edit it."""
    out = []
    for run in p.iter(qn("w:r")):
        parents = [a.tag for a in itertools.takewhile(lambda a: a is not p, run.iterancestors())]
        if not {qn("w:p"), qn("w:del"), qn("w:moveFrom")} & set(parents):  # w:p: a text box, counted on its own
            out += [child_text(k) or "" for k in run]
    return "".join(out)


FALLBACK = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"


def _box(p):
    """The alternative-content block holding a text box paragraph, None outside one."""
    return next((a for a in p.iterancestors() if a.tag == FALLBACK.replace("Fallback", "AlternateContent")), None)


def set_text(run, text):
    for t in run.findall(qn("w:t"))[1:]:
        run.remove(t)
    t = run.find(qn("w:t"))
    t.text = text
    t.set(XML_SPACE, "preserve")


def split_run(run, offset):
    """Split a text run at `offset`; returns the run that starts at the split (the second half)."""
    text = run_text(run)
    if offset <= 0 or offset >= len(text):
        return run
    second = copy.deepcopy(run)
    set_text(run, text[:offset])
    set_text(second, text[offset:])
    run.addnext(second)
    return second


def field_runs(body):
    """Runs that belong to a field (code, result, markers), also across paragraphs, as in a table of contents."""
    locked, depth = set(), 0
    for run in body.iter(qn("w:r")):
        kinds = [c.get(qn("w:fldCharType")) for c in run.findall(qn("w:fldChar"))]
        if depth or kinds:
            locked.add(run)
        depth = max(depth + kinds.count("begin") - kinds.count("end"), 0)
    return locked


class Tracker:
    def __init__(self, doc, author):
        self.roots = [doc.element.body]
        for section in doc.sections:
            for name in ("header", "footer", "first_page_header", "first_page_footer", "even_page_header",
                         "even_page_footer"):
                part = getattr(section, name)
                if not part.is_linked_to_previous and part._element not in self.roots:
                    self.roots.append(part._element)
        self.author = author
        self.doc = doc
        self.date = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        ids = [int(v) for root in [doc.element, *self.roots[1:]] for e in root.iter()
               if (v := e.get(qn("w:id")) or "").isdigit()]
        self.next_id = max(ids, default=0) + 1
        self.style_id = None
        self.partial = False
        self.ambiguous = []
        self.done = set()  # runs already used as an insert-after anchor: not matched again

    def _mark(self, tag):
        el = etree.SubElement(etree.Element("dummy"), qn(tag))
        el.set(qn("w:id"), str(self.next_id))
        el.set(qn("w:author"), self.author)
        el.set(qn("w:date"), self.date)
        self.next_id += 1
        return el

    def _new_run(self, template, text):
        run = etree.Element(qn("w:r"))
        rpr = template.find(qn("w:rPr")) if template is not None else None
        if rpr is not None:
            run.append(copy.deepcopy(rpr))
        for i, line in enumerate(text.split("\n")):
            if i:
                etree.SubElement(run, qn("w:br"))
            for j, piece in enumerate(line.split("\t")):
                if j:
                    etree.SubElement(run, qn("w:tab"))
                t = etree.SubElement(run, qn("w:t"))
                t.text = piece
                t.set(XML_SPACE, "preserve")
        return run

    def apply(self, mode, old, new, first_only):
        """Returns (occurrences changed, occurrences seen but not changeable)."""
        count = total = 0
        paragraphs = [p for root in self.roots for p in root.iter(qn("w:p"))]
        for p in paragraphs:
            isolate(p)
        for root in self.roots:
            self.done |= field_runs(root)
        self.skipped, self.changed = [], []
        twins = self._twins(paragraphs)
        mirrors = set(twins.values())  # Word writes a text box twice: it is one place, changed in both copies
        paragraphs = [p for p in paragraphs if p not in mirrors]
        if mode == "insert-paragraph":
            anchors = []
            for p in paragraphs:
                text, owners = self._map(p)
                start = self._next(p, old, text, owners)
                if start >= 0:
                    anchors.append((p, self._context(text, owners, start, old)))
            if len(anchors) > 1 and not first_only:
                self.ambiguous = [line for _, line in anchors]
                return 0, 0
            for p, line in anchors[:1]:
                self.changed.append(line)
                self.add_paragraphs(p, new)
                if p in twins:
                    self.add_paragraphs(twins[p], new)
            return len(anchors[:1]), 0
        for p in paragraphs:
            shown = visible_text(p)
            wanted = occurrences(shown, old, self.partial)
            self.skipped += [context(shown, at, len(old)) for at in occurrences(shown, old, True) if at not in wanted]
            total += len(wanted)
            while self._one(p, mode, old, new):
                count += 1
                if p in twins:
                    kept = len(self.changed)
                    self._one(twins[p], mode, old, new)
                    del self.changed[kept:]
                if first_only:
                    return count, 0
        return count, max(total - count, 0)

    def _twins(self, paragraphs):
        """{text box paragraph: its copy in the fallback branch}, matched by position inside the same box."""
        boxes = {}
        for p in paragraphs:
            box = _box(p)
            if box is not None:
                fallback = any(a.tag == FALLBACK for a in p.iterancestors())
                boxes.setdefault(box, ([], []))[fallback].append(p)
        return {p: m for main, copies in boxes.values() if len(main) == len(copies)
                for p, m in zip(main, copies) if visible_text(p) == visible_text(m)}

    def _heading_follower(self, anchor):
        """Style id for a paragraph added after a heading: the heading's "next style", as pressing Enter does.
        None when the anchor is not a heading, "" for the default style."""
        node = anchor.find(f"{qn('w:pPr')}/{qn('w:pStyle')}")
        if node is None:
            return None
        styles = {s.style_id: s for s in self.doc.styles}
        style = styles.get(node.get(qn("w:val")))
        heading = re.compile(r"(heading|titolo|title)", re.I)
        if style is None or not heading.match(style.name or ""):
            return None
        following = style.next_paragraph_style
        if following is None or following.style_id == style.style_id or heading.match(following.name or ""):
            return ""
        return following.style_id

    def add_paragraphs(self, anchor, text, style_id=None):
        """Tracked new paragraphs after `anchor`, with its paragraph and character formatting (or a plain style).
        When the anchor ends its cell, control, text box, note, header, body or section, the inserted mark goes on the
        anchor and the last new paragraph keeps the original one, as Word does: rejecting stays inside the container."""
        ppr_of = anchor.find(qn("w:pPr"))
        original = copy.deepcopy(ppr_of) if ppr_of is not None else etree.Element(qn("w:pPr"))
        section = original.find(qn("w:sectPr"))
        blocks = [qn("w:p"), qn("w:tbl"), qn("w:sdt"), qn("w:customXml")]
        at_end = section is not None or not any(s.tag in blocks for s in anchor.itersiblings())
        if style_id is None:
            style_id = self.style_id if self.style_id is not None else self._heading_follower(anchor)
        marks = [qn(n) for n in ("w:ins", "w:del", "w:moveFrom", "w:moveTo")]
        if at_end:
            tracked = any(e.tag in marks for e in original.findall(qn("w:rPr") + "/*"))
            if tracked or style_id is not None and original.find(qn("w:pPrChange")) is not None:
                raise ValueError("the anchor's paragraph mark or format is itself a tracked change: accept or reject "
                                 "it first, or anchor on the paragraph before")
        template = None if style_id is not None else \
            next((r for r in anchor if r.tag == qn("w:r") and r.find(qn("w:t")) is not None), None)
        lines, previous = text.split("\n"), anchor
        for number, line in enumerate(lines):
            survivor = at_end and number == len(lines) - 1
            p = etree.Element(qn("w:p"), nsmap=anchor.nsmap)
            ppr = etree.Element(qn("w:pPr")) if style_id is not None else copy.deepcopy(original)
            if style_id:
                etree.SubElement(ppr, qn("w:pStyle")).set(qn("w:val"), style_id)
            if not survivor:
                for extra in ppr.findall(qn("w:sectPr")) + ppr.findall(qn("w:pPrChange")):
                    ppr.remove(extra)
            rpr = ppr.find(qn("w:rPr"))
            if survivor and style_id is not None:  # its mark stays when rejected: the original's formatting
                kept = original.find(qn("w:rPr"))
                rpr = None if kept is None else copy.deepcopy(kept)
                if rpr is not None:
                    ppr.append(rpr)
                if section is not None:
                    ppr.append(copy.deepcopy(section))
                change = self._mark("w:pPrChange")
                before = copy.deepcopy(original)
                for extra in before.findall(qn("w:rPr")) + before.findall(qn("w:sectPr")):
                    before.remove(extra)
                change.append(before)
                ppr.append(change)
            if not survivor:
                if rpr is None:
                    rpr = etree.SubElement(ppr, qn("w:rPr"))
                for extra in [e for e in rpr if e.tag in marks]:
                    rpr.remove(extra)
                rpr.insert(0, self._mark("w:ins"))
            p.append(ppr)
            insertion = self._mark("w:ins")
            insertion.append(self._new_run(template, line))
            p.append(insertion)
            previous.addnext(p)
            previous = p
        if at_end:
            if ppr_of is None:
                ppr_of = etree.Element(qn("w:pPr"))
                anchor.insert(0, ppr_of)
            for extra in ppr_of.findall(qn("w:sectPr")):
                ppr_of.remove(extra)  # the section break moves after the new paragraphs
            self._add_mark(ppr_of, "w:ins")

    def _add_mark(self, ppr, tag):
        """Tracked insertion or deletion of a paragraph mark, in its place inside w:pPr."""
        rpr = ppr.find(qn("w:rPr"))
        if rpr is None:
            rpr = etree.Element(qn("w:rPr"))
            later = [c for c in ppr if c.tag in (qn("w:sectPr"), qn("w:pPrChange"))]
            if later:
                later[0].addprevious(rpr)
            else:
                ppr.append(rpr)
        rpr.insert(0, self._mark(tag))

    def _delete_mark(self, p):
        """The paragraph was emptied: delete its mark too, so accepting leaves no blank line."""
        parent, ppr = p.getparent(), p.find(qn("w:pPr"))
        following = p.getnext()
        if (ppr is not None and ppr.find(qn("w:sectPr")) is not None) or len(parent.findall(qn("w:p"))) < 2 \
                or following is None or following.tag == qn("w:sectPr"):
            return
        if ppr is None:
            ppr = etree.Element(qn("w:pPr"))
            p.insert(0, ppr)
        self._add_mark(ppr, "w:del")

    def _map(self, p):
        """Paragraph text and, per character, the run that holds it. Direct runs only. Anything else that shows
        something (hyperlink, content control, another revision, equation), a run that is not plain text, part of a
        field or already done counts as one opaque character, so a match never jumps over it."""
        text, owners = "", []
        for child in p:
            if child.tag in SILENT:
                continue
            if child.tag == qn("w:r") and child.find(qn("w:commentReference")) is not None \
                    and all(k.tag in (qn("w:rPr"), qn("w:commentReference")) for k in child):
                continue  # where a comment ends: it shows nothing
            t = run_text(child) if child.tag == qn("w:r") and child not in self.done else None
            piece = t if t is not None else "\ufffc"
            text += piece
            owners.extend([child] * len(piece))
        return text, owners

    def _context(self, text, owners, start, old, new=None):
        """The words around the very match being changed; opaque elements show the text they hold."""
        def shown(a, b):
            return "".join(c if c != "\ufffc" else "".join(t.text or "" for t in owners[i].iter(qn("w:t")))
                           for i, c in enumerate(text[a:b], a))

        before = shown(0, start)
        line = context(before + old + shown(start + len(old), len(text)), len(before), len(old), new)
        return line

    def _next(self, p, old, text, owners):
        """Start of the first editable match that is not a piece of a longer word or number; -1 when none."""
        def shown(i):
            if text[i] != "\ufffc":
                return text[i]
            inside = "".join(t.text or "" for t in owners[i].iter(qn("w:t")))
            return inside or "\ufffc"

        if not old or "\ufffc" in old:
            return -1
        start = text.find(old)
        while start >= 0:
            before = "".join(shown(i) for i in range(max(start - 2, 0), start))
            after = "".join(shown(i) for i in range(start + len(old), min(start + len(old) + 2, len(text))))
            # a barrier stands for a whole element: its last character before the match, its first one after
            if start and text[start - 1] == "\ufffc":
                before = shown(start - 1)[-2:]
            if start + len(old) < len(text) and text[start + len(old)] == "\ufffc":
                after = shown(start + len(old))[:2]
            if self.partial or occurrences(before + old + after, old).count(len(before)):
                return start
            start = text.find(old, start + 1)
        return -1

    def _one(self, p, mode, old, new):
        text, owners = self._map(p)
        start = self._next(p, old, text, owners)
        if start < 0:
            return False
        line = self._context(text, owners, start, old, new if mode == "replace" else None)
        if mode == "insert-after":  # an addition, not a replacement
            line = line.replace(f"[{old}]", f"[{old}]{{+{new}+}}", 1)
        end = start + len(old)
        # cut runs at both ends of the match
        first = owners[start]
        offset = start - owners.index(first)
        split_run(first, offset)
        text, owners = self._map(p)
        last = owners[end - 1]
        split_run(last, end - owners.index(last))
        text, owners = self._map(p)
        matched = list(dict.fromkeys(owners[start:end]))
        if not matched:
            return False
        whole = start == 0 and end == len(text)
        self.changed.append(line)
        template = matched[0]
        anchor = matched[-1]
        if mode in ("replace", "delete"):
            # one w:del per group of adjacent runs, so bookmarks and comment ranges between them stay where they are
            groups = [[matched[0]]]
            for r in matched[1:]:
                if groups[-1][-1].getnext() is r:
                    groups[-1].append(r)
                else:
                    groups.append([r])
            anchor = None
            for group in groups:
                between = group[0].getprevious()
                opens_bookmark = between is not None and between.tag == qn("w:bookmarkStart")
                deletion = self._mark("w:del")
                group[0].addprevious(deletion)
                for r in group:
                    for t in r.findall(qn("w:t")):
                        t.tag = qn("w:delText")
                        t.set(XML_SPACE, "preserve")
                    deletion.append(r)
                # new text goes inside a bookmark that opens within the match, else where the match begins
                if anchor is None or opens_bookmark:
                    anchor = deletion
            if whole and mode == "delete":
                self._delete_mark(p)
        if mode in ("replace", "insert-after"):
            insertion = self._mark("w:ins")
            insertion.append(self._new_run(template, new))
            anchor.addnext(insertion)
        if mode == "insert-after":
            self.done.update(matched)
        return True


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--author", required=True)
    ap.add_argument("--first", action="store_true", help="change only the first occurrence")
    ap.add_argument("--style", help="paragraph style of inserted paragraphs (default: the anchor's)")
    ap.add_argument("--allow-signed", action="store_true", help="accept that a signed file loses its signature")
    ap.add_argument("mode", choices=["replace", "delete", "insert-after", "insert-paragraph"])
    ap.add_argument("values", nargs="*", metavar="TEXT [NEW]")
    ap.add_argument("--text-file", help="read the searched text from a UTF-8 file")
    ap.add_argument("--new-file", help="read the new text from a UTF-8 file")
    ap.add_argument("--partial", action="store_true", help="also change matches inside longer words or numbers")
    args = ap.parse_intermixed_args()

    def read(path):
        return Path(path).read_text(encoding="utf-8-sig").rstrip("\r\n").replace("\r\n", "\n")

    values = list(args.values)
    args.text = read(args.text_file) if args.text_file else (values.pop(0) if values else "")
    args.new = read(args.new_file) if args.new_file else (values.pop(0) if values else "")
    if values or not args.text:
        ap.error("expected the text to find and, unless deleting, the new text")
    if args.mode != "delete" and not args.new:
        ap.error(f"{args.mode} needs the new text")
    if os.path.exists(args.dst):
        sys.exit(f"error: {args.dst} already exists: the output must be a new file, nothing was written")
    with zipfile.ZipFile(args.src) as package:
        if not args.allow_signed and any(n.lower().startswith("_xmlsignatures/") for n in package.namelist()):
            sys.exit("error: the file is digitally signed and an edit breaks the signature (--allow-signed to accept)")
    doc = Document(args.src)
    tracker = Tracker(doc, args.author)
    if args.style:
        match = [s for s in doc.styles if args.style in (s.name, s.style_id) and s.type == WD_STYLE_TYPE.PARAGRAPH]
        if not match:
            sys.exit(f"error: no paragraph style {args.style!r} in the document")
        tracker.style_id = match[0].style_id
    tracker.partial = args.partial
    try:
        n, missed = tracker.apply(args.mode, args.text, args.new, args.first)
    except ValueError as error:
        sys.exit(f"error: {error}, nothing was written")
    if tracker.ambiguous:
        sys.exit("error: the anchor is in several paragraphs, nothing written (use a longer anchor or --first):\n  "
                 + "\n  ".join(tracker.ambiguous))
    if n:
        doc.save(args.dst)
        print(f"{n} tracked change(s) written to {args.dst}")
    else:
        print("0 changes: the text was not found where it can be edited, no file written")
    for line in tracker.changed:
        print(f"  changed: {line}")
    left = [f"part of a longer word or number: {line}" for line in tracker.skipped if not args.first]
    if args.mode != "insert-paragraph" and not args.first:
        left += elsewhere(doc, args.text, tracker.roots, args.partial)
    for line in left:
        print(f"  NOT changed: {line}")
    if missed:
        sys.exit(f"error: {missed} of {n + missed} occurrence(s) could not be changed (inside a hyperlink, content "
                 "control, field or existing revision): change them by hand")
    if left:
        sys.exit(f"error: {len(left)} occurrence(s) left unchanged, listed above")
    sys.exit(0 if n else 1)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # Windows console code page would mangle accents
    main()
