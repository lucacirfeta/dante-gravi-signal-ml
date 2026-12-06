# Sovrapposizione GWTC-4.0/4.1 con il catalogo O4a corretto

Eseguita il 6 dicembre 2026. Protocollo fissato prima del calcolo: `PROTOCOL.md`. Script: `overlap.py` (riusa `_evaluate` e `_circular_shift_null` del repo).
Ingressi: 10.942 candidati corretti, registro esatto delle 811.251 finestre della scansione primaria corretta, gli stessi 135 eventi dell'analisi pubblicata.

## Risultato

| | Pubblicato (v6, copertura stimata) | Catena corretta (copertura esatta) |
|---|---|---|
| Eventi coperti da almeno un rivelatore / da entrambi | 131 / 118 | 131 / 112 |
| Sovrapposizioni in almeno un rivelatore | 2 | 3 |
| Sovrapposizioni in entrambi | 0 | 0 |
| Attese dal null a traslazione circolare | 2.19 ± 1.47 | 2.28 ± 1.49 |
| Intervallo al 95% del null | [0, 5] | [0, 6] |
| p empirico (>= osservato) | 0.651 | 0.399 |

Copertura esatta: H1 148.7 giorni, L1 151.8 giorni.

## Finestre che contengono un evento (descrittivo, non un test)

| Rivelatore | Finestre con evento | Di cui candidate | Frazione candidata su tutte le finestre | Percentile mediano dello score primario [25°, 75°] |
|---|---|---|---|---|
| H1 | 127 | 3 | 1.18% | 53 [24, 77] |
| L1 | 116 | 0 | 1.52% | 45 [24, 74] |

Eventi in una finestra candidata:

| Evento | SNR | Rivelatore | Classe nativa | Score nativo | Percentile score primario |
|---|---|---|---|---|---|
| GW230709_063445 | 7.9 | H1 | BACKGROUND | 0.098 | 98.0 |
| GW230627_015337 | 28.7 | H1 | AMBIGUOUS | 0.195 | 98.7 |
| GW231127_061546 | 8.0 | H1 | ROBUST | 0.417 | 99.7 |

## Lettura

- Nessun eccesso di sovrapposizione: il conteggio osservato sta dentro il null, come nell'analisi pubblicata.
- Con la copertura esatta la frase del v6 "non e' una misura di recall" non serve piu': le finestre con un evento GWTC diventano candidate con la stessa frequenza di una finestra qualunque, e il loro score primario e' distribuito come quello di tutte le finestre.
- La catena non e' sensibile ai segnali CBC del catalogo. E' coerente con quanto il manoscritto gia' dichiara.

## Limiti

- Una sovrapposizione non dice se la finestra e' candidata per il segnale o per un glitch vicino.
- Lista eventi presa dal registro pubblicato nel repo; non riscaricata da GWOSC.
- Il confronto con la colonna "pubblicato" mescola due cambi: catalogo dei candidati e fonte della copertura.
