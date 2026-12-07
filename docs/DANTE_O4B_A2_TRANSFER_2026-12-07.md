# Arm A2 at 4096 Hz: transfer of the frozen O4a native threshold to O4b

Date: 2026-12-07. Diagnostic only: no pipeline code, config or threshold was changed; nothing was fitted. Protocol and window
lists frozen in commit 86d77d0 before any O4b strain was read; author approval of the frozen contract in chat on 2026-12-07
("va bene così, procedi") before the run.

## Summary

20,160 windows scored (10,080 O4b in three strata, 10,080 O4a drawn by the same metadata-only rule), 0 errors, 0 non-finite.

1. **E1, confirmatory: the frozen O4a native P99 transfers to O4b within a factor two, in both detectors.** Ratio of rates
   O4b / O4a: H1 1.28, 97.5% interval [0.86, 1.98]; L1 0.89 [0.53, 1.61]. Verdict `HOLDS` in both; in H1 the upper bound is at
   the edge of the margin.
2. **E0: the nominal 1% is not the rate on unselected windows.** On the matched O4a sample the frozen threshold flags 1.25%
   [0.91, 1.63] of H1 windows and 2.98% [1.85, 4.33] of L1 windows. In L1 the realized rate is three times the nominal one,
   because the calibration cohort excludes the neighbourhood of every primary candidate.
3. **E2: the bulk of the score distribution moves, in opposite directions.** At the 90th percentile of the O4a calibration
   the ratio is 0.60 [0.51, 0.71] in H1 and 1.57 [1.30, 1.90] in L1: inside the factor-two margin (label `HOLDS`), but both
   intervals exclude 1. In L1 the shift starts with the second stratum (rate 16% before 13 September 2024, 31% after).
4. **E4: the written prediction on the LHO input-laser glitch period is not confirmed.** In H1 the rate in that period equals
   the rate outside it, for the native score (1.55% against 1.55% and 1.73%) and for every energy statistic. Label
   `NOT_CONFIRMED` for all nine method/threshold combinations.
5. **E3: tails transfer for every method; the bulk of energy does not transfer in H1.** With thresholds calibrated on the O4a
   arm, the 99th-percentile ratios are between 0.71 and 1.32 for all four methods. At the 90th percentile in H1 the energy
   statistics drift (0.22 to 0.34, label `DRIFT`) while the native score stays at 0.60.
6. **E5: at the operational threshold the native score flags loud windows.** Of the 51 windows above the native 99th
   percentile, 49-50 are also above the 99th percentile of the top-k energy in H1 (O4a and O4b) and 30-40 in L1. Rank
   correlation over all windows is modest and unstable across runs (H1: 0.48 in O4a, 0.15 in O4b; L1: 0.41, 0.66).

## 1. Gates

| gate | result |
|---|---|
| chain against production, 24 O4a calibration windows (before the freeze) | 24/24 image and raw-context hashes equal; largest score difference 3.4e-07 |
| frozen P99 = 99th percentile of the stored calibration scores | true, both detectors |
| window-list hashes | equal to `windows_summary.json` |
| coverage | 5,040 listed and scored per run and detector; 0 missing, 0 non-finite, 0 errors |

## 2. E0 and E1/E2: frozen thresholds (native score)

| detector | threshold | rate O4a arm [95%] | rate O4b (weighted) | by stratum E1 / E2 / E3 | ratio O4b/O4a | interval | verdict |
|---|---|---|---|---|---|---|---|
| H1 | P99 = 0.2122 | 1.25% [0.91, 1.63] (63 of 5,040) | 1.60% | 1.55 / 1.55 / 1.73% | 1.28 | 97.5%: [0.86, 1.98]; 95%: [0.90, 1.87] | HOLDS |
| L1 | P99 = 0.2203 | 2.98% [1.85, 4.33] (150 of 5,040) | 2.63% | 1.96 / 1.96 / 4.76% | 0.89 | 97.5%: [0.53, 1.61]; 95%: [0.56, 1.49] | HOLDS |
| H1 | P90 = 0.0855 | 9.76% [8.61, 10.97] | 5.85% | 5.77 / 5.71 / 6.07% | 0.60 | 95%: [0.51, 0.71] | HOLDS |
| L1 | P90 = 0.0805 | 14.37% [12.36, 16.55] | 22.53% | 15.95 / 31.55 / 30.89% | 1.57 | 95%: [1.30, 1.90] | HOLDS |

Intervals: bootstrap over 4096 s files (180 for O4a, 60 per stratum for O4b), 10,000 resamples. O4b rates are weighted by the
admissible-window counts of the strata.

## 3. E3: thresholds calibrated on the O4a arm, ratio of the O4b rate to the nominal rate [95%]

| method | H1, P99 | H1, P90 | L1, P99 | L1, P90 |
|---|---|---|---|---|
| native score | 1.32 [0.88, 1.86] HOLDS | 0.60 [0.52, 0.70] HOLDS | 0.83 [0.49, 1.31] NOT_RESOLVED | 1.62 [1.29, 2.00] NOT_RESOLVED |
| peak energy | 1.16 [0.76, 1.81] HOLDS | 0.34 [0.29, 0.40] DRIFT | 0.80 [0.52, 1.32] HOLDS | 2.02 [1.55, 2.51] NOT_RESOLVED |
| top-k energy | 1.25 [0.83, 1.71] HOLDS | 0.23 [0.18, 0.27] DRIFT | 0.71 [0.42, 1.24] NOT_RESOLVED | 1.88 [1.45, 2.43] NOT_RESOLVED |
| mean energy | 1.25 [0.81, 1.69] HOLDS | 0.22 [0.18, 0.27] DRIFT | 0.71 [0.42, 1.23] NOT_RESOLVED | 1.65 [1.27, 2.04] NOT_RESOLVED |

The 99th percentile of the native score on the unselected O4a arm is 0.312 (H1) and 0.423 (L1), against the frozen 0.212 and
0.220 of the candidate-free calibration cohort.

## 4. E4: LHO input-laser glitch period (stratum E2) against the other two strata

Difference of rates E2 - (E1, E3 weighted), 95% interval. Prediction written in advance: H1 positive, L1 compatible with zero.

| method and threshold | H1 rates E1 / E2 / E3 | H1 difference | L1 rates E1 / E2 / E3 | L1 difference | label |
|---|---|---|---|---|---|
| native, frozen P99 | 1.55 / 1.55 / 1.73% | -0.07 [-0.78, 0.67] pt | 1.96 / 1.96 / 4.76% | -0.83 [-1.87, 0.25] pt | NOT_CONFIRMED |
| native, O4a-arm P90 | 5.95 / 5.95 / 6.19% | -0.09 [-1.50, 1.36] pt | 10.5 / 23.5 / 23.8% | +9.1 [3.5, 14.8] pt | NOT_CONFIRMED |
| peak, O4a-arm P99 | 1.13 / 1.01 / 1.31% | -0.19 [-0.79, 0.45] pt | 0.71 / 0.77 / 1.01% | -0.03 [-0.57, 0.54] pt | NOT_CONFIRMED |
| peak, O4a-arm P90 | 3.04 / 4.29 / 3.51% | +1.06 [-0.11, 2.24] pt | 11.4 / 32.7 / 31.0% | +15.5 [8.0, 23.1] pt | NOT_CONFIRMED |
| top-k, O4a-arm P90 | 2.20 / 2.56 / 2.14% | +0.38 [-0.61, 1.36] pt | 9.8 / 33.6 / 28.1% | +18.4 [9.7, 27.4] pt | NOT_CONFIRMED |
| mean, O4a-arm P90 | 2.20 / 2.44 / 2.14% | +0.26 [-0.66, 1.23] pt | 9.3 / 27.1 / 25.0% | +13.1 [5.6, 20.8] pt | NOT_CONFIRMED |

(The three remaining P99 rows for native, top-k and mean on the O4a-arm threshold are in `summary.json`; all `NOT_CONFIRMED`.)

No method, at any threshold, shows more flagged 32 s windows in H1 during the reported laser-glitch period. What does change
with time is L1 at the 90th-percentile level, for all four methods, from the second stratum onwards; it persists in the third
stratum, so it is not specific to the H1 period either.

## 5. E5: native score against energy

| run, detector | Spearman with peak [95%] | with top-k | with mean | windows above native P99 also above own P99 of peak / top-k / mean (of 51) |
|---|---|---|---|---|
| O4a, H1 | 0.48 [0.45, 0.52] | 0.44 [0.41, 0.48] | 0.36 [0.32, 0.39] | 44 / 50 / 49 |
| O4a, L1 | 0.41 [0.36, 0.47] | 0.39 [0.34, 0.45] | 0.29 [0.23, 0.34] | 31 / 30 / 30 |
| O4b, H1 | 0.15 [0.11, 0.18] | 0.13 [0.10, 0.17] | 0.09 [0.06, 0.12] | 45 / 49 / 49 |
| O4b, L1 | 0.66 [0.61, 0.70] | 0.62 [0.57, 0.67] | 0.55 [0.49, 0.60] | 41 / 40 / 40 |

## 6. Reading

- A threshold calibrated on O4a can be applied to O4b without changing the rate of flagged windows by more than a factor two.
  This is a statement about the tail. The bulk moves by a factor 0.6 (H1) and 1.6 (L1), so any decision taken at a lower
  threshold would need a per-run calibration.
- The calibrated "1%" must be reported as "1% on candidate-free background". On unselected O4a windows it is 1.25% in H1 and
  3.0% in L1.
- The positive control failed: the pipeline, like the three energy statistics, does not see the LHO laser-glitch period as an
  excess of flagged 32 s windows. Possible reasons, none tested here: those glitches may be rare or weak compared with the
  ordinary glitch population at this threshold; they may be concentrated in times removed by the data-quality segments; a 32 s
  window at a 1% rate may be the wrong granularity. Until one of these is checked, this is a blind spot shared by all four
  methods, not evidence about the instrument.
- At the operational threshold in H1 the native score and the top-k energy flag almost the same windows (49-50 of 51). The
  information that distinguishes the embedding from energy, shown on centred injections, is not what drives the native tail at
  32 s on real data.

## 7. Limits

CAT1 does not remove glitches: every rate includes real transients. Two runs differ in noise, calibration and population
together: a drift does not identify a cause. The factor-two margin was
fixed in advance; with it, `HOLDS` in H1 rests on an upper bound of 1.98. The E2 stratum boundaries come from a report
published after the fact. H1 conclusions hold in the presence of continuous-wave hardware injections.

## 8. Deviations from the protocol

- **Two machines.** 14,728 windows were scored in a Linux VM on the author's PC (same package versions as the cloud
  environment) and 5,432 in the cloud. The chain gate was repeated in the VM (16/16 image hashes equal, largest score
  difference 3.4e-07). 322 windows were scored on both machines: 322/322 image and raw-context hashes equal, largest score
  difference 5.1e-07, energy statistics identical (`cross_machine_check.json`).
- **Runner changed after the freeze, operationally.** A time budget and separate reader processes were added (commits
  380e4c8, 8b7298e). 14 windows recomputed with the new path gave identical outputs (score difference 0.0).
- **Order.** The protocol said the O4a arm would start first; after the author's approval the two arms were run together.
- A second cloud share never started because of a mistake in its launcher; those windows were scored on the PC. Rows computed
  twice were used only for the cross-machine check.

## 9. Exploratory follow-up of E4 (2026-12-07, after unblinding; `explore_segments.py`)

**The premise of E4 was not supported by its source.** arXiv:2608.12193 describes glitches witnessed in the pre-stabilized
laser channels that were "often sufficiently severe to cause the interferometer to lose lock". It does not report an excess of
glitches in the strain during observing time. The prediction "more flagged windows in H1" was an inference of mine, not a
documented fact. E4 stays reported as `NOT_CONFIRMED`; it was not a valid positive control for a strain-window detector.

**The period is real and visible in public metadata, as lock losses.** DATA-segment statistics of O4b:

| detector | period | live days | duty cycle | segment ends per live day | median segment (h) |
|---|---|---|---|---|---|
| H1 | start to 12 Jul 2024 | 56.3 | 0.60 | 6.1 | 2.1 |
| H1 | 24 Aug to 13 Sep | 12.2 | 0.61 | 6.3 | 2.0 |
| H1 | 13 Sep to 23 Oct (first laser) | 22.8 | 0.57 | 8.4 | 2.0 |
| H1 | 29 Oct to 22 Nov (O3 spare) | 6.3 | 0.26 | 13.4 | 1.2 |
| H1 | 22 Nov to 28 Jan 2025 | 43.9 | 0.65 | 5.5 | 2.5 |
| L1 | 24 Aug to 13 Sep | 14.4 | 0.72 | 3.7 | 2.6 |
| L1 | 13 Sep to 23 Oct | 21.8 | 0.55 | 3.7 | 2.1 |
| L1 | 29 Oct to 22 Nov | 16.2 | 0.68 | 3.9 | 2.4 |
| L1 | 22 Nov to 28 Jan 2025 | 47.4 | 0.70 | 3.5 | 2.9 |

In H1 the rate of segment ends rises from about 6 to 8.4 and then 13.4 per live day and returns to 5.5 after the second
replacement; L1 shows no such pattern in the same dates.

**Inside the observing segments there is no excess, even just before a segment ends.** Windows above the frozen native P99:

| run, detector | less than 5 min before the segment end | 5 to 30 min | more than 30 min |
|---|---|---|---|
| O4b, H1 | 3 of 170 | 9 of 759 | 69 of 4,111 |
| O4a, H1 | 0 of 86 | 7 of 384 | 56 of 4,570 |
| O4b, L1 | 7 of 114 | 14 of 404 | 125 of 4,522 |
| O4a, L1 | 8 of 50 | 18 of 261 | 124 of 4,729 |

In H1 stratum E2 alone: 1 of 62 in the last 5 minutes. L1, in both runs, has more flagged windows shortly before a segment
ends (16% and 6% against 2.6-2.8%); numbers are small and this was not a planned comparison.

**Second replacement phase.** Splitting E2 at the first replacement: H1 29 Oct to 22 Nov has 7 flagged of 308 (2.3%) against
26 of 1,680 (1.5%) in E1; too few windows to resolve, and that phase has only 6.3 live days.

**Where the L1 bulk shift sits.** L1 windows above the O4a-arm 90th percentile of peak energy: 191 of 1,680 before 13
September, 251 of 1,092 up to 23 October, 299 of 588 between 29 October and 22 November (median peak energy 52 against 19-23),
521 of 1,680 afterwards. The largest change follows the L1 interruption of 11-29 October 2024 reported in arXiv:2608.23477.

**Consequence for the benchmark.** A positive control on real data needs a population documented as strain glitches with
public times. Gravity Spy provides that for O1-O3b (GPS time, SNR, class); nothing equivalent was found for O4. Time to the
end of the observing segment is a public covariate worth reporting for every method.

## Files

In `scripts/diagnostics/o4b_a2/`: `PROTOCOL.md`, `make_windows.py`, `o4b_a2.py`, `analyze_a2.py`, `windows_O4a.jsonl`, `windows_O4b.jsonl`,
`windows_summary.json`, metadata snapshots, `o4a_native_calibration_scores.csv`, `o4a_prior_use_windows.csv`,
`validation_o4a.json`, `cross_machine_check.json`, `summary.json`, `explore_segments.py` with its two `exploratory_*.csv`, `scores.jsonl.gz` (one row per window: native score, image
and raw-context hashes, three energy statistics, machine).
Not in the repository: the patch-energy grids (20,160 x 1,369, float32), stored in
`E:\dante_cache\dante_light\o4b_a2_20261207\`.
