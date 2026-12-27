---
description: >
  Usala quando si crea un PDF, se ne legge o riassume il contenuto, si uniscono, dividono, ruotano o riordinano pagine,
  si compila un modulo, si aggiunge una filigrana o si esporta in PDF un file Office.
metadata:
  version: "1.0.0"
  label: "guida per i PDF"
  useFor: ["pdf"]
---

# Documenti PDF

Il PDF è un formato di **consegna**: si legge e si distribuisce, non si riscrive. Se l'utente dovrà modificare il testo,
proponi un file Word e il PDF solo come copia finale.

## 1. Scegli la strada giusta

| Richiesta | Strada |
|---|---|
| Un documento nuovo da consegnare | crea il PDF; se servirà modificarlo, crea il Word ed esportalo |
| Il PDF di un file Word, Excel o PowerPoint | esporta quel file, non riscriverne il contenuto |
| Domande, riassunto, dati da un PDF | leggi il testo e cita le pagine |
| Unire, dividere, estrarre, ruotare, riordinare | operazioni sulle pagine; si perdono segnalibri e campi compilabili (vedi 4) |
| Modulo da compilare | leggi prima i campi, poi compila |
| Cambiare una frase dentro un PDF | non si può in modo affidabile: chiedi il file di origine o proponi un documento nuovo |

## 2. Leggere e riassumere

- Leggi il documento prima di rispondere; indica la pagina dei dati importanti.
- Un PDF scansionato può non avere testo o averne di riconosciuto male: se il testo manca o è confuso, dillo e non
  ricostruire a intuito nomi, importi, date o codici.
- Nelle tabelle lette da un PDF le colonne possono slittare: controlla che i totali tornino prima di usare i numeri.
- Se hai letto solo una parte del documento, dillo.

## 3. Creare un PDF

- Un titolo, sezioni con titoli in ordine, paragrafi brevi, tabelle solo per dati confrontabili.
- Tabelle strette: poche colonne e intestazioni brevi. Una tabella larga sta meglio in Excel.
- Numeri e date in formato italiano: `1.234,56`, `31/12/2026`.
- Niente dati inventati: un'informazione che manca resta un segnaposto visibile, `[DA COMPLETARE: importo]`, e lo dici.

## 4. Pagine: unire, dividere, riordinare

- Leggi prima il numero di pagine. Le pagine si contano da 1 e possono non coincidere con i numeri stampati: se l'utente
  dice «pagina 5» e i due conteggi differiscono, chiarisci quale intende.
- Per unire, conferma l'ordine se non è evidente dai nomi o dalla richiesta.
- Dopo l'operazione controlla che il totale delle pagine torni.
- Unione, operazioni sulle pagine, filigrana e metadati creano un file **senza segnalibri e senza campi compilabili**: se c'è un
  modulo, compilalo prima. Se il risultato riporta l'avviso, dillo all'utente.
- L'originale non si tocca: il risultato è sempre un file nuovo, con un nome che dice cosa contiene.

## 5. Moduli

- Leggi l'elenco dei campi con nome, tipo e opzioni; usa i nomi esatti. Per caselle ed elenchi usa solo i valori previsti.
- Compila solo i campi per cui l'utente ha dato un valore. Elenca quelli rimasti vuoti e quelli dubbi.
- Non compilare mai firme, consensi o dichiarazioni al posto dell'utente: segnala dove deve intervenire.
- Rendi i valori non modificabili solo se l'utente lo chiede: dopo non si correggono più.
- Se il PDF non ha campi veri (modulo solo disegnato), dillo: non si può compilare con questi strumenti.

## 6. Limiti da dire chiaramente

- PDF protetto da password: serve una copia non protetta. Non chiedere la password in chat.
- PDF firmato digitalmente: ogni file ricavato non porta più una firma valida. Avvisa prima di procedere.
- Una filigrana segnala («BOZZA»), non protegge. Coprire un testo non lo cancella: per nascondere dati riservati bisogna
  toglierli dal file di origine e rifare il PDF.
- I file ricavati non conservano allegati, script e contenuti multimediali dell'originale.

## 7. Strumenti

**Regola generale**: usa solo gli strumenti realmente disponibili; se uno manca, dillo e proponi l'alternativa.

**App desktop** (nomi indicativi: «se disponibile»):

- Leggere: `read_document` (testo), `pdf_info` (pagine, dimensioni, metadati, campi del modulo; non dà il testo).
- Creare: `create_document` con tipo «pdf» (contenuto in markdown, come per Word); `export_pdf` per un file Office, che
  richiede Microsoft Office o LibreOffice sul PC.
- Pagine: `pdf_merge` (nell'ordine indicato), `pdf_split` (al massimo 5 file per volta), `pdf_pages` (estrai, elimina,
  ruota, riordina).
- Altro: `pdf_fill_form`, `pdf_watermark`, `pdf_metadata` (titolo, autore, oggetto, parole chiave).

I file nuovi vanno nella cartella Risultati dopo l'approvazione dell'utente.

**Pannello in Word, Excel e PowerPoint**: gli strumenti `pdf_*` non ci sono; per lavorare su un PDF rimanda all'app desktop.

## 8. Controllo finale

Numero di pagine atteso, ordine giusto, campi compilati riletti, nome del file chiaro. Riferisci che cosa hai creato e che
cosa resta da fare all'utente.
