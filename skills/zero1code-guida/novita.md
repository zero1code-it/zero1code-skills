---
# Una sezione «## <versione>» per ogni versione pubblicata sul portale (la versione pubblica dell'app, es. 1.3.0),
# la più recente in alto; punti brevi, in italiano semplice, solo cose che l'utente nota. Mai citare l'origine del motore.
# prepare-portal.ps1 rifiuta la pubblicazione se la prima sezione non è la versione che si sta pubblicando.
---

# Novità di zero1code

## 1.5.8

- **Skill aziendali**: le skill assegnate dalla tua azienda arrivano da sole sul PC, sono in sola lettura e, se non ti servono, le puoi spegnere.
- **Pannello Skill più chiaro**: ogni skill ha una riga di sintesi e l'autore, i gruppi si possono annidare e «Dettagli per l'agente» mostra la descrizione completa che l'agente legge.
- **Una sola finestra «Novità»**: skill nuove e novità dell'app compaiono insieme, con i pulsanti per aprirle subito.
- **Skill per i documenti**: le skill per Word, Excel e PowerPoint ora si chiamano `zero1code-docx`, `zero1code-xlsx` e `zero1code-pptx` (l'app le sostituisce da sola) e si aggiornano da sole. Nuova skill `zero1code-pdf` per i PDF: estrae testo e tabelle, unisce e divide file, compila moduli, crea PDF e legge i file firmati e i `.p7m`.
- **Skill ritirate**: quelle tolte dal catalogo vengono rimosse da sole.
- **Code review e revisione di sicurezza**: capiscono anche le richieste in italiano. La revisione di sicurezza copre più linguaggi (Java, C#, Go, PHP, ABAP, Terraform, Kubernetes).
- **Pagina Plugin in italiano**: mostra solo i plugin pubblicati da zero1code; i plugin sperimentali non compaiono più.
- **Più italiano**: messaggi della shell e comandi con la barra (`/`) in italiano. In Impostazioni → Generali trovi «Licenze di terze parti».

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
