---
# Una sezione «## <versione>» per ogni versione pubblicata sul portale (la versione pubblica dell'app, es. 1.3.0),
# la più recente in alto; punti brevi, in italiano semplice, solo cose che l'utente nota. Mai citare l'origine del motore.
# prepare-portal.ps1 rifiuta la pubblicazione se la prima sezione non è la versione che si sta pubblicando.
---

# Novità di zero1code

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
