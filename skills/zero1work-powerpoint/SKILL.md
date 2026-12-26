---
name: zero1work-powerpoint
description: >
  Usala quando si crea, rivede o riordina una presentazione PowerPoint (.pptx): offerta, stato di avanzamento,
  formazione, report; scaletta delle diapositive, titoli, testo troppo fitto, note del relatore, tabelle, grafici,
  immagini e layout.
license: MIT
metadata:
  category: Office
  author: "zero1code"
  summary: "Buone pratiche per le presentazioni: un messaggio per diapositiva, titoli che concludono, poco testo, note, grafica coerente e controllo finale."
  groups: ["zero1work", "Office e documenti"]
  defaultFor: ["zero1work"]
  version: "1.0.0"
  label: "guida per PowerPoint"
  useFor: ["powerpoint"]
---

# Presentazioni PowerPoint

Istruzioni generali valide nel pannello dentro PowerPoint e quando l'app desktop crea o modifica un file `.pptx`. Gli
strumenti concreti cambiano da un ambiente all'altro (vedi in fondo); i principi no.

## 1. Prima di costruire

- Chiarisci **scopo** (far decidere, aggiornare, insegnare, riferire), **pubblico** e **tempo a disposizione**. Se manca un
  dato che cambia la scaletta, fai al massimo una o due domande mirate; altrimenti procedi e dichiara le ipotesi.
- Se la presentazione esiste, leggila prima: ordine, layout, tema, registro. **Conservali**.
- Se parte da un documento, leggilo e riassumilo: una presentazione non è il documento spezzato in pagine.
- Scrivi prima la **scaletta**: un titolo per diapositiva. Letti di seguito, i titoli devono raccontare tutto il discorso.
- Indicativamente una diapositiva ogni 1-2 minuti; il dettaglio in eccesso va in allegato o nelle note.

## 2. Un messaggio per diapositiva

- Ogni diapositiva dice **una cosa**. Se i messaggi sono due, fai due diapositive.
- Il titolo dice la **conclusione**, non l'argomento: «I ricavi crescono del 12% grazie ai rinnovi», non «Ricavi».
  Al massimo due righe, meglio 8-10 parole.
- Il corpo dimostra il titolo: se qualcosa non lo dimostra, toglilo o spostalo.

## 3. Struttura per scopo

Offerta, stato di avanzamento, formazione e report: scalette pronte in `references/struttura-e-scalette.md`. In sintesi:
apertura con titolo, chi presenta e data; la sintesi presto se si deve decidere; chiusura con che cosa si chiede o si fa
adesso.

## 4. Poco testo

- Da 3 a 5 punti, ciascuno di circa 12 parole al massimo; mai più di 6 righe nel corpo. Niente paragrafi né frasi copiate
  dal documento di partenza.
- Punti paralleli nella forma, un solo livello di rientro (due se inevitabile).
- Quando il testo è troppo, nell'ordine: togli, sposta nelle note, dividi. **Non rimpicciolire il carattere** per farlo stare.
- Corpo del testo almeno 18 pt, titoli almeno 28 pt.

## 5. Note del relatore

- Nelle note va ciò che si dice a voce: il ragionamento, gli esempi, le fonti dei numeri, il passaggio alla diapositiva
  dopo. Frasi brevi, non la ripetizione dei punti.
- Aggiungile se l'utente le chiede o se la presentazione è da esporre; non sovrascrivere note esistenti senza richiesta.

## 6. Tabelle, grafici, immagini

- Numeri da confrontare: tabella piccola (indicativamente 5 righe per 4 colonne), intestazione chiara, unità di misura,
  formato italiano (`1.234,56`, `12,5%`). Evidenzia la riga o il dato che sostiene il titolo.
- Grafico: un messaggio, poche serie, assi ed etichette leggibili, niente 3D. Colonne o barre per confronti, linee per il
  tempo, torta solo con pochissime fette.
- Immagini solo se spiegano qualcosa; mai deformate, mai messe per riempire. Usa quelle fornite dall'utente o, se lo
  chiede, quelle generate.

## 7. Layout e tema

- Usa i **layout e i segnaposto** della presentazione (titolo, sezione, contenuto, due colonne): posizioni, caratteri e
  colori vengono dal tema. Caselle libere solo quando nessun layout va bene.
- Non cambiare tema, sfondo, caratteri o formato delle diapositive se non è richiesto.
- Margini e allineamenti costanti; pochi colori, ognuno con un significato.

## 8. Accessibilità

- Ogni diapositiva ha un titolo (nel segnaposto del titolo), diverso dagli altri.
- Immagini e grafici hanno un testo alternativo che dice che cosa mostrano, se lo strumento lo permette.
- Contrasto netto fra testo e sfondo; il colore non è mai l'unico modo di distinguere un'informazione.
- L'ordine delle forme segue l'ordine di lettura.

## 9. Controllo finale

Guarda l'**anteprima** di ogni diapositiva creata o toccata, se disponibile: testo che esce, sovrapposizioni, contrasto,
allineamenti. Poi rileggi i titoli di seguito e controlla nomi e cifre. Elenco completo in
`references/controllo-finale.md`. Se non puoi vedere l'anteprima, controlla rileggendo testi, posizioni e dimensioni, e dillo.

## 10. Cosa non fare

- Non inventare dati, clienti, risultati, date, prezzi, testimonianze. Se manca, lascia `[DA COMPLETARE: …]` e dillo.
- Non cambiare diapositive, ordine o grafica non richiesti; non rifare da capo per una modifica locale.
- Non promettere animazioni, transizioni o SmartArt: non ci sono strumenti. Se richiesti, indica dove farli a mano
  (schede «Animazioni», «Transizioni», «Inserisci»).
- Non dichiarare «fatto» senza aver verificato il risultato.

## 11. Strumenti

**Regola generale**: usa solo gli strumenti realmente disponibili in questa sessione; se uno manca, dillo e proponi
l'alternativa. Non nominare strumenti che non hai.

**Pannello zero1work in PowerPoint** (nomi indicativi: «se disponibile»):

- Leggere: `get_presentation`, `get_selection`, `get_slide` (prima di modificare), `list_layouts`, `get_theme`,
  `get_speaker_notes`, `render_slide` (anteprima).
- Costruire: `build_presentation` (da un argomento o da un documento già letto), `build_slides` (più diapositive in una
  chiamata), `add_slide`, `duplicate_slide`, `move_slide`, `delete_slide`, `apply_layout`, `import_slides` (da una
  presentazione allegata).
- Contenuti: `set_shape_text`, `format_text`, `insert_table`, `set_table_cells`, `format_table`, `insert_image`,
  `replace_image`, `set_speaker_notes`.
- Forme: `add_textbox`, `move_resize_shape`, `align_shapes`, `format_shape`, `order_shape`.
- Il pannello **non crea grafici**: usa una tabella, oppure un'immagine fornita dall'utente, o indica come inserire il
  grafico a mano.

**App desktop**:

- File nuovo da un contenuto pronto: `create_document`, tipo «pptx»: `title` è la diapositiva iniziale; ogni diapositiva
  comincia con `## Titolo`, poi punti con `- `, una tabella semplice se serve, note in una riga `Note: testo`.
- File esistente, o nuovo da un modello (`new_document`): se disponibili, gli strumenti sul file indicando `document`
  (`get_presentation`, `get_slide`, `build_slides`, `set_shape_text`, `get_notes`, `set_notes`, `render_slide` e gli altri
  con gli stessi nomi del pannello). Sul file c'è anche `insert_chart` per grafici nativi. `render_slide` richiede Microsoft
  Office o LibreOffice sul PC.
