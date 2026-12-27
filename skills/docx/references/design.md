# Look and document types

## Themes

`new_document(theme, brand=None)`: `istituzionale` (default), `verde`, `grafite`, `bordeaux`. `brand="#RRGGBB"`
becomes the primary colour; when it is too light for text on white it is darkened: `theme(name, brand)["note"]` says
so, and you tell the user. One dominant colour, accent only on the callout bar. A4, 25 mm margins, Calibri
(LibreOffice substitutes Carlito), `it-IT`.

## Document types

**Letter** (`letter`): letterhead, recipient in the right half, place and date, bold "Oggetto:", greeting, short
paragraphs, closing, signature on the right, "Allegati". One page when possible: cut words before shrinking type.

**Report** (`title_block`): title, subtitle, optional data table, then headings. Open long reports with a `callout`
summarising the conclusion.

**Offer**: `cover(doc, title, subtitle, organisation, data)`, `add_header`, `add_toc(title="Sommario")` when it has
many sections; context, solution, calendar table, price table ending in a "Totale" row, conditions, acceptance
sentence, `signature_block`.

**Minutes** (`title_block` with date, place, attendees): agenda (`numbered`), one heading per item, each decision in a
`callout(doc, text, "Decisione")`, actions table (action, owner, due date), signatures of chair and secretary.

## Tables

`add_table` already does: hairlines between rows only, cell padding, coloured repeating header, rows that do not
split, numeric columns right-aligned, "Totale" row highlighted, column widths from content, short tables kept on one
page with their lead-in sentence. Pass `widths_mm` when the automatic widths are poor; `caption=` numbers it.
Do not use a table to place text side by side. Label/value data without a header: `facts_table(doc, pairs)`.

## Charts

Use a generated image (`bar_chart`, needs only Pillow) for a new document: theme colour
(`theme_colours=theme("verde")`), value labels instead of a y axis, the document's font, no title inside the image
(use `caption=`), figure size equal to the inserted width so 10 pt stays 10 pt. One colour for one series; negative
bars use the theme's negative colour and keep the minus sign. Other kinds: line for trends, horizontal bars for long
labels, no pie with more than 4 slices. Keep the numbers also in the text or a table when they matter.

When the file already has a **native** Word chart, do not replace it with a picture: see `editing.md`.
