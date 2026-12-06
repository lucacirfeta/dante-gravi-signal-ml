# Controllo di decimazione O4b: prodotto GWOSC a 4 kHz contro decimazione pulita del 16 kHz

Eseguito il 5 dicembre 2026 su dati pubblici GWOSC, repo `science/o3-transfer-readiness` @ `b44efbb`.
Protocollo e criteri fissati prima di leggere i dati: `PROTOCOL.md`. Script: `fetch.py`, `process.py`. Dati per finestra: `per_window.csv`.

## Risultato

| Rivelatore | Finestre | R_emb (soglia 0,01) | R_worst (soglia 0,05) | R_emb tra due decimatori | Esito |
|---|---|---|---|---|---|
| H1 | 15 | 4.5e-07 | 3.1e-04 | 1.2e-04 | NEGLIGIBLE |
| L1 | 15 | 5.7e-07 | 2.7e-04 | 1.5e-04 | NEGLIGIBLE |

R_emb = distanza coseno mediana tra patch DINOv2 (A: 4 kHz GWOSC; B: 16 kHz decimato con FIR Kaiser) divisa per la stessa distanza tra due finestre di rumore diverse.

## Differenza relativa dello strain grezzo per banda (mediana sulle finestre)

| Banda (Hz) | H1: 4 kHz GWOSC vs B | H1: tra due decimatori | L1: 4 kHz GWOSC vs B | L1: tra due decimatori |
|---|---|---|---|---|
| 20-1291 | 0.00581 | 0.00195 | 0.00716 | 0.0019 |
| 1291-1700 | 0.00889 | 0.00253 | 0.0197 | 0.00278 |
| 1700-1900 | 2.23 | 0.116 | 1.36 | 0.0617 |
| 1900-2040 | 34.7 | 0.591 | 31.2 | 0.691 |

## Lettura

- Sopra ~1700 Hz il prodotto a 4 kHz differisce molto da una decimazione pulita, come avverte GWOSC.
- Sotto 1291 Hz, dopo whitening e bandpass della catena, immagini ed embedding coincidono entro la precisione numerica. Interpretazione, non misurata: sotto ~1700 Hz i due prodotti differiscono per un filtro lineare, che il whitening annulla.
- La distanza tra due decimatori puliti dello stesso dato a 16 kHz (R_emb ~1e-04) e' piu' grande di quella tra prodotto GWOSC e decimazione FIR.

## Limiti

- Pesi DINOv2 presi da timm/Hugging Face, non la copia locale verificata per hash usata in produzione.
- Nessun indice VQ ne' soglie: nessuna affermazione su score MIL o disposizioni.
- 30 finestre scelte con regola fissa, non selezionate per contenere glitch forti ad alta frequenza.
- La catena e' stata eseguita su CPU in Linux; le differenze numeriche con la macchina di produzione non sono misurate.

## Verifica sugli score MIL (addendum, criteri in `PROTOCOL.md`)

Indice nativo O4a corretto (K=1216), k=68, soglie corrette per rivelatore. Script: `score_check.py`; dati: `score_per_window.csv`, `score_summary.json`.

### Validazione della catena usata qui (CPU, pesi timm/HF) contro la produzione

| Rivelatore | GPS | Classe | Score di produzione | Score ricalcolato | Differenza | SHA-256 immagine |
|---|---|---|---|---|---|---|
| H1 | 1368980224 | BACKGROUND | 0.1237595 | 0.1237593 | 1.7e-07 | identico |
| H1 | 1368982976 | BACKGROUND | 0.1121782 | 0.1121779 | 3.0e-07 | identico |
| H1 | 1368986080 | AMBIGUOUS | 0.3539649 | 0.3539650 | 8.9e-08 | identico |
| L1 | 1368980160 | BACKGROUND | 0.0886560 | 0.0886561 | 8.9e-08 | identico |
| L1 | 1368980224 | ROBUST | 0.4074727 | 0.4074727 | 3.0e-08 | identico |
| L1 | 1368981888 | ROBUST | 0.4362201 | 0.4362204 | 3.3e-07 | identico |

Differenza massima 3.3e-07 (limite fissato 1e-3): la catena e' validata per questo scopo.

### O4b: prodotto a 4 kHz (A) contro 16 kHz decimato (B)

| Rivelatore | Finestre | max \|sA-sB\| (limite 1e-3) | mediana \|sA-sB\| | mediana tra finestre di rumore | Cambi di lato rispetto alle soglie | max tra due decimatori |
|---|---|---|---|---|---|---|
| H1 | 15 | 5.3e-05 | 1.9e-05 | 5.9e-03 | 0 | 1.1e-03 |
| L1 | 15 | 4.0e-05 | 1.1e-05 | 8.7e-03 | 0 | 5.9e-04 |

Esito secondo la regola fissata: NEGLIGIBLE in entrambi i rivelatori.

Gli score O4b sono calcolati contro la reference O4a solo per misurare la differenza A-B: non sono disposizioni O4b.

Questo addendum supera i primi due limiti elencati sopra (pesi non verificati, assenza di indice e soglie).
