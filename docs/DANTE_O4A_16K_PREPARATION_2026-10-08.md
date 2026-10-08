# A1/A2/B: preparazione concreta, 8 ottobre 2026

## 1. Training O4a confermato

L'autore `procedi con tutti e 3 i punti` conferma la coorte corretta:
1294identità detector/GPS,647H1+647L1. Ledger SHA256
`358138d942267b73d5bbd95a8a0204b8dd2f260f1d2797e6cde2f6bd75252b46`.
Il successivo descrittore canonico
`artifacts/dante_light/o4a_v1_parity/provenance_rerun_v1/corrected_native_cohort.json`
documenta anch'esso lo stesso ledger byte-identico: non si sceglie una coorte
superata né si deducono detector dall'elenco GPS ambiguo. Nessun membro cambiato.

Reference nuova e isolata a16384Hz, filtro20–2000/Q20–2048 approvati;
A1/A2 condividono lo stesso indice. Vecchi indici e tutte le run restano intatti.

## 2. Disponibilità verificata: catalogo, non strain ammesso

Il controllo metadata-only congelato in `ee1e70f` è terminato con OSexit0.
O4a_16KHZ_R1 dichiara67108864campioni/4096s, ossia16384Hz. Per ogni identità
è stato verificato l'intero intervallo [GPSstart−4,GPSend+4),40s, usando il
padding del contratto storico e le liste pubbliche dei file e di DATA.

| Detector | Finestre | Contesto coperto da file16k | Contesto dentro DATA | File HDF5 distinti necessari |
|---|---:|---:|---:|---:|
| H1 |647|647|647|599|
| L1 |647|647|647|597|
| Totale |1294|1294|1294|1196|

Fonti: [release ufficiale O4a](https://gwosc.org/O4/O4a/),
[catalogo H1 della coorte](https://gwosc.org/archive/links/O4a_16KHZ_R1/H1/1369226652/1389388164/json/),
[catalogo L1 della coorte](https://gwosc.org/archive/links/O4a_16KHZ_R1/L1/1369068892/1389357540/json/).
Risultato/URL/hash dei cinque JSON e source hash conservati in
`artifacts/dante_workflow/o4a_transfer_preparation_20261008/metadata_coverage_v1.json`.
Le statistiche strain incluse automaticamente dai cataloghi non entrano in
alcuna selezione: il checker usa soltanto detector, rate, formato e intervalli.

In `E:/o4a` risultano presenti0dei1199vecchi percorsi di contesto referenziati
dal ledger. È un controllo su quella root, non una ricerca globale dei dischi
né una prova che i dati non esistano altrove. Anche l'eventuale vecchia cache
4096Hz non può fornire campioni16k mediante upsampling.

Nessun file strain scaricato, nessun campione aperto, nessun preprocessing,
modello, score o soglia calcolati. Catalogo/DATA coperti non dimostrano finitezza,
equivalenza della calibrazione rispetto ai vecchi raw, validità fisica/DQ o
prestazioni del metodo. L'acquisizione16k e la verifica del contenuto restano
uno stage futuro esplicito, non una procedura già avviata.

## 3. Separazione dei ruoli: proposta successivamente approvata

**Aggiornamento:** l'autore `procedi, ma questo lo stiamo facendo con la pipeline
ufficiale? quella è finita?` approva la tabella seguente e il riuso delle sole
identità di calibrazione A1. I budget non richiedono una nuova conferma.
La descrizione della proposta originaria è conservata sotto come storico.
L'allocazione approvata è registrata in
`config/dante_o4_transfer_allocation_v1.json`, contratto parziale non eseguibile:
nuovi membri/GPS e decisioni ancora aperte restano null; tutti i flag di
acquisizione/esecuzione/promozione sono false. Nessun loader attivo lo usa.

La preparazione dei ruoli è autorizzata; non sono stati forniti nuovi numeri
o GPS di calibrazione/evaluation. Per evitare una scelta silenziosa propongo
questa allocazione iniziale, usando dimensioni già presenti nei config:

| Braccio | Reference | Calibrazione proposta | Evaluation proposta |
|---|---|---|---|
| A1/O4a |647H1+647L1 confermati, stessi GPS storici |5000H1+5000L1, stessi membri della calibrazione corretta v2, ricalcolati16k |5000H1+5000L1 nuovi membri disgiunti, selezione a blocchi senza score |
| A2/O4b |Reference A1 byte-identica |5000H1+5000L1 nuovi membri O4b |5000H1+5000L1 nuovi membri O4b |
| B/O4b, secondario |647H1+647L1 nuovi membri O4b |Stesse identità di calibrazione A2, ma score/soglie del proprio braccio |Stesse identità di evaluation A2 |

647proviene dal contratto della coorte;5000dal target per detector in
`config/dante_o4a_corrected_native_calibration_v2.json`. Applicare5000anche
all'evaluation e aO4b è una **proposta di disegno**, non un'adozione automatica
delle vecchie costanti. Non è una dimostrazione di potenza statistica o del
livetime scientifico necessario. B ha lo stesso budget di training diA1.

Fattibilità già verificata per la calibrazione candidata A1: il ledger esiste,
SHA256`31438cd2d2df2014732467b99cf15dbcffd5f38cddf4784f1dc74fbe5ab47c00`
corrisponde al descrittore;10000identità uniche,5000per detector. Minima distanza
tra start di calibrazione e training, anche cross-detector:128s;0sovrapposizioni
dei contesti40s. Sono soltanto identità di input: vecchi RGB/score/soglie non
sono riusati. La copertura16k di questi10000contesti non è stata verificata qui.

Il metodo di assegnazione GPS va congelato prima degli score: blocchi temporali
disgiunti distribuiti nel periodo ammesso, con firewall tra reference,
calibrazione ed evaluation e controlli dei contesti completi anche cross-detector.
Nessuna nuova lista di evaluation o reference B selezionata in questo incremento.
Seed, griglia, blocchi, guardie, criteri/statistiche e capacità dell'indice
devono risultare dal contratto versionato successivo; non si trapiantano regole
statistiche senza valutarne l'applicabilità alla nuova popolazione.

Le evaluation O4a devono dichiarare l'esposizione storica: la vecchia scansione
è retrospettiva e i candidati hanno influenzato le esclusioni del training.
"Disgiunto dal training" non significa "mai osservato". Il confronto A1/A2
non diventa automaticamente causale; B resta benchmark, non upper bound garantito.

Per O4b si propone la release candidata16kR1 nel suo intervallo ufficiale
già inventariato, DATA sul contesto completo e CW annotata senza veto globale.
La definitiva release/GPS/DQ e gli altri veto sono parte del checkpoint, non
sono decisi dal vecchio config metadata-only che conserva la proposta NO_CW
superata. Nessun nuovo veto o cambio alla popolazione già confermata A1.
V1 ha il proprio ramo, reference/calibrazione/null: non viene aggiunto qui.

## Checkpoint e sequenza operativa

La tabella dei ruoli e il riuso delle sole identità A1 sono ora approvati;
la disponibilità del training non è più un blocker. Non serve riconfermare
A1/A2/B, i budget,16k o filtro20–2000/Q20–2048. Restano da congelare GPS,
regola score-blind e ammissione release/DQ, metodo completo e criteri di
calibrazione/validazione/null: approvare i budget non seleziona quei valori.

Dopo questa decisione: preparare il contratto concreto di allocazione con GPS e
regola score-blind, farlo revisionare prima dell'ammissione scientifica,
acquisizione16k isolata, verifica del contenuto, test/freeze del metodo e solo
poi nuova reference e qualificazione A1. O4b richiede comunque autorizzazione
separata dopo readiness. Monitor rimane sospeso; verifier254 non ritentato.

## Pipeline ufficiale: ciò che è finito e ciò che non lo è

Il controllo di disponibilità appena concluso è un'utility di metadati,
non una run scientifica della pipeline ufficiale. Il contratto parziale nuovo
registra il disegno: non costruisce reference, non calcola score o soglie.

Il motore scientifico DANTE già utilizzato per O4a/O3a resta il riferimento;
non viene sostituito da un algoritmo parallelo. Esiste anche il workflow
ufficiale O4a: `src/dante_workflow/adapters/__init__.py` instrada solo
`o4a_corrected`. Il registro `config/dante_workflow_runs_v1.json` mantiene
per O4b `method_contract` e `workflow_contract` null e un vecchio URL4k;
non è quindi già un ingresso attivo O4b16k. Nessun fallback O4a adottato.

CLI, UI e installazione hanno superato la qualificazione amministrativa
documentata in `docs/DANTE_WORKFLOW_INSTALLED_BOUNDARY_2026-10-06.md`.
Questo non conclude la pipeline universale scientifica: restano aperti la
qualificazione reference/metodo16k, calibrazione numerica verificata, catena
scientifica end-to-end installata e contratto/preflight O4b. Il verifier
native_v2 interrotto dall'autore con exit254 non ha PASS_VERIFIED: nessun
retry/resume è stato eseguito. I risultati storici O4a/O3a non si riaprono.

Nuova verifica proporzionata:8test WSL di bookkeeping PASS/1.10s/OSexit0,
Ruff lint/formatPASS. Validano flag disabilitati, budget/versioni/descrittori,
riuso delle sole identità e mancata registrazione attiva; non sono una
qualificazione scientifica né un nuovo controllo integrale dei raw/ledger.

## Verifica e limiti tecnici

Pre-query:43fixture WSL PASS/1.67s,13nuove più30metadataesistenti; RuffPASS.
Freeze prima della query; esecuzione amministrativa8.35s/OS0, non una stima
del tempo di acquisizione o di A1. Nessuna regressione scientifica storica ripetuta.

La prima contabilità PowerShell era invalida per precedenza comma/plus e
endpoint timeline espresso come end anziché duration. Diagnosi con esempio
minimo, controlli corretti/testati, nuovi JSON con binding della query esatto.
Lo zero preliminare non è una failure dei dati e non viene promosso a risultato.
Il primo lintE741 è stato corretto prima della validazione finale e del freeze.

Modifiche limitate al checker metadata, fixture e documentazione; sorgenti/config
scientifici congelati invariati. Gli untracked utente, run, failure e interruzioni
sono preservati. Commit di questo incremento locali soltanto; nessun nuovo push.
