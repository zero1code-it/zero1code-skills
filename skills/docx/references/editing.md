# Changing an existing document

Work on a copy, save under a new name, compare `describe.py` before and after, render both and report what changed.
Do not call `apply_theme` or `save()` styling on someone else's file: `doc.save(path)` is enough (`save` only touches
blocks the helpers created).

## Text

```python
replace_text(doc, "{{cliente}}", "Officine Belvedere")   # also markers split across runs
replace_text(doc, "30 giorni", "60 giorni", count=1)
set_text(table.cell(2, 1).paragraphs[0], "3.600,00 €")   # whole paragraph, formatting of its first run
```

Formatting, footnote references, drawings, hyperlinks and fields survive. A match inside a field result (TOC entry,
cross-reference) is left alone because Word would overwrite it: change the source and update the fields. A match never
crosses an equation, a special hyphen or a tracked change: on revised text use `track.py`.
Never `run.text = ...` / `paragraph.text = ...`.

## Paragraphs, lists, headings

Build with `para`, `heading`, `bullets`, `numbered` (they reuse the document's styles, also with Italian style ids,
and create only what is missing), then move into place:

```python
anchor = next(p for p in doc.paragraphs if p.text == "Prossimi passi")
for p in [heading(doc, "Rischi"), *bullets(doc, ["Copertura radio"])]:
    anchor._p.addprevious(p._p)          # addnext for "after", inserting in reverse order
```

Delete: `p._p.getparent().remove(p._p)` (not if it holds a `w:sectPr`). An added block can push a trailing empty
paragraph onto a blank page: look at the last page.

## Table rows

Copy an existing row so borders, shading and alignment come along:

```python
import copy
table = doc.tables[0]
table.rows[-1]._tr.addprevious(copy.deepcopy(table.rows[-2]._tr))      # before the total row
for cell, value in zip(table.rows[-2].cells, ["Formazione", "6", euro(3600)]):
    set_text(cell.paragraphs[0], value)
set_text(table.rows[-1].cells[2].paragraphs[0], euro(23860))           # totals are plain text: recompute them
```

## Native charts

```python
warning = update_chart(doc, 0, ["Analisi", "Pilota"], [[7800, 21080]])   # one list per existing series
```

Keeps the chart's look, rewrites cached values and the embedded workbook (needs `openpyxl`; otherwise a warning is
returned: pass it on). Not for series laid out in rows, scatter or bubble charts. Images in a document are replaced by
removing their paragraph and adding a new one with `add_image`, or left alone.

`.docm` macros are dropped on save: do not round-trip macro-enabled files.
