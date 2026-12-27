#!/usr/bin/env python3
"""Recalculate an .xlsx with LibreOffice and report formula errors.

  python recalc.py FILE.xlsx [--timeout 75]

openpyxl writes formulas without results, so nothing in the file proves they work. This opens the workbook in
headless LibreOffice, lets it compute every formula, saves a recalculated copy (FILE-recalc.xlsx, or a free
numbered name: nothing is overwritten) and prints every cell that shows an error (#REF!, #DIV/0!, #NAME? ...). Exit code 1 when there are errors.
LibreOffice may rewrite some styling when it saves: keep the original and hand over the openpyxl file unless the
cached values are needed (previews, pandas data_only reads); then deliver the recalculated copy after checking it.
"""
import argparse
import atexit
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import excel
from describe import cached_report
from render import find_soffice


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", type=Path)
    ap.add_argument("--inplace", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--allow-signed", action="store_true", help="write a copy of a signed file (signature is lost)")
    ap.add_argument("--timeout", type=int, default=excel.LIMIT)
    args = ap.parse_args()
    if args.inplace:
        note = " (and the copy would have no macros)" if args.file.suffix.lower() in (".xlsm", ".xltm") else ""
        sys.exit(f"--inplace refused: the original is never overwritten{note}. Run without it to get a separate copy.")
    if args.file.is_file() and excel.signed(args.file) and not args.allow_signed:
        sys.exit("the file is digitally signed: a recalculated copy loses the signature (--allow-signed)")
    soffice = find_soffice(args.file)
    if soffice is None:
        sys.exit("LibreOffice (soffice) not found. With Microsoft Excel run `python excel.py check FILE`; otherwise "
                 "formulas cannot be computed here: Excel computes them when the file is opened (set wb.calculation.fullCalcOnLoad = True); say that they were not verified.")
    work = Path(tempfile.mkdtemp(prefix="recalc-"))
    profile = Path(tempfile.mkdtemp(prefix="lo-profile-"))
    copies = tempfile.mkdtemp(prefix="recalc-in-")
    for folder in (work, profile, copies):
        atexit.register(shutil.rmtree, folder, True)  # they hold copies of the document
    try:
        source = excel.safe_copy(args.file, copies)
    except excel.Refused as reason:
        sys.exit(str(reason))
    cmd = [soffice, f"-env:UserInstallation={profile.as_uri()}", "--headless", "--convert-to",
           "xlsx:Calc MS Excel 2007 XML", "--outdir", str(work), str(source.resolve())]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=args.timeout)
    produced = work / (args.file.stem + ".xlsx")
    shutil.rmtree(profile, ignore_errors=True)
    if not produced.exists():
        sys.exit(f"recalculation failed: {result.stderr or result.stdout}")
    report = cached_report(produced)
    target, number = args.file.with_name(args.file.stem + "-recalc.xlsx"), 1
    while target.exists():
        number += 1
        target = args.file.with_name(f"{args.file.stem}-recalc-{number}.xlsx")
    shutil.copyfile(produced, target)
    print(f"recalculated copy: {target}")
    print(f"formulas: {report['formulas']}, computed: {report['cached']}, errors: {len(report['errors'])}")
    for sheet, cell, value, formula in report["errors"][:50]:
        print(f"  {sheet}!{cell} = {value}  {formula}")
    sys.exit(1 if report["errors"] else 0)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # Windows console code page would mangle accents
    main()
