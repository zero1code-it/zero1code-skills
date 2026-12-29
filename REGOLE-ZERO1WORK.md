# Regole per le skill di zero1work

In zero1work le skill sono **gestite da noi e invisibili all'utente**: non c'è nulla da scegliere, installare o spegnere.
Il programma carica da solo la guida del tipo di file quando si crea o modifica un file; per il resto il modello vede un
indice (nome e descrizione di ogni skill) e decide se aprirla.

## Che cosa entra, e chi decide

- Entrano le guide nella sottocartella `zero1work/` di una skill (`docx`, `xlsx`, `pptx`, `pdf`), le skill di questo catalogo
  con `metadata.defaultFor` che contiene `zero1work` (`zero1work-guida`) e le skill aziendali.
- Le skill `docx`, `xlsx`, `pptx` e `pdf` sono **uniche per tutte le app**: dove zero1work può eseguire codice (`run_code`) usa
  `SKILL.md`, `references/` e `scripts/` come zero1code; dove non può (vedi «Esecuzione degli script») vale la guida nella
  sottocartella `zero1work/`.
- **Catalogo nostro**: decide zero1code (ultima parola e firma: il responsabile del catalogo). Si cambia con un commit in questo repository.
- **Skill aziendali**: le gestisce l'amministratore dell'azienda dal gateway, non stanno qui. Se hanno lo stesso nome di
  una nostra, **vincono le aziendali**: ne ereditano `useFor` e `label`, il programma le carica al nostro posto, ma restano
  contenuto esterno (l'utente legge «Consulto una guida aziendale» e una scrittura chiede conferma).
  Se ne usano solo i testi, da `SKILL.md`: gli script si eseguono solo se vengono da questo catalogo firmato, quindi una skill
  aziendale `docx` che cita script propri qui non li può lanciare.

## Esecuzione degli script

Gli script di `scripts/` girano in zero1work dentro un isolamento. Chi scrive o modifica una skill deve rispettarne i limiti:

- **Si usano** solo `SKILL.md`, `references/*.md|txt`, `scripts/*.py` e la licenza.
- **Chiamata**: `run_code` con `skill`, `script` e `args`, oppure con `code` (mai `code` e `script` insieme; `args` solo con
  `script`). Con `code` gli script della skill si importano per nome.
- **Limiti**: un solo processo (niente sottoprocessi, quindi niente Office o LibreOffice dagli script), niente rete, niente
  installazione di pacchetti, 60 secondi, 1,5 GB di memoria, 400 MB scritti, 2.000 file, scrittura solo nella cartella di lavoro.
- **Consegna** (`deliver`): al massimo 5 file, solo `.docx`, `.xlsx`, `.pptx`, `.pdf`, `.csv`; immagini da guardare (`show`): al
  massimo 3, `.png` o `.jpg`. Con uscita diversa da 0 non si consegna nulla, ma i file restano e si possono consegnare dopo.
  Il nome consegnato è quello del file nella cartella di lavoro. Per correggere si cancella il file con `code` e lo si riscrive
  con lo stesso nome (gli script non sovrascrivono): la nuova consegna sostituisce la bozza.
- **Rifiutati alla consegna**: macro, oggetti e collegamenti esterni nei file Office, parti ripetute, link diversi da `http`,
  `https`, `mailto`, `tel` e `#` (anche relativi), CSV con `sep=` o con celle che Excel eseguirebbe. Il PDF consegnato viene
  riscritto dall'app; un PDF con firma digitale viene rifiutato, un campo firma vuoto va bene.
- **Resa e ricalcolo** li fanno gli strumenti dell'app, non gli script della skill.
- **Lo strumento può mancare**: spento dall'amministratore, pannello Office, librerie in sola lettura. Per questo la guida
  `zero1work/` resta obbligatoria e deve bastare da sola.

## Versione e ritiro

- L'app **non include copie** delle skill: le scarica dal catalogo firmato, all'avvio e ogni 15 minuti. Senza rete usa quelle
  già scaricate; senza un catalogo mai letto non ne ha.
- **Che cosa fa scaricare**: gli sha256 dei file (guida, `SKILL.md`, `references/`, `scripts/`, licenza). Una modifica dei soli
  script arriva quindi senza una nuova versione dell'app.
- **`version` è obbligatoria**, nella forma `x.y.z`: quella della guida in `guides.zero1work`, quella della voce per le skill
  senza guida (`zero1work-guida`). Se manca, zero1work non usa la skill. Il generatore rifiuta l'indice se il contenuto cambia
  senza un numero più alto di quello pubblicato (vedi README).
- **`zero1work-guida` ha sempre la versione dell'app**: `SKILL.md`, `guida.md`, `guida-librerie.md` e `guida-installazione.md` riportano lo stesso
  numero, che si alza solo insieme a un rilascio dell'app (il suo script di pubblicazione si ferma se sono diversi). Una
  correzione della guida già pubblicata esce quindi con la versione successiva dell'app.
- Una skill che non è più nel catalogo non si usa più.

## Campi e limiti

`scripts/build-index.mjs` rifiuta di costruire l'indice se una regola di questa tabella non è rispettata (i test girano in
CI).

| Regola | Perché |
|---|---|
| Ospitata in `skills/`: `<formato>/zero1work/guida.md`, oppure una skill `zero1work-<argomento>` | Arriva a tutti: deve essere nostra e riconoscibile. |
| Solo file `.md` e `.txt`, nessuno script (nella sottocartella `zero1work/` o nella skill `zero1work-*`) | Queste guide servono proprio quando il codice non si può eseguire. |
| `metadata.label`: 3-40 caratteri, una riga | È il nome che l'utente legge: «Consulto la guida per Word». |
| `metadata.useFor` (facoltativo): lista tra `word`, `excel`, `powerpoint`, `pdf`; **una sola skill per valore** | È la guida che il programma carica da solo: due guide per lo stesso file si contraddirebbero. |
| `description` che comincia con «Usala quando», al massimo 300 caratteri (con gli a capo uniti) | È tutto ciò che il modello vede per scegliere. Nelle prove vedeva solo i primi 150 caratteri, e per Word ed Excel il «quando» stava oltre: il caso d'uso va detto subito. |
| `guida.md` (o `SKILL.md`) con `useFor`: al massimo 10.000 caratteri | Viaggia a ogni creazione o modifica di un file: pesa su tempi e consumo. |
| Ogni altro file di testo: al massimo 30.000 caratteri | Oltre, il pannello Office lo taglia. |
| Al massimo 8 tra guide e skill per zero1work | Più l'indice è lungo, peggio sceglie: con 20 skill molto peggio che con 3. |
| `metadata.version` nella sola forma numerica `x.y.z` (`1.0.0`), senza suffissi, più alta di quella pubblicata se il contenuto cambia | L'app capisce che c'è una versione nuova. |

Regole non controllate dal codice (le controlla chi rivede):

- la descrizione usa frasi concrete su quando serve e non si sovrappone a quelle delle altre skill;
- le regole di contenuto qui sotto.

## Contenuto

- È un **metodo di lavoro**, scritto in italiano.
- **Non amplia il compito** chiesto dall'utente.
- **Non chiede dati in più** di quelli che il compito richiede.
- **Non fa inviare dati fuori** (indirizzi, servizi, ricerche con dati dell'utente o dei documenti).
- **Non promette strumenti che non esistono**: i nomi degli strumenti si verificano sul codice dell'app
  (`app/src/shared/agent/catalog.ts` del repo `copilot-agent`), sempre con «se disponibile».
- **Vale nell'app e nel pannello** di Word, Excel e PowerPoint: dove si comportano in modo diverso, lo dice.

## Aggiungere, modificare, togliere

- **Aggiungere** la guida di un formato: `skills/<formato>/zero1work/guida.md` con `description` e, in `metadata`, `label`,
  `version`, `useFor`; i riferimenti in `zero1work/references/`, citati come `references/<file>.md`. Non deve nominare script,
  Python o comandi.
- **Aggiungere** un'altra skill: `skills/zero1work-<argomento>/SKILL.md` con `name`, `description`, `license: MIT` e, in `metadata`,
  `defaultFor: ["zero1work"]`, `label`, `version`, `useFor` se è la guida di un tipo di file; i gruppi in `hostedGroups`
  di `catalog.json`.
- Le skill copiate da terzi (`hostedCopies`) **non possono** avere una sottocartella `zero1work/`: si aggiornano da sole e il loro
  autore scriverebbe una guida nostra. Il generatore e l'aggiornamento automatico la rifiutano.
- **Modificare**: cambia i file e aumenta `version`.
- **Togliere**: cancella la sottocartella `zero1work/`, oppure la cartella della skill e la sua voce in `hostedGroups`. Al primo catalogo
  letto l'app smette di usarla.

## Controllo prima di pubblicare

1. `node --test "scripts/*.test.mjs"`.
2. `node scripts/build-index.mjs` (rigenera `index.json`).
3. Misura della scelta automatica con domande vere, comprese quelle per cui **non** deve aprire la skill.
4. Revisione di un'altra persona o di un altro agente, che non ha scritto la modifica.
5. `version` aumentata.
6. Firma del catalogo (`index.json.sig`, vedi «Firma del catalogo» nel README), nello stesso commit di `index.json`.

## Pubblicare è un rilascio

Una pubblicazione su `main` arriva a **tutti gli utenti senza una nuova versione dell'app**: va trattata come un rilascio,
con tutti i controlli sopra e un push deciso, non automatico.

**Catalogo pubblicato e firmato subito prima dell'app, uscite ravvicinate**: è un passo obbligatorio, perché la guida
cambia anche a chi ha ancora la versione vecchia dell'app.

## Tornare indietro

`git revert` del commit, poi `node scripts/build-index.mjs`, firma e push: è una nuova pubblicazione, con gli stessi
controlli (test e firma sempre; `version` non va abbassata per le skill che restano, si pubblica il contenuto precedente
con un numero più alto).
