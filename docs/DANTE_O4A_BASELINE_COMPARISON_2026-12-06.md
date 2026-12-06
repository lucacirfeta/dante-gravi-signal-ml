# Baseline di eccesso di potenza contro gli score DANTE, O4a corretto

Eseguito il 6 dicembre 2026. Protocollo e regola di lettura fissati prima del calcolo: `PROTOCOL.md`. Script: `baseline.py`, `analyze.py`. Dati: `sample_with_baseline.csv`, `summary.json`.
Campione per rivelatore: 2.000 finestre a caso dal registro delle 811.251 (R) e 1.000 candidate (C). Strain pubblico GWOSC a 4 kHz. Tutte le 6.000 finestre calcolate, nessun errore.
Baseline primaria: energia massima normalizzata dei tile Q sulla stessa finestra sbiancata usata dalla catena. Intervalli al 95% da bootstrap a blocchi sui file sorgente.

## Misure fissate in anticipo

| Misura | H1 | L1 |
|---|---|---|
| 1. Correlazione di rango tra score primario e baseline, finestre a caso | 0.27 [0.23, 0.31] | -0.02 [-0.07, 0.03] |
| 2. Candidati DANTE sopra la soglia della baseline a pari frazione selezionata | 0.47 [0.33, 0.54] | 0.55 [0.42, 0.66] |
| 2b. Finestre a caso sopra quella soglia che sono candidati DANTE | 10 su 24 | 14 su 31 |
| 3a. Correlazione di rango tra score nativo e baseline, tra i candidati | 0.84 [0.83, 0.86] | 0.86 [0.83, 0.88] |
| 3b. AUC della baseline per ROBUST contro BACKGROUND | 1.0000 [0.9998, 1.0000] | 1.0000 [0.9999, 1.0000] |
| Esito della regola di lettura (misure 1 e 2) | NO_LABEL | NO_LABEL |

Baseline secondaria (media dell'1% di pixel piu' energetici): correlazione 0.12 [0.08, 0.17] in H1 e 0.00 [-0.04, 0.05] in L1; sovrapposizione 0.48 [0.35, 0.54] e 0.55 [0.45, 0.66]; AUC 1.0000 [0.9999, 1.0000] e 0.9998 [0.9995, 1.0000].

## Lettura

- **Selezione primaria.** Lo score primario non e' una misura di intensita': sulle finestre ordinarie la correlazione con la baseline e' debole in H1 e nulla in L1, e circa meta' dei candidati non sta tra le finestre piu' energetiche. La regola fissata non assegna un'etichetta (correlazione sotto 0,5 ma sovrapposizione tra 0,30 e 0,80).
- **Classificazione nativa.** Tra i candidati, la separazione ROBUST / BACKGROUND e' riprodotta quasi perfettamente dalla sola energia massima del tile. La classe nativa equivale in pratica a una soglia di eccesso di potenza.
- "Diverso dall'intensita'" non significa "migliore": questo controllo non misura se la selezione primaria recupera morfologie che la baseline perde. Serve il confronto di efficienza sulle iniezioni a pari tasso di falsi positivi.

## Limiti

- Una sola definizione di baseline primaria; non e' Omicron (i trigger Omicron di O4 non sono pubblici).
- La soglia della baseline a pari frazione dipende da 24-31 finestre della coda: il suo intervallo e' largo, e cosi' quello della misura 2.
- La regola di lettura non prevedeva la misura 3: il risultato 3b e' riportato come misura fissata in anticipo, non come esito di una regola.
- Catena eseguita su CPU nel cloud; numero di processi portato da 6 a 12 dopo le prime 415 finestre, senza cambiare campione ne' analisi.
