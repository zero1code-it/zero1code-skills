---
name: pdf
description: >
  Legge, crea e modifica file PDF: estrae testo, tabelle e immagini, unisce, divide, riordina e ruota pagine, aggiunge
  filigrane e numeri di pagina, comprime, compila moduli, confronta due versioni, crea PDF A4 da Word, Markdown, HTML o
  testo (offerte, verbali, relazioni). Da usare quando l'utente nomina un PDF ("PDF", "unisci PDF", "dividi PDF",
  "estrai il testo", "tabella dal PDF", "compila il modulo", "comprimi PDF", "filigrana", "converti in PDF", "merge PDFs",
  "split PDF", "extract text", "fill the form", "convert to PDF") o consegna un .pdf, anche scansionato (OCR solo se
  disponibile). Tratta i casi italiani: PDF firmati digitalmente (PAdES, mai modificati), allegati PEC e fatture,
  file .p7m. Non per modificare liberamente il testo di un PDF, né per Word, Excel e PowerPoint.
license: MIT
metadata:
  version: "2.0.0"
  category: Office
  author: "zero1code"
  summary: "Legge, crea e modifica PDF: estrae testo e tabelle, unisce, divide, compila moduli, confronta versioni; gestisce PAdES e .p7m."
  groups: ["Office e documenti"]
---

# PDF files with pypdf, pdfplumber and reportlab (beta)

Reply in the user's language. A PDF is a printed page, not an editable document: text, tables and forms are recovered
or overlaid, not edited like Word. When the content must really change (rewrite a paragraph, a price, a clause), **ask
for the source file** (Word, Excel, Markdown) and export again; rebuild from the extracted text only if there is none,
and say that the layout will differ.

## 0. Tools

```powershell
python scripts/describe.py --libs      # what is installed (cryptography: only for AES)
pip install "pypdf>=7.2" pdfplumber reportlab pillow pypdfium2    # if missing or older; ask the user first
```

**pypdf 7.2 or later is required** (security fix): the scripts stop with an older one. All these libraries have
permissive licences. PyMuPDF (`fitz`) is AGPL: not used.

| Script (`scripts/`, run with `python`) | Use |
|---|---|
| `describe.py FILE [--check]` | pages, metadata, protection, signatures, forms (also XFA), scanned or not; recognises `.p7m`/XML |
| `pdftool.py render\|ocr\|overlay\|merge\|split\|pages\|rotate\|crop\|stamp\|compress\|decrypt\|encrypt\|text\|tables\|images\|fields\|fill\|flatten\|diff` | `--help` lists the arguments |
| `make_pdf.py IN.md OUT.pdf` | designed A4 PDF from Markdown: report, offer, letter, one-page sheet |
| `make_form.py SPEC.json OUT.pdf` | new fillable form |

## 1. Always start here

1. `python scripts/describe.py file.pdf` first:
   - **not a PDF** (`.p7m`, `daticert.xml`, `.eml`): `references/italia.md`;
   - **digitally signed**: do not modify (section 7);
   - **encrypted**: see Passwords; never guess or bypass;
   - **XFA form**: cannot be filled here, say so;
   - **no text layer**: scanned (section 2).
2. Always write a new name. No command replaces an existing file without `--force` (only if the user asked).
3. Open the result (`describe.py out.pdf`) and report pages, size, what changed.

## 2. Read

```powershell
python scripts/pdftool.py text in.pdf --pages 1-3
python scripts/pdftool.py text in.pdf --layout --out in.txt   # columns kept; use --out, not ">" (accents)
python scripts/pdftool.py tables in.pdf out\tabelle           # CSV with ";"; --xlsx for one workbook
python scripts/pdftool.py images in.pdf out\img
python scripts/pdftool.py ocr scan.pdf cercabile.pdf          # scanned pages: needs Tesseract
```

Exit code 2 from `text` or `tables`: something was **not** read (pictures, numeric rows without lines, `testo non leggibile`, XFA). `tables`: read its NOTE too. Show a few rows and the total of a table: never trust numbers silently (`1.234,50` is text). Tables drawn
without lines, OCR details and what to do without Tesseract: `references/ocr-and-conversion.md`. Never invent the
content of a scan you cannot read.

## 3. Manipulate

Pages are 1-based; ranges `2-5`, lists `3,1,5-7`, `end` for the last page.

```powershell
python scripts/pdftool.py merge out.pdf a.pdf b.pdf c.pdf            # the OUTPUT comes first
python scripts/pdftool.py split in.pdf out\parti --every 5            # or --ranges "1-3,4-9"
python scripts/pdftool.py pages in.pdf out.pdf "3,1,5-end"           # extract and/or reorder
python scripts/pdftool.py rotate in.pdf out.pdf "2,4" 90             # clockwise; 180, 270, -90
python scripts/pdftool.py crop in.pdf out.pdf --margins 10,15,10,10  # mm cut from what is visible: l,t,r,b
python scripts/pdftool.py stamp in.pdf out.pdf --watermark "BOZZA" --footer "Pagina {n} di {N}" --header "Riservato"
python scripts/pdftool.py compress in.pdf out.pdf --quality 70       # keep the original if no gain
```

- Bookmarks, fields, layers and attachments are kept (`merge` renames clashing fields `doc2.`). `split` does **not**
  copy attachments into the parts (warning; `--attachments` to do it).
- `crop` and black boxes only hide: the content stays in the file. For real redaction use a redaction tool.
- `stamp`: light see-through watermark, header/footer moved to a free band. Look at the result.
- **Passwords**: add `--ask-password`: a window opens and the user types it. Never ask for it in chat, never put it in
  a command or file. No desktop: the user runs the command in their own terminal (`--password-env VAR` they set).
  `encrypt` uses it too. Changing a protected file, `decrypt` included, needs the **owner** password, and the copy is
  **not** protected (warning): say it, offer `encrypt`. Never try dictionaries or "unlockers".
- Text with quotes (PowerShell 5.1 drops them from arguments): put it in a UTF-8 file, `stamp ... --texts t.json`
  (`{"header": "Il \"Cliente\""}`); for `make_pdf.py` use the front matter.

## 4. Forms (read `references/forms.md` before filling or creating)

```powershell
python scripts/pdftool.py fields modulo.pdf                       # name, type, current value, allowed states
python scripts/pdftool.py fill modulo.pdf out.pdf valori.json     # add --flatten for the copy to send or archive
python scripts/make_form.py spec.json nuovo.pdf                   # create a fillable form
python scripts/pdftool.py render noform.pdf prev --grid           # no fields: read the coordinates,
python scripts/pdftool.py overlay noform.pdf out.pdf testi.json   # write over it, then render and check
```

`fill` takes text or numbers (never `null` or objects), refuses read-only fields, unknown choices and too long values,
and writes nothing if a value does not stick.
Exit code 2 (text does not fit, or calculated totals not recalculated): fix it before delivering. Never tick consents or sign for the user. XFA forms (Adobe LiveCycle) are refused: say why.

## 5. Create (read `references/design.md`)

`python scripts/make_pdf.py offerta.md offerta.pdf --type offerta [--theme verde] [--brand "#7A1F2B"]`. Types
`relazione|offerta|lettera|scheda|documento` (default `auto`): cover, contents, tables with totals, charts, callouts,
signature blocks, embedded fonts. A front matter key the type does not print is refused. Never invent data: `[DA COMPLETARE: ...]` and say so. The user's own template or style
wins over these themes. From Word, Excel, PowerPoint or HTML: `references/ocr-and-conversion.md` (never drive Office by
hand). Italian: A4, `1.234,50 €`, `2 dicembre 2026`. Output is **not tagged**: not PDF/UA nor PDF/A.

## 6. Compare two versions

`python scripts/pdftool.py diff v1.pdf v2.pdf`: text, field values, comments, attachments and drawing; added or removed
pages are recognised. Exit 0 = identical; 1 = text or values differ; 2 = only other things differ. Each `NOT COMPARED`
line (also with exit 1) names a page: render it in both files and look. Summarise the substantive changes (amounts,
dates, clauses) with their page.

## 7. Italian cases (`references/italia.md`)

- **Digitally signed PDF (PAdES)**: any change, even "save as", invalidates the signature; `pdftool.py` refuses. A
  changed copy (`--allow-break-signature`, only if the user accepts) is **unsigned** and named so; keep the original.
- **`.p7m`** is a signed envelope, not a PDF: extracting it needs the user's ok, and the `.p7m` is kept.
- **PEC**: `daticert.xml` and `postacert.eml` are not PDFs (the PDF is attached inside the `.eml`). FatturaPA is XML:
  a `.pdf` is only a courtesy copy.

## 8. Look before handing over (mandatory)

For anything you created, filled, stamped or overlaid, first `python scripts/describe.py out.pdf --check` (overlaps,
text off page, blank pages, cut fields). Then render and look: if the app offers a rendering tool (in zero1code load the
`office` skill or this one, then `document_render`; dpi 80), use it; otherwise
`python scripts/pdftool.py render out.pdf prev --dpi 80` and open every PNG.

Look for: cut or overlapping text; empty boxes (missing glyphs), wrong accents or `€`; a heading alone at the bottom; a
split signature block; half-empty pages; squeezed columns or wrapped amounts; unreadable chart labels; values off their
line; a stamp hiding text. Fix the source and render again (at most 3 rounds, then say what is left). If you cannot
render or cannot read images, tell the user the layout was **not** visually checked. Then report: output path, what
changed, size, what could not be verified.

## Known limits

No free editing of existing text, no real redaction, no repair of badly damaged files (try `pages in.pdf out.pdf
"1-end"`), no PDF/A or PDF/UA, no digital signing (keys never pass through here), no XFA.
