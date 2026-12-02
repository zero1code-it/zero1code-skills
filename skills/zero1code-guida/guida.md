---
runtime: 0.2.2-rc.5
aggiornata: 2026-12-02
---

# Guida a zero1code

zero1code è l'assistente di programmazione aziendale: un agente che legge e modifica i file dei tuoi progetti, esegue comandi e cerca sul web, usando i modelli del gateway aziendale. Questa guida è anche quella che usa l'agente: puoi sempre chiedergli «Come si fa…?».

Supporto: **supporto@zero1code.it**

Le novità di ogni versione sono nel riquadro «Novità» del pannello «Guida».

## Accesso, account e credito

- Al primo avvio accedi con l'account aziendale: si apre il browser per l'SSO.
- In fondo alla barra laterale c'è la riga dell'account: email, credito residuo («NN% di credito», con la data di rinnovo) oppure «Credito illimitato».
- **Esci** ti disconnette senza chiudere l'app; al centro compare «Accedi a zero1code» con il pulsante **Effettua il log-in**.
- Se compare «Quota di richieste esaurita.» il credito è finito: attendi il rinnovo o scrivi al supporto.
- Se l'account non è abilitato ai modelli, l'app te lo dice all'accesso: chiedi l'abilitazione al supporto.

## Aree di lavoro

- Un'area di lavoro è una cartella del computer, di solito un progetto: l'agente lavora sui file che contiene.
- Per crearne una: il **+** accanto ad «Aree di lavoro» nella barra laterale, oppure **Nuova area di lavoro** nella schermata iniziale.
- Nella schermata iniziale il selettore accanto alla casella di testo indica in quale area parte la nuova conversazione: finché non ne scegli una non puoi scrivere.
- «Elimina area di lavoro» (dal menu dell'area) toglie l'area dall'elenco: la cartella, i suoi file e i log delle sessioni restano. Le sessioni dell'area compaiono sotto «Senza gruppo».

## Conversazioni (sessioni)

- **Nuova sessione** apre una conversazione nuova nell'area scelta.
- Nella barra laterale le sessioni sono raggruppate per area di lavoro. Il campo «Cerca nei nomi delle sessioni» cerca solo nei titoli, non nel testo dei messaggi.
- In «Opzioni di visualizzazione» puoi raggruppare («Area di lavoro», «Albero delle aree di lavoro» o «In un unico elenco»), ordinare («Manuale» o «Ultimo aggiornamento») e scegliere cosa vedere con «Filtra le sessioni»: «Nascondi archiviate», «Tutte le conversazioni (mostra archiviate)» o «Solo archiviate».
- Sul menu di ogni sessione: **Rinomina**, **Fissa sessione** / «Non fissare più la sessione», **Archivia sessione** / **Ripristina sessione**, **Dirama sessione** (una copia da cui proseguire in un'altra direzione), **Copia ID sessione**. Le sessioni non si cancellano: si archiviano.
- Accanto a ogni sessione un'etichetta dice lo stato: «In esecuzione», «Inattiva», «In attesa di approvazione», «In attesa di risposta», «Piano in attesa di revisione», «Completata».
- Nel menu «Altre azioni» della conversazione: «Scarica il registro della sessione» e «Copia la sessione come Markdown».
- Su ogni risposta: copia, «Risposta buona» / «Risposta scadente», «Cita il testo» (seleziona un pezzo e citalo nel messaggio) e «Dirama in una nuova conversazione».
- Durante il lavoro la conversazione mostra le «Cose da fare» dell'agente, le «Attività in background» e i subagenti che ha avviato.
- Per un argomento nuovo apri una nuova sessione: l'agente lavora meglio con un contesto pulito e consuma meno credito (vedi «Risparmiare crediti»). Per ritrovare o ripristinare una chat vedi «Archiviare e ripristinare una chat».

### Archiviare e ripristinare una chat

- L'app non permette di cancellare una chat: puoi solo archiviarla con **Archivia sessione** (menu della sessione, oppure l'azione «Archivia» della sessione).
- Una sessione archiviata sparisce dall'elenco normale e non si apre: se ci provi compare «Le sessioni archiviate non si possono aprire. Ripristinala per vederla.» Ha l'etichetta «Archiviata».
- Subito dopo l'archiviazione un avviso ti lascia **annullare** oppure **filtrare le sessioni archiviate**.
- Per ritrovarle apri «Opzioni di visualizzazione» e scegli «Solo archiviate» (solo quelle) oppure «Tutte le conversazioni (mostra archiviate)» (insieme alle altre).
- Per riaverle usa **Ripristina sessione** (menu della sessione) o l'azione «Ripristina»: la chat torna nell'elenco normale e si può riaprire.
- Se la sessione sta ancora lavorando, l'app chiede «Fermare e archiviare questa sessione?» e mostra cosa verrà fermato (turno in corso, subagenti, attività in background, promemoria pianificati). Con **Ferma e archivia** il lavoro si ferma e dopo il ripristino non riprende da solo.

## Scrivere all'agente

- Descrivi il risultato che vuoi come lo chiederesti a un collega: contesto, file coinvolti, cosa vuol dire «finito». Per lavori lunghi procedi a passi e controlla ogni passo.
- Digita **/** per i comandi, le skill e i subagenti; digita **@** per citare file e cartelle, altre sessioni o subagenti.
- Allegati: trascina file, cartelle o immagini nella casella («Trascina qui file o immagini per aggiungerli») oppure usa il pulsante «Aggiungi file o esegui comandi». Immagini PNG, JPG, WebP e GIF, fino a 20 per messaggio e 50 MB l'una.
- Se una risposta si ferma per un errore del modello, il pulsante «Continua a generare» la riprende senza che tu debba riscrivere la richiesta.
- Mentre l'agente lavora puoi scrivere ancora: **Accoda messaggio** lo manda quando ha finito, **Indirizza messaggio** (Ctrl+Invio) lo corregge subito; «Interrompi la generazione» lo ferma. Il comportamento predefinito si sceglie in Impostazioni → Generali, «Comportamento dell'invio durante l'esecuzione».

### Modalità e permessi

- Accanto all'area di lavoro, sopra la casella, scegli la **modalità**: «Modalità Standard» per lavorare sul codice, «Guida» per le domande su come si usa zero1code, «Modalità Creator» per creare plugin. Con «Mostra la vista di programmazione» (Impostazioni → Generali) compaiono anche le modalità più tecniche.
- Nella casella di testo scegli la **modalità di accesso**: «Sola lettura», «Scrittura nell'area di lavoro» o «Accesso completo»; «Revisione automatica» (sperimentale) lascia valutare le richieste a un revisore automatico. Il predefinito per le nuove sessioni è in Impostazioni → Generali, «Permessi».
- Quando l'agente chiede un permesso rispondi con **Rifiuta**, **Consenti una volta**, **Consenti** o **Consenti sempre**.
- Se l'agente ti fa una domanda compare una scheda con le opzioni (quella «Consigliata» è evidenziata), **Salta** e **Avanti**. In modalità piano (il chip «Piano» sopra la casella la segnala: un clic la disattiva) il piano proposto si può aprire nella barra laterale («Apri il piano nella barra laterale») e si **Approva**, si **Rifiuta** o si chiede di cambiarlo con **Richiedi modifiche**.
- Con un obiettivo attivo (`/goal`) la barra «Obiettivo» permette di metterlo in pausa, riprenderlo, modificarlo o cancellarlo.

### Pannello a destra

- Il pulsante in alto a destra apre il pannello laterale con le schede **File**, **Terminale** e **Browser** («Nuova scheda» per aggiungerne). Mostra l'anteprima di PDF, documenti Office, fogli Excel, HTML e Markdown.
- La scheda **File** ha la casella «Cerca file»: con l'icona «Impostazioni di ricerca» scegli quali file e cartelle escludere (di base si rispettano `.gitignore` e simili; «Mostra le voci nascoste» le include). Se non trova nulla, un'icona spiega quali esclusioni sono attive. Se i risultati sono troppi vengono mostrati solo i primi: restringi la ricerca.
- Nella scheda **Terminale** i terminali aperti dall'agente hanno l'etichetta «Agente» (se scrivi qui ne prendi il controllo, l'agente potrà solo leggerlo) e «Sandbox» quando i comandi girano nella sandbox. C'è un limite ai terminali aperti: se compare l'avviso, chiudi quelli inutilizzati.
- «Rivedi le modifiche di questo turno» mostra cosa ha cambiato l'agente; «Apri in…» apre file e cartelle nel tuo editor.

### Comandi principali

- `/model` — scegli il modello per questa conversazione.
- `/compact` — compatta la parte più vecchia della conversazione (come «Compatta ora»).
- `/plan` — entra o esci dalla modalità piano: l'agente prima propone un piano, poi lavora.
- `/goal` — imposta o mostra l'obiettivo di un'attività lunga.
- `/permission` — cambia il livello dei permessi (cosa l'agente può fare da solo e cosa deve chiederti).
- `/export` — scarica il log della sessione come archivio ZIP.
- `/feedback` — registra un feedback su questa sessione: nella finestra «Invia feedback» scegli la categoria e aggiungi i dettagli; l'invio include il log della conversazione corrente.

## Modelli e ragionamento

- Il selettore del modello è nella casella di testo. Il menu ha due colonne: **Modello** e **Livello**.
- Il livello di ragionamento (dove il modello lo offre) decide quanto l'agente pensa prima di rispondere: più alto vuol dire risposte più ponderate ma più lente e costose. I livelli segnalati come pesanti consumano molti più token e credito.
- Con «Attiva il lavoro di squadra degli agenti», nello stesso menu del modello, più agenti si coordinano con una bacheca di attività condivisa. Di base è spento nelle nuove sessioni e consuma più token: vedi «Risparmiare crediti». Se lo spegni durante una conversazione l'app avvisa che può compromettere il riutilizzo della cache e far salire i costi. Con la squadra attiva, la «Bacheca attività» mostra le «Attività condivise» con stato («In attesa», «In corso», «Completata»), responsabile e dipendenze.
- Modelli, limiti e livelli li decide il gateway aziendale. Se un modello abilitato non è configurato del tutto, l'app non lo propone e all'accesso mostra l'elenco: segnalalo al supporto.

## Conversazioni lunghe e «Compatta ora»

- Ogni modello ha una finestra di contesto limitata. Nella casella di testo c'è un indicatore di quanto è pieno il contesto: cliccandolo trovi **Compatta ora**.
- «Compatta ora» riassume la parte più vecchia della conversazione e libera spazio. È disponibile quando l'agente è fermo e la casella del messaggio è vuota.
- La compattazione parte anche da sola quando il contesto si avvicina al limite: nella conversazione compaiono «Compattazione del contesto…» e poi «Contesto compattato», con «Vedi il riepilogo della compattazione» per leggere cosa è stato riassunto.
- Il pannello che si apre cliccando l'indicatore mostra anche cosa riempie il contesto: «Prompt di sistema», «Definizioni degli strumenti» e «Messaggi».

## Risparmiare crediti

Ogni passaggio dell'agente usa il modello e consuma credito: contano la lunghezza della conversazione, il modello scelto, il livello di ragionamento e quanto lavoro si svolge in parallelo. Consigli pratici:

- **Controlla il saldo.** In fondo alla barra laterale la riga dell'account mostra «NN% di credito» con la data di rinnovo, oppure «Credito illimitato». Se compare «Quota di richieste esaurita.» il credito è finito.
- **Scegli il modello adatto.** Con il selettore nella casella di testo (o `/model`) usa un modello economico e veloce per i lavori semplici o ripetitivi (cercare, leggere, rinominare, eseguire test) e uno più capace solo per le parti delicate.
- **Abbassa il livello di ragionamento quando basta.** Nella colonna «Livello» del menu del modello un livello più basso risponde prima e costa meno; i livelli segnalati come pesanti consumano molti più token. Alzalo solo per problemi difficili.
- **Tieni attive solo le skill che usi.** Ogni skill attiva aggiunge a ogni richiesta il suo nome e la sua descrizione, anche quando non serve; il contenuto completo si carica solo quando l'agente la usa. Nel pannello **Skill** spegni con l'interruttore quelle che non ti servono, anche se installate o assegnate dalla tua azienda, e riaccendile quando servono.
- **Una sessione per argomento.** A ogni passaggio l'agente riceve tutta la conversazione, compresi i risultati degli strumenti: più è lunga, più ogni messaggio costa. Per un argomento nuovo apri una **Nuova sessione** invece di allungare quella vecchia; per proseguire in un'altra direzione da un punto preciso usa «Dirama sessione» o «Dirama in una nuova conversazione».
- **Tieni d'occhio il contesto.** L'indicatore «NN% di contesto utilizzato» nella casella di testo dice quanto è pieno. Quando sale, usa **Compatta ora** (o `/compact`), che riassume la parte più vecchia: l'app compatta comunque da sola vicino al limite, ma farlo tu al momento giusto, per esempio a fine di un blocco di lavoro, evita di trascinare dettagli che non servono più. Vedi «Conversazioni lunghe e «Compatta ora»».
- **Sfrutta la cache.** L'app indica al gateway a quale sessione appartiene ogni richiesta, così la parte già inviata della stessa conversazione può essere riusata a costo ridotto invece di essere rielaborata da capo. Vicino alla casella di testo compare «Hit della cache NN%»: più è alto, più la richiesta è stata servita dalla cache. In Impostazioni → Generali, «Prestazioni e utilizzo» («Dettagliato» è il valore predefinito) aggiunge fra le azioni di ogni risposta il pulsante «Utilizzo …» con «Hit della cache», «Input non in cache», «Input in cache», «Scrittura in cache» e «Output» di quel turno; con «Compatto» resta solo l'hit della cache. Per non perdere il vantaggio: continua la stessa sessione invece di ripartire da zero e non spegnere il lavoro di squadra a metà conversazione (l'app stessa avvisa che può compromettere il riutilizzo della cache). La prima richiesta dopo la ripresa di una sessione può non trovare la cache e costare di più: è normale.
- **Lavoro di squadra e subagenti solo per compiti complessi.** «Attiva il lavoro di squadra degli agenti» (menu del modello) e i subagenti fanno lavorare più agenti insieme e consumano più token: tienili per lavori con parti davvero indipendenti, su un compito piccolo l'agente principale fa prima da solo. Il lavoro dei subagenti consuma credito come quello dell'agente principale. In «Plugin» → «Impostazioni dei plugin integrati» puoi abbassare «Profondità massima di ricorsione» (0 li disattiva) e «Limite di parallelismo dei subagenti», e far scegliere ai subagenti modelli economici: vedi «Subagenti».
- **Accendi solo i plugin che servono.** Alcuni plugin fanno lavorare il modello in più (revisione automatica, consigli personalizzati, titoli, cicli Ralph): spegnili se non li usi. Vedi «Plugin disponibili».
- **Dai all'agente i file giusti.** Cita con **@** i file e le cartelle che servono, o trascinali nella casella, invece di lasciare che esplori tutto il progetto: legge meno e arriva prima al punto. Indica anche il risultato atteso e come verificarlo, così non servono giri di correzione.
- **Pianifica prima di cambiare molto.** Per una modifica grande usa `/plan`: l'agente propone un piano e tu lo **Approva**, lo **Rifiuta** o chiedi **Richiedi modifiche** prima che tocchi i file. Di solito correggere un piano costa meno che rifare il lavoro.
- **Occhio ai risultati lunghi.** I risultati degli strumenti (output di comandi, file letti, pagine web) entrano nella conversazione e vengono rinviati a ogni passaggio. Nelle impostazioni dei plugin, «Limite di output per flusso (byte)» più alto fa leggere all'agente più testo e consuma più credito.
- **Ricerca sul web solo quando serve.** Ogni «Ricerca sul web» e «Visita di pagine web» porta testo nella conversazione. L'agente decide da solo quando cercare; se il lavoro è solo sui file del progetto, scrivilo nella richiesta.
- **Fermati quando non serve più.** Un obiettivo attivo (`/goal`) fa proseguire l'agente da solo: mettilo in pausa o cancellalo dalla barra «Obiettivo» quando hai finito. Le attività di automazione partono agli orari stabiliti e ogni esecuzione consuma credito: mettile in pausa o eliminale se non servono più. La modalità Creator può «consumare molti token»: usala per creare un plugin, non per il lavoro di tutti i giorni.

## Skill

- Una skill è una procedura pronta che l'agente carica quando serve: uno stile aziendale, una checklist, un modo di lavorare. Per i documenti Office e i PDF il catalogo ha skill dedicate (`zero1code-docx`, `zero1code-xlsx`, `zero1code-pptx`, `zero1code-pdf`).
- Puoi anche richiamarle con **/** nella casella di testo.

### Il pannello Skill

- Il pannello **Skill** nella barra laterale mostra in un unico elenco le skill installate e quelle del catalogo. Si filtra per stato con «Tutte», «Installate», «Attive», «Disattivate», «Da installare», si cerca per nome, descrizione o gruppo e si sceglie la vista compatta o estesa.
- A sinistra la colonna **Gruppi** raggruppa le skill per argomento. Un gruppo può averne di annidati: un gruppo chiamato «Genitore · Figlio» compare sotto «Genitore». Se nessuna skill corrisponde ai filtri, «Azzera i filtri» riporta l'elenco completo.
- Ogni riga mostra il nome e una riga di sintesi. Cliccandola si apre il dettaglio a destra (si chiude con Esc o con la X): stato («Attiva», «Disattivata», «Non installata»), etichette come «Predefinita» o «script», badge «di <autore>» se noto, i gruppi, le istruzioni e i file della skill.
- **Dettagli per l'agente** è la descrizione completa: è il testo che l'agente legge per decidere quando usare la skill. La riga di sintesi, invece, serve a te per riconoscerla.
- Una skill con il badge «script» contiene script che l'agente può eseguire: leggi le istruzioni prima di installarla.
- Se il catalogo non è raggiungibile compare «Catalogo non raggiungibile: vedi solo le skill già installate.» con il pulsante «Riprova».

### Installare, attivare, spegnere

- Per una skill del catalogo scegli dove installarla: **Globale** (in `~/.agents/skills`, la vedono anche gli altri strumenti) oppure **Solo zero1code** (non visibile agli altri strumenti).
- L'interruttore «Usa in zero1code» attiva o disattiva una skill installata. Per una skill globale, spegnerla non tocca la libreria condivisa: gli altri strumenti la vedono comunque. «Disinstalla» (o «Elimina», per le tue) la toglie davvero; se è globale la toglie a tutti gli strumenti e l'app lo avvisa prima.
- Tieni attive solo quelle che usi: ogni skill attiva pesa su ogni richiesta (vedi «Risparmiare crediti»).
- Le skill con l'etichetta «Predefinita» arrivano con l'app (se le togli non tornano).

### Crea skill

- **Crea skill** offre tre strade: «Scrivila tu» (un modulo con nome, quando usarla e istruzioni), «Importa una cartella» (da un `SKILL.md` già pronto, anche con script e file) e «Falla scrivere all'agente».
- «Falla scrivere all'agente» installa la skill `zero1code-skill-creator` e poi descrivi in chat cosa vuoi: l'agente ti fa poche domande e propone anche la riga di sintesi, l'autore e i gruppi, oltre a descrizione e istruzioni. Dopo la creazione puoi sempre usare **Modifica** nel dettaglio.

### Skill aziendali

- Sono le skill che la tua azienda assegna al tuo account: si installano da sole, senza che tu faccia nulla.
- Compaiono nel gruppo «Skill aziendali», insieme ai gruppi per argomento che l'azienda ha scelto, con l'indicazione «Gestita dalla tua azienda».
- Sono in sola lettura: niente «Modifica» né «Elimina». Le modifiche fatte sul PC vengono ripristinate alla sincronizzazione successiva.
- Puoi spegnerle con l'interruttore se non ti servono e restano spente.
- Se l'azienda ne revoca una viene rimossa dal tuo PC; lo stesso succede a tutte quando esci dall'account o ne cambi.

### Novità sulle skill e aggiornamenti

- Quando arrivano skill nuove o aggiornate (assegnate dalla tua azienda, comparse nel catalogo o portate da un aggiornamento dell'app) all'apertura successiva una sola finestra, «Skill nuove e aggiornate» (oppure la finestra «Novità», se c'è anche un aggiornamento dell'app), le elenca una volta ciascuna, come «nuova» o «aggiornata».
- Per ogni skill c'è «Apri nel pannello Skill» oppure, se non è installata, «Vedi nel catalogo». In fondo ricorda di tenere attive solo le skill che usi.
- Le skill installate dal catalogo si aggiornano da sole a ogni avvio dell'app, a meno che tu non le abbia modificate: in quel caso la tua copia non viene toccata.
- Se il catalogo ritira o rinomina una skill, l'app la sostituisce da sola. Se avevi modificato la vecchia copia, resta dov'è con l'avviso «sostituita» e puoi eliminarla quando non ti serve.

## Plugin

- Un plugin è un'estensione che aggiunge funzioni a zero1code: nuovi pannelli, modalità, strumenti per l'agente, collegamenti a servizi esterni.
- **Differenza dalla skill**: una skill sono istruzioni e conoscenza che l'agente carica quando servono; un plugin è codice che gira dentro l'app, con i permessi dell'app.
- **Sicurezza**: un plugin di terze parti viene eseguito con i tuoi permessi, nel processo dell'app e fuori dalla sandbox dell'area di lavoro, e può danneggiare zero1code o far trapelare i tuoi dati. Installa solo plugin di cui ti fidi.
- **Credito**: i plugin che fanno lavorare il modello consumano credito (consigli personalizzati, titoli, revisione automatica, cicli Ralph, subagenti). La scheda di ciascuno in «Plugin disponibili» dice quando succede.

### Usare i plugin

- Il pannello **Plugin** è nella barra laterale («Installa, attiva e configura i plugin»). «Aggiorna» rilegge l'elenco e controlla se ci sono versioni nuove.
- La pagina ha tre gruppi:
  - **Impostazioni dei plugin integrati**: subagenti, ciclo dell'agente e shell (vedi sotto).
  - **Plugin sperimentali**: i plugin ufficiali che puoi accendere, con l'etichetta «Sperimentale». **Altri** accanto al titolo apre l'elenco completo.
  - **Plugin installati**: quelli di terze parti che hai aggiunto tu.
- **Attivare o disattivare** un plugin integrato: interruttore sulla sua scheda («Attiva …»). Un clic sulla scheda apre la pagina del plugin, con descrizione e componenti. Se il plugin non è ancora sul PC, accenderlo lo scarica e mostra l'avanzamento; spegnerlo non lo cancella.
- Se compare «Riavvia zero1code per applicare la modifica», riavvia l'app: finché non lo fai la modifica non ha effetto.
- Un plugin con opzioni le mostra sulla sua pagina («Configura …»). Se un plugin non è disponibile sul tuo sistema operativo la scheda lo dice e l'interruttore resta spento.
- **Aggiungere un plugin di terze parti**: **Aggiungi plugin** → «Installa un plugin di terze parti». Inserisci il nome del pacchetto npm, l'indirizzo di un repository Git o il percorso di una cartella locale, poi **Installa** e «Attiva ora». «Guida all'installazione ed esempi» mostra un esempio; «Registro» sceglie il registro npm da cui scaricare. Se un pacchetto ha script di installazione compare «Gli script di installazione richiedono un permesso»: consenti solo pacchetti di cui ti fidi.
- **Aggiornare**: i plugin ufficiali scaricati su richiesta mostrano «Aggiorna» quando la versione differisce da quella di zero1code; per uno di terze parti installato da npm c'è la sezione «Versioni» nella sua pagina, per gli altri si disinstalla e si reinstalla.
- **Rimuovere**: nella pagina del plugin **Disinstalla** e conferma «Disinstallare …?». I plugin forniti con l'app non hanno «Disinstalla»: si spengono.
- Sempre in **Plugin**, «Impostazioni dei plugin integrati» regola subagenti, ciclo dell'agente e shell. Ogni campo mostra «Modificato» quando non usa il valore predefinito; «Ripristina il valore predefinito» lo riporta com'era, «Salva» applica le modifiche.

### Subagenti

Un subagente è un agente secondario che l'agente principale avvia per una parte del lavoro (cercare nel codice, scrivere un modulo, controllare un risultato) e che gli restituisce solo l'esito. Il lavoro dei subagenti si vede nella conversazione e consuma credito come quello dell'agente principale.

- **Profondità massima di ricorsione** (predefinito 1): quanti livelli di subagenti si possono creare. 0 disattiva i subagenti; 1 vuol dire che solo l'agente principale li crea. Alzala solo per lavori molto grandi: ogni livello in più moltiplica le chiamate e il credito.
- **Limite di parallelismo dei subagenti** (predefinito 8): quanti subagenti possono lavorare insieme sotto lo stesso agente principale, a tutti i livelli. Oltre il limite le nuove richieste vengono rifiutate. Abbassalo se vuoi tenere sotto controllo il consumo di credito.
- **Scelta del modello**: con «Consenti agli agenti di scegliere i modelli per i subagenti» attivo, l'agente sceglie modello e livello di ragionamento di ogni subagente fra quelli che spunti nell'elenco (almeno uno). Spento, i subagenti usano il modello dell'agente principale. Vale per le nuove sessioni.

Come scegliere i modelli dei subagenti:

- **Lavoro meccanico o con istruzioni precise** (cercare file, leggere e riassumere, rinominare, eseguire test o comandi, copiare): un modello economico e veloce, con ragionamento basso. Costa molto meno e di solito basta.
- **Sviluppo dentro scelte già fatte** (scrivere o correggere codice seguendo un piano): un modello di fascia media o pari a quello principale, con ragionamento medio.
- **Parti delicate o decisioni importanti** (architettura, sicurezza, revisione indipendente di una modifica): un modello di pari livello a quello principale, con ragionamento alto. Una seconda lettura indipendente vale il credito in più.
- Autorizza nell'elenco almeno un modello economico e uno di pari livello, così l'agente può scegliere in base all'attività. Puoi anche chiederglielo nel messaggio, per esempio: «usa un subagente con un modello economico per cercare dove viene usata questa funzione».
- I subagenti convengono quando le parti del lavoro sono indipendenti; per un compito piccolo l'agente principale fa prima da solo.

### Ciclo dell'agente

- **Chiamate agli strumenti in parallelo** (predefinito 10): quante chiamate sicure (per esempio letture di file e ricerche) l'agente può eseguire insieme nello stesso passaggio. Un valore più alto velocizza le esplorazioni ampie; abbassalo se il PC rallenta o se vuoi che le azioni avvengano una alla volta.

### Shell

- **Timeout dei comandi (ms)** (predefinito 120000, cioè 2 minuti): dopo quanto un comando lanciato dall'agente viene terminato. Alzalo se build, installazioni o test lunghi vengono interrotti.
- **Limite di output per flusso (byte)** (predefinito 64000): quanto output di un comando l'agente riceve direttamente. Quello in più non si perde: finisce in un file temporaneo che l'agente può leggere se serve. Un limite più alto fa leggere all'agente più testo e consuma più credito.

### Plugin disponibili

Tutti spenti all'inizio e sperimentali: accendi solo quelli che ti servono. Compaiono in **Plugin sperimentali**; i primi tre direttamente, gli altri sotto **Altri**.

- **Revisione automatica delle autorizzazioni**: aggiunge la modalità di accesso «Revisione automatica». Prima di ogni chiamata a uno strumento un modello la confronta con ciò che hai chiesto: esegue subito quelle consentite e trattiene le altre in attesa della tua approvazione. Può autorizzare azioni rischiose o rifiutare lavoro utile, e ogni controllo è una richiesta in più al modello: consuma credito.
- **Richieste di modifica e worktree**: tiene accanto alla conversazione le pull request GitHub collegate (controlli, revisioni, diff, feedback all'agente), mostra le modifiche locali e permette di lavorare in un worktree separato per isolare ogni attività. Le funzioni GitHub richiedono la CLI `gh` installata e con accesso effettuato sul PC.
- **Indici di plugin personalizzati**: aggiunge la scheda **Scopri** ai Plugin, dove sfogli e installi i plugin degli indici che aggiungi tu (nessuno è preimpostato). Gli indici sono di terze parti: aggiungi solo origini di cui ti fidi.
- **Consigli personalizzati**: sotto la risposta compaiono schede di consigli. Se ti serve una pagina o un piccolo strumento da conservare, propone una nuova pagina personalizzata, creata in background dopo il clic su **Crea**; se chiedi come fare qualcosa o ti manca una funzione, consiglia il plugin integrato che la offre, attivato con **Attiva**. Non viene creato né acceso nulla senza il tuo clic; la creazione di una pagina usa il modello e consuma credito.
- **Strumenti per sviluppatori**: per la diagnosi dei problemi. Mostra il registro di ciò che zero1code ha registrato in una sessione, la scheda «Statistiche» con i dati per turno e per passaggio e il debug del backend in Chrome DevTools. Non serve nel lavoro di tutti i giorni.
- **Uso del computer**: l'agente può usare il computer (schermo e controlli). Oggi funziona solo su macOS (per Windows è in sviluppo) e quindi su Windows non è disponibile.
- **Traduzione automatica del ragionamento**: traduce nella lingua scelta le righe di ragionamento espanse mentre l'agente le scrive; «Vedi l'originale» torna al testo di partenza. Il testo del ragionamento, che può contenere codice e dettagli della conversazione, viene inviato a un servizio di traduzione online (Bing, oppure Google se lo scegli nelle opzioni del plugin).
- **Ricerca nelle sessioni**: chiedi del lavoro precedente («Come abbiamo risolto…?») e l'agente cerca nelle tue sessioni precedenti della stessa area di lavoro per risponderti. Di norma non compare nell'elenco dei plugin.
- **Titoli che seguono la conversazione**: scrive il titolo di una sessione da tutti i tuoi messaggi e lo aggiorna quando cambia l'attività principale, invece di basarsi solo sul primo. I titoli che hai fissato tu restano. Chiede il titolo al modello.
- **Cicli Ralph**: chiedi un ciclo Ralph con un obiettivo e l'agente avvia un nuovo agente su di esso, round dopo round, finché l'obiettivo è raggiunto, viene segnalato un blocco o si arriva al limite di round. Può consumare molto credito. Di norma non compare nell'elenco dei plugin.
- **Subagente Codex**: delega a Codex una singola attività, con la sua autenticazione e le sue impostazioni native. Richiede Codex installato sul PC e autenticato; il lavoro di Codex ha un contesto e un consumo suoi.

## Attività di automazione

- Il pannello **Attività di automazione** nella barra laterale serve a programmare lavori che l'agente esegue da solo a orari stabiliti.
- **Nuova** chiede come crearla: «Crea in una sessione» (la descrivi all'agente) o «Crea manualmente».
- L'elenco si filtra per Tutte, Attiva, In pausa, Terminata; ogni attività si può mettere in pausa, riprendere o eseguire subito («Esegui ora»). «Elimina attività» toglie una sola attività e le sue registrazioni di consegna, ma non la sessione da cui è nata; «Elimina tutte le attività terminate» ripulisce l'elenco e chiede conferma.
- In una conversazione l'agente può anche creare dei **promemoria** («Crea promemoria»): un indicatore «N promemoria» li elenca con la «Prossima esecuzione» e permette di aprirne i dettagli o di eliminarli.

## Ricerca sul web

- L'agente cerca sul web e legge pagine quando gli serve: nella conversazione compaiono come «Ricerca sul web» e «Visita di pagine web». Non c'è niente da attivare.

## Impostazioni

- Si aprono da **Impostazioni** in fondo alla barra laterale.
- Tre sezioni: **Generali**, **Modelli** (solo consultazione: li gestisce il gateway) e **Preset di agente**.
- In Generali: «Permessi» predefiniti, «Lingua» (italiano o inglese), «Aspetto» (Chiaro, Scuro, Sistema), «Dimensione del carattere» (testo, codice e terminale, con «Altre impostazioni dei caratteri» per scegliere anche il tipo di carattere), «Dettagli del lavoro», compressione dei dettagli e «Risposte dopo la compressione» («Tutte le risposte» oppure «Solo la risposta finale»), «Mostra la vista di programmazione» (traiettoria e differenze del codice), «Scorciatoie da tastiera» («Modifica le scorciatoie»), «Apri i link della chat in», «Comportamento dell'invio durante l'esecuzione», «Canale di aggiornamento» (Stabile o Sviluppo), «Prestazioni e utilizzo» («Compatto» o «Dettagliato»: quanta informazione su velocità, token e cache mostrare, vedi «Risparmiare crediti»), «Licenze di terze parti» (con «Mostra» e «Nascondi» apri o chiudi l'elenco dei componenti di terzi inclusi in zero1code e delle loro licenze) e «Versione attuale» (si può copiare).
- Scorciatoie utili: Ctrl+, apre le Impostazioni, Ctrl+O aggiunge un'area di lavoro.

## Aggiornamenti

- Quando c'è una versione nuova l'app la scarica e mostra **Aggiorna**; poi **Installa e riavvia**. Se il download non riesce, l'app dice il motivo (spazio su disco, permessi, file in uso).
- Dopo un aggiornamento, al primo avvio, compare «Novità di zero1code» con i cambiamenti principali; la stessa lista è nel riquadro «Novità» del pannello «Guida».

## Disinstallazione

- Durante la disinstallazione l'app chiede se togliere solo il programma o anche i dati (conversazioni e impostazioni).

## Problemi frequenti

- **Non riesco a scrivere**: scegli un'area di lavoro, oppure accedi se compare «Accedi per scrivere.».
- **L'area di lavoro non si crea o la cartella scelta non viene accettata**: spesso è l'«Accesso controllato alle cartelle» di Sicurezza di Windows, che protegge Documenti, Desktop e Immagini (anche sotto OneDrive) e blocca le app che non conosce. Scegli una cartella fuori da quelle, per esempio `C:\Users\<nome>\progetti`, oppure chiedi all'IT di consentire zero1code in Sicurezza di Windows → Protezione da virus e minacce → Protezione ransomware → «Consenti un'app tramite Accesso controllato alle cartelle».
- **«Catalogo non raggiungibile»** nel pannello Skill: vedi solo le skill già installate; controlla la connessione e premi «Riprova».
- **Non vedo un modello**: non è abilitato per il tuo account o non è configurato sul gateway; scrivi al supporto.
- **«Compatta ora» è grigio**: aspetta che l'agente finisca e svuota la casella del messaggio.
- **«Questa sessione è già in uso»**: la sessione è aperta in un'altra istanza di zero1code. Chiudi le altre istanze e riprova.
- **«Raggiunto il limite di token in uscita»**: la risposta è stata interrotta ma quanto scritto resta nella conversazione; invia «continua» per farla riprendere.
- **Un turno risulta chiuso con «Il processo zero1code è terminato prima della fine di questo turno»**: l'app si è chiusa o è andata in crash durante il lavoro; l'esito delle azioni non completate è sconosciuto, controlla i file prima di proseguire.
- **Il credito è finito**: attendi il rinnovo indicato nella riga dell'account o scrivi al supporto.
