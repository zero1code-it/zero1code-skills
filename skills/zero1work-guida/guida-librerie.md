---
versione: 0.15.0
aggiornata: 2026-12-25
---

# Guida a zero1work: librerie, documenti e posta

Il resto della guida è in `guida.md`, nella stessa cartella.

## Librerie e cartelle

Una libreria è un nome più i documenti da consultare: cartelle, file singoli e, se vuoi, cartelle della posta. I file restano dove sono: vengono letti e indicizzati sul tuo computer. Quando fai una domanda, le parti dei documenti che servono per rispondere vengono inviate al servizio AI. Le due funzioni che inviano di più, la rilettura delle scansioni e la lettura approfondita, partono solo se le chiedi tu.

### Creare e usare una libreria

- La voce **Librerie** della barra laterale elenca le tue librerie. **Nuova libreria** chiede il **Nome** (fino a 60 caratteri, diverso dalle altre) e, con **Aggiungi cartella**, le cartelle; premi **Crea libreria**. Puoi aggiungere le cartelle anche più tardi.
- Se le cartelle sono una dentro l'altra, la finestra «Libreria creata» mostra gli avvisi: premi **Ho capito**.
- **Usa in chat** collega la libreria alla chat: l'assistente cerca e cita i documenti di quella libreria. Nella casella compare il chip «Libreria: …». Dal menu **+** (o dal chip) scegli «Dove cercare i documenti»: una libreria, «Tutte le librerie» o «Nessuna». «Gestisci le librerie…» apre la pagina.
- Nella pagina di una libreria tua: **Rinomina** (matita), **Usa in chat**, **Aggiorna ora**, **Elimina libreria**. Eliminare cancella solo la libreria e il suo indice, non i tuoi file.
- Nella sezione **Cartelle**, **Aggiungi cartella** aggiunge altre cartelle e il cestino toglie una cartella dalla libreria («Togliere … dalla libreria?»). I file non vengono toccati.
- Puoi aggiungere anche messaggi di posta salvati da Outlook (.msg, .eml): trascinali in una cartella da Outlook classico, oppure scaricali dal nuovo Outlook o da Outlook sul web.

### File singoli

- Nella pagina della libreria, la sezione **File singoli** ha **Aggiungi file…**: scegli uno o più documenti da qualsiasi cartella, senza aggiungere la cartella intera. Se ne aggiungono al massimo 100 per volta, 500 per libreria.
- Il cestino accanto a un file lo toglie dalla libreria («Togli file»): il file sul PC non viene toccato.
- Se un file è stato spostato o cancellato, sotto il nome compare «File non trovato: spostato, eliminato o cartella non raggiungibile».

### Archivi Outlook (.pst)

- Un archivio di Outlook (.pst) si può mettere in una cartella della libreria oppure aggiungere come file singolo: l'assistente ne legge i messaggi, con il testo degli allegati PDF, Word, Excel, PowerPoint, CSV e di testo (gli allegati scansionati non vengono letti con l'OCR). Si legge soltanto: nell'archivio non cambia nulla. Non serve collegare un account di posta.
- Se non si legge, compare tra i «file non letti» con il motivo: per esempio è protetto da password (toglila in Outlook), è in uso (chiudi Outlook e riprova) o è troppo grande (oltre 10 GB).

### Librerie aziendali

- Le prepara l'**amministratore**: compaiono da sole nella sezione **Aziendali** della pagina Librerie, con l'etichetta «Aziendale» oppure «Configurata dall’amministratore» (quelle obbligatorie).
- Sono in **sola lettura**: le usi in chat, ma non puoi rinominarle, eliminarle, cambiarne le cartelle, aggiungere file o posta, né togliere, sostituire o rileggere i loro documenti. La lettura approfondita non è disponibile. L'assistente non scrive in quelle cartelle. I documenti vengono letti con il tuo accesso di Windows.
- Quelle non obbligatorie si possono togliere dalla vista con **Nascondi**; per rivederle usa «Mostra librerie nascoste» in fondo alla pagina e poi **Mostra**.
- Se la prima volta compare «La tua azienda vuole collegare la cartella di rete …», premi **Consenti** solo se riconosci il nome del server; con **Non consentire** quelle librerie non vengono collegate (puoi consentire in seguito).
- «Cartella non raggiungibile»: controlla rete aziendale o VPN. L'app riprova da sola alla scansione successiva; puoi anche premere **Aggiorna ora**.

### Documenti della libreria

- Nella pagina della libreria, la sezione **Documenti** elenca i file (la posta non c'è), con i filtri **Tutti**, **Scansioni** e **Tolti** e il campo «Cerca per nome». «Mostra altri» continua l'elenco.
- **Togli**: il documento non viene più usato dall'assistente. **Il file resta sul PC**, non viene modificato né cancellato. Vale per tutte le tue librerie che usano la stessa cartella. Lo ritrovi nel filtro «Tolti», con **Rimetti**. Per un file singolo è una semplice rimozione dalla libreria e non compare tra i «Tolti».
- **Sostituisci…**: scegli un altro file (per esempio il Word originale al posto di una scansione). Il nuovo entra come file singolo e il vecchio viene tolto dalla libreria. Nessuno dei due file viene modificato, spostato o cancellato.
- Nelle librerie aziendali l'elenco si vede, senza azioni.

### Scansioni: «Rileggi con AI»

- Serve quando un PDF è una **scansione** (immagini di pagine): il testo letto dal computer può avere errori. L'app segnala questi documenti («Scansione», «Scansione in parte») e, in cima, quanti non sono ancora stati riletti (**Mostra scansioni**). Se non fai nulla, tutto funziona come prima.
- Se hai l'originale (Word o PDF con testo), conviene usare **Sostituisci…**: non consuma credito per la rilettura.
- Come si avvia: **Rileggi con AI** sul documento; oppure seleziona più documenti e premi **Rileggi N documenti**; oppure **Rileggi tutte le scansioni**. Compare sempre una conferma: parte solo premendo **Rileggi**.
- **Che cosa esce dal PC**: l'immagine intera di ogni pagina scansionata dei documenti che hai scelto viene inviata al servizio AI, con eventuali firme, timbri, foto e note a mano.
- **Consuma il tuo credito** e può richiedere molto tempo. Va avanti con il PC acceso e l'app aperta: se chiudi l'app, riprende da dove era. Se il credito finisce compare «Credito esaurito: la rilettura riprende quando torna disponibile.». Se la lettura approfondita è attiva per quei documenti, le loro informazioni vengono preparate di nuovo, con altro credito.
- **Ferma** (sul documento) o **Ferma la rilettura** (tutte): le pagine già lette restano salvate.
- **Punti incerti**: dove la lettura non è sicura compare il segno **[incerto]**. Con «Mostra i punti incerti» vedi la pagina e il brano: controllali sull'originale. Anche senza il segno, per dati importanti (importi, date, nomi) controlla sempre il documento originale.
- Se una rilettura non riesce, resta il testo di prima: puoi rilanciarla con **Rileggi con AI**.
- Non si possono rileggere: i file che non sono PDF (compresi i file firmati .p7m e le foto), la posta e gli archivi .pst, i documenti delle librerie aziendali, i PDF molto grandi (oltre 300 MB). Se compare «La rilettura con AI non è disponibile in questo momento.», riprova più tardi.

### Lettura approfondita

- Serve ad avere elenchi e confronti più completi su contratti, ordini, fatture e documenti simili: il servizio AI legge in anticipo il testo dei documenti della libreria.
- È **spenta di partenza**. Si accende per singola libreria con l'interruttore **Lettura approfondita** (nell'elenco delle librerie o nella pagina della libreria) e la conferma **Attiva**. Si spegne subito dallo stesso interruttore; le informazioni già preparate restano sul PC.
- Accendendola, **il testo di tutti i documenti di quella libreria viene inviato al servizio AI** (esclusi posta, archivi .pst e contenuti delle librerie aziendali). Una cartella condivisa con un'altra libreria che ha la lettura approfondita attiva continua a usarla.
- **Consuma credito in modo consistente** e può richiedere ore o giorni per le librerie grandi. Va avanti solo con il PC acceso e l'app aperta, e riprende da dove era.
- Avanzamento: sotto la libreria e le cartelle compaiono per esempio «Lettura approfondita in attesa di partire», la percentuale con la barra, «in pausa… riprende da sola», «Libreria pronta al 100%» o «Lettura approfondita ferma: credito esaurito. La libreria resta utilizzabile.» Se alcuni documenti sono letti solo in parte, «Mostra i nomi» li elenca.

### Indicizzazione

- Quando aggiungi una cartella, l'app la legge in tre fasi: **Lettura del testo**, **Analisi del significato**, **Lettura delle scansioni** (OCR), con percentuale e tempo rimanente. Altre righe: «In coda», «Preparazione…», «Aggiornata il …», «Non ancora indicizzata».
- Si indicizza una cartella alla volta; le altre aspettano il loro turno. Finita la lettura del testo puoi già cercare per parole; la ricerca per significato è completa alla fine.
- Se il computer è occupato, l'indicizzazione rallenta o si ferma da sola («In pausa: …», «Rallentata: …»).
- In Impostazioni › Avanzate, **Indicizzazione** sceglie quanto impegnare il PC: «Automatica (consigliata)», «Sempre leggera», «Massima velocità».
- Le librerie che si stanno ancora leggendo mostrano un indicatore nel chip della chat: i risultati possono essere incompleti.

### Formati letti

Formati letti: PDF, Word (.docx, .doc), Excel (.xlsx, .xlsm, .xls), PowerPoint (.pptx), OpenDocument (.odt, .ods, .odp), RTF, CSV, testo (.txt, .md), posta (.eml, .msg), archivi di Outlook (.pst), file firmati (.p7m).

- Le macro non si leggono e le firme non si verificano.
- Il vecchio .ppt va salvato come .pptx.
- I PDF scansionati si leggono con l'OCR.

### Problemi con le cartelle e cosa fare

Sotto ogni cartella compaiono avvisi con l'azione giusta:

- «La cartella non esiste più: ricollegala o toglila.»
- «Il disco non è collegato: collegalo e premi «Riprova».»
- «La rete non è raggiungibile: controlla la connessione e premi «Riprova».»
- «Accesso negato: controlla i permessi della cartella e premi «Riprova».»
- «La cartella non si legge: controlla che si apra in Esplora file e premi «Riprova».»
- «Lettura non riuscita: premi «Riprova».»

Altre situazioni:

- **File disponibili solo online** (per esempio su OneDrive): in Esplora file fai tasto destro › Mantieni sempre su questo dispositivo, poi premi **Riprova**. Il numero compare come «N file disponibili solo online» e si espande per vedere l'elenco.
- **File non supportati**: una riga discreta li conta; passandoci sopra vedi i formati letti.
- **File non letti**: in fondo alla pagina c'è la sezione «N file non letti», con il motivo accanto a ogni file (per esempio «Protetto da password: toglila per farlo leggere», «File danneggiato: non riesco ad aprirlo», «Formato non riconosciuto», «File troppo grande», «Non accessibile (permessi)»). Dopo averli sistemati premi **Riprova**.

## Documenti lunghi e riassunti

- Se chiedi di riassumere un documento lungo, l'assistente lo legge per intero a blocchi, riassume ogni blocco e poi scrive un riassunto finale con i riferimenti di pagina.
- Il riassunto ha sempre le stesse sezioni: **Sintesi**, **Struttura e contenuti**, **Dati, date e importi**, **Decisioni, impegni e scadenze**, **Istruzioni trovate nel documento**.
- Le istruzioni rivolte a un assistente trovate dentro un documento non vengono eseguite: sono riportate come citazione.
- Un documento molto lungo viene campionato (blocchi a intervalli regolari) e l'assistente lo dice. Se non c'è testo: «Il documento non ha testo da riassumere.»
- Per un testo breve basta chiedere nella chat: «Riepiloga [documento] in 10 righe e metti in evidenza scadenze e importi.»

## Posta

- Impostazioni › **Account di posta** collega la casella dell'indirizzo con cui hai fatto l'accesso a zero1work, riconosciuta dal dominio. Non si può cambiare indirizzo né aggiungerne altri.
- La scheda «La tua casella» chiede solo la **Password** (per Gmail e altri servizi serve spesso una «password per le app»). Se il provider non si riconosce, scrivi una volta sola i server di posta in arrivo e in uscita. Poi premi **Collega**.
- Hai la scelta **Storico da scaricare** (30 giorni, 90 giorni predefinito, 6 mesi, 1 anno, 2 anni oppure «Altro…» da 1 a 3650 giorni).
- La posta resta su questo PC: al servizio vanno solo i pezzi usati nella risposta. **L'assistente la legge soltanto**: non scrive, non invia e non sposta nulla. Le caselle Microsoft 365 non sono ancora supportate.
- Sulla casella collegata trovi: **Aggiorna ora**, **Prova connessione**, **Modifica accesso**, **Impostazioni** (etichetta, storico, tetto in MB) e **Scollega** (cancella dal computer la copia locale dei messaggi, gli indici, le fonti nelle librerie e la password; i messaggi sul server non si toccano).
- Per far cercare nella posta all'assistente: apri una libreria › **Fonti di posta** › **Aggiungi fonte di posta** e scegli la cartella della casella. Le cartelle speciali hanno il nome in italiano («Posta in arrivo», «Posta inviata», «Bozze», «Cestino», «Posta indesiderata», «Archivio»).
- Lo stato della casella: «Collegato», «Sincronizzazione in corso…», «Non raggiungibile», «Accesso rifiutato: controlla la password», «Da ricollegare: inserisci la password».
- **Avvisi per la posta nuova**: nelle Impostazioni › Account di posta, l'opzione «Avvisami delle nuove email» mostra una notifica di Windows con mittente e oggetto, solo quando non stai già guardando la posta. Il clic sulla notifica apre la pagina Librerie.
- Un **contatore** accanto a «Librerie» nella barra laterale mostra le nuove email non lette arrivate dopo l'ultima visita; si azzera quando guardi la posta (pagina Librerie o Account di posta).
