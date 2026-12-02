---
name: zero1code-pdf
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
  category: Office
  author: "zero1code"
  summary: "Legge, crea e modifica PDF: estrae testo e tabelle, unisce, divide, compila moduli, confronta versioni; gestisce PAdES e .p7m."
  groups: ["Office e documenti"]
---

# PDF files with pypdf, pdfplumber and reportlab (beta)

Reply in the user's language. A PDF is a printed page, not an editable document: text, tables and forms are recovered
or overlaid, not edited like Word. Say so when the user expects to rewrite a paragraph; offer to rebuild the document
(Word via `zero1code-docx`, or section 5) from the extracted text.

## 0. Check the tools first (Windows, PowerShell)

```powershell
python -c "import pypdf, pdfplumber, reportlab; print('ok')"     # else: pip install pypdf pdfplumber reportlab pillow
python -c "import cryptography"                                    # only for AES-encrypted PDFs: pip install cryptography
```

Licences: pypdf BSD, pdfplumber MIT, reportlab BSD, cryptography Apache-2.0/BSD, pillow HPND. All permissive.
Optional, never assumed: **Tesseract** (OCR, Apache-2.0: `winget install UB-Mannheim.TesseractOCR`, plus the `ita`
language data), **LibreOffice** or **Microsoft Word** (docx to PDF), **Edge** (HTML to PDF, present on Windows).
PyMuPDF/`fitz` is AGPL: not used here; if the user wants it for speed, they install it themselves and must accept the
AGPL terms for anything they distribute.

Scripts live next to this file (`scripts/`, run with `python`):

| Script | Use |
|---|---|
| `describe.py FILE [--check]` | what the file is: pages, sizes, metadata, encryption, signatures, form fields, text layer vs scanned, OCR tools. Also recognises `.p7m`/XML files that are not PDFs |
| `pdftool.py merge\|split\|pages\|rotate\|crop\|stamp\|compress\|decrypt\|encrypt\|text\|tables\|images\|fields\|fill\|flatten\|diff` | all the operations below; `--help` lists the arguments |
| `make_pdf.py IN.md OUT.pdf` | A4 PDF from Markdown or text, Arial, accents, footer "Pagina X di Y" |

## 1. Always start here

1. `python scripts/describe.py file.pdf`. It tells you, before you touch anything:
   - **not a PDF** (`.p7m`, `daticert.xml`, `.eml`): go to `references/italia.md`;
   - **digitally signed**: do not modify (section 7);
   - **encrypted**: ask the user for the password; never try to guess or bypass it (section 3);
   - **no text layer**: scanned, go to section 2b.
2. Never overwrite the input: write to a new name. `pdftool.py` refuses `OUT == IN`.
3. After writing, open the result again (`describe.py out.pdf`) and report pages, size and what changed.

## 2. Read

**Text** (page by page; `--layout` keeps columns and spacing, useful for invoices and tables without lines):

```powershell
python scripts/pdftool.py text in.pdf --pages 1-3
python scripts/pdftool.py text in.pdf --layout > in.txt
```

**Tables** to CSV (`;` separated, UTF-8 with BOM so Excel on an Italian PC shows accents) or one Excel workbook:

```powershell
python scripts/pdftool.py tables in.pdf out\tabelle            # p1_t1.csv, p1_t2.csv ...
python scripts/pdftool.py tables in.pdf out\tabelle --xlsx     # tables.xlsx, one sheet per table
```

pdfplumber finds tables from ruling lines. For tables drawn without lines, use `text --layout` and split on the
columns, or tune `page.extract_table({"vertical_strategy": "text", "horizontal_strategy": "text"})` in Python. Always
show the user a few rows and the total to confirm the extraction is complete, never trust numbers silently:
amounts such as `1.234,50` are text, convert with care.

**Images and metadata**: `pdftool.py images in.pdf out\img`; metadata and page sizes with `describe.py`.

### 2b. Scanned PDFs (OCR is optional)

`describe.py` reports pages without a text layer. Then:

- **Tesseract found** (`tesseract --list-langs` shows `ita`): either `ocrmypdf -l ita+eng in.pdf out.pdf` if installed
  (MPL-2.0, needs Ghostscript), or render and read the pages yourself:

  ```python
  import pypdfium2 as pdfium, subprocess          # pip install pypdfium2 (Apache-2.0/BSD)
  pdf = pdfium.PdfDocument("in.pdf")
  for i, page in enumerate(pdf):
      page.render(scale=300 / 72).to_pil().save(f"p{i+1}.png")
      subprocess.run(["tesseract", f"p{i+1}.png", f"p{i+1}", "-l", "ita"], check=True)   # p1.txt
  ```

  OCR makes mistakes on numbers, codes, tax IDs and IBANs: say so and ask the user to check them.
- **No OCR engine**: say it clearly ("il PDF è una scansione e sul PC non c'è un motore OCR") and propose: install
  Tesseract (command above), ask for the original digital file, or let the user type the few values needed. Do not
  invent the content and do not guess from the page images unless you can actually see them.

## 3. Manipulate

All commands write a new file. Pages are 1-based; ranges `2-5`, lists `3,1,5-7`, `end` for the last page.

```powershell
python scripts/pdftool.py merge out.pdf a.pdf b.pdf c.pdf
python scripts/pdftool.py split in.pdf out\parti --every 5            # or --ranges "1-3,4-9" (one file per range)
python scripts/pdftool.py pages in.pdf out.pdf "3,1,5-end"           # extract and/or reorder
python scripts/pdftool.py rotate in.pdf out.pdf "2,4" 90             # clockwise; 180, 270 or -90 also
python scripts/pdftool.py crop in.pdf out.pdf --margins 10,15,10,10  # mm to cut: left,top,right,bottom
python scripts/pdftool.py stamp in.pdf out.pdf --watermark "BOZZA" --footer "Pagina {n} di {N}" --header "Riservato"
python scripts/pdftool.py compress in.pdf out.pdf --quality 70      # reports sizes; keep the original if no gain
```

- `stamp` uses Helvetica: plain Latin text with accents and `€` is fine; for other scripts build the overlay with a
  TTF font (see `make_pdf.py` `register`).
- `crop` hides content outside the new box but does not remove it from the file: for redaction use a real
  redaction tool, never a crop or a black rectangle drawn over text (the text stays selectable underneath).
- Compression recompresses images and drops duplicate objects. Scans compress most; text PDFs barely.
- **Passwords**: pass the password the user gave through an environment variable, not on the command line (history):
  ```powershell
  $env:PDF_PW = Read-Host "Password"      # typed by the user, never stored in files
  python scripts/pdftool.py decrypt in.pdf out.pdf --password-env PDF_PW
  python scripts/pdftool.py encrypt in.pdf out.pdf --password-env PDF_PW      # protect with AES-256
  Remove-Item Env:PDF_PW
  ```
  `decrypt` works only with the correct password: never remove a protection without it, never try dictionaries or
  "unlockers". Other commands accept `--password-env` to open a protected file.

## 4. Forms

```powershell
python scripts/pdftool.py fields modulo.pdf                       # name, type, current value, allowed states
python scripts/pdftool.py fill modulo.pdf out.pdf valori.json     # {"cognome": "Rossi", "consenso": "/Yes"}
python scripts/pdftool.py fill modulo.pdf out.pdf valori.json --flatten    # fields become fixed text
python scripts/pdftool.py flatten out.pdf definitivo.pdf
```

`fill` refuses unknown field names (typos would silently do nothing). Checkboxes and radio buttons take the state
shown by `fields` (`/Yes`, `/Off`, `/1`...). Without `--flatten` the fields stay editable and viewers redraw them;
flatten for the copy that is sent or archived. A PDF without fields (a scanned or "printed" form) cannot be filled
this way: overlay text at coordinates with a reportlab canvas merged by `page.merge_page` after checking positions on a
rendered page, and tell the user it is an overlay. XFA forms (old Adobe LiveCycle) are not supported: say so.

## 5. Create

- **From Markdown or text** (offers, minutes, reports): write the text, then
  `python scripts/make_pdf.py offerta.md offerta.pdf --title "Offerta n. 12" --author "Rossi Srl"`. A4, margins
  22 mm, headings, lists, pipe tables, bold/italic, `---` = page break, footer "Pagina X di Y", Arial so that `è à ù €`
  render correctly (falls back to Helvetica, which also covers Italian accents). Check the result with
  `pdftool.py text out.pdf` and, if the user needs to see it, open it.
- **From Word (.docx)**: build or edit the document with `zero1code-docx`, then convert, best fidelity first:
  ```powershell
  # Microsoft Word installed (uses the real layout):
  $w = New-Object -ComObject Word.Application; $d = $w.Documents.Open("C:\path\in.docx", $false, $true)
  $d.ExportAsFixedFormat("C:\path\out.pdf", 17); $d.Close($false); $w.Quit()
  # else LibreOffice: python ..\zero1code-docx\scripts\render.py in.docx   (writes the PDF and PNG previews)
  ```
  Use absolute paths. If neither is installed, rebuild from Markdown with `make_pdf.py` and say the layout differs.
  Fonts must be installed on the PC doing the conversion; otherwise they are substituted.
- **From HTML**: Edge prints it with no extra install (CSS `@page { size: A4; margin: 20mm }`):
  ```powershell
  & "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --headless --disable-gpu --no-pdf-header-footer `
    --print-to-pdf="C:\path\out.pdf" "file:///C:/path/in.html"
  ```
- Italian conventions: A4, `it-IT` number format (`1.234,50 €`), dates `2 dicembre 2026`, VAT/IBAN as text with
  no breaking line, page numbers "Pagina X di Y", PDF title and author set (they show in the viewer's tab).
- Accessibility basics for what you generate: real text (never a picture of text), a title, headings in order.

## 6. Compare two versions

```powershell
python scripts/pdftool.py diff v1.pdf v2.pdf       # unified diff of the text, page by page; exit 1 if different
```

It compares text only: layout, images and colours are not compared. Differences in hyphenation or line breaks can
appear as changes; read the diff, summarise what is substantive (amounts, dates, clauses) and quote the page. If a
file is scanned, compare only after OCR and warn about OCR noise.

## 7. Italian cases (read `references/italia.md` for details)

- **Digitally signed PDF (PAdES)**: it must not be modified in any way (rotate, stamp, compress, fill, merge,
  even "save as"): the signature stops validating. `pdftool.py` refuses by default on signed files. If the user needs
  a changed copy, it is an **unsigned** copy and must be named so; the signed original stays as is and the new
  document needs signing again. To use a signed PDF as one piece of a merge, tell the user the signature will not
  survive in the merged file. Reading text, tables and metadata is safe.
- **`.p7m`** is a CAdES signed envelope, not a PDF (often `fattura.pdf.p7m`): `describe.py` recognises it. Extracting
  the content is a separate step that needs the user's ok (it detaches the document from its signature, but the
  original `.p7m` must be kept, as it is the legally valid file). See `references/italia.md`.
- **PEC**: `daticert.xml` is the mail-receipt metadata, `postacert.eml` the original message; neither is a PDF. The
  PDF is the attachment inside the `.eml`. Invoices (FatturaPA) are XML, `.pdf` copies are courtesy copies.

## 8. Verify before handing over

1. `describe.py out.pdf` loads it and shows the expected page count; for forms `fields` shows the values.
2. Spot-check text with `pdftool.py text out.pdf --pages 1`: accents, euro sign, numbers.
3. Report: the output path, what changed, size before/after, and what could not be checked (no visual preview, no
   OCR engine, signature broken, table extraction approximate).

## Known limits

No free-form editing of existing PDF text, no real redaction, no repair of badly corrupted files (try `pdftool.py pages
in.pdf out.pdf "1-end"` to rebuild the structure), no PDF/A or PDF/UA conformance, no digital signing (the user signs
with their own tool, keys never pass through here), XFA forms unsupported.
