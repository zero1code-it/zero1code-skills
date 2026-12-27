---
name: pptx
description: >
  Crea, legge e modifica presentazioni PowerPoint (.pptx, .potx): presentazioni commerciali, stato avanzamento
  progetti, formazione, pitch, report trasformati in slide, modelli da compilare. Da usare quando l'utente chiede una
  presentazione ("slide", "presentazione", "deck", "PowerPoint", "presentation", "slides") o consegna un .pptx da
  modificare, tradurre, rifare nello stile, aggiornare nei numeri o riempire da un modello. Costruisce slide 16:9
  con titoli veri, grafici e tabelle nativi modificabili, immagini adattate con testo alternativo e note del
  relatore. Non per Word, Excel, PDF o link a Google Slides.
license: MIT
metadata:
  version: "2.0.0"
  category: Office
  author: "zero1code"
  summary: "Crea, legge e modifica presentazioni PowerPoint: slide 16:9 con grafici e tabelle modificabili, anche partendo da un modello."
  groups: ["Office e documenti"]
---

# PowerPoint decks with python-pptx

Reply in the user's language and write the slides in the language they asked for. Read a file in `references/` only
when you need it. Creating, editing and checking need no child process, network or pip install; only rendering does.

## 0. Tools

```bash
python scripts/describe.py --libs      # else: pip install python-pptx pillow
```

| Script | Use |
|---|---|
| `pptx_slides.py` | composed slides (below); re-exports everything in `helpers.py` |
| `helpers.py` | `new_deck`, charts, tables, pictures, notes, and safe edits of existing decks |
| `describe.py FILE [--check] [--original IN]` | what each slide holds; `--check` lists visual defects, unfilled placeholders and package damage, `--original` compares shape by shape and cell by cell (removals are problems; changed texts, alternative texts, amounts, chart values, places, links and slide order are listed; formatting is not compared); exit 1, or 2 if only something (SmartArt, embedded objects, 3D or newer charts, equations) was not checked |
| `render.py FILE --montage` | PNG of every slide + contact sheets (6 per sheet): PowerPoint via COM, else LibreOffice; `--layouts` shows a template's layouts |
| `replace_text.py IN OUT --map values.json` | fill template markers keeping formatting; OUT must be new; prints each change; exit 1 if a marker is missing or some occurrence remains |

## 1. Plan the story

1. Audience, and the one thing they must remember or decide.
2. One idea per slide. The title states the message ("I ricavi crescono del 12%", not "Ricavi"); read in order, the
   titles tell the whole story.
3. One visual element per slide, serving the message (design choices: `references/design.md`).
4. Vary the layout with the content (not two bullet slides in a row), without decoration for its own sake.
5. Detail goes in the speaker notes. At most ~6 bullets / 70 words on a slide, never over 120.

## 2. Build

```python
import sys
sys.path.insert(0, "<folder of this skill>/scripts")   # keep your script out of folders with received files
from pptx_slides import *

prs = new_deck(theme="istituzionale", brand=None, footer="Cliente · Riservato")   # themes: verde, grafite, bordeaux
cover(prs, "Il magazzino digitale ripaga in 20 mesi", "Officine Belvedere S.p.A.", "27 dicembre 2026")
points(prs, "Oggi perdiamo tempo a cercare i lotti", ["...", "..."], highlight=("40 min", "per trovare un lotto"),
       notes="Dati di novembre.")
closing(prs, "Chiediamo il via entro il 31 gennaio", ["Approvare il budget"], contact="Giulia Ferri")
prs.save("magazzino.pptx")
```

`brand="#0FA3B1"` becomes the primary colour (darkened, and said, if too light for text). Every function takes
`notes=`.

| Function | Slide | Elements |
|---|---|---|
| `cover(title, subtitle, date)` | cover | |
| `agenda(items, title="Agenda")` | numbered rows | 2-10 |
| `section(title, lead, number)` | divider | |
| `points(title, items, highlight=(value, caption))` | bullets + big number; without highlight numbered bands, an item may be `(heading, explanation)` | 2-6 |
| `comparison(title, (heading, [..]), (heading, [..]))` | two panels, right one highlighted | 1-7 each |
| `kpis(title, [(value, label, detail?)], note)` | big numbers | 2-5 |
| `chart_slide(title, categories, {name: values}, kind, message, unit)` | `column`, `bar`, `stacked`, `line`, `doughnut` | |
| `table_slide(title, header, rows, emphasize_last, note)` | table | <= 9 x 7 |
| `process(title, [(step, text?)])` | chevrons | 2-6 |
| `timeline(title, [(date, name, text?)])` | line of events | 2-6 |
| `quote(text, attribution)` | quotation | |
| `picture_text(title, path, alt, items)` | half-page picture + points | 1-5 |
| `closing(title, actions, contact)` | the request or next steps | 1-5 |

(`prs` is always the first argument.) A `ValueError` "too long" or "n items" means: shorten or split, do not force it.

Numbers and dates in Italian text are written the Italian way (`48.600 €`, `12,5%`, `27 dicembre 2026`).

- **The user's template or deck wins**: `new_deck("brand.potx")` (or `.pptx`) keeps its theme and layouts and
  ignores `theme`/`brand`; its slide size stays. Composed functions use its colours and layouts where they exist;
  otherwise `add_slide`. Choose layouts by looking: `python scripts/render.py brand.potx --layouts`.
- Anything the functions do not cover: use the layouts' placeholders for title and body, theme colours
  (`MSO_THEME_COLOR.ACCENT_1`), text >= 14 pt. Never draw a title as a text box.
- Charts and tables stay native and editable; never paste a chart as a picture.

## 3. Edit an existing deck

Put texts for `replace_text.py` in a UTF-8 JSON file (`--map`): quotes inside a PowerShell 5.1 argument get lost.
`--set "{{x}}=Y"` is for plain values. A match glued to a letter or digit ("Q3" in "Q30") is reported, not replaced
(`--partial` forces it).

Read it first (`describe.py`), change only what was asked, **save under a new name**, never reset formatting with
`text_frame.text = ...`. Recipes (text, new slide with the deck's layouts, table rows, chart data, duplicate,
reorder, templates): `references/recipes.md`.

`duplicate_slide` and `update_chart` accept only what they can redo without loss and otherwise refuse before changing
anything: then edit in PowerPoint, or build a new slide or chart.

A slide added with `add_slide` takes the transition the other slides share. Do not invent transitions or
animations. A digitally signed file (`describe.py` says so) loses its signature on any change: ask first.

## 4. Look at it, fix it, then hand over (mandatory)

1. `python scripts/describe.py out.pptx --check` (after an edit add `--original in.pptx`) until 0 problems (on a
   user's deck, report the ones that were already there instead of restyling it).
2. If the app offers a rendering tool (in zero1code load the `office` skill or this one, then `document_render`;
   dpi 80), use it; otherwise `python scripts/render.py out.pptx --montage`. **Open the images** and look for: text cut
   off, wrapped inside a word or a single word left on a line; overlaps; a slide half empty; a missing picture or
   bar; chart labels over bars or gridlines; unreadable contrast; colours against the user's style. Fix, render again.
   English number separators in a LibreOffice render are not defects.
3. If nothing can render, or you cannot read images, tell the user plainly that the layout was not looked at. From a
   sandboxed process `render.py` does not start PowerPoint: ask the user's permission to run it outside.
4. Tell the user: number of slides, what each carries, where the notes are, anything not verified.

## Limits

python-pptx creates no animations, transitions, SmartArt or video; existing ones are kept by edits. Fonts (Cambria, Calibri in our themes) are referenced by name. Overflow and overlap in the check
are estimates: the render decides.
