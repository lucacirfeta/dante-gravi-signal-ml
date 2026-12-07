# Positive control on real catalogued glitches: Gravity Spy, O3b, 4096 Hz

Written 2026-12-07. Frozen by the commit that adds this file, the contract `config/dante_gspy_o3b_control_v1.json`, the
three window lists and `analyze_control.py`, **before any O3b strain is read for this analysis and before any score
exists**. Diagnostic: no pipeline code, config, index or threshold is changed. The scoring starts only after the author
has approved this contract.

## Why
Arm A2 had no valid positive control: its endpoint E4 relied on a period whose documented glitches are in laser channels,
not in the strain. This analysis supplies the control with glitches that are catalogued in the strain itself, and gives
the benchmark its first real-data recall table: per class and per Omicron SNR, at a fixed false-alarm rate, for the
native DANTE score and for three energy statistics computed on the same map.

## What is fixed and what is not adapted
- Chain and runner: `scripts/diagnostics/o4b_a2/o4b_a2.py`, mode `run`, unchanged
  (sha256 `a0ca16e9ac9fe9da6e8da86a46e52c52ab5816edd79c655c3b8686e4b8389544`); its chain gate on 24 O4a calibration windows
  is in `scripts/diagnostics/o4b_a2/validation_o4a.json` (24/24 hashes, largest score difference 3.4e-07).
- Native score: frozen corrected O4a index (sha256 `6a24ba02...2403b`), k from `config.yaml`. **Nothing is fitted on O3b**:
  no index, no dictionary. The only O3b quantity is the decision threshold of each method (below).
- Energy statistics on the 32 s map behind the image: `peak`, `topk` (mean of the k most energetic encoder patches),
  `mean` (all patches).
- The multiscale statistic A1 is **not** tested here: its crops are centred, and here the glitch is wherever it falls.

## Catalogue
Zenodo record 5649212 (CC BY 4.0), files `H1_O3b.csv` and `L1_O3b.csv`, md5 in the contract (sha256 `f17ae634...` and
`dd2e66c2...`, the same files as the v6 control). Every row is an Omicron trigger with SNR >= 7.5 and peak frequency
10-2048 Hz, with the label and confidence of the Gravity Spy model. Rows with the same `event_time` are duplicates (same
SNR, same label, different identifier; 13,607 in H1 and 16,343 in L1) and are counted once.

## Windows (metadata and catalogue only; `make_windows.py`, `windows_summary.json`)
GWOSC `O3b_4KHZ_R1`, H1 and L1; DATA, CBC_CAT1, NO_DETCHAR_HW_INJ and NO_STOCH_HW_INJ (no CBC or burst hardware injection
exists in O3b; continuous-wave injections are not vetoed, as in A2); 32 s windows on a 32 s grid, 40 s context in one
segment and one file. Files are split by hash into evaluation and reserve; **only the evaluation half is used**, the
reserve half of O3b stays untouched for a later arm.
Removed with a 128 s guard, in both detectors: every O3b time already stored in the repository by earlier work (v6
known-glitch controls, cross-run domain-shift splits, DANTE-Light splits, identities and replay cases: 2,214 times) and
the 45 GWOSC events of O3b. The DANTE-Light source snapshot (7,767 identities) is a pool that was never scored as a whole
and is not removed; 524 selected positives belong to it and are marked for a sensitivity check.

- **Background**: 180 evaluation files x 28 windows per detector, drawn exactly as in A2, without looking at the
  catalogue: 5,040 windows per detector. A background window is **quiet** if no catalogued trigger of any class or
  confidence falls in [g - 8 s, g + 40 s): 3,988 (H1) and 3,046 (L1).
- **Positives**: evaluation-file windows whose span [g - 8 s, g + 40 s) contains triggers of one label only, with the
  loudest trigger at confidence >= 0.9 and between 2 s and 30 s from the window start. Labels `No_Glitch`,
  `None_of_the_Above`, `Chirp` are not used. Cell = detector x label x SNR bin of the loudest trigger
  (7.5-10, 10-15, 15-30, 30-100, 100+). Per cell: hash order, at most 2 windows per file, at most 100 windows; cells with
  fewer than 50 are not evaluated. Result: 22 cells in H1 (1,899 windows), 28 in L1 (2,584 windows).
- Scored list: the union, 14,378 windows (185 are in both lists).

The SNR bins, the limits 50 and 100 and the cap of 2 per file were chosen after looking at catalogue counts, before any
strain. No score was available when they were chosen.

## Gates (any failure stops the analysis)
List hashes equal `windows_summary.json`. Every listed window scored or explicitly excluded as non-finite; zero errors.
At least 200 windows computed on both machines (cloud and PC): equal image hashes, score difference below 1e-5.

## Definitions, per detector and method
- T_Q: 99th percentile of the statistic on the quiet background windows. **Primary threshold**: false-alarm rate 1% of
  catalogue-quiet windows. T_B: 99th percentile on all background windows (secondary).
- Recall of a cell: fraction of its windows above T_Q. Intervals: bootstrap over 4096 s files (background and positive
  windows resampled together, thresholds re-estimated in every replicate), 10,000 replicates, seed 20261207 (+1 for L1).
  No i.i.d. resampling.

## Endpoints
- **C0, validity of the control.** Cell `Extremely_Loud|100+`, per detector and method: `valid` if the lower bound of the
  95% interval of the recall is at least 0.8. If no method is valid in a detector, the chain or the window definition is
  wrong: stop and diagnose, nothing else is read for that detector. If the energy statistics are valid and the native
  score is not, that is a result about the native score and is reported as such.
- **C1, recall table.** Per cell and method: recall at T_Q with interval; `above_false_alarm` if the lower bound exceeds
  0.01.
- **C2, native score against energy (confirmatory).** Per cell, exact McNemar between the native score and each energy
  statistic, each at its own T_Q; Holm over the 50 cells at 0.05, separately for the three statistics. Reading rule per
  detector and label, as in the injection comparisons: `DANTE_ADDS_SENSITIVITY` (native significantly better in at least
  one SNR cell and worse in none), `BASELINE_DOMINATES` (the reverse), `NOT_RESOLVED`. Combined label over the three
  statistics: `DANTE_ADDS_OVER_ENERGY` (adds against all three), `ENERGY_AT_LEAST_AS_GOOD` (dominated by at least one),
  `NOT_SHOWN`. Robustness: repeated with every threshold at each bound of its bootstrap interval (four combinations); a
  label is `stable` if it is the same in all four. Labels are per class and are never pooled across classes.
- **C3, complementarity (secondary).** Per cell: fraction flagged by the native score and by none of the three energy
  statistics, and the reverse, with intervals.
- **C4 (secondary).** Area under the ROC curve of each method, cell against quiet windows, with interval.
- **C5 (descriptive).** Recall at T_B; recall by position of the loudest trigger (thirds of the window), by one or several
  triggers, by peak frequency below or above 20 Hz (the lower edge of the analysed band); rate of the frozen O4a native
  P99 on O3b background and quiet windows; number of quiet windows flagged by each method and by both.

## Predictions written before the data
1. `Extremely_Loud|100+` and `Koi_Fish|100+`: recall above 0.9 for peak and top-k energy in both detectors.
2. Short broadband classes at low SNR (`Blip`, `Tomte`, `Blip_Low_Frequency`, 7.5-15): energy at least as good as the
   native score. Basis: injected blips (peak 94-98% against 56-60% at injected SNR 16), A2 (in H1 nearly every window
   above the native threshold is above the top-k energy threshold), and the v6 control (Blip against clean windows: AUC
   0.67 in H1, 0.52 in L1, with a 56-centroid O3b dictionary).
3. If the native score adds anything, it is expected in `Whistle` and in H1 `Scattered_Light` (injection results). Only
   one Whistle cell per detector has enough windows, so a null there is weak evidence.
4. Triggers peaking below 20 Hz (165 positives in H1, 516 in L1, mostly `Low_Frequency_Burst` and
   `Low_Frequency_Lines`): low recall for every method, because part of the energy is outside the map.

## What each outcome would mean
- C0 valid for all methods: the chain sees loud real glitches at natural position; the benchmark has its positive control.
- C2 `ENERGY_AT_LEAST_AS_GOOD` for most classes and C3 native-only near zero: at 32 s the native score adds nothing over
  energy on catalogued glitches. With the selection bias below this is the expected outcome and is not, alone, evidence
  against the method; together with the same reading in A2 it would bound what the paper can claim.
- C3 native-only clearly above zero in some class: a population that energy at the same rate misses; first candidate for
  the centred, multiscale arm on the reserve half.

## Limits known in advance
1. **Selection favours energy.** The positives exist because Omicron, an excess-power search on a Q tiling, saw them
   above SNR 7.5, and the quiet windows are those where it saw nothing. The peak statistic is close to the selection
   variable. The control cannot show that any method finds glitches that Omicron misses, and a quiet window flagged by a
   method counts as a false alarm even when it contains a real transient.
2. Labels are machine labels at confidence >= 0.9, not vetted by eye here.
3. Single-label windows leave out the densest times (15% of non-quiet evaluation windows in H1 and 28% in L1 carry more
   than one label).
4. The index is O4a and the data are O3b: any change of the noise between runs is absorbed only by the threshold.
5. One window length (32 s), glitch at its natural position; no conclusion about the multiscale statistic.
6. Whistle, Repeating_Blips, Fast_Scattering (H1) and all rare classes have one cell or none.
