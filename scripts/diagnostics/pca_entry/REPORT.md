# Third benchmark entry (PCA reconstruction error on the stored energy grids): results

Run 2026-12-08 under the frozen contract `config/dante_pca_entry_v1.json` and `PROTOCOL.md` (commit merged with PR #28, approved by
the author). Script identical to the frozen commit (sha256 `73c6277d...`), clean tree. No strain read. Numbers: `summary.json`;
per-window scores: `pca_scores.jsonl.gz`. Descriptive entry: no confirmatory hypothesis.

## What the frozen rule produced
The rule for the number of components (90% of the training variance, at most 64) **stopped at the cap everywhere**: 64 components
explain 0.21 (H1) and 0.21 (L1) of the variance of the 32 s grids, and in the centred arm primary_32 0.24, 0.5 0.34, 1 0.30, 2 0.26, 4 0.25 (H1).
The log patch-energy grids of quiet windows are close to white: there is no low-dimensional structure for a linear model to learn,
and the score is close to an average squared deviation over the grid. This is the entry as frozen; it is a weak learned baseline, and
that is the first result. The tables with k fixed at 8 and at 32 give the same picture (labels in `summary.json`).

## 32 s arm (glitch at natural position; threshold = 99th percentile of quiet windows)
### H1
| class | SNR | n | native or A1 | peak | top-k | mean | PCA | native vs PCA (discordant, Holm p) |
|---|---|---|---|---|---|---|---|---|
| Extremely_Loud | 100+ | 100 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0/0, 1 |
| Koi_Fish | 30-100 | 100 | 0.87 | 1.00 | 0.90 | 0.89 | 0.81 | 7/1, 1 |
| Koi_Fish | 100+ | 100 | 0.99 | 1.00 | 1.00 | 0.97 | 0.95 | 4/0, 1 |
| Blip | 7.5-10 | 100 | 0.03 | 0.11 | 0.05 | 0.03 | 0.00 | 3/0, 1 |
| Blip | 10-15 | 100 | 0.14 | 0.50 | 0.12 | 0.05 | 0.07 | 7/0, 0.5 |
| Blip | 15-30 | 100 | 0.17 | 0.65 | 0.20 | 0.18 | 0.13 | 5/1, 1 |
| Blip | 30-100 | 100 | 0.40 | 0.97 | 0.41 | 0.35 | 0.38 | 5/3, 1 |
| Blip_Low_Frequency | 7.5-10 | 100 | 0.02 | 0.64 | 0.27 | 0.21 | 0.11 | 1/10, 0.39 |
| Blip_Low_Frequency | 10-15 | 79 | 0.08 | 0.85 | 0.27 | 0.18 | 0.14 | 1/6, 1 |
| Blip_Low_Frequency | 15-30 | 67 | 0.31 | 0.99 | 0.42 | 0.36 | 0.28 | 4/2, 1 |
| Tomte | 10-15 | 50 | 0.30 | 1.00 | 0.46 | 0.40 | 0.18 | 8/2, 1 |
| Tomte | 15-30 | 84 | 0.57 | 0.99 | 0.76 | 0.58 | 0.38 | 19/3, 0.033 |
| Tomte | 30-100 | 57 | 0.81 | 1.00 | 0.91 | 0.84 | 0.70 | 8/2, 1 |
| Repeating_Blips | 15-30 | 51 | 0.29 | 0.94 | 0.49 | 0.39 | 0.31 | 2/3, 1 |
| Whistle | 7.5-10 | 100 | 0.14 | 0.37 | 0.04 | 0.00 | 0.03 | 13/2, 0.25 |
| Scattered_Light | 7.5-10 | 100 | 0.15 | 0.97 | 0.84 | 0.09 | 0.07 | 14/6, 1 |
| Scattered_Light | 10-15 | 100 | 0.79 | 1.00 | 1.00 | 0.62 | 0.53 | 34/8, 0.0029 |
| Scattered_Light | 15-30 | 100 | 0.98 | 1.00 | 1.00 | 0.97 | 0.89 | 11/2, 0.67 |
| Scattered_Light | 30-100 | 100 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0/0, 1 |
| Fast_Scattering | 7.5-10 | 50 | 0.02 | 0.86 | 0.80 | 0.32 | 0.34 | 1/17, 0.0059 |
| Low_Frequency_Burst | 7.5-10 | 61 | 0.03 | 0.02 | 0.03 | 0.05 | 0.07 | 1/3, 1 |
| Low_Frequency_Lines | 7.5-10 | 100 | 0.00 | 0.01 | 0.12 | 0.01 | 0.05 | 0/5, 1 |

### L1
| class | SNR | n | native or A1 | peak | top-k | mean | PCA | native vs PCA (discordant, Holm p) |
|---|---|---|---|---|---|---|---|---|
| Extremely_Loud | 100+ | 100 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0/0, 1 |
| Koi_Fish | 30-100 | 100 | 0.94 | 1.00 | 0.89 | 0.88 | 0.78 | 16/0, 0.0013 |
| Koi_Fish | 100+ | 100 | 0.96 | 1.00 | 0.96 | 0.95 | 0.92 | 4/0, 1 |
| Blip | 7.5-10 | 100 | 0.06 | 0.00 | 0.01 | 0.01 | 0.00 | 6/0, 0.91 |
| Blip | 10-15 | 100 | 0.09 | 0.15 | 0.05 | 0.05 | 0.05 | 4/0, 1 |
| Blip | 15-30 | 100 | 0.13 | 0.37 | 0.06 | 0.06 | 0.06 | 7/0, 0.5 |
| Blip | 30-100 | 61 | 0.39 | 0.67 | 0.28 | 0.25 | 0.30 | 6/0, 0.91 |
| Blip_Low_Frequency | 7.5-10 | 100 | 0.03 | 0.00 | 0.00 | 0.01 | 0.02 | 2/1, 1 |
| Blip_Low_Frequency | 10-15 | 100 | 0.10 | 0.47 | 0.05 | 0.05 | 0.04 | 9/3, 1 |
| Blip_Low_Frequency | 15-30 | 64 | 0.53 | 0.91 | 0.34 | 0.31 | 0.23 | 21/2, 0.0028 |
| Tomte | 7.5-10 | 100 | 0.05 | 0.06 | 0.01 | 0.03 | 0.00 | 5/0, 1 |
| Tomte | 10-15 | 100 | 0.29 | 0.75 | 0.06 | 0.07 | 0.03 | 26/0, 1.4e-06 |
| Tomte | 15-30 | 100 | 0.65 | 1.00 | 0.47 | 0.37 | 0.20 | 45/0, 2.7e-12 |
| Tomte | 30-100 | 100 | 0.87 | 1.00 | 0.79 | 0.75 | 0.61 | 26/0, 1.4e-06 |
| Whistle | 7.5-10 | 52 | 0.27 | 0.02 | 0.06 | 0.02 | 0.02 | 14/1, 0.037 |
| Scattered_Light | 7.5-10 | 100 | 0.11 | 0.23 | 0.15 | 0.01 | 0.01 | 11/1, 0.22 |
| Scattered_Light | 10-15 | 100 | 0.62 | 0.82 | 0.62 | 0.25 | 0.03 | 59/0, 1.7e-16 |
| Scattered_Light | 15-30 | 100 | 0.91 | 0.92 | 0.96 | 0.86 | 0.37 | 55/1, 7.8e-14 |
| Scattered_Light | 30-100 | 100 | 1.00 | 0.98 | 1.00 | 0.99 | 0.88 | 12/0, 0.02 |
| Scattered_Light | 100+ | 68 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0/0, 1 |
| Fast_Scattering | 7.5-10 | 100 | 0.03 | 0.19 | 0.41 | 0.36 | 0.36 | 1/34, 9.8e-08 |
| Fast_Scattering | 10-15 | 100 | 0.37 | 0.85 | 0.81 | 0.73 | 0.60 | 13/36, 0.052 |
| Fast_Scattering | 15-30 | 100 | 0.78 | 1.00 | 1.00 | 0.99 | 0.93 | 4/19, 0.094 |
| Low_Frequency_Burst | 7.5-10 | 100 | 0.01 | 0.00 | 0.00 | 0.00 | 0.01 | 1/1, 1 |
| Low_Frequency_Burst | 10-15 | 100 | 0.06 | 0.11 | 0.08 | 0.02 | 0.04 | 5/3, 1 |
| Low_Frequency_Burst | 15-30 | 77 | 0.12 | 0.16 | 0.17 | 0.08 | 0.06 | 7/3, 1 |
| Low_Frequency_Lines | 7.5-10 | 100 | 0.02 | 0.00 | 0.00 | 0.00 | 0.00 | 2/0, 1 |
| Low_Frequency_Lines | 10-15 | 62 | 0.02 | 0.02 | 0.02 | 0.02 | 0.05 | 0/2, 1 |

Labels (native vs PCA, peak vs PCA). H1: Extremely_Loud: NOT_RESOLVED, NOT_RESOLVED; Koi_Fish: NOT_RESOLVED, PEAK_ABOVE_PCA; Blip: NOT_RESOLVED, PEAK_ABOVE_PCA; Blip_Low_Frequency: NOT_RESOLVED, PEAK_ABOVE_PCA; Tomte: NATIVE_ABOVE_PCA, PEAK_ABOVE_PCA; Repeating_Blips: NOT_RESOLVED, PEAK_ABOVE_PCA; Whistle: NOT_RESOLVED, PEAK_ABOVE_PCA; Scattered_Light: NATIVE_ABOVE_PCA, PEAK_ABOVE_PCA; Fast_Scattering: PCA_ABOVE_NATIVE, PEAK_ABOVE_PCA; Low_Frequency_Burst: NOT_RESOLVED, NOT_RESOLVED; Low_Frequency_Lines: NOT_RESOLVED, NOT_RESOLVED. L1: Extremely_Loud: NOT_RESOLVED, NOT_RESOLVED; Koi_Fish: NATIVE_ABOVE_PCA, PEAK_ABOVE_PCA; Blip: NOT_RESOLVED, PEAK_ABOVE_PCA; Blip_Low_Frequency: NATIVE_ABOVE_PCA, PEAK_ABOVE_PCA; Tomte: NATIVE_ABOVE_PCA, PEAK_ABOVE_PCA; Whistle: NATIVE_ABOVE_PCA, NOT_RESOLVED; Scattered_Light: NATIVE_ABOVE_PCA, PEAK_ABOVE_PCA; Fast_Scattering: PCA_ABOVE_NATIVE, NOT_RESOLVED; Low_Frequency_Burst: NOT_RESOLVED, NOT_RESOLVED; Low_Frequency_Lines: NOT_RESOLVED, NOT_RESOLVED.

## Centred multiscale arm (joint statistic over five endpoints)
Rate check on the held-out quiet windows, PCA: 14/750 in H1 (Holm p 0.084), 3/750 in L1. H1 is read first at matched rate, as in
the arm's own report (the check still fails for mean energy); L1 at the point threshold.

### L1, point threshold (read first)
| class | SNR | n | native or A1 | peak | top-k | mean | PCA | native vs PCA (discordant, Holm p) |
|---|---|---|---|---|---|---|---|---|
| Extremely_Loud | 100+ | 60 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0/0, 1 |
| Koi_Fish | 30-100 | 60 | 1.00 | 1.00 | 1.00 | 1.00 | 0.93 | 4/0, 1 |
| Koi_Fish | 100+ | 60 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0/0, 1 |
| Blip | 7.5-10 | 60 | 0.77 | 0.78 | 0.28 | 0.22 | 0.00 | 46/0, 8.5e-13 |
| Blip | 10-15 | 60 | 1.00 | 1.00 | 0.90 | 0.85 | 0.02 | 59/0, 1.3e-16 |
| Blip | 15-30 | 60 | 1.00 | 1.00 | 1.00 | 1.00 | 0.12 | 53/0, 7.8e-15 |
| Blip | 30-100 | 60 | 1.00 | 1.00 | 1.00 | 1.00 | 0.80 | 12/0, 0.0078 |
| Tomte | 7.5-10 | 60 | 0.98 | 0.83 | 0.97 | 0.98 | 0.00 | 59/0, 1.3e-16 |
| Tomte | 10-15 | 60 | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 | 60/0, 6.9e-17 |
| Tomte | 15-30 | 60 | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 | 60/0, 6.9e-17 |
| Tomte | 30-100 | 60 | 1.00 | 1.00 | 1.00 | 1.00 | 0.13 | 52/0, 1.5e-14 |
| Whistle | 7.5-10 | 150 | 0.63 | 0.52 | 0.17 | 0.20 | 0.40 | 46/12, 0.00017 |
| Whistle | 10-15 | 150 | 0.70 | 0.69 | 0.55 | 0.55 | 0.56 | 23/2, 0.00037 |
| Whistle | 15-30 | 150 | 0.54 | 0.53 | 0.48 | 0.45 | 0.49 | 9/1, 0.28 |
| Whistle | 30-100 | 136 | 0.82 | 0.82 | 0.79 | 0.79 | 0.76 | 7/0, 0.22 |
| Scattered_Light | 7.5-10 | 60 | 0.18 | 0.08 | 0.40 | 0.40 | 0.00 | 11/0, 0.015 |
| Scattered_Light | 10-15 | 60 | 0.52 | 0.47 | 0.72 | 0.68 | 0.12 | 27/3, 0.00017 |
| Scattered_Light | 15-30 | 60 | 0.82 | 0.78 | 0.82 | 0.82 | 0.23 | 36/1, 1.4e-08 |
| Scattered_Light | 30-100 | 60 | 0.98 | 0.98 | 0.97 | 0.98 | 0.70 | 18/1, 0.0013 |
| Scattered_Light | 100+ | 60 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0/0, 1 |
| Fast_Scattering | 7.5-10 | 60 | 0.48 | 0.68 | 0.73 | 0.75 | 0.08 | 26/2, 6.7e-05 |
| Fast_Scattering | 10-15 | 60 | 0.78 | 0.87 | 0.88 | 0.90 | 0.15 | 40/2, 1.1e-08 |
| Fast_Scattering | 15-30 | 60 | 1.00 | 1.00 | 1.00 | 1.00 | 0.45 | 33/0, 6.5e-09 |

### H1, matched rate (read first)
| class | SNR | n | native or A1 | peak | top-k | mean | PCA | native vs PCA (discordant, Holm p) |
|---|---|---|---|---|---|---|---|---|
| Extremely_Loud | 100+ | 60 | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 | 60/0, 6.9e-17 |
| Koi_Fish | 30-100 | 60 | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 | 60/0, 6.9e-17 |
| Koi_Fish | 100+ | 60 | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 | 60/0, 6.9e-17 |
| Blip | 7.5-10 | 60 | 0.52 | 1.00 | 0.27 | 0.32 | 0.00 | 31/0, 2e-08 |
| Blip | 10-15 | 60 | 0.95 | 1.00 | 0.85 | 0.90 | 0.00 | 57/0, 3.7e-16 |
| Blip | 15-30 | 60 | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 | 60/0, 6.9e-17 |
| Blip | 30-100 | 60 | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 | 60/0, 6.9e-17 |
| Tomte | 15-30 | 60 | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 | 60/0, 6.9e-17 |
| Tomte | 30-100 | 60 | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 | 60/0, 6.9e-17 |
| Whistle | 7.5-10 | 150 | 0.40 | 0.57 | 0.03 | 0.06 | 0.00 | 60/0, 6.9e-17 |
| Whistle | 10-15 | 75 | 0.57 | 0.68 | 0.28 | 0.36 | 0.00 | 43/0, 5.2e-12 |
| Scattered_Light | 7.5-10 | 60 | 0.02 | 0.70 | 0.55 | 0.53 | 0.00 | 1/0, 1 |
| Scattered_Light | 10-15 | 60 | 0.18 | 1.00 | 0.95 | 0.92 | 0.00 | 11/0, 0.013 |
| Scattered_Light | 15-30 | 60 | 0.73 | 1.00 | 1.00 | 1.00 | 0.00 | 44/0, 2.7e-12 |
| Scattered_Light | 30-100 | 60 | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 | 60/0, 6.9e-17 |
| Fast_Scattering | 7.5-10 | 60 | 0.12 | 0.67 | 0.62 | 0.60 | 0.00 | 7/0, 0.12 |
| Fast_Scattering | 10-15 | 60 | 0.18 | 0.98 | 0.97 | 0.98 | 0.00 | 11/0, 0.013 |

**At matched rate the PCA entry recovers nothing in H1, not even `Extremely_Loud`.** More than 1% of the held-out quiet windows have a
PCA score above every calibration window, so the 99th percentile of the held-out joint statistic sits at its largest attainable
value and no window can exceed it. The PCA reconstruction error of quiet H1 data is not stable between the calibration files and the
held-out files. The point-threshold table shows what the entry does when that is ignored:

### H1, point threshold (second reading)
| class | SNR | n | native or A1 | peak | top-k | mean | PCA | native vs PCA (discordant, Holm p) |
|---|---|---|---|---|---|---|---|---|
| Extremely_Loud | 100+ | 60 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0/0, 1 |
| Koi_Fish | 30-100 | 60 | 1.00 | 1.00 | 1.00 | 1.00 | 0.97 | 2/0, 1 |
| Koi_Fish | 100+ | 60 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0/0, 1 |
| Blip | 7.5-10 | 60 | 0.80 | 1.00 | 0.32 | 0.37 | 0.02 | 47/0, 4.4e-13 |
| Blip | 10-15 | 60 | 0.98 | 1.00 | 0.92 | 0.93 | 0.00 | 59/0, 1.3e-16 |
| Blip | 15-30 | 60 | 1.00 | 1.00 | 1.00 | 1.00 | 0.13 | 52/0, 1.5e-14 |
| Blip | 30-100 | 60 | 1.00 | 1.00 | 1.00 | 1.00 | 0.60 | 24/0, 2.9e-06 |
| Tomte | 15-30 | 60 | 1.00 | 1.00 | 1.00 | 1.00 | 0.18 | 49/0, 1.1e-13 |
| Tomte | 30-100 | 60 | 1.00 | 1.00 | 1.00 | 1.00 | 0.53 | 28/0, 1.9e-07 |
| Whistle | 7.5-10 | 150 | 0.53 | 0.57 | 0.05 | 0.07 | 0.18 | 59/7, 6.9e-10 |
| Whistle | 10-15 | 75 | 0.69 | 0.68 | 0.36 | 0.41 | 0.40 | 22/0, 1.1e-05 |
| Scattered_Light | 7.5-10 | 60 | 0.07 | 0.70 | 0.65 | 0.58 | 0.07 | 3/3, 1 |
| Scattered_Light | 10-15 | 60 | 0.50 | 1.00 | 0.98 | 0.93 | 0.37 | 16/8, 1 |
| Scattered_Light | 15-30 | 60 | 0.93 | 1.00 | 1.00 | 1.00 | 0.88 | 7/4, 1 |
| Scattered_Light | 30-100 | 60 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0/0, 1 |
| Fast_Scattering | 7.5-10 | 60 | 0.20 | 0.67 | 0.70 | 0.68 | 0.13 | 10/6, 1 |
| Fast_Scattering | 10-15 | 60 | 0.22 | 0.98 | 0.98 | 0.98 | 0.62 | 5/29, 0.00069 |

Labels at the reading given first. L1: Extremely_Loud: NOT_RESOLVED, NOT_RESOLVED; Koi_Fish: NOT_RESOLVED, NOT_RESOLVED; Blip: NATIVE_ABOVE_PCA, PEAK_ABOVE_PCA; Tomte: NATIVE_ABOVE_PCA, PEAK_ABOVE_PCA; Whistle: NATIVE_ABOVE_PCA, PEAK_ABOVE_PCA; Scattered_Light: NATIVE_ABOVE_PCA, PEAK_ABOVE_PCA; Fast_Scattering: NATIVE_ABOVE_PCA, PEAK_ABOVE_PCA. H1: Extremely_Loud: NATIVE_ABOVE_PCA, PEAK_ABOVE_PCA; Koi_Fish: NATIVE_ABOVE_PCA, PEAK_ABOVE_PCA; Blip: NATIVE_ABOVE_PCA, PEAK_ABOVE_PCA; Tomte: NATIVE_ABOVE_PCA, PEAK_ABOVE_PCA; Whistle: NATIVE_ABOVE_PCA, PEAK_ABOVE_PCA; Scattered_Light: NATIVE_ABOVE_PCA, PEAK_ABOVE_PCA; Fast_Scattering: NATIVE_ABOVE_PCA, PEAK_ABOVE_PCA.

## Predictions written before the data
1. Extremely_Loud above 0.9 in both arms: **confirmed at the point threshold** (1.00 everywhere); fails in H1 at matched rate for the
   reason above.
2. PCA at or below peak energy for Blip, Tomte, Koi_Fish: **confirmed**.
3. PCA at or above the native score for scattering in H1: **confirmed for Fast_Scattering** (32 s: 0.34 against 0.02; centred, point
   threshold: 0.62 against 0.22), **not for Scattered_Light** (32 s: the native score is better).

## Reading
- Peak energy is above this PCA entry in almost every class of both arms.
- The DANTE scores are above it for short glitches and for Whistle, by a wide margin when the glitch is centred (L1 Blip 15-30:
  1.00 against 0.12; L1 Tomte 15-30: 1.00 against 0.00; L1 Whistle 7.5-10: 0.63 against 0.40). At 32 s in H1 the two are mostly not
  distinguishable. The PCA entry is above the native score only for Fast_Scattering: in the 32 s arm of both
  detectors and, in the centred arm, in H1 at the point threshold only.
- So the ordering on catalogued glitches is: peak energy at or above the DANTE scores, DANTE scores above a linear model learned on
  the patch-energy grids. The statement of arXiv:2606.09933 that conventional learned baselines are weak in this regime holds for this
  one; it does not hold for the maximum of the energy map, which is not learned at all.

## Limits
1. The entry works on 37 x 37 patch means, not on the Q-transform map, and uses one linear model; nothing here says what a model on
   the full map, an autoencoder or a density model would do.
2. The rule for k degenerated to the cap. A reader should take this as "a PCA on these grids has nothing to learn", not as a tuned baseline.
3. Recalls of the four other methods are those of the arms' reports; intervals in `summary.json` use fixed thresholds.
