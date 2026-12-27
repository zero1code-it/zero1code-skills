---
name: xlsx
description: >
  Crea, legge, analizza e modifica cartelle Excel (.xlsx, .xlsm, .csv): budget, listini, report, tracker,
  modelli finanziari, pulizia dei dati, tabelle con formule, grafici, convalida dei dati e formattazione condizionale.
  Da usare quando l'utente chiede un file Excel o un foglio di calcolo ("foglio Excel", "file xlsx", "budget",
  "preventivo", "report in Excel", "Excel file", "spreadsheet") o consegna un foglio da leggere, correggere, estendere
  o analizzare. Le formule restano attive e vengono controllate per errori. Non per file Word o PowerPoint,
  né per link a Google Sheets.
license: MIT
metadata:
  version: "2.0.0"
  category: Office
  author: "zero1code"
  summary: "Crea, legge e modifica fogli Excel: budget, listini e report con formule attive e controllate, grafici e formattazione."
  groups: ["Office e documenti"]
---

# Excel workbooks with openpyxl (and pandas for analysis) (beta)

Reply in the user's language. Excel shows numbers and dates with the reader's regional settings, so Italian users see
`1.234,50`; the file itself always stores US-style formats and English function names.

Commands also work in PowerShell 5.1. Some apps run scripts without child processes, network or
pip: creating, editing and `describe.py` still work there. Read `references/` if needed.

## 0. Check the tools

```bash
python "<folder of this skill>/scripts/describe.py" --tools      # openpyxl missing? pip install openpyxl (pandas for analysis)
```

If the app offers a rendering tool (in zero1code load the `office` skill or this one, then `document_render`; dpi 80),
use it; otherwise `scripts/render.py`. A per-sheet rendering shows a chart only if the range includes it: convert to
PDF to judge the print. If the app offers a recalculation tool (`document_recalculate`), it returns a temporary file:
copy it under a new name, check it for error cells and **deliver that copy**, with the values saved in it. Otherwise
`excel.py recalc` (Windows with Excel) makes such a copy, or `recalc.py` (LibreOffice). With none of them, say that
formulas were not computed (`save()` already makes Excel calculate on open).

Excel only gets a temporary copy, outside links cut. A file is **not opened** if it has a password, a data connection,
DDE, a remote reference, an address outside text and links, a part it cannot read or does not know, or a function
outside the known local ones (`WEBSERVICE`, `IMAGE`, add-in or macro functions...): do not work around it.
Inside a sandbox Excel is not started: use the app's tool, or ask the user's permission to run outside.

| Script | Use |
|---|---|
| `helpers.py` | themes, title, key figures, styled tables, charts, print setup, `save` |
| `describe.py FILE [--check]` | contents; `--check` fails on formula errors, numbers stored as text, charts without title or axes, unreadable print, narrow columns |
| `excel.py check/pdf/recalc/append-row/append-column` | Excel COM (Windows) |
| `comment.py FILE --sheet S --cell B4 --text-file n.txt --out NEW` | add or change a cell comment without Office |
| `render.py FILE --montage` | PNG pages (Excel, else LibreOffice) for the visual check |
| `recalc.py FILE` | LibreOffice recalculation when Excel is missing |

## 1. The rules that matter most

1. **Formulas, not pasted results.** If a number can be derived from other cells, write the formula
   (`ws["D2"] = "=B2*C2"`), never `ws["D2"] = 2*10.5`. Totals, percentages, margins, growth rates: all formulas.
2. **Inputs in cells, never inside formulas.** Rates, prices, thresholds go in labelled cells (an "Ipotesi" area or
   sheet); formulas point to them (`=B2*$F$1`). Mark the assumptions the user may change in blue (`mark_input(cell)`), formulas stay black. In a block where
   every number is typed (imported data, a register) keep it black and say so in the subtitle: no all-blue sheets.
3. **English function names and commas in the file**, whatever the Excel language: `=SUMIF(A:A,"x",B:B)`, not
   `SOMMA.SE(...;...)`. Functions newer than Excel 2007 need the `_xlfn.` prefix or they show `#NAME?`:
   `=_xlfn.XLOOKUP(...)`, `=_xlfn.IFS(...)`, `=_xlfn.TEXTJOIN(...)`. Prefer classic functions (`INDEX/MATCH`,
   `SUMIFS`, `IFERROR`) when the file may be opened by older Excel or LibreOffice. Avoid dynamic-array formulas
   (`FILTER`, `UNIQUE`, `SORT`, `LET`).
4. **Sheet names in formulas**: `=Dati!B2`, and with spaces `='Foglio 1'!B2`. Names are at most 31 characters and
   cannot contain `[]:*?/\`.
5. **Data sheets**: one table, one header row, no blank rows or columns inside, no merged cells.
   **Presentation sheets** (what people read or print): title, subtitle with unit, period and source, key figures,
   table, chart below it; summary sheet first. Keep revenues and costs apart, with subtotals.
6. **Types**: numbers as numbers, dates as `datetime.date`/`datetime` with `number_format = DATE`, percentages as
   fractions (`0.22` with `PCT`), currency with `EUR`. Text that looks like a number is a bug (`describe.py --check`).
7. **Never leave a default empty "Sheet"**; name sheets for their content; put the summary first.
8. **Sources and assumptions are visible in the sheet** (subtitle, note or an "Ipotesi" area), not only in your reply.
   A workbook to be filled in gets a short legend (which cells to type in) and one example row marked as such.

## 2. Build a new workbook

Call the helpers with content only: they bring the look. Order matters.

```python
import sys
sys.path.insert(0, "<folder of this skill>/scripts")
import openpyxl
from helpers import *

wb = openpyxl.Workbook()
ws = wb.active
ws.title = "Riepilogo"
t = theme("istituzionale")            # or verde, grafite, bordeaux; theme(..., brand="#RRGGBB"), report t.get("note")
row = title_block(ws, "Vendite 2027", "Importi in euro, IVA esclusa · gennaio-marzo 2027", t)
row = kpi_row(ws, row, [("Totale trimestre", "=B10", EUR0)], t)          # returns the next free row (7)
data_table(ws, [["Mese", "Vendite"], ["Gen", 1200], ["Feb", 1350], ["Totale", "=SUM(B8:B9)"]], row, t,
           formats={"B": EUR0}, total_rows=[10])   # also subtotal_rows, section_rows (sheet row numbers)
autofit_columns(ws)                   # before the chart: it takes the table's width
add_chart(ws, "column", "B7:B9", "A8:A9", "Vendite per mese (€)", theme_=t)   # column, bar, line, doughnut; never one row
fit_to_page(ws)                       # last: A4, orientation, print area, readable scale, repeated header, page numbers
save(wb, "vendite.xlsx")              # not wb.save: chart alternative text, never replaces an existing file
```

- Negative values are coloured and keep the minus sign; a chart with one series has no legend; doughnuts up to six
  slices or series (`add_chart` refuses more: group the rest in "Altro"); long category names go in `bar`, not
  `column`. Column and bar axes start at zero; if formulas can turn negative, recalculate and check.
- **The user's template or styled file wins**: copy its styles (`cell._style`) and do not apply themes or helpers
  that restyle it.
- Also available: `add_table(ws, "A4", ref="A4:E20", style="TableStyleLight1")` for filters, `DataValidation` lists,
  conditional formatting, `DefinedName`. For 50k+ rows use `Workbook(write_only=True)`.

## 3. Read and analyse

```python
import pandas as pd
df = pd.read_excel("in.xlsx", sheet_name="Dati")           # values (cached results of formulas)
wb_values = openpyxl.load_workbook("in.xlsx", data_only=True)   # cached values, cell by cell
wb_formulas = openpyxl.load_workbook("in.xlsx")                  # formulas as text
```

Cached values exist only if Excel/LibreOffice saved the file after calculating. A file written by openpyxl shows
`None` for formulas until it has been recalculated (`recalc.py`).
**Never open with `data_only=True` and then save: every formula is replaced by its last value.**

## 4. Edit an existing workbook

Run `python scripts/describe.py in.xlsx` first, then read `references/editing.md` (recipes and what gets lost).

- **Excel available (preferred)**: `excel.py append-row/append-column`, `--kind` required: `continue` (one more item of
  the series) or `separate --format "0.0%"` (calculated or different line; no existing value may change). Nothing is
  guessed: exit 3 saves nothing and lists what reads the old last line. Read the list, choose `--extend`, `--keep` or
  `--set "ID=formula"` for each by what the sheet means; ask the user if unclear. Never choose at random to pass.
- **openpyxl is enough** for changing values or formulas and appending to plain data, when `describe.py` warns of
  nothing that would be dropped.
- **Comments**: `comment.py` (changes nothing else in the file).
- Never overwrite the original. Keep its style.

## CSV files

- **Separator and decimals**: Italian Excel expects `;` and a decimal comma. Look at the file before reading
  (`pd.read_csv(path, sep=";", decimal=",", thousands=".", encoding="utf-8-sig")`); keep the same conventions when
  writing back.
- **Encoding**: write `utf-8-sig` (the BOM makes Excel show accents). Files exported by Excel or old management
  software may be `cp1252`: try it when UTF-8 fails, and do not replace unreadable characters silently.
- **Codes** (postcode, VAT number, item code): read them as text (`dtype=str`) so leading zeros survive.
- **Formula injection**: a text cell starting with `=`, `+`, `-`, `@`, tab or return can run as a formula when the CSV
  is opened. When the values come from other people, prefix such text with `'` (leave real negative numbers as they
  are) and say so.

## 5. Verify before handing over (mandatory)

1. `python scripts/describe.py out.xlsx --check` reports 0 problems.
2. Recalculate (app tool, `excel.py check`/`recalc` or `recalc.py`): 0 errors. Check two or three results by hand.
3. Render (above), **open the images and look**, fix, render again. In a LibreOffice rendering English number
   separators are not a defect. If you cannot read images, tell the user the layout was not checked. Look for:
   - `####`, cut titles or labels, columns far too wide or narrow;
   - a chart without axis labels, a column axis that does not start at zero, over the table, split between pages, or with indistinct series;
   - text too small to read, a lone column or chart on its own page, empty pages;
   - totals and subtotals that do not stand out, unit or period missing.
4. Tell the user: the sheets, the input cells, and anything not verified (no Excel/LibreOffice, not looked at).

## Known limits

openpyxl rewrites existing charts losing part of their formatting and drops text boxes and shapes, slicers, threaded
comments, sparklines, extended validations and conditional formats (stored in `extLst`), SmartArt, data
connections, dynamic arrays and macros (without `keep_vba`); `describe.py` warns.
It cannot evaluate formulas and does not render. Pivot tables are kept but not refreshed. Images need Pillow.
