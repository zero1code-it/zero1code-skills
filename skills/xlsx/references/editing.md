# Editing an existing workbook

## Choose the way

| The file has / you need | Use |
|---|---|
| values or formulas to change, plain data sheets | openpyxl (`keep_vba=True` for `.xlsm`), save under a new name |
| anything `describe.py` says would be dropped, or charts whose look matters | Excel (`excel.py` or your own COM script) |
| a new row or column beside a block | `excel.py append-row` / `append-column` |
| no Excel, and the file has those parts | add the content to a new workbook, or tell the user what would be lost |

## Add a row or a column

Put the values in a file: quoting JSON on the command line fails in Windows PowerShell 5.1.

```powershell
'{"A":"Dic","B":116500,"C":71800}' | Set-Content -Encoding UTF8 v.json
python scripts/excel.py append-row in.xlsx --sheet Consuntivo --row 14 --kind continue --values-file v.json --out out.xlsx
'{"3":"Margine %","4":"=(C4-D4)/C4","5":"=(C5-D5)/C5"}' | Set-Content -Encoding UTF8 m.json
python scripts/excel.py append-column in.xlsx --sheet Vendite --column D --kind separate --format "0.0%" --values-file m.json --out out.xlsx
```

`--row` / `--column` is the **last data line of the block**, not the total. Keys are column letters (new row) or row
numbers (new column). `--kind` is required.

| Case | `--kind` | What happens |
|---|---|---|
| next month, one more item of the same kind | `continue` | a copy of the last line goes under it; what reads the old last line is extended, or listed for you to decide |
| percentage, difference, total, other unit | `separate` | written after the block with `--format`; if any existing cell would change value, nothing is saved |

**Done without asking**: a `$`-consistent range covering all data lines of the block, under a certain text header,
inside `SUM`, `AVERAGE`, `MIN`, `MAX`, `COUNT`, `COUNTA`, `SUBTOTAL`, `SUMIF(S)`, `COUNTIF(S)`, `AVERAGEIF(S)`,
`MINIFS`, `MAXIFS`, `SUMPRODUCT`, `RANK`, or a chart series; structured table references; new-line formulas that only
use cells of their own line, fixed cells elsewhere or whole-block ranges.

**Everything else is a choice** (exit 3, nothing saved): single cells (`=B9`, `=$B$4`, `=B2+B3+B4`), part of the block
(last three months), other functions, names, series, print areas, formats, validations, `INDIRECT`/`OFFSET`, and the
new line's formula when it looks at other lines. Each entry has an ID, the formula, the value now and what each
option gives. Add one per ID and run again:

```powershell
python scripts/excel.py append-row in.xlsx --sheet D --row 5 --kind continue --values-file v.json --out out.xlsx `
  --extend "D!B7" --keep "nome:Ultimo" --set "D!C9==AVERAGE(B5:B6)"
```

- `--extend` takes the new line in, `--keep` leaves the reader on the old lines, `--set` writes your formula (in the
  sheet as it is after the insertion; IDs are the places before it). For a moving window (last N) use `--set`.
- `cf:`, `dv:`, `sparkline:`, `pivot:` can only be kept: change them in Excel afterwards. `nuova:` is the new line.
- Choose by what the sheet means; ask the user when it is not clear. Never choose just to make the command pass.

**Refused** (exit 2): an empty `--row`, unknown or doubled IDs, a protected sheet, merged cells across the last line,
array formulas or a picture in it, 3D references, threaded comments. **Not saved** (exit 1): a value changes without
reading anything extended, the new line does not hold what was asked, a new error or `####`.

**Other points.**

- Strings in `--values` are written as text (`"01/02/2027"`, `"1E5"` stay text); only `AAAA-MM-GG` becomes a date;
  send numbers as JSON numbers. About 3000 rows of 8 columns fit the default 75 s; larger: `--timeout 300` (up to 600).
- Charts of newer types (waterfall, treemap) cannot be read and are not extended. A cell of the block with no value
  given is left empty and said.
- Only the run of used columns (rows) around the given keys is copied: a table past an empty column is another one.
  A whole row or column is inserted, unless something stands beside and the place is free; a split is said.
- Read the printed changes. Then `render.py out.xlsx --montage` and look.

## Saved values and comments

- `excel.py recalc in.xlsx --out out.xlsx`: copy with the computed values, for previews and other programs.
- `comment.py in.xlsx --sheet S --cell B4 --text-file note.txt --out out.xlsx` (`--append` or `--replace` on an existing
  one; a UTF-8 file keeps quotes intact in PowerShell 5.1, `--text` is fine for plain words). Only the comment parts
  are written, saved values included; for a threaded comment reply in Excel.

## Other changes through COM

Write a short PowerShell script like `scripts/excel.ps1`: new `Excel.Application`, `Visible=$false`,
`DisplayAlerts=$false`, `AutomationSecurity=3`, open a copy with `UpdateLinks=0` and read-only, `SaveAs` a new name,
`Close` and `Quit` in `finally`. Change no option that Excel remembers (such as `AskToUpdateLinks`). Never attach to
or close the user's running Excel. Pass paths as parameters, never by building command text.

**Number formats and formulas in a non-English Windows.** From PowerShell, `$cell.NumberFormat = '0.0%'` is read in
the local notation: with Italian settings 32.4% shows as `32%`. Pass the en-US culture:

```powershell
$us = [Globalization.CultureInfo]::GetCultureInfo('en-US')
[void]$cell.GetType().InvokeMember('NumberFormat', 'SetProperty', $null, $cell, @('0.0%'), $us)   # shows 32,4%
```

The same call works for `Formula` and `Value2`, and avoids PowerShell refusing a second assignment of another type.

## With openpyxl

- `insert_rows` / `insert_cols` move cells only: formulas, tables, merged ranges, charts, formats and print area keep
  pointing at the old places. Append at the end, or rewrite every reference.
- Appending below a table: update `ws.tables[name].ref`; copy `cell._style` from the row above.
- Never load with `data_only=True` and save.
