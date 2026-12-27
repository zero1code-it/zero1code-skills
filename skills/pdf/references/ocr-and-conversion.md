# OCR, hard tables, conversion to PDF

## Scanned PDFs

`describe.py` lists the pages without a text layer. `python scripts/pdftool.py ocr scan.pdf cercabile.pdf` adds an
invisible Italian text layer to those pages only (`--lang ita+eng` for mixed text); the image is unchanged. It needs
Tesseract with the language data (Apache-2.0; `winget install UB-Mannheim.TesseractOCR`, with the user's ok) and an
environment that allows external programs; otherwise the command says which is missing.

Without it, tell the user the PDF is a scan and there is no OCR engine here: install Tesseract, ask for the original
digital file, or let them type the few values needed. Read page images only if you can actually see them. OCR makes
mistakes on numbers, codes, tax IDs and IBANs: ask the user to check them.

## Tables without ruling lines

`tables` finds tables from their lines; it warns (exit 2, page numbers) when rows with numbers clearly stay outside them or
run together, as in Word and Excel tables with horizontal rules only. Text-only rows and two-column lists without lines
(a price list set with tabs) are not extracted and exit is still 0: its NOTE counts them and shows the first ones. If they
belong to a table, use `text --layout --out f.txt` and split on the columns, or in
Python `page.extract_table({"vertical_strategy": "text", "horizontal_strategy": "text"})` (pdfplumber). Check totals.

## Conversion to PDF

- **Word, Excel, PowerPoint**: use the app's conversion or rendering tool if there is one. Otherwise the render script
  of that skill, which opens the file with macros off and writes the PDF in a new folder:
  `python ..\docx\scripts\render.py C:\path\in.docx --out C:\path\nuova-cartella` (`xlsx` and `pptx` have their own).
  Never drive Office with hand-written COM commands: macros would run and Office could stay open. With neither, say so;
  rebuilding from Markdown with `make_pdf.py` changes the layout.
- **HTML**: Edge prints it with no extra install (CSS `@page { size: A4; margin: 20mm }`), to a new file name. Only for
  HTML you wrote or trust: the page can load remote content.

  ```powershell
  & "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --headless --disable-gpu --no-pdf-header-footer --print-to-pdf="C:\path\out.pdf" "file:///C:/path/in.html"
  ```
