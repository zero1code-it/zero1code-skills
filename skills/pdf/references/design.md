# Designed PDFs with make_pdf.py

## Types (`--type`, or `type:` in the front matter)

| type | What it produces |
|---|---|
| `auto` (default) | `relazione` for a long text with 3+ `##` sections, otherwise `documento` |
| `documento` | title block on page 1, running header and footer (minutes, notes) |
| `relazione` | cover, clickable contents (3+ headings), bookmarks, header, footer |
| `offerta` | cover with client, number, date, validity; contents only if long |
| `lettera` | letterhead, recipient on the right (window envelope), date, subject, signature kept with the text |
| `scheda` | coloured title band, one page (text shrinks a little; a warning if it still does not fit) |

## Front matter

Between two `---` lines at the very top, `key: value`, `;` for a line break inside a value:
`type, theme, brand, title, subtitle, org, address, author, date, recipient, number, validity, subject, signer, role`.

Each type prints only its own keys (`type`, `theme`, `brand` always apply). A key with a value that the type does not
print, or written twice, is an error and no file is written:

| type | keys it prints |
|---|---|
| `relazione` | title, subtitle, org, author, date, recipient, number, validity |
| `offerta` | the same, plus address (the sender, on the cover) |
| `lettera` | title (only if there is no `subject`, or equal to it), org, address, date, recipient, subject, signer, role (with signer) |
| `scheda` | title, subtitle, org |
| `documento` | title, subtitle, org, author, date |

`author` is also accepted by every type when `org` is absent (it takes its place) or identical to it. The `# Title`
line counts as `title`. Keys may be capitalised; lines starting with `#` inside the block are comments; any other line
that is not `key: value` is an error.

```markdown
---
type: offerta
org: Aurora Sistemi S.r.l.
recipient: Officine Belvedere S.p.A.; Via dell'Industria 14; 40100 Bologna
number: 2026/147
date: 27 dicembre 2026
validity: 60 giorni
---
# Offerta per la digitalizzazione del magazzino
## 1. Contesto
> **In sintesi.** Rientro atteso in 20 mesi.

Tabella: Corrispettivi, IVA esclusa
| Voce | Quantità | Importo |
|---|---|---|
| Analisi (giornate) | 12 | 7.800,00 € |
| Totale | | 7.800,00 € |

```grafico barre
Titolo: Flusso di cassa (migliaia di euro)
Anno 0: -48,6
Anno 1: 21,4
```

```firme
Per il fornitore: Giulia Ferri
Per il cliente: Il legale rappresentante
```
```

- Charts: `barre`, `barre-orizzontali`, `linea`; one series each, Italian numbers, values printed on the chart (negative
  bars also change colour, and keep the minus sign). A chart is a drawing without alt text: state the message in the
  title or in the text next to it.
- Chart values are printed as typed: decimals, `%`, `€` (`3,125`, `12,5%`); more than 15 digits are refused.
- `barre` with names or amounts too wide for their column are drawn as horizontal bars; a crowded `linea` turns its
  labels (values in a row above the plot), and with too many points stops with an error. Other chart types are refused.
- Horizontal bars fit one page: at most 31.
- A callout, a table cell or a chart taller than one page, or category names too long for a horizontal chart, stop
  with an error and no file.
- Tables: number columns align right, a row starting with `Totale` is set off, the header repeats on every page.
- Callout: lines starting with `>`. Page break: a line with `---`.
- Not supported: images, links, nested lists, merged cells, several chart series. For those use HTML + Edge.

## Themes

`istituzionale` (default), `verde`, `grafite`, `bordeaux`; `--brand "#RRGGBB"` replaces the main colour. A brand
colour too light for white text (contrast under 4.5:1) is darkened and the script says so: tell the user.
**If the user has their own template or document, their style wins**: build from their Word/HTML file, do not apply
these themes.

## Accessibility and standards

Real selectable text, embedded fonts, title, language, bookmarks, clickable contents. The files are **not tagged**: no
PDF/UA (no reading-order structure, no alt text) and no PDF/A. If the user needs either, export from Word with
"tags for accessibility" / "PDF/A", then verify with a validator (veraPDF, PAC).
