---
# Una sezione «## <versione>» per ogni versione pubblicata sul portale (la versione pubblica dell'app, es. 1.3.0),
# la più recente in alto; punti brevi, in italiano semplice, solo cose che l'utente nota. Mai citare l'origine del motore.
# prepare-portal.ps1 rifiuta la pubblicazione se la prima sezione non è la versione che si sta pubblicando.
---

# Novità di zero1code

## 1.8.1

- **Skill più sicure**: gli aggiornamenti non toccano più le skill che hai creato o modificato tu.
- **Fix e interventi di performance**.

## 1.8.0

- **Uso del computer (sperimentale)**: l'agente può lavorare al posto tuo nelle app di Windows, usando mouse e tastiera. Si attiva da Plugin → «Uso del computer»; ogni app la autorizzi tu.
- **Skill per i documenti rinnovate**: Word, Excel, PowerPoint e PDF creano e modificano i file meglio.
- **Fix e interventi di performance**.

## 1.7.1

- **Ricerca web migliorata**: risultati più pertinenti e più affidabili.
- **Fix e interventi di performance**.

## 1.7.0

- **Genera immagini**: chiedi in chat un'immagine descrivendola a parole («crea un logo minimal per il portale CRM», «un'illustrazione per la homepage»). L'agente la genera e la salva nella cartella `assets` del progetto; in chat vedi l'anteprima e la apri a tutto schermo con un clic. Disponibile se il tuo piano include un modello per immagini; ogni immagine consuma credito.
- **Fix e interventi di performance**.

## 1.6.3

- **Scegli quando auto-compattare la conversazione**: in Impostazioni → Modelli trovi «Soglia di compattazione automatica». Di default la conversazione viene riassunta al 50% del contesto del modello: risposte migliori e più veloci, meno credito consumato.
- **Fix e interventi di performance**.

## 1.6.2

- **Il tuo piano a colpo d'occhio**: sopra il tuo nome compare il piano attivo.
- **Fix e interventi di performance**.

## 1.6.1

- **Risposte lunghe senza interruzioni**: l'agente non si ferma più a metà con «Raggiunto il limite di token in uscita». Ogni modello può usare tutto lo spazio di risposta che offre.
- **Fix e interventi di performance**.

## 1.6.0

- **Aggiornamenti automatici**: la nuova versione si scarica da sola in background. Al riavvio successivo l'app ti chiede di installarla prima di continuare.
- **Fix e interventi di performance**.

## 1.5.14

- **Fix e interventi di performance**.

## 1.5.13

- **Fix e interventi di performance**.

## 1.5.12

- **Modelli sempre aggiornati**: se i modelli disponibili cambiano, l'app li aggiorna da sola, senza doverla riavviare. Se il modello di una chat non c'è più, passa al modello predefinito e te lo segnala.
- **Fix e interventi di performance**.

## 1.5.11

- **Modello gratuito spiegato**: la guida spiega come funziona «01:free model (auto)» e quali dati non inserire.
- **Sicurezza**: aggiornati i componenti dell'app e dell'agente.
- **Fix e interventi di performance**.

## 1.5.9

- **Pannello Skill più chiaro**: ogni skill ha una riga di sintesi e l'autore, e i gruppi si possono annidare.
- **Una sola finestra «Novità»**: skill nuove e novità dell'app compaiono insieme, con i pulsanti per aprirle subito.
- **Skill aziendali**: se la tua azienda ti assegna delle skill, arrivano da sole; se non ti servono puoi spegnerle.
- **Nuove skill SAP**: per le aziende che le attivano, skill su SAP IS-U (dati anagrafici e apparecchi, letture, fatturazione, FI-CA, migrazione), BRIM, BRF+ e ABAP, con la mappa delle tabelle IS-U e le transazioni da usare.
- **Skill per i documenti**: Word, Excel e PowerPoint con le skill `zero1code-docx`, `zero1code-xlsx` e `zero1code-pptx`, e la nuova `zero1code-pdf` per i PDF: estrae testo e tabelle, unisce e divide file, compila moduli, crea PDF e legge i file firmati e i `.p7m`.
- **Revisioni del codice aggiornate**: `zero1code-code-review` e `zero1code-security-review` capiscono anche le richieste in italiano; la revisione di sicurezza copre più linguaggi (Java, C#, Go, PHP, ABAP, Terraform, Kubernetes e altri).
- **Pagina Plugin**: mostra solo i plugin verificati e pubblicati da zero1code.

## 1.5.0

- **Cerca nei file**: nella scheda File del pannello laterale la nuova casella «Cerca file» trova file e cartelle del progetto. Puoi scegliere cosa escludere dalla ricerca (di base si rispettano anche i file di esclusione come `.gitignore`).
- **Continua a generare**: se una risposta si ferma per un errore del modello, compare il pulsante «Continua a generare» e non serve riscrivere la richiesta.
- **Terminali dell'agente**: i terminali aperti dall'agente sono segnati «Agente» e, quando serve, «Sandbox». Se scrivi in uno di essi ne prendi il controllo; l'agente potrà solo leggerlo.
- **Risposte dopo la compressione**: in Impostazioni → Generali scegli se, quando i dettagli del lavoro sono compressi, restano visibili «Tutte le risposte» o «Solo la risposta finale».
- **Aggiornamenti**: in Impostazioni → Generali c'è il «Canale di aggiornamento» (Stabile o Sviluppo) e l'app spiega meglio perché un aggiornamento non riesce (per esempio spazio su disco insufficiente).
- **Correzioni e miglioramenti**: conversazioni lunghe più fluide, messaggi più chiari e diverse rifiniture a menu e pannelli.

## 1.4.9

- **Code review**: la nuova skill `zero1-code-review`, già installata, rivede le modifiche del progetto confrontandole con le regole del repository e con ciò che era stato chiesto. Chiedi all'agente «fai una code review delle modifiche».
- **Revisione di sicurezza**: la nuova skill `zero1-security-review`, già installata, cerca vulnerabilità nel codice (iniezioni, XSS, permessi, segreti) e segnala solo i problemi confermati. Chiedi «controlla la sicurezza di questo progetto».
- **Domande sull'app?** Chiedile all'assistente nella sezione Guida.

## 1.4.8

- **Benvenuto in zero1code Harness**: il tuo AI code-assistant.
- **Per iniziare**: accedi con il tuo account, crea un'area di lavoro sulla cartella di un progetto e apri una nuova sessione.
- **Guida e assistente**: nella sezione Guida trovi la guida completa e un assistente dedicato che risponde alle domande sull'uso dell'app.
- **Skill**: dal catalogo installi procedure pronte per l'agente. Quelle installate si aggiornano da sole, salvo quelle che hai modificato.
- **Supporto**: supporto@zero1code.it
