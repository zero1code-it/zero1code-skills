#!/usr/bin/env python3
"""Describe an .xlsx/.xlsm and, with --check, list problems in it.

  python describe.py FILE.xlsx [--check]

Per sheet: size, formulas, cached errors, merged ranges, tables, charts, images, freeze panes, filters, validations,
conditional formats. --check exits with 1 on error values, formulas pointing at missing sheets or #REF!, numbers
stored as text, charts without a title or with hidden axes, unreadable print layout, and columns too narrow (####,
cut text). Formulas written by openpyxl have no cached result until Excel or LibreOffice opens the file
(recalc.py does that); that is reported as a note, not as a problem.
"""
import argparse
import importlib.util
import re
import sys
import zipfile
from xml.etree import ElementTree

import openpyxl
from openpyxl.formula.tokenizer import Tokenizer
from openpyxl.utils import get_column_letter, range_boundaries

from helpers import cell_length, col_width, content_size, page_area

CHART_NS = "{http://schemas.openxmlformats.org/drawingml/2006/chart}"

ERRORS = {"#DIV/0!", "#N/A", "#NAME?", "#NULL!", "#NUM!", "#REF!", "#VALUE!", "#SPILL!", "#CALC!"}
NUMBER_TEXT = re.compile(r"^\s*-?\d{1,3}([.,]\d{3})*([.,]\d+)?\s*$|^\s*-?\d+([.,]\d+)?\s*$")
ZERO_CODE = re.compile(r"^\s*0\d+\s*$")  # postcodes, VAT numbers, item codes: text on purpose
def missing_sheets(formula, sheetnames):
    """Sheets a formula names that the workbook does not have ('Dell''anno'!B2 and 3D 'Gen:Feb'!B2 included)."""
    known = {n.lower() for n in sheetnames}
    out = []
    for token in Tokenizer(formula).items:
        if token.type == "OPERAND" and token.subtype == "RANGE" and "!" in token.value:
            sheet = token.value.rpartition("!")[0]
            if sheet.startswith("'"):
                sheet = sheet[1:-1].replace("''", "'")
            if "[" not in sheet and "#REF" not in token.value:
                out += [n for n in sheet.split(":") if n.lower() not in known]
    return out


def looks_like_code(text):
    """Years, VAT and phone numbers, EAN codes: digits kept as text on purpose."""
    return bool(re.fullmatch(r"\s*((19|20)\d\d|\+?\d{8,})\s*", text))

def cached_report(path):
    """Cached-value facts used by describe and recalc: error cells and how many formulas have a cached result."""
    formulas = openpyxl.load_workbook(path)
    values = openpyxl.load_workbook(path, data_only=True)
    errors, total, cached = [], 0, 0
    for ws in formulas.worksheets:
        vs = values[ws.title]
        for row in ws.iter_rows():
            for cell in row:
                if cell.data_type == "f":
                    total += 1
                    v = vs[cell.coordinate].value
                    if v is not None:
                        cached += 1
                    if isinstance(v, str) and v in ERRORS:
                        errors.append((ws.title, cell.coordinate, v, str(cell.value)[:60]))
                elif isinstance(cell.value, str) and cell.value in ERRORS:
                    errors.append((ws.title, cell.coordinate, cell.value, ""))
    return {"formulas": total, "cached": cached, "errors": errors}


# What saving with openpyxl drops: (part name prefix) or (XML part folder, pattern inside it).
# Charts survive but are rewritten and lose part of their formatting.
LOST_ON_SAVE = {
    "slicers": "xl/slicers/", "macros (use keep_vba=True)": "xl/vbaProject.bin",
    "threaded comments": "xl/threadedComments/",
    "text boxes or shapes": ("xl/drawings/", rb"<(?:xdr:)?(?:sp|grpSp|cxnSp)[ >]"),
    "sparklines": ("xl/worksheets/", rb"<x14:sparklineGroup[ >]"),
    "extended data validations": ("xl/worksheets/", rb"<x14:dataValidation[ >]"),
    "extended conditional formats (data bars, icons)": ("xl/worksheets/", rb"<x14:conditionalFormatting[ >]"),
    "EMF/WMF pictures": ("xl/media/", None),
    "SmartArt": "xl/diagrams/",
    "validation lists with quoted items": ("xl/worksheets/", rb"<x12ac:list[ >]"),
    "text inside charts": ("xl/drawings/", rb"<cdr:(?:relSizeAnchor|absSizeAnchor)[ >]"),
    "sheet background pictures": ("xl/worksheets/", rb"<picture [^>]*r:id"),
    "data connections": "xl/connections.xml",
    "query tables": "xl/queryTables/",
    "dynamic arrays or rich values": "xl/metadata.xml",
    "print areas on whole columns or rows": ("xl/workbook.xml",
        rb'name="_xlnm\.Print_Area"[^>]*>[^<]*(?:\$[A-Z]{1,3}:\$[A-Z]|\$\d+:\$\d)'),
}
REWRITTEN_ON_SAVE = {"charts": "xl/charts/chart"}


def risky_parts(path, parts=LOST_ON_SAVE):
    """Counts of the given parts present in the file."""
    out = {}
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        for label, rule in parts.items():
            if isinstance(rule, str):
                count = sum(1 for n in names if n.startswith(rule))
            elif rule[1] is None:
                count = sum(1 for n in names if n.startswith(rule[0]) and n.lower().endswith((".emf", ".wmf")))
            else:
                count = sum(len(re.findall(rule[1], z.read(n))) for n in names
                            if n.startswith(rule[0]) and n.endswith(".xml"))
            if count:
                out[label] = count
        if parts is LOST_ON_SAVE:
            for n in names:
                low = n.lower()
                if low.endswith(".vml.rels") and b"/image" in z.read(n):
                    out["pictures in headers, footers or comment boxes"] = 1
                elif low.startswith("xl/") and low.endswith(".xml") and "sheet" in low and b"legacyDrawingHF" in z.read(n):
                    out["pictures in headers, footers or comment boxes"] = 1
                elif low.startswith("customxml/") and any(m in z.read(n) for m in
                                                          (b"DataMashup", "DataMashup".encode("utf-16-le"))):
                    out["Power Query queries"] = 1
    return out


def signed(path):
    with zipfile.ZipFile(path) as z:
        return any(n.startswith("_xmlsignatures/") for n in z.namelist())


def axis_problem(chart, values):
    """A column or bar axis that does not start at zero, or that hides negative values (needs cached values)."""
    if values is None or chart.find(f".//{CHART_NS}barChart") is None:
        return None
    low = chart.find(f".//{CHART_NS}valAx/{CHART_NS}scaling/{CHART_NS}min")
    numbers = []
    for ref in chart.iterfind(f".//{CHART_NS}barChart/{CHART_NS}ser/{CHART_NS}val/{CHART_NS}numRef/{CHART_NS}f"):
        sheet, _, cells = ref.text.rpartition("!")
        sheet = sheet.strip("'").replace("''", "'")
        if sheet in values.sheetnames:
            c1, r1, c2, r2 = range_boundaries(cells.replace("$", ""))
            numbers += [v for row in values[sheet].iter_rows(r1, r2, c1, c2, values_only=True) for v in row
                        if isinstance(v, (int, float))]
    if not numbers:
        return None
    if low is not None:
        low = float(low.get("val"))
        if min(numbers) < low:
            return f"hides values below its axis minimum {low:g} (lowest {min(numbers):g}: change y_min)"
        return "has a column axis that does not start at zero" if low > 0 else None
    if min(numbers) > 0 and min(numbers) > max(numbers) * 5 / 6:  # Excel then cuts the axis by itself
        return "has a column axis that Excel will not start at zero (set the minimum to 0)"
    return None


def chart_problems(path, values=None):
    out = []
    with zipfile.ZipFile(path) as z:
        for name in sorted(n for n in z.namelist() if re.fullmatch(r"xl/charts/chart\d+\.xml", n)):
            chart = ElementTree.fromstring(z.read(name)).find(CHART_NS + "chart")
            if chart is None:
                continue
            label = name.rsplit("/", 1)[1][:-4]
            if chart.find(CHART_NS + "title") is None:
                out.append(f"{label} has no title")
            if problem := axis_problem(chart, values):
                out.append(f"{label} {problem}")
            # a combo chart normally hides one of its two category axes: a problem only when none of a kind shows
            shown = {}
            for axis in chart.find(CHART_NS + "plotArea"):
                if axis.tag in (CHART_NS + "catAx", CHART_NS + "valAx", CHART_NS + "dateAx"):
                    delete = axis.find(CHART_NS + "delete")
                    value = axis.tag == CHART_NS + "valAx"
                    shown[value] = shown.get(value, False) or (
                        delete is not None and delete.get("val", "1") in ("0", "false"))
            if not all(shown.values()):
                out.append(f"{label} has a hidden axis (set chart.x_axis.delete = chart.y_axis.delete = False)")
    return out


def print_problem(ws):
    """None, or why the sheet prints badly. Estimate from column widths and row heights."""
    _, _, width, height = content_size(ws)
    setup = ws.page_setup
    page_w, page_h = page_area(setup.orientation == "landscape")
    if ws.sheet_properties.pageSetUpPr and ws.sheet_properties.pageSetUpPr.fitToPage:
        scale = 1.0
        if setup.fitToWidth != 0:
            scale = min(scale, (setup.fitToWidth or 1) * page_w / width)
        if setup.fitToHeight != 0:
            scale = min(scale, (setup.fitToHeight or 1) * page_h / height)
    else:
        scale = (setup.scale or 100) / 100
        if width * scale > page_w * 1.05 and not ws.print_title_cols:
            return "is wider than the page and columns split across sheets of paper (call fit_to_page)"
    if scale < 0.59:
        return f"prints at about {scale:.0%}: unreadable (call fit_to_page, or use fewer columns per page)"
    return None


def layout_problems(ws, values):
    """Columns too narrow: numbers that show as ####, texts cut by the next cell."""
    merged = {(r, c) for m in ws.merged_cells.ranges for r in range(m.min_row, m.max_row + 1)
              for c in range(m.min_col, m.max_col + 1)}
    out, seen = [], set()
    for row in ws.iter_rows():
        for cell in row:
            v = values[cell.coordinate].value if cell.data_type == "f" else cell.value
            if v is None or (cell.row, cell.column) in merged or (cell.column, isinstance(v, str)) in seen:
                continue
            width, need = col_width(ws, cell.column), cell_length(cell, v)
            if width == 0:
                continue
            if not isinstance(v, str):
                # General numbers are shortened by Excel, not turned into ####
                if cell.number_format != "General" and need > width:
                    seen.add((cell.column, False))
                    out.append(f"{ws.title}!{cell.coordinate} shows #### (column {get_column_letter(cell.column)} too narrow)")
            elif not cell.alignment.wrap_text and need > width * 1.15 + 1 \
                    and ws.cell(cell.row, cell.column + 1).value is not None:
                seen.add((cell.column, True))
                out.append(f"{ws.title}!{cell.coordinate} text is cut off: widen the column or wrap")
    return out


def describe(path):
    if signed(path):
        print("== WARNING: digitally signed: any change to a copy loses the signature")
    wb = openpyxl.load_workbook(path)
    risky = risky_parts(path)
    if risky:
        print("== WARNING: this file contains", ", ".join(f"{n} {k}" for k, n in risky.items()),
              "- loading and saving with openpyxl would drop them (edit with excel.py or Excel)")
    rewritten = risky_parts(path, REWRITTEN_ON_SAVE)
    if rewritten:
        print("== NOTE: this file contains", ", ".join(f"{n} {k}" for k, n in rewritten.items()),
              "- openpyxl rewrites them and loses part of their formatting (to edit, prefer excel.py or Excel)")
    print(f"== workbook: {len(wb.sheetnames)} sheet(s): {', '.join(wb.sheetnames)}")
    names = list(wb.defined_names.keys()) if hasattr(wb.defined_names, "keys") else []
    if names:
        print("   defined names:", ", ".join(names[:12]))
    for ws in wb.worksheets:
        formulas = sum(1 for row in ws.iter_rows() for c in row if c.data_type == "f")
        flags = [
            f"freeze={ws.freeze_panes}" if ws.freeze_panes else "no freeze panes",
            f"filter={ws.auto_filter.ref}" if ws.auto_filter and ws.auto_filter.ref else "no filter",
        ]
        print(f"== sheet {ws.title!r} ({ws.sheet_state}): {ws.dimensions}, {ws.max_row} rows x {ws.max_column} cols, "
              f"{formulas} formulas")
        print(f"   merged={len(ws.merged_cells.ranges)} tables={list(ws.tables.keys())} charts={len(ws._charts)} "
              f"images={len(ws._images)} validations={len(ws.data_validations.dataValidation)} "
              f"conditional={len(ws.conditional_formatting)} {' '.join(flags)}")
        head = [str(c.value)[:14] for c in next(ws.iter_rows(min_row=1, max_row=1), []) if c.value is not None]
        if head:
            print("   row 1:", " | ".join(head[:10]))
    report = cached_report(path)
    print(f"== formulas: {report['formulas']}, with a cached result: {report['cached']}")
    if report["formulas"] and not report["cached"]:
        print("   note: no cached results yet; Excel computes them on open, or run recalc.py to compute and check them")
    for sheet, cell, value, formula in report["errors"][:20]:
        print(f"   ERROR {sheet}!{cell} = {value} {formula}")


def check(path):
    wb = openpyxl.load_workbook(path)
    values = openpyxl.load_workbook(path, data_only=True)
    problems = chart_problems(path, values)
    report = cached_report(path)
    for sheet, cell, value, formula in report["errors"]:
        problems.append(f"{sheet}!{cell} shows {value} {formula}".strip())
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if c.data_type == "f" and isinstance(c.value, str):
                    if "#REF!" in c.value:
                        problems.append(f"{ws.title}!{c.coordinate} formula contains #REF!")
                    for name in missing_sheets(c.value, wb.sheetnames):
                        problems.append(f"{ws.title}!{c.coordinate} refers to a sheet that does not exist: {name!r}")
                elif c.data_type == "s" and isinstance(c.value, str) and c.row > 1 \
                        and NUMBER_TEXT.match(c.value) and not ZERO_CODE.match(c.value) \
                        and not looks_like_code(c.value):
                    problems.append(f"{ws.title}!{c.coordinate} is text that looks like a number: {c.value!r}")
        if ws.sheet_state == "visible":
            if printing := print_problem(ws):
                problems.append(f"{ws.title}: {printing}")
            problems += layout_problems(ws, values[ws.title])[:10]
    return problems[:100]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", nargs="?")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--tools", action="store_true", help="show which libraries and programs are available")
    args = ap.parse_args()
    if args.tools:
        for name in ("openpyxl", "pandas", "PIL"):
            found = importlib.util.find_spec(name)
            print(f"{name}: {importlib.import_module(name).__version__ if found else 'missing (pip install ...)'}")
        import excel
        import render
        print("Microsoft Excel:", "yes" if excel.available() else "no")
        print("LibreOffice:", "yes" if render.find_soffice() else "no")
        return
    if not args.file:
        ap.error("give a file, or --tools")
    describe(args.file)
    if args.check:
        problems = check(args.file)
        print(f"== check: {len(problems)} problem(s)")
        for line in problems:
            print("  -", line)
        sys.exit(1 if problems else 0)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # Windows console code page would mangle accents
    main()
