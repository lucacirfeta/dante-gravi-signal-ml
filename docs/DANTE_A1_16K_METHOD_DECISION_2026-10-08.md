# A1: decisione sul primo ingresso scientifico a16k

**Aggiornamento:** l'autore `procedi` dopo il commit3b67ace approva
**M1 + R1 + veto-fail**. Non serve un'altra conferma di queste tre scelte.
Contratto isolato ora versionato in `config/dante_a1_reference_method_v1.json`;
nessuna promozione del default, registrazione O4b o approvazione delle future
statistiche di calibrazione/evaluation. La proposta sotto resta come storico.
Base della preparazione originaria: `556b30c`.

## Il prossimo incremento, delimitato

Ricostruire soltanto la reference A1 dalle **1294 identità O4a già approvate**,
647H1+647L1. Non occorre scegliere adesso i nuovi membri di evaluation O4a,
le popolazioni O4b o i criteri statistici: serviranno prima dei relativi stage,
non prima della costruzione di questa reference fissa.

Già approvati, da non rimettere in discussione: disegno A1/A2/B, membership
reference, budget dei ruoli, ingresso16384Hz, bandpass20–2000Hz e Q20–2048Hz.
L'approvazione dei budget è nel contratto parziale
`config/dante_o4_transfer_allocation_v1.json`, ancora disabilitato.

Le tre decisioni residue per questo solo incremento sono riportate sotto.
La raccomandazione è **M1 + R1 + veto-fail**. Nessun valore proposto è già attivo.

## M1 — mantenere rappresentazione e capacità storiche

Proposta: riusare le primitive ufficiali DANTE e i parametri versionati,
con un nuovo contratto isolato a16k; non creare un algoritmo parallelo.

| Parte | Valore proposto | Fonte versionata |
|---|---|---|
| Finestra e contesto |32s di analisi,4s per lato,40s completi |`dante_o4a_corrected_native_index_v1.json` |
| Catena |Whitening sul contesto40s → bandpass → crop32s → Q, senza secondo whitening |`src/core/preprocessor.py` |
| PSD/whitening |ASD stimata sul contesto dello stesso ingresso, default GWpy congelati; nessuna PSD esterna |`preprocessor.py`, `dante_cw_stage_a_v1.json` |
| Filtro effettivo |GWpy Chebyshev I, SOS forward-backward; gpass2/gstop30 |`dante_cw_stage_a_v1.json` e diagnosi Stage A conservata |
| Q |qrange[4,64], frange[20,2048], asse log-frequenza |`dante_o4a_corrected_native_index_v1.json` |
| Immagine |256×256, interpolazione order1, min–max per immagine, cividis, RGB uint8 |`preprocessor.py`, contratto native-index |
| Encoder |dinov2_vits14_reg storico, ingresso518,384 componenti,1369 token/immagine |Contratti native/protocol-v4 e `src/core/encoder.py` |
| Pesi |SHA256 `f433177089a681826f849f194ece3bb48f4d63fb38d32fc837e3dc7a4e5641fb` |`dante_o4a_corrected_protocol_v4.json` |
| Indice |1216 centroidi,50000 token campionati, MiniBatchKMeans batch4096, n_init=auto, compute_labels=false, seed42 |`dante_o4a_corrected_native_index_v1.json` |
| Ordine/normalizzazione |cohort_index crescente, patch row-major; campione e centroidi L2 |Stesso contratto native-index |

Tutti i nomi JSON della tabella sono in `config/`. Il futuro contratto deve
copiarne esplicitamente i valori e riferimenti, non affidarsi ai default dei
costruttori. Totale atteso:1294×1369=1771486 token; indice1216×384.
Revision del modello proposta, dal protocol-v4:
`7b187bd4df8efce2cbcbbb67bd01532c19bf4c9c`.

La diagnosi già conservata in
[Stage A](DANTE_CW_PREPROCESSING_STAGE_A_DRAFT_2026-10-07.md) riporta per
GWpy4.0.1 median Welch/Hann2s, overlap0, FIR whitening2s e ordine prototipo
del bandpass5 (ordine bandpass10 per passaggio). Sono evidenze della catena
ispezionata, non una nuova misura di attenuazione o un PASS scientifico.
Il futuro freeze deve vincolare anche questi default effettivi. Non si usa
la documentazione online "stable" per sostituire la versione congelata.

Il docstring storico dice Butterworth, ma non descrive il filtro effettivo:
non viene corretto o normalizzato qui il sorgente congelato.
Il clamp storico a0,9Nyquist rendeva il bordo superiore4k pari a1843,2Hz;
a16k il bordo richiesto2000Hz è ammesso. Quindi non si promette equivalenza
alla banda alta4k. La release ufficiale avverte inoltre che il prodotto
downsampled4096Hz non è valido sopra circa1700Hz.
[Fonte GWOSC](https://gwosc.org/O4/O4a/).

**Alternativa:** cambiare Q, normalizzazione, modello o capacità dell'indice.
Sarebbe un altro metodo, non la prima qualificazione approvata del trasferimento;
non è raccomandato e richiede una proposta distinta.

Top-k68 è il valore storico versionato dello scorer. Non serve a costruire
la reference: resta candidato per il successivo contratto di scoring, non
viene qui attivato né insieme a soglie, p99, bootstrap o null storici.

## R1 — ammissione dei raw O4a nativi

Proposta: usare la release pubblica finale
[O4a_16KHZ_R1](https://gwosc.org/archive/O4a_16KHZ_R1/), soltanto sulle
identità confermate nel ledger SHA256
`358138d942267b73d5bbd95a8a0204b8dd2f260f1d2797e6cde2f6bd75252b46`.
Nessuna nuova selezione GPS o finestra sostitutiva.

L'intero contesto [start−4,start+36) deve essere coperto dal flag DATA e dai
file16k della release: la verifica metadata già chiusa dimostra questo per
1294/1294 finestre e1196 file HDF5 distinti. Non va ripetuta.
Receipt esistente:
`artifacts/dante_workflow/o4a_transfer_preparation_20261008/metadata_coverage_v1.json`.

L'ammissione del contenuto è ancora da implementare/eseguire: detector,
release/canale, rate esatto, griglia temporale completa, finitezza e hash dei
raw devono essere verificati prima del consumo. Niente upsampling4k,
riuso di clean/RGB/token storici o riduzione del contesto. File mancanti o
contenuto non conforme bloccano il gate, non producono sostituzioni di membri.
Raw/archivio possono stare su E:, lavoro e token temporanei su Linux ext4.

DATA significa disponibilità pubblica, **non certificazione fisica/DQ**.
La proposta non aggiunge veto DQ, CW o injection alla membership già fissata
e non dimostra che sia rappresentativa di un fondo incontaminato.
[Definizione e release GWOSC](https://gwosc.org/O4/O4a/).

**Alternativa:** aggiungere requisiti DQ/injection che escludano membri.
In caso di incompatibilità con la coorte fissa occorre una nuova decisione
scientifica; non si modifica la popolazione in modo implicito.

## veto-fail — veto storico a16k, senza reselezione

Il replay storico in `src/dante_light/o4a_corrected_native_index.py` usa
raw/clean hash4k e controlla anche `excess_power_veto`. Non basta cambiare
sample_rate: il confronto dei nuovi clean16k con gli hash4k fallirebbe per
costruzione. Quei guard e quel replay restano immutabili.

Proposta: nel nuovo contratto proiettare il ledger storico alle **sole
identità/ordine**, produrre nuovi hash16k e applicare la stessa primitiva
del veto al rate nativo come gate di qualificazione. Se anche un membro
cambia disposizione, **fermare l'intera reference e presentare l'evidenza**.
Non scartarlo, sostituirlo, rilassare il veto o dichiarare uguale la popolazione
dopo una riduzione. Non è ancora stato osservato alcun cambio di disposizione.

**Alternativa veto-diagnostic:** mantenere tutte1294 finestre ma registrare il
veto soltanto come diagnostica. Cambia il ruolo scientifico del criterio di
ammissione e richiede autorizzazione esplicita. Non adottata qui.

## Esecuzione dopo l'approvazione, non prima

1. Versionare metodo/ammissione/veto e adapter di qualificazione A1 isolato
   raggiungibile dalla CLI comune con worker scientifico esplicito. Nessuna
   promozione del default e nessun adapter O4b attivo.
2. Test di regressione mirati verdi e source freeze prima di acquisizione,
   preprocessing o fit. Definire in quel contratto i gate del verifier e le
   tolleranze già versionate applicabili; nessuna epsilon nuova implicita.
3. Acquisire/ammettere i raw, costruire nuovi RGB/token/indice e verificare
   i nuovi artefatti con le primitive congelate. Qualificazione numerica sul
   runtime effettivo; la sola versione del driver non è né PASS né blocker.
4. Chiudere solo il gate reference A1 con exit osservati, receipt/verifier,
   regressioni post-run e commit locale. Non chiamarlo full A1/E2E concluso.

Prima della successiva calibrazione/evaluation vanno ancora approvati
statistiche/endpoint/null e nuove identità score-blind con firewall di contesto.
Le10000 identità storiche di calibrazione A1 sono già approvate, ma richiedono
nuovi dati/score16k e soglie fresche; la loro copertura16k non è ancora verificata.
La popolazione storica è candidate-conditioned: il suo flag rate non diventa
automaticamente un FPR della popolazione generale. Bootstrap eventualmente
usato sempre a blocchi; nessun pooling improprio tra detector/morfologie.

O4b e Virgo restano checkpoint separati. Il vecchio verifier interrotto con
exit254 non viene ripreso né reinterpretato come PASS. Nessuna run scientifica,
acquisizione, config attiva, push o monitor avviati in questo incremento.

## Controllo di questo documento

Verifica documentale originaria PowerShell osservata OSexit0:15 controlli di coerenza con i config e
9 percorsi sorgente presenti; diff check pulito. Due ulteriori controlli
vincolano peso/revision del modello al protocol-v4 (OSexit0). Nessun test
scientifico eseguito: per un diff soltanto documentale non si ripetono suite,
Stage A o verifiche storiche già concluse. Eccezione `.gitignore` limitata
all'inclusione di questo documento. Le tre scelte sono successivamente approvate
come indicato nell'aggiornamento iniziale; gli altri checkpoint restano aperti.

## Implementazione approvata: incremento08.55

Freeze locale `8a6f623d5a1ceead7a7f9df1d0cd9707ca798e0a`:

- `load_method` verifica autorità/seal e byte di9 riferimenti. Deriva rate,
  padding, rappresentazione e capacità dalle fonti versionate; non adotta
  il modello di rumore, le dosi o le conclusioni CW dello Stage A.
- `project_cohort` legge soltanto il ledger hash-bound e restituisce identità,
  ordine e binding del metodo. Vecchi raw/clean/RGB/token non sono consumati.
- `preprocess_context` ammette soltanto membri del binding dichiarato e
  contesti completi finiti al rate nativo. Chiama le primitive ufficiali
  whitening→bandpass→crop→veto→Q→RGB uint8; il veto solleva un errore, non
  restituisce uno skip. Nuovi hash di campioni/clean/RGB, nessun confronto4k.
- Le receipt dicono esplicitamente `raw_admission_verified=false`: questa
  funzione non sostituisce DATA/release/file-provenance admission né il verifier.

Evidenza realmente osservata: prima33fixture PASS/10.79s/OS0; dopo completamento
dei controlli binding/runtime, suite mirata finale **57PASS/12.91s/OS0**,11warning
GWpy/matplotlib upstream. Ruff lint e formatPASS. Dopo il freeze,3test mirati
native-RGB/parity/veto **3PASS/8.32s/OS0**. Nessuna suite storica completa ripetuta.

La parità RGB usa un contesto gaussiano sintetico16k e un veto sostituito con
false per isolare la catena; il fail-gate è testato con veto sostituito con true.
Separatamente il vero veto congelato viene chiamato su un impulso sintetico2s
con esito positivo. Non sono1294 esiti reali del veto, una reference costruita,
un replay numerico CUDA, una verifica fisica/DQ o una qualificazione universale.

**Prossima implementazione già nel perimetro approvato:** acquisizione/ammissione
dei raw e stage A1 espliciti nella CLI comune, poi token/fit/verifier. Controllare
spazio e percorsi prima dei download. Il modulo è una fondazione della pipeline,
non un adapter eseguibile già registrato. Nessuna acquisizione, reference reale,
monitor o processo scientifico rimane in background da questo incremento.
