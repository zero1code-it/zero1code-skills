---
name: docx
description: >
  Crea, legge e modifica documenti Word (.docx): relazioni, lettere, contratti, promemoria, offerte, verbali, modelli.
  Da usare quando l'utente chiede un file Word ("documento Word", "relazione", "lettera", "contratto", "verbale",
  "Word document", "report", "letter", "contract", "minutes") o consegna un .docx da rivedere, compilare, correggere
  o annotare (commenti, revisioni con modifiche tracciate). Gestisce titoli e stili, tabelle, immagini,
  intestazioni e piè di pagina con numeri di pagina, indice, collegamenti, pagine A4 e orizzontali.
  Non per PDF, Google Docs, fogli di calcolo o presentazioni.
license: MIT
metadata:
  version: "2.0.0"
  category: Office
  author: "zero1code"
  summary: "Crea, legge e modifica documenti Word: relazioni, lettere, contratti e verbali, con stili, tabelle, commenti e modifiche tracciate."
  groups: ["Office e documenti"]
---

# Word documents (.docx) with python-docx (beta)

Use `python-docx` >= 1.2. Reply in the user's language; write in the language asked for (Italian by default for Italian users: A4, `it-IT`, decimal comma in numbers shown to people).

## 0. Check the tools first

Commands work in PowerShell 5.1 and bash. Creating, editing and `describe.py` need only `python-docx` and `pillow`:
no child processes, network or installs. Previews need Word on Windows or LibreOffice, plus `pypdfium2`; updating a chart's workbook needs `openpyxl`. Read `references/` as needed.

| Script (in `scripts/`) | Use |
|---|---|
| `helpers.py` | themes, building blocks, safe editing, charts |
| `describe.py FILE [--check]` | what is in the file; `--check` lists visual and package defects (exit 1 if any); `--against ORIGINAL` what an edit lost |
| `render.py FILE [--montage]` | PDF + PNG pages (Word or LibreOffice); `--revisions` shows tracked changes; `--update-toc OUT.docx` fills the TOC in a new copy (Word) |
| `track.py IN OUT --author N replace\|delete\|insert-after\|insert-paragraph ...` | edits as tracked changes |
| `revisions.py accept\|reject IN OUT`, `verify ORIGINAL NEW` | clean copy without Office; find untracked edits |
| `comments.py IN OUT --author N add\|reply\|resolve ...` | comments on a phrase, replies, resolved |

On demand: `references/design.md` (document types, look, tables, charts), `references/editing.md` (existing files,
native charts).

## 1. Decide: new document or existing one

- **Existing file**: change it in place and save under a new name; never rebuild it, never overwrite the original
  unless asked. Its styles rule: do not call `apply_theme`.
- **User's template or sample**: open it (`.dotx`: `open_template(path)`) and fill it; its styles rule.
- **New file**: `new_document(theme, brand)` below.
- **Someone else's text to correct**: comments and tracked changes (section 4), not silent edits.

## 2. New document

```python
import sys
sys.path.insert(0, "<folder of this skill>/scripts")
from helpers import *

doc = new_document("istituzionale")          # also: verde, grafite, bordeaux; brand="#RRGGBB"
heading(doc, "Analisi")                      # heading(doc, text, level)
para(doc, "Testo.")
bullets(doc, ["Primo", "Secondo"]); numbered(doc, ["Passo uno", "Passo due"])
add_table(doc, ["Voce", "Importo"], [["Licenza", euro(120)], ["Totale", euro(120)]], caption="Costi")
callout(doc, "Il messaggio da non perdere.", "In sintesi")
add_image(doc, "g.png", width_mm=150, alt="Cosa mostra il grafico", caption="Andamento")
signature_block(doc, ["Per il cliente", ("Per il fornitore", "Anna Bianchi")])
add_page_number_footer(doc.sections[0])      # "Pagina X di Y"
save(doc, "out.docx")                        # always save(); overwrite=True only to redo your own output
```

Pick the shape from the kind of document (details in `references/design.md`):

| Kind | Build with | Do not add |
|---|---|---|
| Letter | `letter(doc, sender, recipient, place_date, subject, paragraphs, signer, ...)` | cover, TOC, headings |
| Report | `title_block(...)`; over ~6 pages `cover(...)` + `add_toc(doc, title="Sommario")` | cover on 2 pages |
| Offer | `cover(...)`, `add_header`, TOC if long, price table with "Totale", `signature_block` | |
| Minutes | `title_block(doc, title, subtitle, {"Data": ..., "Presenti": ...})`, decisions in `callout`, actions table | cover |

Rules:

1. Styles, not manual formatting; always `para`/`heading`/`style(doc, name)`: `add_paragraph(style="List Bullet")`
   fails on documents without that style and leaves an empty paragraph behind.
2. No blank paragraphs for spacing. Numbers and dates Italian (`num`, `euro`, `date_it`), one currency.
3. TOC title goes in `add_toc(title=...)`, never as a heading (it would list itself). After `save`, with Word:
   `render.py out.docx --update-toc final.docx` and deliver `final.docx`. It refuses external content, non-local fields
   and results whose links would differ. Without Word or when refused: `update_fields_on_open(doc)`
   before saving and tell the user the TOC fills in when they open the file and accept the update.
4. Images with alt text, at most the text width (160 mm). Colour never the only signal.
5. One wide table: `doc.add_section()`, `landscape(doc.sections[-1])`, and back: `doc.add_section()`, `portrait(doc.sections[-1])`.
6. Over a page limit: cut words, not the type size, margins or spacing.
7. Footnotes, content controls, equations and new native charts are not supported: use a "Note" section and
   `bar_chart` images.

## 3. Read or edit an existing document

`python scripts/describe.py in.docx` outlines the file.
`p.text` omits tracked insertions. Previews show the saved value of external,
user-name and file-path fields; their PDF is not a deliverable. `.doc` must be converted to `.docx` first (LibreOffice, or the user saves it
from Word). A digitally signed file (`describe.py` says so) loses the signature with any edit: ask first.

**Never assign `run.text` or `paragraph.text` on an existing file**: it deletes drawings, footnote references and
fields in that run. Use `replace_text(doc, old, new)` (body, tables, headers, footers; returns how many) or
`set_text(paragraph_or_run, text)` (not on paragraphs with tracked changes; `\n` and `\t` become breaks and tabs). Text bound to a document property is
left alone: change the property. Added rows, paragraphs, lists, chart data: `references/editing.md`.

## 4. Comments and tracked changes (outputs are new files)

```bash
python scripts/comments.py in.docx c1.docx --author "Nome Cognome" add "entro 30 giorni" "Verificare il termine."
python scripts/comments.py c1.docx list
python scripts/comments.py c1.docx c2.docx --author "Nome Cognome" reply 0 "Confermato."
python scripts/comments.py c2.docx c3.docx resolve 0
python scripts/track.py in.docx t1.docx --author "Nome Cognome" replace "30 giorni" "60 giorni"
python scripts/track.py t1.docx t2.docx --author "Nome Cognome" delete "Il presente articolo decade."
python scripts/track.py t2.docx t3.docx --author "Nome Cognome" insert-after "Art. 4" " (rinnovo)"
python scripts/track.py t3.docx t4.docx --author "Nome Cognome" insert-paragraph "Testo dell'ultimo comma." "Testo del nuovo comma."
python scripts/revisions.py verify in.docx t4.docx
python scripts/render.py t4.docx --revisions --montage
```

PowerShell 5.1 drops **double quotes** in arguments: use a UTF-8 file with
`--text-file` / `--new-file` (track.py) or `--phrase-file` / `--text-file` (comments.py) instead.

`track.py` keeps the first run's formatting, works in body, headers and footers, and never crosses hyperlinks,
content controls, field results or others' revisions. A match inside a longer word or number ("30 giorni" in "130
giorni") stays (`--partial` forces it); `--first` stops at the first one. Anchor `insert-paragraph` on the article's
last paragraph; after a heading it uses the heading's next style. Several matching paragraphs need `--first`.
Read the context of each change. No change, no output file. Exit 1 with "NOT changed" lines (notes, comments, charts, alternative text) means
incomplete: the rest is in the output, tell the user what stayed (`replace_text` returns them in `.left`).
`revisions.py verify` must report 0 before you hand over a redlined file (a file re-saved by another editor also shows
markup changes; resolving an old comment gives 1). `accept`/`reject` refuse Strict files and revision types they do not handle.
Legal text: only the edits asked for, listed.

## 5. Look at it before delivering (mandatory)

1. `python scripts/describe.py out.docx --check` must report 0 problems (on a user's file: add `--against in.docx`
   and introduce none).
2. If the app offers a rendering tool (in zero1code load the `office` skill or this one, then `document_render`;
   dpi 80), use it; otherwise `python scripts/render.py out.docx --montage`. Then **open the images and look**, every
   page. If you cannot read images, tell the user the layout was not checked. Check:
   - cover: title block and data table only, no header or page number;
   - no nearly empty page, no heading or lead-in left at the bottom, signatures with their text;
   - tables: nothing clipped or wrapped badly, header repeated, total visible, air before the next text;
   - figures: legible labels, caption on the same page; TOC filled and not listing itself.
3. Fix, render again (3 rounds at most).
4. Say what was not checked (no renderer: layout not seen); a LibreOffice preview can differ from
   Word. Previews load no linked content.
