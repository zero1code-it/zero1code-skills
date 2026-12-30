# AGENTS.md — zero1code-skills

Regole per qualunque agente di coding in questo repo. `CLAUDE.md` importa solo questo file.

Catalogo pubblico delle skill letto dall'app desktop di zero1code e da zero1work. Ogni modifica a una skill ricostruisce `index.json` (`node scripts/build-index.mjs`) nello stesso commit; i test (`node --test "scripts/*.test.mjs"`) devono passare.

Prima di aggiungere, modificare o togliere una skill di zero1work (`zero1work-*`, oppure la sottocartella `zero1work/` di `docx`, `xlsx`, `pptx`, `pdf`) leggi [REGOLE-ZERO1WORK.md](REGOLE-ZERO1WORK.md).

## Per riprendere il lavoro

1. `git fetch`, poi `git status -sb`: il bot committa su `main` ogni giorno (`upstream-state.json`, skill di terzi), quindi la copia locale è spesso indietro.
2. Stato reale: `node scripts/build-index.mjs --check`, `node scripts/sign-index.mjs verify`, `gh run list --limit 5` e `gh issue list` (l'issue «Skill di terzi da rivedere» esiste solo se c'è qualcosa di bloccato).
3. Versioni e predefinite si leggono da `index.json`, non dai documenti. Struttura, copie di terzi, versioni e firma: [README.md](README.md).
4. L'hook `post-commit` rigenera `graphify-out/` e lo committa a parte. Se `pre-push` ferma il push perché ha appena committato il grafo, rilancialo.

Un push su `main` è una pubblicazione: zero1work e zero1code prendono le skill da qui senza un rilascio dell'app. Fanno eccezione le predefinite di zero1code con script e i pannelli «Guida» e «Novità», che stanno nell'installer.

`zero1work-guida` ha sempre lo stesso numero dell'app zero1work e si pubblica subito prima del suo rilascio. `novita.md` di `zero1code-guida` si aggiorna con la versione dell'app zero1code.

## Skill

Valgono le regole globali (`~/.claude/CLAUDE.md`), anche per scegliere skill e subagenti; qui solo ciò che è specifico del progetto.

## Git

- Commit, push e ogni altra operazione Git solo su richiesta esplicita dell'utente, una volta per ciascuna.
- Mai segreti (chiavi, `.env`, password) nel codice, nei log o nei commit.

## Firma del catalogo

- Dopo OGNI modifica a index.json (anche con build-index) va rigenerata la firma: `$env:ZERO1WORK_SKILLS_SIGNING_KEY='C:\Users\<utente>\.zero1work-skills-signing\skills-index-signing-private.pem'; node scripts/sign-index.mjs sign`, poi si committa index.json.sig insieme a index.json. Si passa solo il percorso della chiave: mai aprirla, leggerla o copiarla. Senza firma valida zero1work rifiuta il catalogo e il check CI fallisce.
