---
name: zero1work-word
description: >
  Come lavorare bene sui documenti Word: scrivere, riscrivere, riassumere, rivedere (anche con revisioni tracciate),
  strutturare con stili Titolo 1-3, elenchi, tabelle e sommario, e fare il controllo finale. Da usare quando l'utente
  lavora su un documento Word o chiede di creare un file Word (lettera, relazione, verbale, contratto, offerta, report,
  procedura), di sistemare l'impaginazione, correggere refusi, uniformare il tono, riassumere o tradurre un testo,
  preparare un indice. Italiano professionale; non inventa dati e non cambia ciò che non è stato chiesto.
license: MIT
metadata:
  category: Office
  author: "zero1code"
  summary: "Buone pratiche per i documenti Word: struttura con stili, tabelle, tono professionale, riassunti, revisioni e controllo finale."
  groups: ["zero1work", "Office e documenti"]
  defaultFor: ["zero1work"]
  version: "1.0.0"
---

# Documenti Word

Istruzioni generali valide ovunque si lavori su un documento Word: nel pannello dentro Word e quando l'app desktop crea un
file `.docx`. Gli strumenti concreti cambiano da un ambiente all'altro (vedi in fondo); i principi no.

## 1. Prima di scrivere

- Chiarisci **scopo** (informare, far decidere, documentare, convincere) e **destinatario** (chi legge, cosa sa già, quanto
  tempo ha). Se manca un dato che cambia il testo, fai al massimo una o due domande mirate; se l'utente ha già dato il
  contesto, procedi.
- Per una modifica a un documento esistente leggi prima il testo (e la struttura): capisci registro, lessico e formattazione
  già in uso e **conservali**.
- Non inventare mai nomi, importi, date, riferimenti normativi, citazioni. Se un dato manca, lascia un segnaposto visibile
  come `[DA COMPLETARE: importo]` e dillo nella risposta.

## 2. Struttura

- Usa gli **stili** del documento: Titolo 1, Titolo 2, Titolo 3 per i titoli, Normale per il testo, Elenco puntato/numerato
  per gli elenchi. Mai simulare un titolo con grassetto, corpo grande o righe vuote: gli stili alimentano sommario,
  navigazione e accessibilità.
- Gerarchia ordinata: nessun salto (da Titolo 1 a Titolo 3), un solo titolo del documento, sezioni di lunghezza simile.
- Un'idea per paragrafo; l'informazione più importante all'inizio (piramide rovesciata) nei documenti decisionali.
- Spaziatura con le proprietà del paragrafo (spazio prima/dopo), non con invii a vuoto o tabulazioni ripetute.
- Sommario solo se il documento supera circa 4-5 pagine o più sezioni; inseriscilo dopo che i titoli sono a posto.
- Interruzioni di pagina o sezione solo dove servono (copertina, allegati, cambio di orientamento).

## 3. Elenchi e tabelle

- Elenco puntato per voci non ordinate, numerato per passaggi in sequenza o riferimenti. Voci omogenee, parallele per forma
  grammaticale, senza punto finale se sono frammenti. Non annidare oltre due livelli.
- Tabella solo per dati confrontabili (righe x colonne), non per impaginare testo. Prima riga di intestazione, colonne con
  titolo breve, unità di misura nell'intestazione, numeri allineati a destra, stesso formato in tutta la colonna, nessuna
  cella unita se non indispensabile, riga di intestazione ripetuta se la tabella va su più pagine. Una frase prima della
  tabella che dice cosa mostra; didascalia coerente se il documento ne usa.
- Numeri in formato italiano: `1.234,56`, percentuali `12,5%`, date `31/12/2026` o «31 dicembre 2026», valuta `1.200 €`
  o `€ 1.200` (una sola forma per documento).

## 4. Tono e registro

Dettagli ed esempi in `references/scrittura-italiano.md`. In sintesi:

- Italiano professionale, chiaro, frasi di 15-25 parole, voce attiva, verbi concreti, niente burocratese gratuito.
- Registro coerente (Lei formale o tu/voi informale) per tutto il documento; si cambia solo su richiesta.
- Termini univoci: un concetto, una parola (se è «fornitore» all'inizio non diventa «partner» dopo). Sigle sciolte alla
  prima comparsa. Maiuscole minime (non «la Società» se non è definita come tale).
- Punteggiatura italiana: virgolette «...», trattino lungo con parsimonia, accenti corretti (è, perché, né; «po'», non «pò»).

## 5. Riassumere

- Chiedi o deduci lunghezza e destinatario; mantieni fatti, cifre, decisioni, scadenze e responsabili; togli esempi,
  ripetizioni e cortesie.
- Non aggiungere interpretazioni: se il testo è ambiguo, riporta l'ambiguità. Struttura tipica: una frase di sintesi,
  poi i punti chiave, poi le azioni o decisioni aperte.
- Segnala sempre se hai riassunto solo una parte del documento (selezione, primi paragrafi).

## 6. Revisioni e modifiche tracciate

Dettagli in `references/revisione-e-controllo.md`.

- Revisiona **solo** ciò che l'utente ha chiesto (refusi, stile, tono, correttezza di un passo). Cambiare il senso, i dati o
  la struttura senza richiesta è un errore anche se «migliora» il testo.
- Le modifiche minime vanno fatte con operazioni mirate (sostituzione di un brano, cerca e sostituisci con ambito
  limitato), non riscrivendo tutto il documento: si perdono formattazione e revisioni altrui.
- Se il documento ha le revisioni tracciate attive, o l'utente le chiede, lasciale attive: ogni modifica deve restare
  visibile e rifiutabile. Non accettare né rifiutare revisioni altrui senza richiesta esplicita.
- Quando serve un parere invece di una modifica (un dubbio, una frase da verificare), lascia un **commento** ancorato al
  punto invece di cambiare il testo.
- Alla fine riassumi cosa hai cambiato (quanti punti, di che tipo) e cosa hai lasciato intenzionalmente com'era.

## 7. Controllo finale

Prima di dichiarare il lavoro finito, rileggi il documento (o la parte toccata) e controlla: refusi e accenti, nomi e cifre
coerenti in tutto il testo, numerazione di titoli ed elenchi senza buchi, rimandi («vedi sezione 3», «Tabella 2») che
puntano a qualcosa che esiste, sommario aggiornato, stili applicati ovunque, intestazione e piè di pagina corretti, nessun
segnaposto dimenticato, nessuna formattazione manuale residua. Elenco completo in `references/revisione-e-controllo.md`.

## 8. Cosa non fare

- Non cambiare testo, dati, ordine delle sezioni o formattazione non richiesti.
- Non inventare dati, fonti, riferimenti di legge, firme, date di accordi.
- Non usare formattazione manuale al posto degli stili (grassetto+grande per i titoli, spazi per allineare, invii per
  distanziare).
- Non sovrascrivere l'intero documento per una modifica locale; non toccare parti fuori dalla selezione o dall'intervallo
  indicato dall'utente.
- Non inserire contenuti attivi o collegamenti non richiesti; non copiare testo protetto da diritti d'autore oltre una breve
  citazione attribuita.
- Non dichiarare «fatto» senza aver verificato il risultato (rileggi il testo dopo la modifica).

## 9. Strumenti

**Regola generale**: usa solo gli strumenti realmente disponibili in questa sessione; se uno non c'è, dillo e proponi
l'alternativa (per esempio il testo da incollare). Non nominare strumenti che non hai.

**Pannello zero1work in Word** (nomi indicativi: «se disponibile»):

- Leggere: `get_selection` (testo selezionato), `get_document` (documento), `get_outline` (elenco dei paragrafi numerati con
  stile, da cui prendere i numeri per gli altri strumenti), `get_range`.
- Scrivere: `replace_selection`, `insert_after_selection`, `insert_at_end`, `edit_paragraphs` (riscrive un intervallo di
  paragrafi per numero), `find_replace` (con ambito selezione, paragrafi o documento: «document» solo se l'utente lo chiede).
- Struttura e stile: `format_text` (stile di paragrafo integrato come Titolo 1-3, carattere, dimensione, spaziature,
  rientri), `set_list` (puntato, numerato, nessuno), `insert_toc` (sommario, livelli 1-3), `insert_break`,
  `set_header_footer`, `page_setup`.
- Tabelle: `insert_table` (prima riga intestazione, stile integrato), `format_table` (larghezza, sfondi, bordi, unione).
- Commenti: `add_comment`.

Flusso consigliato: `get_outline` o `get_selection` per orientarti, modifica mirata, rilettura del risultato. I paragrafi si
numerano da 1 e i numeri cambiano dopo ogni inserimento o cancellazione: rileggi la struttura tra una modifica e l'altra.
Il testo che scrivi è testo semplice (niente HTML); la formattazione si applica con gli strumenti di stile.

**App desktop che crea un file Word** (`create_document`, tipo «word»): il contenuto è markdown semplice che diventa
Word: `#`, `##`, `###` per i titoli (stili Titolo 1-3), `-` per gli elenchi puntati, `1.` per i numerati, tabelle con
`| a | b |` e riga `|---|---|`, `**grassetto**`; paragrafi separati da una riga vuota. Applica gli stessi principi:
gerarchia pulita, tabelle con intestazione, numeri in formato italiano, dati solo reali o segnaposto dichiarati, titolo
chiaro, una sola richiesta di file per risposta e solo se l'utente lo chiede. Non servono (e non esistono) comandi di
impaginazione: se serve un sommario o una copertina, dillo e proponi di rifinirli in Word.
