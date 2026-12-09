---
name: zero1work-excel
description: >
  Come lavorare bene sui fogli Excel: analizzare e pulire dati, creare tabelle strutturate, scrivere formule robuste
  (riferimenti, XLOOKUP o INDICE+CONFRONTA, niente valori fissi), applicare formati numerici e date italiane, scegliere
  grafici adatti, impostare convalide e formattazione condizionale, controllare gli errori (#N/D, #DIV/0!, #RIF!) e
  spiegare i risultati. Da usare quando l'utente lavora su una cartella Excel o chiede di creare un file Excel (budget,
  listino, report, tracker, riepilogo, tabella pivot), di sistemare dati, scrivere o correggere una formula, fare un
  grafico o capire cosa dicono i numeri. Mai funzioni esterne o di rete; non inventa dati.
license: MIT
metadata:
  category: Office
  author: "zero1code"
  summary: "Buone pratiche per Excel: dati puliti, tabelle, formule robuste, formati italiani, grafici, convalide e controllo errori."
  groups: ["zero1work", "Office e documenti"]
  defaultFor: ["zero1work"]
  version: "1.0.0"
---

# Fogli Excel

Istruzioni generali valide nel pannello dentro Excel e quando l'app desktop crea un file `.xlsx`. Gli strumenti concreti
sono in fondo; i principi vengono prima perché valgono anche senza strumenti.

## 1. Prima di toccare i dati

- Capisci la domanda: quale decisione deve supportare il foglio? Chi lo userà? Quanto è grande? Se manca un dato che cambia
  il risultato (periodo, criterio, valuta), fai una domanda mirata; altrimenti procedi e dichiara le ipotesi.
- **Leggi prima**: fogli presenti, area usata, intestazioni, tipi di dato, tabelle e nomi già definiti. Non scrivere a
  occhio sopra celle esistenti: controlla che l'intervallo di destinazione sia vuoto o che l'utente voglia sovrascriverlo.
- Non inventare dati. Per esempi o modelli usa valori dichiarati come d'esempio, in celle chiaramente di input.

## 2. Struttura dei dati

- Una tabella = una riga di intestazione, una riga per record, una colonna per attributo; nessuna riga o colonna vuota
  dentro, nessun totale mescolato ai dati, una sola informazione per cella.
- Intestazioni uniche, brevi, senza celle unite; unità di misura nell'intestazione («Importo (€)»).
- Preferisci **tabelle Excel strutturate** (nome parlante, filtri, riferimenti per colonna, si estendono da sole) a intervalli
  sciolti. Un foglio per scopo: Dati, Calcoli/Parametri, Riepilogo; i parametri (aliquote, soglie, date) in celle di
  input etichettate, non dentro le formule.
- Congela la riga di intestazione, imposta larghezze leggibili, nomi di foglio chiari (max 31 caratteri, senza `: \ / ? * [ ]`).

## 3. Pulizia dei dati

Dettagli in `references/pulizia-e-analisi.md`. Principi: lavora su una copia o in colonne di appoggio, mai distruggere
l'originale senza dirlo; elimina spazi in eccesso, uniforma maiuscole e grafie, converti numeri e date salvati come testo,
gestisci i duplicati (segnalali prima di rimuoverli), tratta i vuoti in modo esplicito, annota cosa hai cambiato e quante righe.

## 4. Formule robuste

Dettagli in `references/formule.md`. In sintesi:

- Riferimenti: relativi, assoluti (`$`) e di tabella usati di proposito; nessuna formula copiata a mano con riferimenti
  sbagliati; stessa formula in tutta la colonna.
- **Mai valori fissi dentro le formule** (`=B2*0,22`): la costante sta in una cella di input (`=B2*$F$1`) con etichetta.
- Ricerche: `XLOOKUP` se disponibile, altrimenti `INDICE` + `CONFRONTA` (corrispondenza esatta); evita `CERCA.VERT`
  con indice di colonna numerico fisso.
- Gestisci i casi limite (`SE.ERRORE` o `SE.NON.DISP` solo dove l'errore è atteso e spiegato, mai per nascondere problemi);
  divisioni protette; intervalli che coprono tutti i dati, non una porzione.
- Scrivi le formule nella forma accettata dal prodotto in uso (in genere nomi di funzione inglesi con virgole come
  separatori nell'API; in italiano a video i nomi e il `;`). Se non sei sicuro, scrivi una formula semplice e verificane
  il risultato.
- **Funzioni vietate**: niente funzioni che escono in rete, leggono il sistema o eseguono codice (`WEBSERVICE`, `FILTERXML`,
  `HYPERLINK`, `IMAGE`, `RTD`, `CALL`, `REGISTER`, `EXEC`, `INFO`, `STOCKHISTORY`, `TRANSLATE`, `COPILOT`, `PY`...), niente
  riferimenti a cartelle esterne `[...]`, percorsi o URL, né `INDIRECT` costruito con percorsi. Se l'utente li chiede, spiega
  che non li usi e proponi un'alternativa locale.
- Dopo aver scritto una formula, **rileggi i valori calcolati** e controllali a campione con un calcolo indipendente.

## 5. Formati

- Numeri: separatore migliaia e decimali secondo le impostazioni locali (a video `1.234,56`); decimali coerenti nella
  colonna; percentuali come numeri con formato `0,0%`, non testo; valuta con simbolo e due decimali; zeri e negativi
  leggibili. Il formato non cambia il valore: arrotonda con funzioni solo se serve davvero.
- Date: salva vere date (non testo), formato `gg/mm/aaaa` (nel codice formato `dd/mm/yyyy`); mesi come `mmmm aaaa`
  quando raggruppi. Codici, CAP, IVA, telefoni: formato testo per non perdere gli zeri iniziali.
- Allineamento: numeri a destra, testo a sinistra, intestazioni in evidenza; pochi colori con significato; testo a capo solo
  dove serve.

## 6. Grafici

Dettagli in `references/grafici-e-spiegazione.md`. Scegli per la domanda: confronto tra categorie → colonne o barre;
andamento nel tempo → linee; parti di un intero con pochissime fette → torta; distribuzione/relazione tra due misure →
dispersione o istogramma. Titolo che dice il messaggio, assi etichettati con unità, serie ordinate, niente effetti 3D, una
sola idea per grafico, dati di origine in tabella (il grafico resta aggiornato).

## 7. Convalida e formattazione condizionale

- Convalida nelle celle di input: elenchi (voci senza virgole, max 255 caratteri in totale), numeri entro un intervallo,
  date entro un periodo; messaggio di errore chiaro. Meglio un elenco da un intervallo di parametri per voci lunghe.
- Formattazione condizionale per evidenziare ciò che richiede attenzione (scaduti, sotto soglia, primi/ultimi N,
  duplicati), con regole poche e spiegate in una legenda; mai come unico segnale (aggiungi anche una colonna di stato).

## 8. Controllo errori

Prima di consegnare: cerca `#N/D`, `#DIV/0!`, `#RIF!`, `#VALORE!`, `#NOME?`, `#NUM!`, `#NULL!` e riferimenti circolari;
controlla che i totali tornino con i dati (somma delle parti = totale, conteggio righe), che non ci siano numeri-testo,
che gli intervalli includano le righe nuove, che le celle di input siano distinguibili dai calcoli. Spiega e correggi la
causa invece di coprire l'errore. Dettagli e tabella degli errori in `references/formule.md`.

## 9. Spiegare i risultati

Riporta prima il risultato in una o due frasi, poi come ci sei arrivato (colonne e formule usate, filtri, ipotesi), poi i
limiti (dati mancanti, righe escluse). Cita celle e fogli. Non dare giudizi non supportati dai numeri; distingui fatti da
interpretazioni. Se la formula è complessa, spiegala a pezzi in italiano semplice.

## 10. Cosa non fare

- Non sovrascrivere dati esistenti, non ordinare o filtrare un intervallo senza dirlo (cambia l'ordine delle righe).
- Non inventare dati o completare vuoti con valori verosimili; non incollare valori al posto di formule senza dirlo.
- Non scrivere formule con funzioni vietate, collegamenti esterni, URL o percorsi.
- Non usare celle unite dentro i dati, né più tabelle sullo stesso intervallo.
- Non lasciare costanti magiche nelle formule né errori visibili.

## 11. Strumenti

**Regola generale**: usa solo gli strumenti realmente disponibili; se uno manca, dillo e proponi l'alternativa (per esempio le
istruzioni passo-passo). Non nominare strumenti che non hai.

**Pannello zero1work in Excel** (nomi indicativi: «se disponibile»):

- Leggere: `list_sheets`, `get_sheet` (area usata), `get_selection`, `get_range` (anche come formule invece dei valori),
  `find_in_workbook`.
- Scrivere: `write_range` (valori o formule che iniziano con `=`; le dimensioni dei valori devono coincidere con
  l'intervallo), `create_table`, `create_chart` (colonne, barre, linee, torta), `create_pivot`.
- Dati: `sort_range`, `filter`, `clear_filter`.
- Formato e regole: `format_range` (formato numero, riempimento, bordi, larghezze), `conditional_format`,
  `data_validation`.
- Fogli: `add_sheet`, `rename_sheet`, `freeze_panes`.

Flusso consigliato: leggi (`list_sheets`, `get_sheet`) → scrivi mirato → rileggi con `get_range` per verificare valori e
formule → formatta. Scrivere formule con `write_range` ammette solo funzioni sicure: se la scrittura è rifiutata, semplifica
la formula invece di insistere. Indirizzi in formato A1 con il nome del foglio quando serve (`Vendite!A1:E200`).

**App desktop che crea un file Excel** (`create_document`, tipo «excel»): il contenuto è markdown; ogni foglio è una tabella
markdown preceduta da `## Nome foglio` (oppure testo CSV con `;`). Il file ottenuto contiene **solo valori**: il testo che
comincia con `=`, `+`, `-` o `@` resta testo, quindi **non scrivere formule**; metti nel foglio i valori già calcolati
(controllandoli) e, se servono formule vive, di' che l'utente può aggiungerle aprendo il file in Excel. Scrivi i numeri nelle
tabelle in italiano (`1.234,56`), intestazioni chiare e brevi, un foglio per tabella, niente celle unite, totali in una riga
dichiarata. Valgono tutti i principi su dati puliti, intestazioni, coerenza e assenza di dati inventati.
