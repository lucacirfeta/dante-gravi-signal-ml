# Injection efficiency at matched support: integrated-energy baselines vs DANTE multiscale A1

Date: 2026-12-06. Diagnostic only: no pipeline code, config or threshold was changed. DANTE outcomes are read from the stored
A1 held-out run. Protocol: `PROTOCOL.md`, written before any integrated-energy value. Third and last comparison of the series
(stopping rule in the protocol); it closes the limit of the second one, which tested only the peak of the energy map.

## Summary

Same five images, same 5,000 calibration windows per detector and same joint rule as A1. Two statistics on the encoder's
37 x 37 patch grid of each energy map, with no parameter chosen here: `topk` = mean of the 68 most energetic patches (the DANTE
aggregator and its k, applied to energy instead of novelty); `mean` = mean of all patches (total energy of the map).

1. **Gate passed.** 19,720 raw contexts and 7,440 unit, scaled and injected series have the stored SHA-256; the recomputed peak
   of all 98,600 endpoint values equals the value of the second comparison exactly.
2. **Rates match.** Clean windows flagged of 1,140, baseline vs A1: `topk` H1 10 vs 12, L1 12 vs 10; `mean` H1 9 vs 12,
   L1 11 vs 10 (exact McNemar p >= 0.61). The matched-rate repetition was not triggered.
3. **Integrating the energy does not close the gap on chirps and whistles.** Combined label over the three energy statistics
   (peak, topk, mean), fixed in advance:
   - `DANTE_ADDS_OVER_ENERGY`: NarrowChirp and Whistle in both detectors, ScatteredLight in H1. All stable over the threshold
     intervals of all three baselines.
   - `ENERGY_AT_LEAST_AS_GOOD`: Blip in both detectors (through the peak), KoiFish in L1 (through `mean`), ScatteredLight in L1
     (through `topk` and `mean`, **not stable**: at the upper threshold bound the `mean` verdict reverses).
   - `NOT_SHOWN`: KoiFish in H1; HarmonicComb, NoiseBlob, WallOfLines in both (recovered by nobody).
4. **Sizes.** Whistle at SNR 32: A1 100/100 in both detectors; best energy statistic 18 (H1, peak) and 40 (L1, peak); the
   integrated ones 2 (H1) and 26-28 (L1). NarrowChirp at SNR 16: A1 43 (H1) and 30 (L1); every energy statistic at most 5.
   Blip at SNR 16: peak 94 (H1) and 98 (L1); A1 60 and 56.
5. **Totals of 7,440:** A1 2,695; peak 2,364; topk 2,268; mean 2,137.

What this supports: on these maps, at 1% per window and for centred transients, the patch-novelty score carries information
that none of three energy statistics carries for narrowband, slowly varying morphologies, and loses to the plain peak for
compact ones. What it does not support: a claim against excess-power pipelines in general (see Limits).

## 1. Gate

| check | equal to stored | different |
|---|---|---|
| raw context SHA-256 | 19,720 | 0 |
| unit / scaled / injected SHA-256 | 7,440 each | 0 |
| peak per endpoint vs second comparison (19,720 rows x 5 endpoints) | all, maximum relative difference 0.0 | 0 |

## 2. Thresholds and rate check

Joint threshold (99th percentile, block bootstrap over raw source blocks, contract parameters):

| statistic | H1 | L1 |
|---|---|---|
| topk | 2.523 [2.339, 2.671] | 2.495 [2.373, 2.658] |
| mean | 2.523 [2.301, 2.699] | 2.495 [2.357, 2.648] |

Clean windows flagged (1,140 per detector):

| statistic | detector | baseline | A1 | both | exact McNemar p |
|---|---|---|---|---|---|
| topk | H1 | 10 | 12 | 3 | 0.80 |
| topk | L1 | 12 | 10 | 7 | 0.73 |
| mean | H1 | 9 | 12 | 3 | 0.61 |
| mean | L1 | 11 | 10 | 7 | 1.0 |

## 3. Recovered trials, baseline / A1 (`*` = Holm-significant over 96 cells)

**topk, H1**

| morphology (n) | SNR 8 | 12 | 16 | 24 | 32 | 48 |
|---|---|---|---|---|---|---|
| Blip (100) | 1/0 | 1/12 | 12/60 * | 99/100 | 100/100 | 100/100 |
| NarrowChirp (100) | 1/0 | 1/1 | 1/43 * | 19/100 * | 97/100 | 100/100 |
| Whistle (100) | 1/1 | 1/1 | 1/1 | 1/54 * | 2/100 * | 64/100 * |
| ScatteredLight (100) | 1/0 | 1/1 | 1/2 | 25/68 * | 85/99 * | 100/100 |
| KoiFish (40) | 0/1 | 0/3 | 6/9 | 38/33 | 40/40 | 40/40 |

**topk, L1**

| morphology (n) | SNR 8 | 12 | 16 | 24 | 32 | 48 |
|---|---|---|---|---|---|---|
| Blip (100) | 1/1 | 14/9 | 82/56 * | 100/99 | 100/100 | 100/100 |
| NarrowChirp (100) | 1/1 | 1/3 | 3/30 * | 98/100 | 100/100 | 100/100 |
| Whistle (100) | 1/1 | 1/1 | 1/2 | 3/47 * | 28/100 * | 100/100 |
| ScatteredLight (100) | 3/1 | 2/2 | 18/4 * | 95/34 * | 100/94 | 100/100 |
| KoiFish (40) | 1/0 | 8/5 | 36/9 * | 40/35 | 40/40 | 40/40 |

**mean, H1**

| morphology (n) | SNR 8 | 12 | 16 | 24 | 32 | 48 |
|---|---|---|---|---|---|---|
| Blip (100) | 0/0 | 1/12 | 9/60 * | 95/100 | 100/100 | 100/100 |
| NarrowChirp (100) | 0/0 | 0/1 | 0/43 * | 14/100 * | 94/100 | 100/100 |
| Whistle (100) | 0/1 | 0/1 | 0/1 | 1/54 * | 2/100 * | 50/100 * |
| ScatteredLight (100) | 0/0 | 0/1 | 0/2 | 12/68 * | 74/99 * | 100/100 |
| KoiFish (40) | 0/1 | 0/3 | 6/9 | 38/33 | 40/40 | 40/40 |

**mean, L1**

| morphology (n) | SNR 8 | 12 | 16 | 24 | 32 | 48 |
|---|---|---|---|---|---|---|
| Blip (100) | 1/1 | 6/9 | 54/56 | 100/99 | 100/100 | 100/100 |
| NarrowChirp (100) | 1/1 | 2/3 | 4/30 * | 80/100 * | 100/100 | 100/100 |
| Whistle (100) | 1/1 | 1/1 | 1/2 | 3/47 * | 26/100 * | 100/100 |
| ScatteredLight (100) | 2/1 | 3/2 | 17/4 * | 93/34 * | 100/94 | 100/100 |
| KoiFish (40) | 1/0 | 8/5 | 31/9 * | 40/35 | 40/40 | 40/40 |

HarmonicComb, NoiseBlob and WallOfLines: at most 1 recovered per cell by any method (full tables in `cells_topk.csv`,
`cells_mean.csv`). Significant cells: topk 15 (11 A1, 4 baseline); mean 15 (12 A1, 3 baseline).

## 4. Verdicts per baseline and combined label

DA = DANTE_ADDS_SENSITIVITY, BD = BASELINE_DOMINATES, NR = NOT_RESOLVED; `~` = not the same at both bounds of the threshold interval.

| detector | morphology | peak | topk | mean | combined |
|---|---|---|---|---|---|
| H1 | Blip | BD | DA | DA | ENERGY_AT_LEAST_AS_GOOD |
| H1 | NarrowChirp | DA | DA | DA | DANTE_ADDS_OVER_ENERGY |
| H1 | Whistle | DA | DA | DA | DANTE_ADDS_OVER_ENERGY |
| H1 | ScatteredLight | DA | DA | DA | DANTE_ADDS_OVER_ENERGY |
| H1 | KoiFish | NR | NR | NR | NOT_SHOWN |
| L1 | Blip | BD | BD ~ | NR ~ | ENERGY_AT_LEAST_AS_GOOD |
| L1 | NarrowChirp | DA | DA | DA | DANTE_ADDS_OVER_ENERGY |
| L1 | Whistle | DA | DA | DA | DANTE_ADDS_OVER_ENERGY |
| L1 | ScatteredLight | NR ~ | BD ~ | BD ~ | ENERGY_AT_LEAST_AS_GOOD (not stable) |
| L1 | KoiFish | NR ~ | BD ~ | BD | ENERGY_AT_LEAST_AS_GOOD |
| both | HarmonicComb, NoiseBlob, WallOfLines | NR | NR | NR | NOT_SHOWN |

Robustness to the threshold: with the threshold at the lower / upper bound, `topk` flags 17 / 5 clean windows in H1 and 14 / 8
in L1 and recovers 2,475 / 1,904 trials; `mean` flags 15 / 6 and 16 / 9 and recovers 2,387 / 1,807. The unstable verdicts are
all in L1: topk Blip, KoiFish, ScatteredLight go from BD to NR at the upper bound; mean Blip goes from NR to DA and mean
ScatteredLight from BD to DA.

## 5. Descriptive

**Detector dependence of ScatteredLight.** At SNR 24 the integrated statistics recover 93-95 of 100 in L1 and 12-25 in H1,
while A1 recovers 34 in L1 and 68 in H1. The 99th percentile of `topk` in the 2 s crop on calibration is 5.80 in L1 and 8.82 in
H1: the L1 centred-crop background is quieter in energy, which helps an energy statistic. Not investigated further.

**Trials recovered by A1 and by none of the three energy statistics** (`descriptive_overlap_by_morphology.csv`): Whistle 138
of 257 (H1) and 87 of 251 (L1); NarrowChirp 104 of 344 and 30 of 334; ScatteredLight 58 of 270 (H1) and 0 of 235 (L1).
**Recovered by at least one energy statistic and not by A1:** Blip 72 (H1) and 112 (L1); ScatteredLight L1 90; KoiFish 21 and 41.
The union of three baselines runs at up to three times the false-positive rate, so these counts favour energy.

**Driving endpoint.** The integrated statistics recover Blip, KoiFish and NarrowChirp through the 0.5 s crop, Whistle through
the 1 s crop, ScatteredLight through the 2 s crop; `primary_32` drives none.

## 6. Limits

- **Normalization of the maps.** The energy maps are the ones behind the DANTE images: each frequency row is normalized by
  its own median over the crop. A narrowband signal that fills the crop raises that median and is partly normalized away;
  this handicaps energy statistics for whistles and lines in short crops. DANTE receives the same maps, so the comparison is
  fair as "same input, different statistic", but an excess-power pipeline that estimates the noise on a longer baseline
  (Omicron-class) is a different comparator and was not run.
- `topk` and `mean` take patch means, which dilute a compact transient; the peak is the right energy statistic for blips and
  it is the one that beats A1 there.
- Everything is for transients centred in the window, at 1% per window; trials at different SNR share hosts (Holm valid).
- The combined label uses the verdicts at the point thresholds; stability is reported next to it.

## 7. Deviations from the protocol

- None in the run: single uninterrupted execution, 0 errors, no retry.
- Before the run: smoke test on 4 windows and 60 trials (hashes, timing, equality of the peak with the second comparison);
  analysis script exercised on random numbers.
- Section 5 was added after seeing the results.

## Files

In `scripts/diagnostics/injection_efficiency_integrated/`: `PROTOCOL.md`, `integrated.py`, `analyze_integrated.py`, `summary.json`, `cells_topk.csv`, `cells_mean.csv`,
`descriptive_overlap_by_morphology.csv`, `integrated_endpoints.jsonl.gz` (one row per window or trial: peak, topk, mean for
five endpoints), `trials_integrated.csv.gz`.
Not in the repository: the patch-energy grids (float32, 19,720 rows x 5 endpoints x 1,369 patches, 522 MB), kept in the
analysis workspace; any further statistic is a post-processing of those grids and must be labelled exploratory.
