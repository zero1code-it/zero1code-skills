# Formule robuste

## Riferimenti
- Relativo `A2`: cambia copiando. Assoluto `$A$2`: fisso (parametri, tassi, soglie). Misto `$A2` / `A$2`: blocca solo
  colonna o riga (tabelle a doppia entrata).
- Nelle tabelle strutturate usa i riferimenti per colonna (`Vendite[Importo]`): si estendono con i nuovi dati.
- Intervalli interi coerenti: `SOMMA(B2:B500)` ma se i dati crescono usa la tabella o una colonna intera dichiarata.
- Dai nomi parlanti alle celle di parametro (`Aliquota_IVA`) quando le formule sono molte.

## Niente costanti magiche
Sbagliato `=B2*1,22`. Giusto: `Aliquota` in `F1` con etichetta, formula `=B2*(1+$F$1)`. Anche soglie, sconti, date di
riferimento, mesi dell'anno fiscale.

## Ricerche
- `CERCA.X(chiave; colonna_chiavi; colonna_risultato; "non trovato"; 0)` (in inglese `XLOOKUP`): corrispondenza esatta, nessun indice di colonna.
- Alternativa universale: `INDICE(colonna_risultato; CONFRONTA(chiave; colonna_chiavi; 0))`.
- `CERCA.VERT` solo con ultimo argomento `FALSO` e senza indice fisso in tabelle che cambiano.
- Più criteri: `SOMMA.PIÙ.SE`, `CONTA.PIÙ.SE`, `MEDIA.PIÙ.SE`; per chiavi composte aggiungi una colonna di appoggio.
- Chiavi come testo vs numero: se la ricerca fallisce con `#N/D`, controlla spazi (`ANNULLA.SPAZI`) e tipo.

## Funzioni utili
`SOMMA.SE`, `CONTA.VALORI`, `SE`, `E/O`, `SE.ERRORE`, `SE.NON.DISP`, `TESTO`, `DATA`, `ANNO/MESE/GIORNO`, `FINE.MESE`,
`GIORNI`, `ARROTONDA`, `MAX/MIN`, `DATI.ORDINA`, `FILTRO`, `UNICI` (versioni recenti: indica se la versione potrebbe non
supportarle). Prediligi funzioni semplici e leggibili a formule annidate oltre 3 livelli: spezza con colonne di appoggio.

## Funzioni vietate (mai scriverle)
Rete o sistema: `WEBSERVICE`, `FILTERXML`, `HYPERLINK`, `IMAGE`, `RTD`, `CALL`, `REGISTER`, `REGISTER.ID`, `EXEC`,
`SQL.REQUEST`, `EUROCONVERT`, `INFO`, `PY`, `COPILOT`, `STOCKHISTORY`, `TRANSLATE`, `DETECTLANGUAGE`, `EVALUATE`.
Nemmeno come argomento di altre funzioni. Vietati anche: riferimenti a file esterni (`[Cartella.xlsx]Foglio!A1`), percorsi,
URL, `\\server`, fogli con `\ / :` nel nome tra apici, `CELL("filename")`, `INDIRECT` con percorsi. Per i collegamenti ipertestuali
spiega che non si inseriscono; per i tassi di cambio o dati online chiedi i valori all'utente e mettili in celle di input.

## Casi limite
- Divisione: `=SE(C2=0;"";B2/C2)` oppure `SE.ERRORE` con commento sulla causa attesa.
- Celle vuote nelle somme e medie: decidi se contano come zero.
- Testo nei numeri, date come testo (`DATA.VALORE`, `VALORE`), negativi tra parentesi.
- Intervalli di ricerca che non coprono tutte le righe, righe filtrate (`SUBTOTALE` per sommare solo il visibile).

## Tabella degli errori
| Errore | Causa tipica | Cosa fare |
|---|---|---|
| `#N/D` | chiave non trovata, tipo diverso, spazi | controllare chiave e tipo; ricerca esatta; `SE.NON.DISP` solo se atteso |
| `#DIV/0!` | divisione per zero o cella vuota | proteggere il denominatore |
| `#RIF!` | riferimento a celle eliminate | ripristinare o correggere il riferimento |
| `#VALORE!` | tipo sbagliato (testo in operazione) | convertire i dati, controllare gli argomenti |
| `#NOME?` | funzione o nome inesistente o scritto male | verificare nome, lingua, disponibilità |
| `#NUM!` | numero non valido (radice di negativo, risultato enorme) | verificare gli argomenti |
| `#NULL!` | intersezione vuota (spazio al posto di `;`/`:`) | correggere la sintassi |
| `#ESPANSIONE!` (`#SPILL!`) | l'area di versamento non è libera | liberare le celle sotto/destra |
| `#CALC!` | calcolo impossibile (matrice vuota) | gestire il caso vuoto |
| Riferimento circolare | la formula dipende da sé stessa | rompere il ciclo con una colonna di appoggio |

## Verifica
Dopo la scrittura rileggi risultati e formule; confronta due o tre righe a mano; controlla somma delle parti = totale;
verifica che le formule non siano diventate testo (cella allineata a sinistra con `=` visibile).
