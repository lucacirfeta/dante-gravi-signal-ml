# A1 — proposta di contratto calibrazione nativa

Stato attuale: **C1 APPROVATA dall'autore il10ottobre2026**: `procedi`
in risposta a `Approvi C1?`. Implementazione e qualificazione isolate, poi
calibrazione nativa con tutte le10000identità e regole C1 qui definite.
Evaluation/O4b/V1/promozione restano esclusi. Nessun PASS scientifico nuovo.

Stato storico della preparazione08.65: **DRAFT / NON EXECUTABLE**.
Il `procedi` del10ottobre autorizza questa preparazione, non acquisizione,
scoring, bootstrap di produzione, nuovi membri o promozione. Nessun config
attivo viene creato; monitor e run storiche restano sospesi/immutabili.

## Scelta C1 approvata: continuità del metodo, valori tutti freschi

Usare la reference nativa verificata08.64 (1271finestre640H1+631L1), le
10000identità di calibrazione già approvate (5000H1+5000L1), e adottare
esplicitamente le regole statistiche versionate sotto. Proposta, NON approvazione
implicita dal budget o dai risultati di preprocessing/indice. Nessun riuso di
score, RGB, token di calibrazione, soglie o classi storici4k.

Alternativa C2: definire un diverso protocollo statistico prima di implementare.
Non cambiare blocchi/quantili/null a risultato letto; C2 richiede un nuovo
contratto, non un aggiustamento operativo di C1.

### Parametri e significato, estratti dai config correnti

| Componente | Proposta C1 | Fonte versionata |
|---|---|---|
| Reference | Nuovo indice isolato08.64;1271membri, nessuna sostituzione | `config/dante_a1_selected_index_v1.json` + ricevuta eseguita08.64 |
| Ingresso | O4a_16KHZ_R1,32s+4s per lato; whitening prima del crop; filtro20–2000Hz/Q20–2048Hz | `config/dante_a1_reference_method_v1.json` e suoi parent |
| Popolazione | Identità/ordine congelati5000per detector; nuova ammissione16k di ogni contesto | `config/dante_o4_transfer_allocation_v1.json`, `approved_identity_sources.A1.calibration` |
| Scoring | Primitive ufficiali: token L2, novelty patch=1−massima similarità col riferimento, media Top-k MIL; k=68 | `src/core/patch_scorer.py`, `config/dante_o4a_corrected_protocol_v4.json:representation.top_k` |
| Stima primaria di calibrazione | p99 separatoH1/L1 su tutte5000righe; float64/percentile lineare | `config/dante_o4a_corrected_native_calibration_v2.json:future_threshold_contract`, `background_calibration.py:block_bootstrap_p99_ci` |
| Ricampionamento | Non-overlapping temporal block bootstrap,17righe/blocco,294blocchi completi/4998righe; ultime2fuori dai draw, dentro il p99puntuale | stesso config, `population.temporal_block_length` e `future_threshold_contract` |
| Monte Carlo | B=1000000, seed42, chunk500; preservare stream e ordine, nessuna ottimizzazione che cambi la distribuzione | `future_threshold_contract` e implementazione versionata |
| Intervallo | Percentili2.5/97.5 dei p99bootstrap, per detector; non intervallo simultaneo H1/L1 | `future_threshold_contract.confidence_percentiles` |
| Classificazione descrittiva | BACKGROUND se score<limite inferiore; ROBUST se score>limite superiore; AMBIGUOUS altrimenti, incluse uguaglianze | `future_threshold_contract.classification_rule` |

Il default `method='linear'` è confermato dalla [documentazione NumPy2.4](https://numpy.org/doc/2.4/reference/generated/numpy.percentile.html).
L'implementazione locale converte gli score in float64 e chiama quel percentile;
nessun nuovo estimatore proposto. B elevato non aumenta il numero di blocchi
osservati né certifica indipendenza/stazionarietà o copertura frequentista.
Le due righe escluse dai draw sono una limitazione ereditata esplicita, non uno
skip di dati problematici. Cambiarla richiede scelta C2, non modifica silenziosa.

## Endpoint, null e limiti della claim

- Questo incremento stima **due soglie empiriche e due intervalli condizionali**
  alla popolazione di calibrazione. Non è una prova di prestazioni né un test
  CW; la dose-risposta e i margini di equivalenza CW restano protocolli distinti.
- Come successivo endpoint descrittivo di evaluation si propone il conteggio
  e la frazione di finestre con `score > p99` per detector, usando soglie
  già congelate; uguaglianza non flaggata. È una proposta da approvare insieme
  alla popolazione evaluation, non una metrica computata qui. ROBUST/AMBIGUOUS
  restano descrittori distinti, non sinonimi di questo flag.
- Il riferimento nullo qui è il background empirico di calibrazione, che esclude
  temporalmente candidati e reference. **Non** è un null universale o una
  stima automaticamente valida del FPR generale: la selezione è
  candidate-conditioned e la copertura16k della coorte non è ancora ammessa.
- Le294unità di ricampionamento per detector non sono certificate come294
  osservazioni indipendenti. Non ricampionare righe i.i.d.; non collegare un
  blocco oltre gap/GPS, detector o componenti dati diversi. Conservare i blocchi
  esistenti, non ridisegnarli dopo il veto o dopo gli score.
- Intervalli separati/pointwise, nessuna significatività pooled, simultanea o
  family-wise. Ogni successiva claim confermativa o confronto A1/A2/B richiede
  famiglia di ipotesi, endpoint, margini e correzione di molteplicità congelati
  prima dei relativi score. Nessuno di questi viene scelto in questo documento.
- Sintra e tau_coh non sono confrontati; null cross-detector, morphologie,
  known glitches/injections e Virgo richiedono contratti dedicati. Nessun riuso
  H1/L1 perV1, nessuna reintroduzione PEM-EX_VMON/PEM-EY_MAINSMON.

## Gate di ammissione prima degli score — proposti, non eseguiti

1. Vincolare indexSHA e ricevuta terminale08.64, manifest1271 e modello/runtime
   attuale. Nessuna registry/default promotion; eventuale manifest per indice
   isolato deve mantenere la verifica SHA, mai `verify_md5=False` come bypass.
2. Leggere solo ledger identità:10000righe/ordine/hash originali e blocchi.
   Veto/blocchi mancanti/ammissioneDATA/griglia/contesto non validi fermano
   l'intero incremento; **nessun drop, sostituzione o ricomposizione automatica**.
   Questa estensione fail-closed del veto al campione di calibrazione è parte
   della scelta C1 da approvare. Non diventa autorizzazione a reselezionare.
3. Proporre la stessa ammissioneDATA del metodo A1, senza nuovi filtriDQ, ma
   verificare copertura release16k/griglia finita e padding per tutte le identità.
   I vecchi `expected_image_sha256` appartengono alla catena storica: identità
   sì, uguaglianza RGB4k↔16k no. Nessuna certificazione fisica/DQ/sensor safety.
4. Confermare firewall sui contesti completi reference/calibrazione/evaluation,
   anche cross-detector secondo la separazione già prescritta. Preservare il
   candidate firewall storico, non ridurlo perché la reference è scesa a1271.
   Evaluation non è definita e non può ancora essere ammessa.
5. Implementazione/test/freeze prima di una nuova esecuzione isolata: fresh
   native inputs e preprocessing/encoding/scoring ufficiali, numerico sul runtime
   effettivo, verifier completo con gli stessi estimatori e sole tolleranze
   già versionate applicabili. Nessun algoritmo scientifico indipendente
   improvvisato, sampling sostitutivo o epsilon nuova; receipt con exit osservati
   e regressioni post-run. Contratto/runtime/tolleranze concreti sono da congelare
   nell'incremento implementativo, non vengono qualificati da questo draft.

## Evidenza amministrativa osservata10ottobre, senza strain/score

Ledger storico presente suE, SHA31438cd2d2df2014732467b99cf15dbcffd5f38cddf4784f1dc74fbe5ab47c00,
10000righe/uniche detector+GPS,5000per detector; nessun campo outcome proibito.
Ordine GPS crescente in ciascun detector; `calibration_index` globale0..4999H1
e5000..9999L1, non due indici locali0..4999. Per detector294blocchi da17righe
con stride64s e un blocco finale da2. Questi sono controlli di metadati, non
fresh admission16k o qualificazione statistica della lunghezza del blocco.
Intersezioni dei contesti completi con la reference1271: **zero**, controllate
anche cross-detector; non certifica il firewall con evaluation ancora assente.

Descriptor calibrazioneSHAa97aacc920f4c95db5a9ad761558aa8a69412d9a0fa1d24254a6923c8083658f;
config calibrazioneSHAf5dd04747b04b1224d1f0158cacc7d1c75040b90d8a97db974a55e5a75200584;
allocationSHA352c2fb6e5cbe726efe6ddbfc1cc7061dee713e8c618cca02a68b556f5d76699;
protocolSHA d88535676a73301c329e3f942a140b6557c6499a6fb2fc66eb966f4a7bb875dc.
MetodoA1SHAff100d8b89d33a8573e4b24ad36d19cee56f4d078e6427cc7a7106dd09b12131.

Indice08.64SHA370d69a98af5e8ea0699b8ac521cb5a2ba2932d05d47d8b9508df5f8f5e636fe;
receiptSHA261c17ee20798471d84adcf29bef47b536253c8e96afa07af26b5e1f21b01acb.
Bootstrap source currentSHA832e141e78a6c084fe7bdc5d444853657799b31890871ac533463370e34e1d24
coincide con il parent storico. Scorer correnteSHA6367d7dfff43d2225d41ea9723b18fd8dbab3e4bce4dfefc1d52f902e9ef6363
NON coincide con il pin storico protocollo30ab4b53: nel codice corrente
encoding/scoring sono separati e sono presenti modalità score_only/timing.
Non è presentato come sorgente byte-identica o come parità numerica dimostrata:
il futuro incremento deve qualificare le primitive/dispatch e congelare il
binding corrente, senza modificare/bypassare i vecchi guard.

## Decisione richiesta e confine del prossimo incremento

**C1**: approvare l'adozione esplicita del metodo sopra, per la sola calibrazione
A1 isolata e condizionale, compresi fail-closed senza reselezione, p99/17righe-per-blocco/
294draw-units/ultime2fuori dai draw e intervalli pointwise. Dopo approvazione,
implementare e qualificare tecnicamente i nuovi contratti/worker; un problema
di ammissione o un mismatch ferma il flusso e conserva le evidenze.

**C2**: cambiare il disegno prima dei dati, specificando quali scelte differiscono.

In entrambi i casi evaluation necessita ancora regola score-blind, GPS/DQ,
membership e statistiche di validazione approvati. A2/B/O4b, V1, null
cross-detector, promozione pipeline universale e launch restano esclusi.
L'approvazione di questa preparazione NON è C1 e NON riattiva il monitor.
