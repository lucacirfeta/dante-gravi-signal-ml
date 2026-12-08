# Benchmark release: validation of unsupervised transient-noise detectors on public LIGO data

Status: **pre-submission snapshot** accompanying the paper in `paper_draft/benchmark_v1/` (in preparation; draft text, not yet
reviewed in full by the author). Everything here is computed from public data: GWOSC strain at 4096 Hz (O3b, O4a, O4b) and the
Gravity Spy machine-learning classifications of O3b (Zenodo, doi:10.5281/zenodo.5649212, CC BY 4.0).

## What is here

| Experiment | Folder | Frozen contract |
|---|---|---|
| Injections at matched support (O4a) | `scripts/diagnostics/injection_efficiency_{baseline,matched,integrated}/` | `PROTOCOL.md` in each folder |
| Threshold transfer O4a to O4b | `scripts/diagnostics/o4b_a2/` | `PROTOCOL.md`, `config/` entry named there |
| Catalogued O3b glitches, 32 s windows | `scripts/diagnostics/gspy_o3b_control/` | `config/dante_gspy_o3b_control_v1.json` |
| Catalogued O3b glitches, centred, five time scales | `scripts/diagnostics/gspy_o3b_centred/` | `config/dante_gspy_o3b_centred_v1.json` |
| Linear (PCA) entry on stored patch energies | `scripts/diagnostics/pca_entry/` | `config/dante_pca_entry_v1.json` |

Each folder holds the protocol written before the data were read, the window lists (`windows_*.jsonl`, built from segment metadata
and the catalogue only), the per-window scores of every statistic (`scores.jsonl.gz`), the frozen analysis script, its output
(`summary.json`) and a report with the deviations of execution. Files named `explore_*` and `exploratory_*` are analyses done after
the data were seen; they are not pre-registered.

## Check the numbers of the paper

    python paper_draft/benchmark_v1/tools/check_results_numbers.py .

recomputes every number quoted in the Results from the files above (131 checks). It needs Python 3 with numpy and scipy and the
packages imported by `src/pipeline_v3_multiscale/` (see `requirements.txt`). `paper_draft/benchmark_v1/tools/make_figures.py`
redraws the figures from the same files.

## Enter another method

Score the windows listed in `scripts/diagnostics/gspy_o3b_control/windows_run.jsonl` (32 s of H1 or L1 O3b strain starting at
`gps_start`; any amount of context may be read around them) and write one row per window:

    detector,gps_start,score

with `gps_start` exactly as in the list and larger scores for more anomalous windows. Then

    python scripts/diagnostics/benchmark_entry/evaluate_entry.py . control my_scores.csv out/

runs the frozen analysis with your score in the place of the DANTE score: threshold at 1% of catalogue-quiet windows, recall per
Gravity Spy class and bin of Omicron SNR with intervals from bootstrap over 4096 s files, exact McNemar tests against the peak of
the Q-transform energy, the top-k patch energy and the mean energy, Holm correction, and the label of each class. For the centred
experiment the list is `scripts/diagnostics/gspy_o3b_centred/windows_run.jsonl`, the arm name is `centred`, and the file has five
score columns (`score_primary_32`, `score_0.5`, `score_1`, `score_2`, `score_4`): the 32 s window and crops of 0.5, 1, 2 and 4 s
centred at its midpoint. Feeding the tool the committed DANTE scores reproduces the committed summaries.

No model, reference or threshold may be fitted on the listed windows. A method that needs quiet reference data should take it from
another observing run or from O3b files that are in neither list.

## Not included

- Strain data: public, from GWOSC. The catalogue: Zenodo record above.
- Patch-energy grids (37 x 37 per window and endpoint), needed only to re-run the PCA entry: distributed as separate files.
- The reference indices used by the DANTE scores: see the repository documentation.

## Known open items

- The repository test suite passes only on a Windows checkout: provenance hashes were sealed on files with CRLF line endings.
- The native reference index in use has a file hash that differs from the one recorded in `config/dante_multiscale_efficiency_v2.json`;
  scores computed with it agree with stored scores within 5e-7 on the 36 windows compared. The cause is not identified.
- About one fifth of the catalogued L1 Whistles of O3b show no excess power in the public strain (see the paper).

## Licence and citation

Code: GPL-3.0-only (see `LICENSE`). Window lists and positives derive from the Gravity Spy classifications (CC BY 4.0): cite
Glanzer et al., Class. Quantum Grav. 40, 065004 (2023) and the Zenodo record above. To cite this release use the DOI of the
Zenodo record that distributes it.
