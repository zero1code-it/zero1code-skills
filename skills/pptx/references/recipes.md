# Editing recipes

All from `from helpers import *` (also re-exported by `pptx_slides`). Open with `prs = Presentation("in.pptx")`
(`new_deck("in.potx")` for a template), save under a new name.

## Change text without losing formatting

```python
set_text(prs.slides[0].shapes.title, "Stato progetto, dicembre")
set_text(shape, ["Primo punto", ("sotto-punto", 1)])      # paragraph i keeps the format of the old paragraph i
set_text(table.cell(2, 1), "In corso")
```

For the same string in many places (also groups, tables, notes): `replace_text.py in.pptx out.pptx --set "Q3=Q4"`.
With `--map`, values are JSON strings (`"12"`, not `12`). All markers are replaced in one pass, into a new file; a signed one needs `--allow-signed`.

## Add a slide in the deck's own style

```python
add_slide(prs, "Due rischi restano aperti", ["Copertura radio", "Anagrafica incompleta"], after=2, notes="...")
add_slide(prs, "Titolo", {1: ["a"], 2: ["b"]}, layout="Due contenuti")     # {placeholder idx: content}
```

`layout` is a name or part of it (the error lists them); default: the "title and content" layout. Unused
placeholders are removed; footer, slide number and the shared transition follow the other slides.

## Add a row to a table

```python
table = next(s for s in prs.slides[2].shapes if s.has_table)
add_table_row(table, ["Estensione", "Da avviare", "16.060 €"], before=-1)   # -1: above the totals row
set_text(table.table.cell(len(table.table.rows) - 1, 2), "44.940 €")        # then update the total
```

## Update a native chart

```python
chart = next(s for s in prs.slides[1].shapes if s.has_chart).chart
update_chart(chart, ["Lug", "Ago", "Set"], {"Ricavi (k€)": [107, 109, 110]})
```

Pass every series, with the same names; values are numbers or `None`. Colours (single points included), labels, axes and
number formats stay; negative bars are painted; points coloured by hand stay at their position (a note says so when the
categories change). The
alternative text is rewritten if the skill wrote it (otherwise a note asks you to check it). Accepted: one column, bar,
line, area, pie or doughnut plot, text categories in one level, and a data workbook with a single sheet holding only the
plain table (categories in A, one series per column), no formulas. Everything else raises `ValueError` and nothing is
changed. Then check that titles, bullets and tables still match the new numbers. Do not use `add_bar_chart` to "update".

## Duplicate, reorder, remove

`duplicate_slide(prs, i)` copies only (with the slide's own settings: hidden graphics, colour map): text boxes and shapes, pictures, tables, connectors, groups of these, layout,
background, links, speaker notes, plain transitions and animations of the slide's own shapes. Charts, SmartArt,
embedded objects, audio/video, comments, equations/ink (AlternateContent) and unknown relationships raise `ValueError`
before the deck changes: duplicate in PowerPoint, or rebuild with `add_slide` and the helpers.
`move_slide(prs, old, new)`; `delete_slide(prs, i)` also removes the links that jumped to that slide, so its text does
not stay in the file. It refuses the target of a PowerPoint slide zoom.

## Translate

Paragraph by paragraph with `set_text`; longer languages overflow, so run the check and render.
