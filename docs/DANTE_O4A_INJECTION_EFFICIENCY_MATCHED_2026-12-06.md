# Injection efficiency at matched support: energy baseline on the A1 endpoints vs DANTE multiscale A1

> Follow-up with integrated-energy statistics: `docs/DANTE_O4A_INJECTION_EFFICIENCY_INTEGRATED_2026-12-06.md`.

Date: 2026-12-06. Diagnostic only: no pipeline code, config or threshold was changed. DANTE outcomes are read from the stored
A1 held-out run; only the baseline was computed. Protocol: `PROTOCOL.md`, written before any short-scale baseline value.
This replaces, for the like-for-like question, the first comparison (`docs/DANTE_O4A_INJECTION_EFFICIENCY_BASELINE_2026-12-06.md`), whose baseline
spanned 32 s while the A1 short endpoints are crops centred on the injection time.

## Summary

Same five images as A1 (32 s and centred crops of 0.5, 1, 2, 4 s), same 5,000 calibration windows per detector, same joint
decision rule (repository functions), baseline = maximum of the energy map each image is rendered from.

1. **Gate passed.** 19,720 raw contexts and 7,440 unit, scaled and injected series have the stored SHA-256.
2. **Rates match.** Held-out clean windows flagged, baseline vs A1: H1 13 vs 12, L1 9 vs 10 of 1,140 (exact McNemar p = 1.0 both).
3. **Neither method dominates; the split follows morphology.**
   - Blip: `BASELINE_DOMINATES` in both detectors. At SNR 12 the baseline recovers 42/100 (H1) and 64/100 (L1), A1 12 and 9.
   - NarrowChirp and Whistle: `DANTE_ADDS_SENSITIVITY` in both detectors. Whistle at SNR 32: A1 100/100 in both, baseline 18 (H1) and 40 (L1).
   - ScatteredLight: `DANTE_ADDS_SENSITIVITY` in H1 (SNR 24: 68 vs 15); `NOT_RESOLVED` and unstable in L1 (34 vs 33).
   - KoiFish: `NOT_RESOLVED` (unstable in L1, where the baseline is ahead at SNR 16: 23 vs 9 of 40).
   - HarmonicComb, NoiseBlob, WallOfLines: `NOT_RESOLVED`; both methods recover close to nothing.
4. **Totals:** baseline 2,364 and A1 2,695 of 7,440 trials; 2,080 by both, 284 by the baseline only, 615 by A1 only.
   14 of 96 cells are Holm-significant: 4 for the baseline (Blip at SNR 12 and 16, both detectors), 10 for A1.
5. **The first comparison overstated A1.** It gave A1 35 significant cells and the baseline none. With the support matched,
   most of that gap is gone: it came from where the methods looked, not from what they computed.
6. **What can and cannot be claimed.** The patch-novelty score recovers more than the *peak* of the energy map for
   morphologies whose energy is spread over many tiles (chirps, whistles, scattered-light arches), and less for compact ones
   (blips). This is not a comparison with excess-power methods in general: a statistic that integrates energy over a cluster
   of tiles was not tested and may close the gap on the spread-out morphologies.

Everything here is an efficiency for transients centred in the analysis window, at 1% per window. In both methods the 32 s
endpoint is never the one that drives a recovery.

## 1. Gate

| check | equal to stored | different |
|---|---|---|
| raw context SHA-256 (10,000 calibration, 2,280 held-out clean, 7,440 trials) | 19,720 | 0 |
| unit / scaled / injected SHA-256 | 7,440 each | 0 |
| `primary_32` recomputed vs value stored by the first comparison | 458 compared, maximum relative difference 0.0 | 0 |

`primary_32` reused from the first comparison: 13,262 rows; computed fresh: 6,000 new calibration windows and the 458 checked.

## 2. Calibration and thresholds

Baseline energy per endpoint on the 5,000 calibration windows (median / 99th percentile):

| endpoint | H1 | L1 |
|---|---|---|
| `primary_32` | 28.8 / 415.8 | 18.8 / 4,247.1 |
| 0.5 s | 16.1 / 35.6 | 16.0 / 34.2 |
| 1 s | 16.7 / 41.2 | 16.5 / 32.7 |
| 2 s | 17.4 / 49.4 | 16.8 / 31.6 |
| 4 s | 18.2 / 59.4 | 17.0 / 43.5 |

The heavy tail produced by real glitches is a property of the 32 s endpoint. In centred crops the 99th percentile is 1.9 to
3.3 times the median; at 32 s it is 14 times (H1) and 226 times (L1).

Joint threshold (99th percentile of the joint statistic, block bootstrap over raw source blocks, contract parameters):

| detector | point | 95% interval | calibration blocks | fraction of calibration above |
|---|---|---|---|---|
| H1 | 2.553 | [2.444, 2.699] | 175 | 0.0098 |
| L1 | 2.523 | [2.398, 2.697] | 173 | 0.0096 |

For reference, the stored DANTE A1 joint threshold in H1 is 2.585.

## 3. Rate check on the 1,140 held-out clean windows per detector

| detector | baseline (joint) | A1 | both | baseline only | A1 only | exact McNemar p |
|---|---|---|---|---|---|---|
| H1 | 13 | 12 | 3 | 10 | 9 | 1.0 |
| L1 | 9 | 10 | 6 | 3 | 4 | 1.0 |

The pre-registered matched-rate repetition was not triggered (p >= 0.05 in both detectors).
In H1 the two methods flag mostly different clean windows (3 in common).

## 4. Primary endpoint: recovered trials, baseline / A1 (n per cell)

`*` = Holm-significant difference (96 cells, 0.05).

**H1**

| morphology (n) | SNR 8 | 12 | 16 | 24 | 32 | 48 |
|---|---|---|---|---|---|---|
| Blip (100) | 4/0 | 42/12 * | 94/60 * | 100/100 | 100/100 | 100/100 |
| NarrowChirp (100) | 2/0 | 2/1 | 5/43 * | 30/100 * | 95/100 | 100/100 |
| Whistle (100) | 2/1 | 2/1 | 2/1 | 2/54 * | 18/100 * | 100/100 |
| ScatteredLight (100) | 2/0 | 2/1 | 2/2 | 15/68 * | 43/99 * | 99/100 |
| NoiseBlob (100) | 2/0 | 2/0 | 2/0 | 2/0 | 2/0 | 2/0 |
| KoiFish (40) | 0/1 | 2/3 | 13/9 | 38/33 | 40/40 | 40/40 |
| HarmonicComb (40) | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| WallOfLines (40) | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |

**L1**

| morphology (n) | SNR 8 | 12 | 16 | 24 | 32 | 48 |
|---|---|---|---|---|---|---|
| Blip (100) | 11/1 | 64/9 * | 98/56 * | 100/99 | 100/100 | 100/100 |
| NarrowChirp (100) | 2/1 | 2/3 | 4/30 * | 37/100 * | 100/100 | 100/100 |
| Whistle (100) | 2/1 | 2/1 | 2/2 | 3/47 * | 40/100 * | 100/100 |
| ScatteredLight (100) | 3/1 | 3/2 | 5/4 | 33/34 | 86/94 | 100/100 |
| NoiseBlob (100) | 2/1 | 2/1 | 2/1 | 2/1 | 2/1 | 3/1 |
| KoiFish (40) | 1/0 | 2/5 | 23/9 | 40/35 | 40/40 | 40/40 |
| HarmonicComb (40) | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| WallOfLines (40) | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |

Counts that stay constant across SNR in a row (the 2 in H1 primary rows, NoiseBlob) are hosts flagged without help from the
injection. Two cells have unadjusted p < 0.01 without passing Holm, both for the baseline: L1 Blip at SNR 8 (11 vs 1,
adjusted p = 0.16) and L1 KoiFish at SNR 16 (23 vs 9, adjusted p = 0.11).

## 5. Reading rule and stability

| morphology | H1 | L1 |
|---|---|---|
| Blip | BASELINE_DOMINATES | BASELINE_DOMINATES |
| NarrowChirp | DANTE_ADDS_SENSITIVITY | DANTE_ADDS_SENSITIVITY |
| Whistle | DANTE_ADDS_SENSITIVITY | DANTE_ADDS_SENSITIVITY |
| ScatteredLight | DANTE_ADDS_SENSITIVITY | NOT_RESOLVED (unstable) |
| KoiFish | NOT_RESOLVED | NOT_RESOLVED (unstable) |
| HarmonicComb, NoiseBlob, WallOfLines | NOT_RESOLVED | NOT_RESOLVED |

Robustness to the baseline threshold (pre-registered): with the threshold at the lower / upper bound of its interval the
baseline flags 18 / 8 clean windows in H1 and 16 / 8 in L1 and recovers 2,575 / 2,099 trials. Fourteen of the 16 verdicts are
identical at both bounds. L1 ScatteredLight goes from BASELINE_DOMINATES (lower) to DANTE_ADDS_SENSITIVITY (upper); L1
KoiFish from BASELINE_DOMINATES (lower) to NOT_RESOLVED (upper). Those two say nothing either way.

## 6. Descriptive

**Per morphology, all SNR pooled** (`descriptive_overlap_by_morphology.csv`): the recoveries are close to nested.
H1 Blip: baseline 440, A1 372, both 369, either 443. H1 Whistle: baseline 126, A1 257, both 119, either 264.
An OR of the two would gain little over the better one within a morphology; the complementarity is across morphologies.

**Which endpoint drives a recovery** (smallest tail probability). Blip, H1: baseline 0.5 s in 382 of 440; A1 spread over
0.5 s (166), 1 s (159), 2 s (47). ScatteredLight, H1: baseline 2 s (117 of 163); A1 2 s (128) and 4 s (139). `primary_32`
drives no recovered trial in either method.

**32 s against 32 s** (`cells_32.csv`; thresholds now from all 5,000 calibration windows: H1 415.8 [186.2, 1,176.6],
L1 4,247.1 [383.7, 10,896.2]). Single-scale DANTE is better in 11 cells (HarmonicComb, NarrowChirp, ScatteredLight at SNR 32
and 48), the baseline in 1 (H1 Blip at SNR 48: 71 vs 4). Rates on clean windows: H1 12 vs 10 (p = 0.5); L1 8 vs 15
(p = 0.016), so in L1 the two are not at the same realized rate and the L1 cells favour DANTE partly for that reason.

## 7. Limits

- One baseline statistic: the peak of the interpolated energy map of the single loudest Q plane, as produced by the gwpy call
  behind the DANTE images. A tile-level peak or an integrated (cluster) energy was not tested. The claim is about peak energy.
- The baseline has absolute energy; the min-max images given to DANTE do not. Accepted in the protocol.
- Injections are centred; so are the crops. No statement about transients at other positions or about a scan.
- Trials at different SNR share hosts and waveforms; cells are not independent (Holm remains valid).
- HarmonicComb, NoiseBlob and WallOfLines are not recovered by either method. Whether those injections are visible at all at
  the stated SNR in these maps was not investigated.

## 8. Deviations from the protocol

- The protocol said the recomputation check of `primary_32` would use windows whose identity digest starts with `0`. The code
  applied the rule to trial identifiers only: 458 trials were recomputed and compared, no clean or calibration window.
  All 458 agree exactly.
- The run was stopped once after 1,417 windows and resumed with 14 workers instead of 6 (it was waiting on the network).
  Completed rows were kept; the output file was checked for a truncated last line (none).
- Before the run, a smoke test on 4 windows and 60 trials was inspected for hashes and timing only, and the analysis script
  was exercised on random numbers.
- Section 6 "per morphology" and "which endpoint" tables were added after seeing the results.

## Files

In `scripts/diagnostics/injection_efficiency_matched/`: `PROTOCOL.md`, `matched.py`, `analyze_matched.py`, `summary.json`, `cells.csv`, `cells_32.csv`,
`descriptive_overlap_by_morphology.csv`, `baseline_endpoints.jsonl.gz` (one row per window or trial, five energies),
`trials_matched.csv.gz`, `clean_matched.csv.gz`.
Inputs not in the repository: the A1 held-out ledgers and the short-scale calibration cohort from `E:\dante_cache\dante_light`,
and `baseline_values.jsonl` of the first comparison.
