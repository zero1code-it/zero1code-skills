#!/usr/bin/env python3
"""Fill a template deck: replace text (slides, tables, groups, notes) keeping the formatting.

  python replace_text.py IN.pptx OUT.pptx --map values.json          # {"{{cliente}}": "ACME", ...}
  python replace_text.py IN.pptx OUT.pptx --set "{{cliente}}=ACME"

Prefer --map (a UTF-8 file): Windows PowerShell 5.1 loses the double quotes inside a command argument.
The output must be a new file. All markers are replaced in one pass; a marker split across runs is handled. A match
glued to a letter or digit ("Q3" inside "Q30", "30 giorni" inside "130 giorni") is left alone and reported (--partial
forces it). Every changed place is printed. Exit 1 if a marker was not found, or some occurrence is still in the file
(glued, in a chart, alternative text, layout, comment...), or embedded objects could not be searched.
"""
import argparse
import json
import os
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path

from pptx import Presentation
from pptx.oxml.ns import qn

sys.path.insert(0, str(Path(__file__).resolve().parent))
from describe import NOT_A_PACKAGE, package_texts  # noqa: E402
from helpers import _as_presentation, _forget_titles, _set_run  # noqa: E402


def paragraphs(shapes):
    for shape in shapes:
        if shape._element.tag == qn("p:grpSp"):
            yield from paragraphs(shape.shapes)
        if getattr(shape, "has_text_frame", False) and shape.has_text_frame:
            yield from shape.text_frame.paragraphs
        if getattr(shape, "has_table", False) and shape.has_table:
            for row in shape.table.rows:
                for cell in row.cells:
                    yield from cell.text_frame.paragraphs


def glued(text, start, end):
    """The match is only a piece of a longer word or number."""
    def joins(outer, further, inner):
        return inner.isalnum() and (outer.isalnum() or (inner.isdigit() and outer in ".," and further.isdigit()))
    before, before2 = text[start - 1:start], text[start - 2:start - 1] if start > 1 else ""
    after, after2 = text[end:end + 1], text[end + 1:end + 2]
    return joins(before, before2, text[start]) or joins(after, after2, text[end - 1])


def replace_in_paragraph(paragraph, values, pattern, partial=False):
    """Replace all markers in ONE pass over the original text, so a new value is never replaced again.
    Text on the two sides of a line break or field is separate. Returns (marker, context after the change) pairs."""
    groups, previous = [], None
    for run in paragraph.runs:
        if previous is None or previous.getnext() is not run._r:
            groups.append([])
        groups[-1].append(run)
        previous = run._r
    return [hit for runs in groups for hit in replace_in_runs(runs, values, pattern, partial)]


def replace_in_runs(runs, values, pattern, partial):
    text = "".join(r.text for r in runs)
    matches = [m for m in pattern.finditer(text) if partial or not glued(text, m.start(), m.end())]
    starts, position = [], 0
    for run in runs:
        starts.append(position)
        position += len(run.text)
    done = []
    for match in reversed(matches):                      # from the end: earlier offsets stay valid
        first = max(i for i, at in enumerate(starts) if at <= match.start() and runs[i].text)
        last = max(i for i, at in enumerate(starts) if at < match.end() and runs[i].text)
        head = runs[first].text[:match.start() - starts[first]]
        tail = runs[last].text[match.end() - starts[last]:]
        new = values[match.group()]
        context = text[max(0, match.start() - 30):match.start()] + "[" + new + "]" + text[match.end():match.end() + 30]
        if first == last:
            _set_run(runs[first], head + new + tail)
        else:
            runs[last].text = tail
            for run in runs[first + 1:last]:
                run.text = ""
            _set_run(runs[first], head + new)
        done.append((match.group(), context))
    return done[::-1]


def occurrences(source, pattern, unreadable=None):
    """{(part, marker): count} in every text of the file."""
    found = Counter()
    for part, text in package_texts(source, unreadable):
        for match in pattern.finditer(text):
            found[(part, match.group())] += 1
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--set", action="append", default=[], metavar="OLD=NEW")
    ap.add_argument("--map", help="UTF-8 JSON file with an object of OLD: NEW")
    ap.add_argument("--partial", action="store_true", help="also replace inside longer words and numbers")
    ap.add_argument("--allow-signed", action="store_true", help="edit a signed file (the signature becomes invalid)")
    args = ap.parse_args()
    values = {}
    if args.map:
        with open(args.map, encoding="utf-8-sig") as handle:
            values = json.load(handle)
    if not isinstance(values, dict) or not all(isinstance(v, str) for v in values.values()):
        ap.error('--map needs a JSON object of texts, e.g. {"{{x}}": "12"}: put numbers between quotes')
    for item in args.set:
        old, sep, new = item.partition("=")
        if not sep:
            ap.error(f"--set needs OLD=NEW, got {item!r}")
        values[old] = new
    if not values or "" in values:
        ap.error("give --set or --map with non-empty markers")
    if os.path.exists(args.dst):
        same = os.path.samefile(args.src, args.dst)
        ap.error(f"the output {'is the input' if same else 'already exists'}: {args.dst}. Choose a new name.")
    if not zipfile.is_zipfile(args.src):
        sys.exit(NOT_A_PACKAGE.format(args.src))
    with zipfile.ZipFile(args.src) as package:
        names = [n.lower() for n in package.namelist()]
    if not args.allow_signed and any(n.startswith("_xmlsignatures/") for n in names):
        sys.exit("the file is digitally signed and editing it breaks the signature: ask the user, then use "
                 "--allow-signed")
    with zipfile.ZipFile(args.src) as package:
        template = b"presentationml.template.main" in package.read("[Content_Types].xml")
    if template and not args.dst.lower().endswith(".pptx"):
        ap.error("the input is a template: the filled deck must be a .pptx")
    pattern = re.compile("|".join(re.escape(k) for k in sorted(values, key=len, reverse=True)))
    unreadable = []
    before = occurrences(args.src, pattern, unreadable)
    prs = Presentation(_as_presentation(args.src))
    found = Counter()
    for number, slide in enumerate(prs.slides, start=1):
        scopes = [(f"slide {number}", slide.shapes)]
        if slide.has_notes_slide:
            scopes.append((f"notes {number}", slide.notes_slide.shapes))
        for where, scope in scopes:
            for paragraph in paragraphs(scope):
                for old, context in replace_in_paragraph(paragraph, values, pattern, args.partial):
                    found[old] += 1
                    print(f"  {where}: {context!r}")
    _forget_titles(prs.part.package)
    prs.save(args.dst)
    failed = False
    after = occurrences(args.dst, pattern)
    for old in values:
        # docProps/app.xml lost its list of titles: what counts there is only what is still in it
        left = Counter({part: count for (part, marker), count in before.items() if marker == old})
        left["docProps/app.xml"] = after["docProps/app.xml", old]
        remaining = sum(left.values()) - found[old]
        print(f"{found[old]:3} x {old}" + (f"  -- {remaining} NOT replaced" if remaining > 0 else ""))
        failed = failed or not found[old] or remaining > 0
    for (part, marker), count in sorted(after.items()):
        if marker not in values[marker]:                  # a new value may contain its own marker
            print(f"  still there: {marker!r} {count}x in {part}")
    embedded = [n for n in names if n.startswith("ppt/embeddings/") and not n.endswith(".xlsx")]
    if embedded:
        print(f"  NOT searched, embedded objects: {', '.join(embedded)}")
    if unreadable:
        print(f"  NOT searched, unreadable (protected or damaged): {', '.join(unreadable)}")
    sys.exit(1 if failed or embedded or unreadable else 0)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # Windows console code page would mangle accents
    main()
