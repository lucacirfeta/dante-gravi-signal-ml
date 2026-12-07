# Positive control on catalogued Gravity Spy glitches, O3b: results

Run 2026-12-07 under the frozen contract `config/dante_gspy_o3b_control_v1.json` and `PROTOCOL.md` (commit 4f2f043, approved by
the author by merging PR #23). Analysis code unchanged since the freeze (sha256 `39a83fc5...`). Numbers: `summary.json`.

## Gates
- Window lists: hashes equal. 14,378 of 14,378 windows scored; 0 errors, 0 non-finite exclusions.
- Cross-machine: 220 windows computed on both machines, 220 equal image hashes, largest native-score difference 7.7e-07; energy statistics identical.

## C0. The control is valid
`Extremely_Loud|100+`: recall 1.00 [1.00, 1.00] for all four methods in both detectors (100 windows each). The chain sees loud
real glitches at their natural position in a 32 s window.

## C1. Recall at 1% of catalogue-quiet windows (95% file-block bootstrap intervals)
Thresholds (99th percentile of quiet windows, with interval). H1: native_score 0.109 [0.1025, 0.1153]; peak 39.52 [35.29, 47.05]; topk 2.987 [2.891, 3.24]; mean 1.501 [1.495, 1.508]. L1: native_score 0.103 [0.09352, 0.1118]; peak 72.38 [51.68, 109.8]; topk 3.786 [3.568, 4.991]; mean 1.535 [1.516, 1.576].

![Recall by class and SNR](recall_by_class_snr.png)

Figure: recall against the SNR bin of the loudest catalogued trigger, six classes with at least two cells; 50-100 windows per
point; bars are 95% intervals. Single-cell classes are in the tables only.

### H1 (1899 positive windows, 3988 quiet of 5040 background)
| class | SNR | n | native | peak | top-k | mean | native only | energy only |
|---|---|---|---|---|---|---|---|---|
| Blip_Low_Frequency | 10-15 | 79 | 0.08 [0.01, 0.17] | 0.85 [0.69, 0.94] | 0.27 [0.12, 0.38] | 0.18 [0.10, 0.28] | 0.00 | 0.78 |
| Blip_Low_Frequency | 15-30 | 67 | 0.31 [0.19, 0.43] | 0.99 [0.92, 1.00] | 0.42 [0.26, 0.55] | 0.36 [0.24, 0.48] | 0.00 | 0.67 |
| Blip_Low_Frequency | 7.5-10 | 100 | 0.02 [0.00, 0.05] | 0.64 [0.34, 0.81] | 0.27 [0.13, 0.39] | 0.21 [0.12, 0.30] | 0.00 | 0.74 |
| Blip | 10-15 | 100 | 0.14 [0.07, 0.21] | 0.50 [0.36, 0.60] | 0.12 [0.06, 0.21] | 0.05 [0.01, 0.12] | 0.01 | 0.39 |
| Blip | 15-30 | 100 | 0.17 [0.10, 0.26] | 0.65 [0.55, 0.75] | 0.20 [0.11, 0.29] | 0.18 [0.09, 0.26] | 0.00 | 0.51 |
| Blip | 30-100 | 100 | 0.40 [0.30, 0.50] | 0.97 [0.93, 1.00] | 0.41 [0.30, 0.52] | 0.35 [0.26, 0.46] | 0.00 | 0.57 |
| Blip | 7.5-10 | 100 | 0.03 [0.00, 0.08] | 0.11 [0.04, 0.22] | 0.05 [0.00, 0.09] | 0.03 [0.00, 0.07] | 0.01 | 0.13 |
| Extremely_Loud | 100+ | 100 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.00 | 0.00 |
| Fast_Scattering | 7.5-10 | 50 | 0.02 [0.00, 0.10] | 0.86 [0.44, 0.98] | 0.80 [0.35, 0.94] | 0.32 [0.16, 0.45] | 0.00 | 0.94 |
| Koi_Fish | 100+ | 100 | 0.99 [0.97, 1.00] | 1.00 [1.00, 1.00] | 1.00 [0.97, 1.00] | 0.97 [0.93, 1.00] | 0.00 | 0.01 |
| Koi_Fish | 30-100 | 100 | 0.87 [0.80, 0.94] | 1.00 [1.00, 1.00] | 0.90 [0.85, 0.98] | 0.89 [0.82, 0.94] | 0.00 | 0.13 |
| Low_Frequency_Burst | 7.5-10 | 61 | 0.03 [0.00, 0.08] | 0.02 [0.00, 0.07] | 0.03 [0.00, 0.10] | 0.05 [0.00, 0.11] | 0.02 | 0.05 |
| Low_Frequency_Lines | 7.5-10 | 100 | 0.00 [0.00, 0.05] | 0.01 [0.00, 0.10] | 0.12 [0.02, 0.29] | 0.01 [0.00, 0.04] | 0.00 | 0.14 |
| Repeating_Blips | 15-30 | 51 | 0.29 [0.18, 0.44] | 0.94 [0.87, 1.00] | 0.49 [0.33, 0.64] | 0.39 [0.27, 0.54] | 0.00 | 0.65 |
| Scattered_Light | 10-15 | 100 | 0.79 [0.72, 0.90] | 1.00 [0.98, 1.00] | 1.00 [0.92, 1.00] | 0.62 [0.51, 0.72] | 0.00 | 0.21 |
| Scattered_Light | 15-30 | 100 | 0.98 [0.93, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.97 [0.92, 1.00] | 0.00 | 0.02 |
| Scattered_Light | 30-100 | 100 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.00 | 0.00 |
| Scattered_Light | 7.5-10 | 100 | 0.15 [0.08, 0.30] | 0.97 [0.73, 1.00] | 0.84 [0.48, 0.99] | 0.09 [0.03, 0.17] | 0.00 | 0.85 |
| Tomte | 10-15 | 50 | 0.30 [0.17, 0.45] | 1.00 [1.00, 1.00] | 0.46 [0.31, 0.65] | 0.40 [0.24, 0.54] | 0.00 | 0.70 |
| Tomte | 15-30 | 84 | 0.57 [0.46, 0.67] | 0.99 [0.96, 1.00] | 0.76 [0.60, 0.88] | 0.58 [0.47, 0.70] | 0.00 | 0.43 |
| Tomte | 30-100 | 57 | 0.81 [0.71, 0.90] | 1.00 [1.00, 1.00] | 0.91 [0.81, 0.98] | 0.84 [0.72, 0.94] | 0.00 | 0.19 |
| Whistle | 7.5-10 | 100 | 0.14 [0.06, 0.21] | 0.37 [0.17, 0.50] | 0.04 [0.00, 0.10] | 0.00 [0.00, 0.03] | 0.02 | 0.27 |

### L1 (2584 positive windows, 3046 quiet of 5040 background)
| class | SNR | n | native | peak | top-k | mean | native only | energy only |
|---|---|---|---|---|---|---|---|---|
| Blip_Low_Frequency | 10-15 | 100 | 0.10 [0.02, 0.18] | 0.47 [0.05, 0.82] | 0.05 [0.00, 0.12] | 0.05 [0.01, 0.15] | 0.01 | 0.39 |
| Blip_Low_Frequency | 15-30 | 64 | 0.53 [0.39, 0.69] | 0.91 [0.67, 0.97] | 0.34 [0.10, 0.49] | 0.31 [0.13, 0.45] | 0.03 | 0.41 |
| Blip_Low_Frequency | 7.5-10 | 100 | 0.03 [0.00, 0.08] | 0.00 [0.00, 0.23] | 0.00 [0.00, 0.03] | 0.01 [0.00, 0.07] | 0.03 | 0.01 |
| Blip | 10-15 | 100 | 0.09 [0.03, 0.17] | 0.15 [0.03, 0.28] | 0.05 [0.00, 0.09] | 0.05 [0.00, 0.11] | 0.03 | 0.10 |
| Blip | 15-30 | 100 | 0.13 [0.06, 0.21] | 0.37 [0.20, 0.52] | 0.06 [0.01, 0.11] | 0.06 [0.02, 0.13] | 0.01 | 0.25 |
| Blip | 30-100 | 61 | 0.39 [0.27, 0.57] | 0.67 [0.44, 0.81] | 0.28 [0.12, 0.39] | 0.25 [0.12, 0.39] | 0.02 | 0.31 |
| Blip | 7.5-10 | 100 | 0.06 [0.02, 0.12] | 0.00 [0.00, 0.04] | 0.01 [0.00, 0.03] | 0.01 [0.00, 0.06] | 0.05 | 0.00 |
| Extremely_Loud | 100+ | 100 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.00 | 0.00 |
| Fast_Scattering | 10-15 | 100 | 0.37 [0.19, 0.64] | 0.85 [0.41, 1.00] | 0.81 [0.48, 0.91] | 0.73 [0.51, 0.87] | 0.00 | 0.59 |
| Fast_Scattering | 15-30 | 100 | 0.78 [0.55, 0.99] | 1.00 [1.00, 1.00] | 1.00 [0.95, 1.00] | 0.99 [0.93, 1.00] | 0.00 | 0.22 |
| Fast_Scattering | 7.5-10 | 100 | 0.03 [0.00, 0.11] | 0.19 [0.01, 0.69] | 0.41 [0.11, 0.60] | 0.36 [0.18, 0.54] | 0.01 | 0.46 |
| Koi_Fish | 100+ | 100 | 0.96 [0.92, 0.99] | 1.00 [1.00, 1.00] | 0.96 [0.90, 0.99] | 0.95 [0.89, 0.99] | 0.00 | 0.04 |
| Koi_Fish | 30-100 | 100 | 0.94 [0.88, 0.99] | 1.00 [1.00, 1.00] | 0.89 [0.79, 0.96] | 0.88 [0.80, 0.94] | 0.00 | 0.06 |
| Low_Frequency_Burst | 10-15 | 100 | 0.06 [0.01, 0.12] | 0.11 [0.02, 0.22] | 0.08 [0.00, 0.21] | 0.02 [0.00, 0.09] | 0.01 | 0.11 |
| Low_Frequency_Burst | 15-30 | 77 | 0.12 [0.05, 0.22] | 0.16 [0.05, 0.33] | 0.17 [0.01, 0.31] | 0.08 [0.00, 0.21] | 0.00 | 0.08 |
| Low_Frequency_Burst | 7.5-10 | 100 | 0.01 [0.00, 0.03] | 0.00 [0.00, 0.05] | 0.00 [0.00, 0.02] | 0.00 [0.00, 0.03] | 0.01 | 0.00 |
| Low_Frequency_Lines | 10-15 | 62 | 0.02 [0.00, 0.07] | 0.02 [0.00, 0.08] | 0.02 [0.00, 0.05] | 0.02 [0.00, 0.05] | 0.00 | 0.00 |
| Low_Frequency_Lines | 7.5-10 | 100 | 0.02 [0.00, 0.05] | 0.00 [0.00, 0.06] | 0.00 [0.00, 0.03] | 0.00 [0.00, 0.00] | 0.02 | 0.00 |
| Scattered_Light | 10-15 | 100 | 0.62 [0.47, 0.75] | 0.82 [0.21, 1.00] | 0.62 [0.09, 0.85] | 0.25 [0.06, 0.52] | 0.00 | 0.29 |
| Scattered_Light | 100+ | 68 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.00 | 0.00 |
| Scattered_Light | 15-30 | 100 | 0.91 [0.85, 0.96] | 0.92 [0.79, 0.98] | 0.96 [0.69, 1.00] | 0.86 [0.57, 0.97] | 0.00 | 0.07 |
| Scattered_Light | 30-100 | 100 | 1.00 [1.00, 1.00] | 0.98 [0.94, 1.00] | 1.00 [0.97, 1.00] | 0.99 [0.96, 1.00] | 0.00 | 0.00 |
| Scattered_Light | 7.5-10 | 100 | 0.11 [0.05, 0.25] | 0.23 [0.00, 0.64] | 0.15 [0.00, 0.38] | 0.01 [0.00, 0.09] | 0.01 | 0.21 |
| Tomte | 10-15 | 100 | 0.29 [0.15, 0.44] | 0.75 [0.20, 0.99] | 0.06 [0.00, 0.14] | 0.07 [0.01, 0.13] | 0.03 | 0.50 |
| Tomte | 15-30 | 100 | 0.65 [0.53, 0.77] | 1.00 [0.95, 1.00] | 0.47 [0.24, 0.58] | 0.37 [0.23, 0.51] | 0.00 | 0.35 |
| Tomte | 30-100 | 100 | 0.87 [0.80, 0.94] | 1.00 [1.00, 1.00] | 0.79 [0.67, 0.88] | 0.75 [0.65, 0.84] | 0.00 | 0.13 |
| Tomte | 7.5-10 | 100 | 0.05 [0.00, 0.16] | 0.06 [0.00, 0.45] | 0.01 [0.00, 0.05] | 0.03 [0.00, 0.09] | 0.03 | 0.06 |
| Whistle | 7.5-10 | 52 | 0.27 [0.16, 0.37] | 0.02 [0.00, 0.22] | 0.06 [0.00, 0.15] | 0.02 [0.00, 0.07] | 0.21 | 0.00 |

"native only" = flagged by the native score and by none of the three energy statistics; "energy only" = the reverse.

## C2. Native score against energy (exact McNemar, Holm over the 50 cells, per class)
### H1
| class | vs peak | vs top-k | vs mean | combined | stable |
|---|---|---|---|---|---|
| Blip | BASELINE_DOMINATES | NOT_RESOLVED | NOT_RESOLVED | ENERGY_AT_LEAST_AS_GOOD | yes |
| Blip_Low_Frequency | BASELINE_DOMINATES | BASELINE_DOMINATES | BASELINE_DOMINATES | ENERGY_AT_LEAST_AS_GOOD | yes |
| Extremely_Loud | NOT_RESOLVED | NOT_RESOLVED | NOT_RESOLVED | NOT_SHOWN | yes |
| Fast_Scattering | BASELINE_DOMINATES | BASELINE_DOMINATES | BASELINE_DOMINATES | ENERGY_AT_LEAST_AS_GOOD | yes |
| Koi_Fish | BASELINE_DOMINATES | NOT_RESOLVED | NOT_RESOLVED | ENERGY_AT_LEAST_AS_GOOD | yes |
| Low_Frequency_Burst | NOT_RESOLVED | NOT_RESOLVED | NOT_RESOLVED | NOT_SHOWN | yes |
| Low_Frequency_Lines | NOT_RESOLVED | BASELINE_DOMINATES | NOT_RESOLVED | ENERGY_AT_LEAST_AS_GOOD | no |
| Repeating_Blips | BASELINE_DOMINATES | NOT_RESOLVED | NOT_RESOLVED | ENERGY_AT_LEAST_AS_GOOD | yes |
| Scattered_Light | BASELINE_DOMINATES | BASELINE_DOMINATES | NOT_RESOLVED | ENERGY_AT_LEAST_AS_GOOD | yes |
| Tomte | BASELINE_DOMINATES | BASELINE_DOMINATES | NOT_RESOLVED | ENERGY_AT_LEAST_AS_GOOD | yes |
| Whistle | BASELINE_DOMINATES | NOT_RESOLVED | DANTE_ADDS_SENSITIVITY | ENERGY_AT_LEAST_AS_GOOD | no |

### L1
| class | vs peak | vs top-k | vs mean | combined | stable |
|---|---|---|---|---|---|
| Blip | BASELINE_DOMINATES | NOT_RESOLVED | NOT_RESOLVED | ENERGY_AT_LEAST_AS_GOOD | no |
| Blip_Low_Frequency | BASELINE_DOMINATES | NOT_RESOLVED | DANTE_ADDS_SENSITIVITY | ENERGY_AT_LEAST_AS_GOOD | no |
| Extremely_Loud | NOT_RESOLVED | NOT_RESOLVED | NOT_RESOLVED | NOT_SHOWN | yes |
| Fast_Scattering | BASELINE_DOMINATES | BASELINE_DOMINATES | BASELINE_DOMINATES | ENERGY_AT_LEAST_AS_GOOD | no |
| Koi_Fish | NOT_RESOLVED | NOT_RESOLVED | NOT_RESOLVED | NOT_SHOWN | yes |
| Low_Frequency_Burst | NOT_RESOLVED | NOT_RESOLVED | NOT_RESOLVED | NOT_SHOWN | no |
| Low_Frequency_Lines | NOT_RESOLVED | NOT_RESOLVED | NOT_RESOLVED | NOT_SHOWN | yes |
| Scattered_Light | BASELINE_DOMINATES | NOT_RESOLVED | DANTE_ADDS_SENSITIVITY | ENERGY_AT_LEAST_AS_GOOD | no |
| Tomte | BASELINE_DOMINATES | DANTE_ADDS_SENSITIVITY | DANTE_ADDS_SENSITIVITY | ENERGY_AT_LEAST_AS_GOOD | no |
| Whistle | DANTE_ADDS_SENSITIVITY | DANTE_ADDS_SENSITIVITY | DANTE_ADDS_SENSITIVITY | DANTE_ADDS_OVER_ENERGY | no |

Reading:
- **Peak energy is at least as good as the native score in every class with enough power, in both detectors**, with one
  exception (L1 Whistle, below). In H1 the labels are stable at the bounds of the thresholds; in L1 most are not, because the
  energy thresholds of L1 are poorly determined (peak: 72 [52, 110]).
- Against the two integrated statistics the picture is mixed: in L1 Tomte the native score is better than top-k and mean
  energy (10-15: 23 against 0 discordant windows for top-k), in H1 the top-k statistic is better for
  Blip_Low_Frequency, Fast_Scattering, Scattered_Light and Tomte.
- **L1 Whistle 7.5-10 (n = 52)**: native 0.27 [0.16, 0.37], peak 0.02, top-k 0.06, mean 0.02; native only 0.21 [0.09, 0.32]; label `DANTE_ADDS_OVER_ENERGY`, **not stable**
  (with the peak threshold at its lower bound the discordant windows are 9 against 4, or 7 against 5: not significant).
  The threshold-free view points the other way: AUC against quiet windows 0.73 (native), 0.90 (peak), 0.81 (top-k). In H1 the
  same cell (n = 100) has native 0.14 against peak 0.37 (peak significantly better). This is one cell, not replicated across detectors,
  and depends on where the L1 energy threshold falls: a lead to test, not a result.

## C3. Complementarity
The fraction flagged by the native score and by no energy statistic is at most 0.05 in 49 of the 50 cells (the exception is L1
Whistle). At 32 s and natural position the native score finds, among catalogued glitches, almost nothing that energy at the
same rate misses.

## C4. Area under the ROC curve (cell against quiet windows)
In `summary.json` for every cell. Lowest SNR bin of Blip: H1 native 0.49, peak 0.56; L1 native 0.55, peak 0.56: a
blip at Omicron SNR 7.5-10 somewhere in a 32 s window is invisible to all four statistics.

## C5. Descriptive
- Frozen O4a native P99 applied to O3b: flags 0.13% (H1) and 0.30% (L1) of quiet windows, 5.9% and 5.2% of random
  background windows (arm A2, O4a random windows: 1.25% and 2.98%).
- Random background windows above the quiet threshold: H1 native 11.2%, peak 15.0%; L1 native 13.8%, peak 18.2%.
- Quiet windows above threshold: of the 40 flagged by peak energy in H1, 13 are also flagged by the native score; in L1 16 of 31.
  On quiet data the two flag mostly different windows. These windows have not been inspected.
- Position of the glitch in the window (thirds): no visible effect for Blip, Tomte or Scattered_Light.
- Triggers peaking below 20 Hz: `Low_Frequency_Burst` and `Low_Frequency_Lines` have recall at most 0.17 for every method.

## Predictions written before the data
1. Extremely_Loud and Koi_Fish 100+ above 0.9 for peak and top-k: **confirmed**.
2. Energy at least as good for short classes at low SNR: **confirmed for peak energy**; not for top-k in L1 Tomte.
3. Native score adds in Whistle and in H1 Scattered_Light: **not confirmed** for H1 Scattered_Light (energy dominates) and for H1
   Whistle; seen in L1 Whistle only, not stable.
4. Low recall for triggers below 20 Hz: **confirmed**.

## Sensitivity announced in the protocol
The 524 positives that belong to the DANTE-Light source snapshot are in the Blip and Koi_Fish cells. Recall with and without
them differs by at most 0.11, for the native score and for peak energy, and the ordering of the methods is the same. The
McNemar labels were not recomputed without them.

## Execution notes
PC (9,381 windows) and cloud (4,997 windows); the split was by file hash, and a second cloud share was taken from the end of the
PC list during the run to save time. No window was scored twice except the 220 of the cross-machine check. One PC chunk
stopped for memory with 24 reader processes and was resumed; no error rows.

## What this does and does not show
- It shows that the chain is sound on real glitches, and it gives the benchmark its first real-data recall table.
- It shows that, at 32 s with the glitch wherever it falls, the native score is dominated by the peak of the same map on
  catalogued glitches. The peak statistic is close to the variable that selected the positives (limit 1 of the protocol),
  so this was the expected direction. The gap for short glitches is large (H1 Blip 30-100: 0.40 against 0.97) and goes the
  same way as the injection study and arm A2. How much of it is selection cannot be said from this control.
- It does not test the multiscale statistic, centred windows, or glitches that Omicron does not catalogue.
