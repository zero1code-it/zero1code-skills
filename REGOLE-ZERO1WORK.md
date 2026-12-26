# Regole per le skill di zero1work

In zero1work le skill sono **gestite da noi e invisibili all'utente**: non c'è nulla da scegliere, installare o spegnere.
Il programma carica da solo la guida del tipo di file quando si crea o modifica un file; per il resto il modello vede un
indice (nome e descrizione di ogni skill) e decide se aprirla.

## Che cosa entra, e chi decide

- Entrano le skill di questo catalogo con `metadata.defaultFor` che contiene `zero1work`, più le skill aziendali.
- **Catalogo nostro**: decide zero1code (ultima parola e firma: Marco). Si cambia con un commit in questo repository.
- **Skill aziendali**: le gestisce l'amministratore dell'azienda dal gateway, non stanno qui. Se hanno lo stesso nome di
  una nostra, **vincono le aziendali**: ne ereditano `useFor` e `label`, il programma le carica al nostro posto, ma restano
  contenuto esterno (l'utente legge «Consulto una guida aziendale» e una scrittura chiede conferma).

## Versione e ritiro

- L'indice porta `version` e `useFor` di ogni skill zero1work. L'app include una copia delle skill: la voce del catalogo
  vince sulla copia omonima solo se la sua `version` è uguale o più alta (confronto numerico). Una voce senza `version` è di
  vecchia generazione e non vince mai.
- Un catalogo valido con almeno una voce zero1work con `version` è **autorevole**: una skill inclusa nell'app che non
  compare più non si usa (anche dopo un cambio di account, dal primo catalogo letto). Finché il catalogo non è mai stato
  letto, è illeggibile o è vecchio, valgono le copie incluse.

## Campi e limiti

`scripts/build-index.mjs` rifiuta di costruire l'indice se una regola di questa tabella non è rispettata (i test girano in
CI).

| Regola | Perché |
|---|---|
| Ospitata in `skills/`, nome `zero1work-<argomento>` | Arriva a tutti: deve essere nostra e riconoscibile. |
| Solo file `.md` e `.txt`, nessuno script né cartella `scripts/` | Le guide si leggono, non si eseguono; il pannello Office scarta le skill con script. |
| `metadata.label`: 3-40 caratteri, una riga | È il nome che l'utente legge: «Consulto la guida per Word». |
| `metadata.useFor` (facoltativo): lista tra `word`, `excel`, `powerpoint`; **una sola skill per valore** | È la guida che il programma carica da solo: due guide per lo stesso file si contraddirebbero. |
| `description` che comincia con «Usala quando», al massimo 300 caratteri (con gli a capo uniti) | È tutto ciò che il modello vede per scegliere. Nelle prove vedeva solo i primi 150 caratteri, e per Word ed Excel il «quando» stava oltre: il caso d'uso va detto subito. |
| `SKILL.md` di una skill con `useFor`: al massimo 10.000 caratteri | Viaggia a ogni creazione o modifica di un file: pesa su tempi e consumo. |
| Ogni altro file di testo: al massimo 30.000 caratteri | Oltre, il pannello Office lo taglia. |
| Al massimo 8 skill con `defaultFor` `zero1work` | Più l'indice è lungo, peggio sceglie: con 20 skill molto peggio che con 3. |
| `metadata.version` nella sola forma numerica `x.y.z` (`1.0.0`), senza suffissi | Si vede che cosa è cambiato. |

Regole non controllate dal codice (le controlla chi rivede):

- la descrizione usa frasi concrete su quando serve e non si sovrappone a quelle delle altre skill;
- la versione aumenta a ogni modifica della skill;
- le regole di contenuto qui sotto.

## Contenuto

- È un **metodo di lavoro**, scritto in italiano.
- **Non amplia il compito** chiesto dall'utente.
- **Non chiede dati in più** di quelli che il compito richiede.
- **Non fa inviare dati fuori** (indirizzi, servizi, ricerche con dati dell'utente o dei documenti).
- **Non promette strumenti che non esistono**: i nomi degli strumenti si verificano sul codice dell'app
  (`app/src/shared/agent/catalog.ts`), sempre con «se disponibile».
- **Vale nell'app e nel pannello** di Word, Excel e PowerPoint: dove si comportano in modo diverso, lo dice.

## Aggiungere, modificare, togliere

- **Aggiungere**: `skills/zero1work-<argomento>/SKILL.md` con `name`, `description`, `license: MIT` e, in `metadata`,
  `defaultFor: ["zero1work"]`, `label`, `version`, `useFor` se è la guida di un tipo di file; i gruppi in `hostedGroups`
  di `catalog.json`.
- **Modificare**: cambia i file e aumenta `version`.
- **Togliere**: cancella la cartella e la sua voce in `hostedGroups`. Al primo catalogo letto l'app smette di usarla, anche
  se ne ha una copia dentro (vedi «Versione e ritiro»).

## Controllo prima di pubblicare

1. `node --test "scripts/*.test.mjs"`.
2. `node scripts/build-index.mjs` (rigenera `index.json`).
3. Misura della scelta automatica con domande vere, comprese quelle per cui **non** deve aprire la skill.
4. Revisione di un'altra persona o di un altro agente, che non ha scritto la modifica.
5. `version` aumentata.
6. Firma di Marco (`index.json.sig`, vedi «Firma del catalogo» nel README), nello stesso commit di `index.json`.

## Pubblicare è un rilascio

Una pubblicazione su `main` arriva a **tutti gli utenti senza una nuova versione dell'app**: va trattata come un rilascio,
con tutti i controlli sopra e un push deciso, non automatico.

**Catalogo pubblicato e firmato subito prima dell'app, uscite ravvicinate**: è un passo obbligatorio, perché la guida
cambia anche a chi ha ancora la versione vecchia dell'app.

L'app include anche una **copia di partenza** delle skill (per il primo avvio e senza rete): si rigenera a ogni rilascio
con lo script `app/scripts/bundle-skills.mjs` del repository dell'app.

## Tornare indietro

`git revert` del commit, poi `node scripts/build-index.mjs`, firma e push: è una nuova pubblicazione, con gli stessi
controlli (test e firma sempre; `version` non va abbassata per le skill che restano, si pubblica il contenuto precedente
con un numero più alto). La copia di partenza dentro l'app si corregge solo con un nuovo rilascio dell'app.
