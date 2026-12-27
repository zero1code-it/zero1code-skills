# Forms

## Fill an existing form

`fields`, then `fill` with a JSON of field names (nested ones as `persona.nome`). XFA forms are refused. The values
are read back before writing: if a field did not take its value the command fails, lists it and writes nothing.
Read-only and signature fields, choices not in the list and values over the field's maximum length are refused.
A value is text or a number (kept as typed: `3.10` stays `3.10`), or a list of them for a multiple choice; `null`,
`true`/`false`, objects and other lists are refused with the field name. A form whose `/Parent` chain loops is
reported as damaged.
Scripts in the form are not run: if it computes totals, `fill` warns and exits 2. Text fields are drawn with an embedded font, wrapped in multiline
fields and shrunk down to 7 pt. If it still does not fit, the command prints `WARNING` and **exits 2** (the file is
written, with `…`): do not deliver it, shorten the value with the user. Buttons take `"Yes"` or `"/Yes"`; unknown
states are refused.

`flatten` draws only the fields filled now or without a drawing (or with an empty one); every other field keeps what it shows (a warning
and exit 2 if that visibly differs from its stored value). Exception: if the form asks viewers to redraw
(NeedAppearances), a field without a format script whose drawing differs from its value is redrawn from the value.

## Create a fillable form

`python scripts/make_form.py spec.json modulo.pdf [--theme verde] [--brand "#RRGGBB"]`

```json
{"title": "Richiesta di abilitazione", "org": "Officine Belvedere S.p.A.", "intro": "Consegnare al responsabile.",
 "sections": [{"title": "Dati del richiedente", "fields": [
   {"name": "cognome", "label": "Cognome", "half": true, "required": true},
   {"name": "nome", "label": "Nome", "half": true, "required": true},
   {"name": "reparto", "label": "Reparto", "type": "choice", "options": ["Prelievo", "Spedizioni"]},
   {"name": "turno", "label": "Turno", "type": "radio", "options": ["Mattino", "Pomeriggio"]},
   {"name": "note", "label": "Note", "type": "multiline", "lines": 5},
   {"name": "privacy", "label": "Ho letto l'informativa", "type": "checkbox", "required": true}]}],
 "signatures": ["Firma del richiedente", "Firma del responsabile"]}
```

Types: `text` (default), `date`, `multiline`, `choice`, `radio`, `checkbox`. Two consecutive `half` fields share a row.
Tab order is the order in the spec; every field has its label as tooltip (read by screen readers). Blank editable
fields are drawn by the viewer with its standard fonts. Render it, then fill it with long test values and render again.

## A form without fields (scan or "printed" form)

1. `python scripts/pdftool.py render modulo.pdf prev --grid --dpi 90`: look at the image; the grid is in millimetres
   from the top left corner of the page as shown.
2. Write the spec: `x`, `y` = top left of the space to fill, `w`, `h` in mm (`y` = a little above the ruled line, so
   that `y + h` sits on it). Tall boxes wrap. `"check": true` puts an X in a box; `"comb": 16` spaces 16 characters
   evenly (tax code boxes); `page` defaults to 1.
   Other keys, or a `check` that is not `true`/`false`, are refused.
   `[{"page": 1, "x": 68, "y": 34, "w": 120, "h": 6, "text": "Niccolò Bianchi"}, {"x": 21, "y": 123, "w": 4, "h": 4, "check": true}]`
3. `python scripts/pdftool.py overlay modulo.pdf compilato.pdf spec.json`, then **render the result and look at every
   value**: on the line, not over labels, nothing cut. Correct the coordinates and repeat.
4. Tell the user it is text written over the page, not form data.
