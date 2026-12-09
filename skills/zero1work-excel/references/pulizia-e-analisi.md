# Pulizia e analisi dei dati

## Ispezione iniziale
Righe e colonne, intestazioni, tipo di ogni colonna, vuoti, valori anomali (negativi, zero, date impossibili), duplicati,
varianti dello stesso valore («Roma», «ROMA », «roma»), numeri come testo, date come testo, celle unite, totali dentro i dati,
righe di intestazione ripetute. Riassumi i problemi trovati **prima** di correggerli quando le modifiche sono molte.

## Pulizia (colonne di appoggio o copia del foglio)
- Spazi: elimina iniziali/finali/doppi (`ANNULLA.SPAZI`), caratteri non stampabili (`LIMPIA`).
- Maiuscole: `MAIUSC.INIZ` per nomi propri, `MINUSC` per e-mail e codici.
- Numeri e date: converti testo in valore (`VALORE`, `DATA.VALORE`), uniforma separatori decimali; verifica il risultato.
- Codici con zeri iniziali: formato testo, non numero.
- Separare/unire colonne: `TESTO.DOPO`/`TESTO.PRIMA`, `CONCAT`; mantieni l'originale finché non è verificato.
- Duplicati: contali e mostrali (formattazione condizionale o `CONTA.SE`) prima di eliminarli; chiedi il criterio di chiave.
- Vuoti: lascia vuoto, segna «n.d.» o stima? Decide l'utente; mai riempire con valori inventati.
- Registra: quante righe toccate, quali regole applicate.

## Analisi
1. Definisci la domanda e la misura (totale, media, mediana, conteggio, quota, variazione %).
2. Raggruppa con **tabella pivot** per riepiloghi veloci per categoria/periodo, o con `SOMMA.PIÙ.SE` quando il risultato
   deve restare in celle con formula.
3. Confronta: periodo su periodo, scostamento rispetto a budget, quota sul totale, ranking.
4. Controlla: i totali del riepilogo coincidono con il totale dei dati? ci sono righe escluse da filtri?
5. Ordina e filtra senza perdere le righe: dichiara il criterio; per tornare all'ordine originale serve una colonna di indice.
6. Interpreta con cautela: correlazione non è causa; pochi dati non permettono conclusioni forti; segnala outlier.

## Modelli tipici
- **Budget**: parametri in alto, voci per riga, mesi per colonna, totali con `SOMMA`, scostamento = consuntivo - budget,
  % = scostamento / budget con protezione dello zero.
- **Listino**: codice (testo), descrizione, unità, prezzo; IVA e sconti come parametri.
- **Tracker**: stato con elenco convalidato, scadenza come data, formattazione condizionale su scaduti.
- **Report**: foglio Dati (tabella) + foglio Riepilogo (pivot o formule) + grafico.
