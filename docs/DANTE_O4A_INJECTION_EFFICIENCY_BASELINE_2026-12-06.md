# Injection efficiency on the A1 held-out trials: excess-power baseline vs DANTE

> Follow-up at matched support: `docs/DANTE_O4A_INJECTION_EFFICIENCY_MATCHED_2026-12-06.md`. Read that one for the
> question "does the embedding add sensitivity over energy"; this document stands for the gate, the 32 s results and section 5.

Date: 2026-12-06. Diagnostic only: no pipeline code, config or threshold was changed. DANTE outcomes are read from the stored
A1 held-out run; only the baseline was computed. Protocol: `PROTOCOL.md`, written before any baseline value on these windows.

## Summary

1. **Reproducibility gate passed.** All 13,720 raw contexts and all 7,440 unit, scaled and injected series regenerated from public
   GWOSC O4a 4 kHz strain have the stored SHA-256. The A1 injection set is reproducible bit for bit without the local cache.
2. **Pre-registered reading rule:** `DANTE_ADDS_SENSITIVITY` for Blip, KoiFish, NarrowChirp, ScatteredLight and Whistle in both
   detectors; `NOT_RESOLVED` for HarmonicComb, NoiseBlob and WallOfLines in both detectors; `BASELINE_DOMINATES` nowhere.
   35 of 96 cells are Holm-significant, all in favour of multiscale A1. In no cell does the baseline recover a trial that A1 misses.
3. **The comparison is not like for like, so point 2 must not be read as "the embedding beats excess power".** The A1 short
   endpoints are crops of 0.5, 1, 2 and 4 s centred on the midpoint of the 32 s window, which is where every injection is placed.
   The baseline is the maximum over the whole 32 s. A1 is therefore exposed to real glitches for a fraction of the window and the
   baseline for all of it, at the same nominal rate per window. The data show it directly (post-hoc, section 5): of the 12 H1
   clean windows above the baseline threshold (real transients, maximum normalized energy 593 to 176,294) A1 flags 2, while
   single-scale DANTE flags 10. This flaw is in my design of this comparison; I should have matched the time support.
4. **What stands at matched support (32 s vs 32 s, descriptive as pre-registered):** neither dominates. The baseline is better on
   loud Blip (H1, SNR 48: 68/100 vs 4/100); single-scale DANTE is better on NarrowChirp (H1, SNR 48: 99/100 vs 0/100),
   ScatteredLight (84/100 vs 3/100) and HarmonicComb (34/40 vs 0/40). Below SNR 32 neither recovers more than 6 of 100.
5. **A 1% rate on "clean" 32 s windows is set by real glitches.** The calibration distribution of the baseline is heavy-tailed
   (H1 percentiles 97.5 / 99 / 99.5: 94 / 444 / 6,885; L1: 154 / 5,338 / 10,070). The injections are visible to the baseline
   (H1 Blip at SNR 16: median 68.6 against a host median of 30.5, 77% of trials raise the window maximum by more than 10%)
   but sit below a threshold that only the loudest 1% of real windows exceed.

## 1. Gate

| check | equal to stored hash | different |
|---|---|---|
| raw context (trial hosts, clean cohort, calibration) | 13,720 | 0 |
| unit waveform | 7,440 | 0 |
| scaled waveform | 7,440 | 0 |
| injected context | 7,440 | 0 |

Rows: 7,440 trials, 2,280 held-out cohort windows, 4,000 calibration windows. Errors after retry: 0.

## 2. Thresholds and realized false-positive counts

Baseline threshold = 99th percentile of the maximum normalized Q-tile energy on 2,000 calibration windows per detector
(173 raw blocks; 95% interval from 2,000 block-bootstrap resamples).

| detector | threshold | 95% interval | calibration median |
|---|---|---|---|
| H1 | 444.0 | [166.0, 1,897.7] | 29.4 |
| L1 | 5,338.1 | [337.9, 10,063.4] | 18.7 |

Flagged among the 1,140 held-out clean windows per detector:

| detector | baseline | multiscale A1 | single-scale 32 s | exact McNemar p, baseline vs A1 |
|---|---|---|---|---|
| H1 | 12 | 12 | 10 | 1.0 |
| L1 | 8 | 10 | 15 | 0.69 |

The realized rates are compatible. The width of the threshold intervals (a factor 11 in H1, 30 in L1) is itself a result: the
99th percentile of a heavy-tailed statistic on 2,000 windows is poorly determined.

## 3. Recovered trials: baseline / multiscale A1 / single-scale 32 s (n per cell)

`*` = Holm-significant difference between baseline and A1 (96 cells, 0.05).

**H1**

| morphology (n) | SNR 8 | 12 | 16 | 24 | 32 | 48 |
|---|---|---|---|---|---|---|
| Blip (100) | 0/0/0 | 0/12/0 * | 0/60/0 * | 0/100/0 * | 2/100/0 * | 68/100/4 * |
| NarrowChirp (100) | 0/0/0 | 0/1/0 | 0/43/0 * | 0/100/0 * | 0/100/29 * | 0/100/99 * |
| Whistle (100) | 0/1/0 | 0/1/0 | 0/1/0 | 0/54/0 * | 0/100/0 * | 0/100/2 * |
| ScatteredLight (100) | 0/0/0 | 0/1/0 | 0/2/0 | 0/68/6 * | 0/99/50 * | 3/100/84 * |
| NoiseBlob (100) | 0/0/0 | 0/0/0 | 0/0/0 | 0/0/0 | 0/0/0 | 0/0/0 |
| KoiFish (40) | 0/1/0 | 0/3/0 | 0/9/0 | 0/33/1 * | 0/40/3 * | 6/40/9 * |
| HarmonicComb (40) | 0/1/0 | 0/1/0 | 0/1/0 | 0/1/0 | 0/1/12 | 0/1/34 |
| WallOfLines (40) | 0/0/0 | 0/0/0 | 0/0/0 | 0/0/0 | 0/0/0 | 0/0/2 |

**L1**

| morphology (n) | SNR 8 | 12 | 16 | 24 | 32 | 48 |
|---|---|---|---|---|---|---|
| Blip (100) | 1/1/1 | 1/9/1 | 1/56/1 * | 1/99/1 * | 1/100/1 * | 1/100/1 * |
| NarrowChirp (100) | 1/1/1 | 1/3/1 | 1/30/1 * | 1/100/1 * | 1/100/29 * | 1/100/91 * |
| Whistle (100) | 1/1/1 | 1/1/1 | 1/2/1 | 1/47/1 * | 1/100/1 * | 1/100/1 * |
| ScatteredLight (100) | 1/1/1 | 1/2/1 | 1/4/1 | 1/34/2 * | 1/94/22 * | 1/100/40 * |
| NoiseBlob (100) | 1/1/1 | 1/1/1 | 1/1/1 | 1/1/1 | 1/1/1 | 1/1/1 |
| KoiFish (40) | 0/0/0 | 0/5/0 | 0/9/0 | 0/35/0 * | 0/40/2 * | 0/40/3 * |
| HarmonicComb (40) | 0/0/0 | 0/0/0 | 0/0/0 | 0/0/0 | 0/0/7 | 0/0/39 |
| WallOfLines (40) | 0/0/0 | 0/0/0 | 0/0/0 | 0/0/0 | 0/0/0 | 0/0/1 |

The constant "1" in the L1 primary rows is one host window that all three methods flag at every SNR and for NoiseBlob, where the
injection is invisible: the host, not the injection, is being detected.

Two cells narrowly miss the Holm threshold with 9 discordant trials out of 40, all for A1 (KoiFish at SNR 16 in both detectors,
unadjusted p = 0.0039, adjusted 0.24). They do not change any verdict.

## 4. Reading rule

| morphology | H1 | L1 |
|---|---|---|
| Blip, NarrowChirp, Whistle, ScatteredLight, KoiFish | DANTE_ADDS_SENSITIVITY | DANTE_ADDS_SENSITIVITY |
| NoiseBlob, HarmonicComb, WallOfLines | NOT_RESOLVED | NOT_RESOLVED |

## 5. Post-hoc descriptive checks (not pre-registered; `descriptive.py`)

**Which clean windows each method flags.**

| detector | baseline | A1 | single 32 s | baseline and A1 | baseline and single 32 s | A1 and single 32 s |
|---|---|---|---|---|---|---|
| H1 | 12 | 12 | 10 | 2 | 10 | 2 |
| L1 | 8 | 10 | 15 | 6 | 8 | 7 |

H1: the 12 windows flagged by the baseline have maximum energy 593, 1,118, 1,512, 1,583, 3,242, 3,340, 3,826, 7,350, 10,904,
138,664, 168,866 and 176,294. A1 flags the ones at 3,340 and 176,294 only. The other 10 windows flagged by A1 have maximum
energy 25 to 108, below the 99th percentile of the calibration distribution. L1: A1 flags 6 of the 8 baseline windows and misses the ones
at 12,609 and 745,267.

Reading: at a 1% rate per window, multiscale A1 does not respond to most loud transients that are present somewhere in its 32 s
window. Its recovery curve is an efficiency for transients at the window midpoint.

**Injected statistic against the same host without injection** (`descriptive_paired_energy.csv`). H1 Blip, median injected
maximum energy by SNR 8 / 12 / 16 / 24 / 32 / 48: 31.8 / 43.5 / 68.6 / 139.0 / 238.5 / 544.0, against a host median of 30.5.
Fraction of calibration windows at or above the injected median: 0.42 / 0.20 / 0.048 / 0.017 / 0.014 / 0.009.
NoiseBlob and WallOfLines do not move the statistic at any SNR (H1 NoiseBlob median 30.4 at SNR 48), which is consistent with
A1 recovering 0 of them: these injections may be invisible in this representation at the stated SNR, or the SNR bookkeeping for
4 s broadband waveforms does not translate into tile energy. Not investigated here.

## 6. Consequences

- The stored A1 result should be described as "efficiency for transients centred in the analysis window at a 1% rate per
  window". It does not transfer to a scan with 32 s stride. A scan that keeps this efficiency needs a stride no longer than the
  short scales, with the false-alarm budget recalculated for the larger number of evaluations.
- A fair test of representation against energy needs the baseline computed on the same centred crops with the same joint-null
  calibration. Not run: it changes what is compared, so it needs the author's approval.
- For the benchmark specification: a false-positive rate on real windows that are not vetted to be free of transients rewards a
  detector for ignoring real glitches and penalizes one that finds them. The reference population for the rate must be defined
  with this in mind (vetted quiet windows, or a rate per unit time with known transients accounted for).

## 7. Limits

- One baseline definition (maximum tile energy). Other simple statistics (number of tiles above a level, band-limited RMS) were
  not tried, to avoid choosing after seeing the data.
- Baseline threshold from 2,000 of the 5,000 calibration windows; DANTE thresholds from all 5,000.
- Trials at different SNR share hosts and waveforms; the 96 cells are not independent. Holm is valid under dependence.
- Single-scale DANTE here is the stored `baseline_32_recovered` endpoint of the A1 run, not the production chain.

## 8. Deviations from the protocol

- The run was restarted once to raise the worker count from 6 to 12 (IO-bound); an edit made during that restart broke one
  line and was fixed before any row was written by the new process. Completed rows were kept; the script is resumable.
- One calibration window failed on a network error from GWOSC. The row was moved to `retried_errors.jsonl` and recomputed;
  its hash then matched. No row was dropped.
- Section 5 was added after seeing the results.

## Files

In `scripts/diagnostics/injection_efficiency_baseline/`: `PROTOCOL.md`, `injeff.py`, `analyze.py`, `descriptive.py`, `summary.json`, `cells.csv`, `descriptive_paired_energy.csv`,
`descriptive_clean_overlap.json`, `calibration_sample_identities.json`, `retried_errors.jsonl`,
`baseline_values.jsonl.gz` (one row per window or trial), `trials_with_baseline.csv.gz`.
Inputs not in the repository: the A1 held-out ledgers (`cohort`, `trials`, `controls`, `joint_null`) and the short-scale
calibration cohort, read from the local cache `E:\dante_cache\dante_light`.
