---
runtime: 0.3.0-rc.5
aggiornata: 2026-12-27
---

# Guida a zero1code

zero1code è l'assistente di programmazione aziendale: un agente che legge e modifica i file dei tuoi progetti, esegue comandi e cerca sul web con i modelli del gateway aziendale. Questa guida è anche quella che usa l'agente: puoi chiedergli «Come si fa…?».

Supporto: **supporto@zero1code.it**

Le novità compaiono dopo ogni aggiornamento; questa guida è sempre aggiornata alla versione corrente.

## Accesso, account e credito

- Al primo avvio accedi con l'account aziendale: si apre il browser per l'SSO.
- In fondo alla barra laterale c'è la riga dell'account: email, credito residuo («NN% di credito», con la data di rinnovo) oppure «Credito illimitato».
- **Esci** ti disconnette senza chiudere l'app; al centro compare «Accedi a zero1code» con il pulsante **Effettua il log-in**.
- Se compare «Quota di richieste esaurita.» il credito è finito: attendi il rinnovo o scrivi al supporto.
- Se l'account non è abilitato ai modelli, l'app te lo dice all'accesso: chiedi l'abilitazione al supporto.

## Aree di lavoro

- Un'area di lavoro è una cartella del computer, di solito un progetto: l'agente lavora sui file che contiene.
- Per crearne una: il **+** accanto ad «Aree di lavoro» nella barra laterale, oppure **Nuova area di lavoro** nella schermata iniziale.
- Nella schermata iniziale il selettore accanto alla casella indica in quale area parte la conversazione: finché non ne scegli una non puoi scrivere.
- «Elimina area di lavoro» (menu dell'area) la toglie dall'elenco: cartella, file e log delle sessioni restano; le sue sessioni passano sotto «Senza gruppo».

## Conversazioni (sessioni)

- **Nuova sessione** apre una conversazione nuova nell'area scelta.
- «Cerca nei nomi delle sessioni» cerca solo nei titoli, non nel testo dei messaggi.
- «Opzioni di visualizzazione»: raggruppa («Area di lavoro», «Albero delle aree di lavoro», «In un unico elenco»), ordina («Manuale», «Ultimo aggiornamento»), «Filtra le sessioni» («Nascondi archiviate», «Tutte le conversazioni (mostra archiviate)», «Solo archiviate»).
- Menu di ogni sessione: **Rinomina**, **Fissa sessione** / «Non fissare più la sessione», **Archivia sessione** / **Ripristina sessione**, **Dirama sessione** (copia per proseguire in un'altra direzione), **Copia ID sessione**.
- Etichette di stato: «In esecuzione», «Inattiva», «In attesa di approvazione», «In attesa di risposta», «Piano in attesa di revisione», «Completata».
- Menu «Altre azioni» della conversazione: «Scarica il registro della sessione» e «Copia la sessione come Markdown».
- Su ogni risposta: copia, «Risposta buona» / «Risposta scadente», «Cita il testo» (seleziona un pezzo e citalo nel messaggio), «Dirama in una nuova conversazione».
- Durante il lavoro compaiono le «Cose da fare» dell'agente, le «Attività in background» e i subagenti avviati.

### Archiviare e ripristinare una chat

- Le chat non si cancellano: si archiviano con **Archivia sessione** (menu della sessione, o azione «Archivia»).
- Una sessione archiviata ha l'etichetta «Archiviata», sparisce dall'elenco normale e non si apre: compare «Le sessioni archiviate non si possono aprire. Ripristinala per vederla.» Dopo l'archiviazione un avviso ti lascia **annullare** o **filtrare le sessioni archiviate**.
- Per ritrovarle: «Opzioni di visualizzazione» → «Solo archiviate» o «Tutte le conversazioni (mostra archiviate)». Per riaverle: **Ripristina sessione** (o azione «Ripristina»).
- Se la sessione sta lavorando, l'app chiede «Fermare e archiviare questa sessione?» elencando cosa verrà fermato (turno, subagenti, attività in background, promemoria pianificati); con **Ferma e archivia** il lavoro non riprende da solo dopo il ripristino.

## Scrivere all'agente

- Descrivi il risultato come lo chiederesti a un collega: contesto, file coinvolti, cosa vuol dire «finito». Per lavori lunghi procedi a passi.
- **/** per comandi, skill e subagenti; **@** per citare file, cartelle, altre sessioni o subagenti.
- Allegati: trascina file, cartelle o immagini nella casella («Trascina qui file o immagini per aggiungerli») o usa «Aggiungi file o esegui comandi». Immagini PNG, JPG, WebP, GIF: fino a 20 per messaggio, 50 MB l'una.
- Risposta fermata da un errore del modello: «Continua a generare» la riprende.
- Mentre l'agente lavora puoi scrivere ancora: **Accoda messaggio** lo manda a fine lavoro, **Indirizza messaggio** (Ctrl+Invio) lo corregge subito; «Interrompi la generazione» ferma. Predefinito: Impostazioni → Generali, «Comportamento dell'invio durante l'esecuzione».

### Modalità e permessi

- **Modalità** (accanto all'area di lavoro, sopra la casella): «Modalità Standard» (codice), «Guida» (domande su zero1code), «Modalità Creator» (creare plugin). Con «Mostra la vista di programmazione» (Impostazioni → Generali) compaiono anche le più tecniche.
- **Modalità di accesso** (nella casella): «Sola lettura», «Scrittura nell'area di lavoro» o «Accesso completo»; predefinito per le nuove sessioni in Impostazioni → Generali, «Permessi».
- A una richiesta di permesso rispondi **Rifiuta** o **Consenti una volta**; quando la scelta si può ricordare trovi **Consenti** con la casella «Ricorda la mia scelta».
- Una domanda dell'agente compare come scheda con le opzioni (quella «Consigliata» è evidenziata), **Salta** e **Avanti**.
- Modalità piano: il chip «Piano» sopra la casella la segnala (un clic la disattiva). Il piano si apre nella barra laterale («Apri il piano nella barra laterale») e si **Approva**, si **Rifiuta** o si chiede di cambiarlo con **Richiedi modifiche**.
- Con un obiettivo attivo (`/goal`) la barra «Obiettivo» permette di metterlo in pausa, riprenderlo, modificarlo o cancellarlo.

### Pannello a destra

- Il pulsante in alto a destra apre il pannello con le schede **File**, **Terminale** e **Browser** («Nuova scheda» per aggiungerne), con anteprima di PDF, documenti Office, fogli Excel, HTML e Markdown.
- Scheda **File**: «Cerca file» ha «Impostazioni di ricerca» per scegliere cosa escludere (si rispettano `.gitignore` e simili; «Mostra le voci nascoste» le include); un'icona spiega le esclusioni attive. Se i risultati sono troppi vedi solo i primi.
- Scheda **Terminale**: quelli aperti dall'agente hanno l'etichetta «Agente» (se scrivi qui ne prendi il controllo, l'agente potrà solo leggerlo) e «Sandbox» se girano nella sandbox. Con l'avviso di limite raggiunto chiudi i terminali inutilizzati.
- «Rivedi le modifiche di questo turno» mostra cosa ha cambiato l'agente; «Apri in…» apre file e cartelle nel tuo editor.

### Comandi principali

- `/model` — scegli il modello per questa conversazione.
- `/compact` — compatta la parte più vecchia della conversazione (come «Compatta ora»).
- `/plan` — entra o esci dalla modalità piano: l'agente prima propone un piano, poi lavora.
- `/goal` — imposta o mostra l'obiettivo di un'attività lunga.
- `/permission` — cambia il livello dei permessi (cosa l'agente fa da solo e cosa chiede).
- `/export` — scarica il log della sessione come ZIP.
- `/feedback` — finestra «Invia feedback»: scegli la categoria e aggiungi i dettagli; l'invio include il log della conversazione.

## Modelli e ragionamento

- Il selettore del modello è nella casella: il menu elenca i modelli disponibili.
- Il livello di ragionamento non è selezionabile: lo predefinisce il gateway aziendale per ogni modello.
- «Attiva il lavoro di squadra degli agenti» (stesso menu): più agenti si coordinano con una bacheca di attività condivisa; spento di base nelle nuove sessioni, consuma più token. Spegnerlo a metà conversazione può compromettere il riutilizzo della cache e far salire i costi (l'app avvisa). Con la squadra attiva, «Attività condivise» le mostra con stato («In attesa», «In corso», «Completata»), responsabile e dipendenze.
- Modelli, limiti e livelli li decide il gateway aziendale. Un modello abilitato ma non configurato del tutto non viene proposto e all'accesso compare l'elenco: segnalalo al supporto.

### Modelli automatici «auto-code» e «auto-free»

Queste due voci del selettore non sono un modello fisso: scelgono da sole quale modello usare.

- **«auto-code (adapts model by task complexity)»**: pensato per programmare. Sceglie il modello in base alla difficoltà del compito e a come procede il lavoro (modifiche, test, errori); se serve passa a un modello più capace, anche nella stessa conversazione. Consuma credito come il modello che risponde di volta in volta.
- **«auto-free (auto-selects available free models)»**: usa uno dei modelli gratuiti disponibili in quel momento. Non consuma credito; può essere più lento o rispondere «riprova tra qualche secondo».
- Con queste due voci le risposte possono venire da modelli diversi anche nella stessa conversazione.
- Sono disponibili solo in alcuni piani: se non le vedi nel selettore, il tuo piano non le comprende.

## Conversazioni lunghe e «Compatta ora»

- Il contesto di ogni modello è limitato: l'indicatore nella casella mostra quanto è pieno; cliccandolo trovi **Compatta ora** e cosa lo riempie («Prompt di sistema», «Definizioni degli strumenti», «Messaggi»).
- «Compatta ora» riassume la parte più vecchia e libera spazio; è disponibile quando l'agente è fermo e la casella del messaggio è vuota.
- Parte anche da sola quando il contesto supera la soglia scelta in Impostazioni → Modelli, «Soglia di compattazione automatica» (predefinita 50%, da 40% a 80%: più bassa consuma meno credito, più alta conserva più dettagli): compaiono «Compattazione del contesto…» e «Contesto compattato», con «Apri il riepilogo di compattazione nella barra laterale».

## Risparmiare crediti

Il credito dipende da lunghezza della conversazione, modello, ragionamento e lavoro in parallelo.

- **Modello:** con il selettore (o `/model`) usa un modello economico e veloce per lavori semplici o ripetitivi (cercare, leggere, rinominare, eseguire test), uno più capace solo per le parti delicate.
- **Solo skill e plugin che usi:** ogni skill attiva aggiunge a ogni richiesta nome e descrizione (nel pannello **Skill** spegni quelle inutili, anche se assegnate dall'azienda); i plugin che usano il modello consumano credito.
- **Una sessione per argomento:** a ogni passaggio l'agente riceve tutta la conversazione, quindi più è lunga più ogni messaggio costa. Apri una **Nuova sessione** o «Dirama sessione» / «Dirama in una nuova conversazione».
- **Contesto:** quando «NN% di contesto utilizzato» sale, usa **Compatta ora** (o `/compact`), per esempio a fine di un blocco di lavoro. L'app compatta comunque da sola alla soglia impostata in Impostazioni → Modelli; abbassarla fa risparmiare credito nelle conversazioni lunghe.
- **Cache.** L'app indica al gateway a quale sessione appartiene ogni richiesta, così la parte già inviata si riusa a costo ridotto; vicino alla casella compare «Hit della cache NN%». In Impostazioni → Generali, «Prestazioni e utilizzo»: «Dettagliato» (predefinito) aggiunge a ogni risposta «Utilizzo …» con «Hit della cache», «Input non in cache», «Input in cache», «Scrittura in cache» e «Output»; «Compatto» lascia solo l'hit. Continua la stessa sessione e non spegnere il lavoro di squadra a metà conversazione. La prima richiesta dopo la ripresa di una sessione può non trovare la cache e costare di più: è normale.
- **Squadra e subagenti solo per compiti complessi:** consumano più token; su un compito piccolo l'agente principale fa prima da solo (limiti: vedi «Subagenti»).
- **File giusti e piano:** cita con **@** file e cartelle invece di lasciare che l'agente esplori tutto il progetto, indica il risultato atteso e come verificarlo; per modifiche grandi usa `/plan` (correggere un piano costa meno che rifare il lavoro).
- **Risultati lunghi e web:** output di comandi, file letti, «Ricerca sul web» e «Visita di pagine web» restano nella conversazione e vengono rinviati a ogni passaggio; se il lavoro è solo sui file, scrivilo nella richiesta.
- **Fermati quando non serve più:** pausa o cancella un obiettivo (`/goal`) dalla barra «Obiettivo»; pausa o elimina le attività di automazione (consumano a ogni esecuzione); la modalità Creator può «consumare molti token».

## Skill

- Una skill è una procedura pronta che l'agente carica quando serve (stile aziendale, checklist, modo di lavorare); si richiama anche con **/**. Per Office e PDF il catalogo ha `docx`, `xlsx`, `pptx`, `pdf`.

### Il pannello Skill

- Il pannello **Skill** nella barra laterale elenca skill installate e del catalogo. Filtri: «Tutte», «Installate», «Attive», «Disattivate», «Da installare»; ricerca per nome, descrizione o gruppo; vista compatta o estesa.
- La colonna **Gruppi** raggruppa per argomento («Genitore · Figlio» compare sotto «Genitore»). Se nulla corrisponde, «Azzera i filtri» riporta l'elenco completo.
- Ogni riga ha nome e sintesi; un clic apre il dettaglio a destra (si chiude con Esc o la X): stato («Attiva», «Disattivata», «Non installata»), etichette come «Predefinita» o «script», badge «di <autore>» se noto, gruppi, istruzioni e file.
- **Dettagli per l'agente** è la descrizione completa che l'agente legge per decidere quando usare la skill; la riga di sintesi serve a te. Il badge «script» indica script eseguibili dall'agente: leggi le istruzioni prima di installarla.
- Se il catalogo non è raggiungibile compare «Catalogo non raggiungibile: vedi solo le skill già installate.» con «Riprova».

### Installare, attivare, spegnere

- Per una skill del catalogo scegli dove installarla: **Globale** (in `~/.agents/skills`, la vedono anche gli altri strumenti) oppure **Solo zero1code**.
- L'interruttore «Usa in zero1code» attiva o disattiva una skill installata (una globale resta visibile agli altri strumenti). «Disinstalla» (o «Elimina», per le tue) la toglie davvero; se è globale la toglie a tutti gli strumenti e l'app avvisa prima.
- Le skill «Predefinita» arrivano con l'app (se le togli non tornano).

### Crea skill

- **Crea skill** offre tre strade: «Scrivila tu» (modulo con nome, quando usarla e istruzioni), «Importa una cartella» (da un `SKILL.md` già pronto, anche con script e file) e «Falla scrivere all'agente».
- «Falla scrivere all'agente» installa `skill-creator`: descrivi in chat cosa vuoi, l'agente fa poche domande e propone anche riga di sintesi, autore e gruppi. Dopo puoi usare **Modifica** nel dettaglio.

### Skill aziendali

- Le skill che la tua azienda assegna al tuo account si installano da sole.
- Compaiono nel gruppo «Skill aziendali» (più i gruppi scelti dall'azienda), con «Gestita dalla tua azienda». Sono in sola lettura (niente «Modifica» né «Elimina»): le modifiche sul PC vengono ripristinate alla sincronizzazione.
- Puoi spegnerle con l'interruttore e restano spente. Se l'azienda ne revoca una viene rimossa dal PC; lo stesso succede a tutte quando esci dall'account o ne cambi.

### Novità sulle skill e aggiornamenti

- Skill nuove o aggiornate (dal catalogo o da un aggiornamento dell'app; quelle dell'azienda solo quando sono nuove): all'apertura successiva una sola finestra, «Skill nuove e aggiornate» (o «Novità», se c'è anche un aggiornamento dell'app), le elenca come «nuova» o «aggiornata», con «Apri nel pannello Skill» o, se non installata, «Vedi nel catalogo».
- Le skill installate dal catalogo si aggiornano da sole a ogni avvio, a meno che tu non le abbia modificate: in quel caso la tua copia non viene toccata.
- Se una nostra skill cambia nome, l'app passa da sola a quella nuova. Se avevi modificato la vecchia, la tua copia resta con l'avviso «sostituita» e la nuova è installata ma spenta: attivala tu. Una skill tolta dal catalogo di norma resta sul PC, ma non si aggiorna più.

## Plugin

- Un plugin è un'estensione che aggiunge funzioni (pannelli, modalità, strumenti per l'agente, collegamenti a servizi esterni). A differenza della skill (istruzioni e conoscenza caricate quando servono) è codice che gira dentro l'app, con i suoi permessi.
- **Sicurezza**: un plugin di terze parti gira con i tuoi permessi, nel processo dell'app e fuori dalla sandbox: può danneggiare zero1code o far trapelare i tuoi dati. Installa solo plugin di cui ti fidi.
- **Credito**: i plugin che usano il modello (per esempio i subagenti) consumano credito; la scheda dice quando.

### Usare i plugin

- Il pannello **Plugin** (barra laterale, «Installa, attiva e configura i plugin») mostra i plugin pubblicati da zero1code (ognuno ha la sua scheda in questa guida); «Aggiorna» rilegge l'elenco e controlla le versioni. Due gruppi: **Impostazioni dei plugin integrati** (subagenti, ciclo dell'agente, shell, uso del computer) e **Plugin installati** (terze parti aggiunti da te).
- **Attivare o disattivare**: interruttore sulla scheda («Attiva …»); un clic sulla scheda apre la pagina con descrizione e componenti. Se il plugin non è sul PC, accenderlo lo scarica; spegnerlo non lo cancella.
- «Riavvia zero1code per applicare la modifica»: finché non riavvii l'app la modifica non ha effetto.
- Le opzioni sono sulla pagina del plugin («Configura …»). Se non è disponibile sul tuo sistema operativo l'interruttore resta spento e la scheda lo dice.
- **Aggiungere un plugin di terze parti**: **Aggiungi plugin** → «Installa un plugin di terze parti»; inserisci nome del pacchetto npm, indirizzo di un repository Git o percorso di una cartella locale, poi **Installa** e «Attiva ora». «Guida all'installazione ed esempi» mostra un esempio; «Registro» sceglie il registro npm. Con «Gli script di installazione richiedono un permesso» consenti solo pacchetti fidati.
- **Aggiornare**: i plugin ufficiali scaricati su richiesta mostrano «Aggiorna» quando la versione differisce da quella di zero1code; per uno di terze parti da npm c'è «Versioni» nella sua pagina, per gli altri si reinstalla.
- **Rimuovere**: **Disinstalla** nella pagina del plugin e conferma «Disinstallare …?»; quelli forniti con l'app non lo hanno: si spengono.
- «Impostazioni dei plugin integrati»: ogni campo mostra «Modificato» se non usa il predefinito; «Ripristina il valore predefinito» lo riporta com'era, «Salva» applica.

### Subagenti

Un subagente è un agente secondario che l'agente principale avvia per una parte del lavoro (cercare nel codice, scrivere un modulo, controllare un risultato) e che gli restituisce solo l'esito. Consuma credito come l'agente principale.

- **Profondità massima di ricorsione** (predefinito 1): livelli di subagenti creabili. 0 li disattiva; 1 = solo l'agente principale li crea. Ogni livello in più moltiplica chiamate e credito.
- **Limite di parallelismo dei subagenti** (predefinito 8): quanti lavorano insieme sotto lo stesso agente principale, a tutti i livelli; oltre il limite le nuove richieste vengono rifiutate.
- **Scelta del modello**: con «Consenti agli agenti di scegliere i modelli per i subagenti» l'agente sceglie il modello di ogni subagente fra quelli che spunti (almeno uno); spento, usano il modello dell'agente principale. Vale per le nuove sessioni. Se un modello viene rinominato, la selezione passa da sola al nuovo nome; i modelli che non esistono più vengono tolti all'aggiornamento dell'app (se non ne resta nessuno, la scelta si spegne e i subagenti usano il modello dell'agente principale).

Come scegliere i modelli dei subagenti:

- **Lavoro meccanico o con istruzioni precise** (cercare file, leggere, rinominare, eseguire test o comandi, copiare): modello economico e veloce.
- **Sviluppo dentro scelte già fatte** (scrivere o correggere codice seguendo un piano): modello di fascia media o pari al principale.
- **Parti delicate o decisioni importanti** (architettura, sicurezza, revisione indipendente): modello di pari livello al principale.
- Autorizza almeno un modello economico e uno di pari livello; puoi anche chiederlo nel messaggio, per esempio: «usa un subagente con un modello economico per cercare dove viene usata questa funzione».

### Ciclo dell'agente

- **Chiamate agli strumenti in parallelo** (predefinito 10): quante chiamate sicure (letture di file, ricerche) l'agente esegue insieme in un passaggio. Più alto velocizza le esplorazioni; abbassalo se il PC rallenta.

### Shell

- **Timeout dei comandi (ms)** (predefinito 120000, cioè 2 minuti): dopo quanto un comando dell'agente viene terminato. Alzalo se build, installazioni o test lunghi vengono interrotti.
- **Limite di output per flusso (byte)** (predefinito 64000): quanto output di un comando l'agente riceve direttamente; il resto finisce in un file temporaneo leggibile se serve. Più alto = più credito.

### Uso del computer (sperimentale)

L'agente vede le finestre delle app che autorizzi e ci lavora con mouse e tastiera. Esempio: «apri il Blocco note e scrivi l'elenco delle cose da fare».

- **Attivarlo**: Plugin → «Uso del computer (Sperimentale)» → interruttore. Di base è spento.
- **Consenso**: la prima volta che serve un'app, zero1code ti chiede il permesso. Con «Ricorda la mia scelta per questa app» vale anche per le conversazioni future; lo revochi in «Permessi salvati per le app».
- **Fermarlo**: «Ferma» interrompe l'azione in corso.
- **Responsabilità**: approvi le app sotto la tua responsabilità. Fai attenzione con terminali, posta, banca e gestori di password.
- **Privacy**: le immagini dello schermo vanno al modello e restano nella conversazione. Chiudi prima ciò che non vuoi mostrare.
- **Limiti**: tieni il PC sbloccato. Le app avviate come amministratore potrebbero non rispondere, e zero1code non può comandare se stessa.
- **Credito**: ogni passaggio usa il modello e consuma credito.

## Attività di automazione

- Il pannello **Attività di automazione** nella barra laterale programma lavori che l'agente esegue da solo a orari stabiliti.
- **Nuova** chiede come crearla: «Crea in una sessione» (la descrivi all'agente) o «Crea manualmente».
- Filtri: Tutte, Attiva, In pausa, Terminata. Ogni attività si mette in pausa, riprende o esegue subito («Esegui ora»). «Elimina attività» toglie una sola attività e le sue registrazioni di consegna, non la sessione d'origine; «Elimina tutte le attività terminate» chiede conferma.
- In una conversazione l'agente può creare dei **promemoria** («Crea promemoria»): un indicatore «N promemoria» li elenca con la «Prossima esecuzione» e permette di aprirne i dettagli o eliminarli.

## Ricerca sul web

- L'agente cerca sul web e legge pagine da solo («Ricerca sul web», «Visita di pagine web»): non c'è niente da attivare.
- La ricerca parte dal tuo PC e interroga più fonti insieme: motori generali e siti per sviluppatori (documentazione, Stack Overflow, GitHub, registri dei pacchetti).
- Se i motori generali non rispondono, l'agente ne tiene conto: riprova dopo qualche minuto o dagli l'indirizzo della pagina da leggere.

## Generare immagini

- Chiedi un'immagine in chat descrivendola a parole: soggetto, stile, colori, uso («un logo minimal per il portale CRM, blu e bianco, sfondo trasparente»). Più la descrizione è precisa, meno tentativi servono.
- Puoi indicare il formato (quadrato, orizzontale, verticale) e quante varianti vuoi: l'agente usa solo le misure e il numero massimo che il modello permette.
- Le immagini vengono salvate nella cartella `assets` dell'area di lavoro, con nomi tipo `immagine-20261221-182546-1.webp`; in chat compare l'anteprima e con un clic la apri a tutto schermo.
- I file restano lì finché non li cancelli tu: non c'è pulizia automatica. Se lavori nell'area predefinita, la cartella è `Documenti\zero1code\default-workspace\assets`; se Documenti è sincronizzato con OneDrive, le immagini occupano spazio anche lì.
- Lo strumento compare solo se il tuo piano include un modello per immagini, e non è disponibile nella chat Guida né nelle sessioni in sola lettura.
- Ogni immagine consuma credito: il saldo si aggiorna entro qualche minuto.
- Se la richiesta viene rifiutata dalle regole sui contenuti, riformulala: l'agente ti mostra il motivo.

## Impostazioni

- Si aprono da **Impostazioni** in fondo alla barra laterale. Tre sezioni: **Generali**, **Modelli** (i modelli li gestisce il gateway; qui scegli la «Soglia di compattazione automatica») e **Preset di agente**.
- In Generali: «Permessi» predefiniti, «Lingua» (italiano o inglese), «Aspetto» (Chiaro, Scuro, Sistema), «Dimensione del carattere» (con «Altre impostazioni dei caratteri» anche il tipo di carattere), «Dettagli del lavoro», compressione dei dettagli e «Risposte dopo la compressione» («Tutte le risposte» o «Solo la risposta finale»), «Mostra la vista di programmazione» (traiettoria e differenze del codice), «Scorciatoie da tastiera» («Modifica le scorciatoie»), «Apri i link della chat in», «Comportamento dell'invio durante l'esecuzione», «Prestazioni e utilizzo» («Compatto» o «Dettagliato»), «Licenze di terze parti» («Mostra»/«Nascondi» l'elenco) e «Versione attuale» (copiabile).
- Scorciatoie utili: Ctrl+, apre le Impostazioni, Ctrl+O aggiunge un'area di lavoro.

## Aggiornamenti

- Una versione nuova si scarica da sola in background. Quando è pronta compare **Installa e riavvia**; se non la installi, all'avvio successivo l'app chiede di farlo prima di continuare: **Installa e riavvia** o **Esci**. Se il download non riesce dice il motivo (spazio su disco, permessi, file in uso).
- Per controllare a mano: menu **Applicazione → Verifica aggiornamenti…**; se hai già l'ultima versione compare «Sei aggiornato!».
- Al primo avvio dopo l'aggiornamento compare «Novità di zero1code», con le novità di tutte le versioni uscite dall'ultima che hai usato.

## Disinstallazione

- Durante la disinstallazione l'app chiede se togliere solo il programma o anche i dati (conversazioni e impostazioni).

## Problemi frequenti

- **Non riesco a scrivere**: scegli un'area di lavoro, o accedi se compare «Accedi per scrivere.».
- **L'area di lavoro non si crea o la cartella non viene accettata**: spesso è l'«Accesso controllato alle cartelle» di Sicurezza di Windows (protegge Documenti, Desktop e Immagini, anche sotto OneDrive). Scegli una cartella fuori da quelle, per esempio `C:\Users\<nome>\progetti`, oppure chiedi all'IT di consentire zero1code in Sicurezza di Windows → Protezione da virus e minacce → Protezione ransomware → «Consenti un'app tramite Accesso controllato alle cartelle».
- **Non vedo un modello**: non è abilitato per il tuo account o non è configurato sul gateway; scrivi al supporto.
- **«Questa sessione è già in uso»**: è aperta in un'altra istanza di zero1code. Chiudi le altre istanze e riprova.
- **«Raggiunto il limite di token in uscita»**: la risposta è interrotta ma quanto scritto resta; invia «continua» per farla riprendere.
- **«Il processo zero1code è terminato prima della fine di questo turno»**: l'app si è chiusa o è andata in crash; l'esito delle azioni non completate è sconosciuto, controlla i file prima di proseguire.
