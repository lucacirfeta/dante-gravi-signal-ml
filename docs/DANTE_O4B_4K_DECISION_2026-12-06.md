# O4b: decisione sulla frequenza di campionamento (6 dicembre 2026)

**Decisione dell'autore (chat del 6 dicembre 2026, "Sì"):** la strada a 16 kHz
(reference A1 e calibrazione C1) è **in pausa**. O4b si analizza a 4096 Hz con
la catena e la reference O4a corretta già pubblicate.

Questa decisione sostituisce, per il solo punto dell'ingresso a 16384 Hz, il
disegno approvato l'8 ottobre
([DANTE_O4B_TRANSFER_DESIGN_2026-10-08.md](DANTE_O4B_TRANSFER_DESIGN_2026-10-08.md),
[DANTE_A1_16K_METHOD_DECISION_2026-10-08.md](DANTE_A1_16K_METHOD_DECISION_2026-10-08.md)).

## Motivo

La migrazione a 16 kHz era motivata dall'avviso GWOSC sul prodotto a 4096 Hz
sopra ~1700 Hz. Il controllo
[DANTE_O4B_DECIMATION_CHECK_2026-12-05.md](DANTE_O4B_DECIMATION_CHECK_2026-12-05.md),
con criteri fissati prima dei dati, mostra che su 30 finestre O4b (15 H1, 15 L1):

- l'asse Q effettivo a 4096 Hz si ferma a 1291 Hz;
- lo score MIL contro l'indice nativo O4a corretto differisce al più di
  5,3e-05 (H1) e 4,0e-05 (L1) tra prodotto a 4 kHz e 16 kHz decimato, contro
  una differenza mediana tra finestre di rumore di 5,9e-03 e 8,7e-03;
- nessuna finestra cambia lato rispetto a τ_lo, P99 o τ_hi.

## Cosa cambia

| Elemento | Stato |
|---|---|
| Reference A1 a 16 kHz (indice selezionato, 9–10 ottobre) | In pausa. Evidenze e contratti restano invariati nel repo. |
| Calibrazione C1 a 16 kHz (bloccata il 13 ottobre dal veto su 497/10.000) | In pausa. Nessuna esclusione, nessun nuovo contratto. |
| Braccio A2 (reference O4a applicata a O4b) | Diventa il primo esperimento O4b, a 4096 Hz, con indice e soglie O4a corretti. |
| Braccio B (reference costruita su O4b) | Invariato come confronto secondario, a 4096 Hz. |
| Decisioni CW del 7 ottobre | Invariate: nessun veto CW globale; H1 fuori dalle conclusioni dimostrate direttamente. |

## Cosa NON è deciso qui

- Popolazioni O4b, budget di valutazione e criteri statistici: richiedono un
  contratto proprio, da approvare prima di qualunque score O4b.
- Nessun codice, config o soglia di produzione è modificato da questo documento.
- La riapertura della strada a 16 kHz resta possibile: serve una motivazione
  nuova (per esempio contenuto scientifico sopra 1291 Hz), non la qualità del
  prodotto a 4 kHz.

## Limiti del controllo su cui si basa la decisione

30 finestre scelte con regola fissa, non selezionate per glitch forti ad alta
frequenza; catena eseguita su CPU con pesi DINOv2 da Hugging Face, validata
contro la produzione su sei candidati O4a (hash immagine identico, score entro
3,3e-07).
