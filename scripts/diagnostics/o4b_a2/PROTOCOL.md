# Arm A2 at 4096 Hz: does the frozen O4a native threshold transfer to O4b?

Written 2026-12-07. Frozen by the commit that adds this file, the contract `config/dante_o4b_a2_4k_population_v1.json` and
the two window lists, **before any O4b strain is read for this analysis**. Diagnostic: no pipeline code, config or threshold
is changed; nothing is fitted or re-calibrated.

## Changes with respect to the proposal shown to the author on 2026-12-06 (and why)
1. **Endpoint.** The proposal compared O4b with "the O4a primary selection rate". The primary selection uses per-session
   thresholds, which have no meaning outside their O4a sessions. The transferable frozen object is the corrected native index
   with its per-detector native P99. The endpoints below use the native score only.
2. **Matched O4a arm added.** The O4a native calibration cohort excludes windows within 96 s of every primary candidate and
   of every index-training window. Its 1% is therefore not the rate on unselected windows, and comparing a random O4b sample
   with "1%" would confound drift with selection. The same metadata-only sampler is applied to O4a (without the candidate
   guard) and the two samples are compared with each other.
3. **Shadow windows.** The 768 DANTE-Light "shadow v2" windows have stored dispositions, so files overlapping the shadow
   tuning interval and its three evaluation blocks are excluded. Files containing the windows scored in the decimation check
   are excluded too.
The O4b arm is run only after the author has approved this frozen contract. The O4a arm reads no O4b data and starts first.

## Populations
Exactly as in the contract: GWOSC 4 kHz strain, H1 and L1, DATA and CBC_CAT1, 32 s windows on a 32 s grid with the whole 40 s
context in one segment and one file; files assigned to evaluation or reserve by hash before any read.
- O4b: three strata declared in advance (E1, E2 = LHO input-laser glitch period reported in arXiv:2608.12193, E3), 60 files
  x 28 windows each per detector: 10,080 windows.
- O4a: one stratum, 180 files x 28 windows per detector: 10,080 windows; windows within 96 s of an index-training or
  native-calibration window (either detector) removed; primary candidates not removed.
Window lists: `windows_O4b.jsonl`, `windows_O4a.jsonl`; hashes and admissible-window counts in `windows_summary.json`.

## Computed per window
Native score (corrected O4a index, k from `config.yaml`), on the CPU chain; and three energy statistics on the 32 s energy
map behind the image: peak, mean of the k most energetic encoder patches, mean of all patches. The patch-energy grid is stored.

## Gates (any failure stops the analysis)
- Chain: 24 O4a native-calibration windows recomputed before the freeze: 24/24 image hashes and raw-context hashes equal to
  production, largest score difference 3.4e-07 (`validation_o4a.json`).
- The frozen native P99 equals the 99th percentile of the stored calibration scores.
- Window-list hashes equal `windows_summary.json`. Every listed window is either scored or explicitly excluded as non-finite;
  zero errors. A stratum with more than 2% non-finite exclusions is flagged.

## Definitions
Per detector. rate_A(t): fraction of O4a-arm windows with statistic above t. rate_B(t): the same on O4b, as the average of
the three strata weighted by their admissible-window counts (known before scoring). Intervals: bootstrap over 4096 s files
(within strata for O4b), 10,000 resamples, seed 20261207. No i.i.d. resampling anywhere.

## Endpoints
- **E0, within-run rate (descriptive).** rate_A at the frozen native P99, against the nominal 0.01.
- **E1, transfer of the operational threshold (confirmatory).** R = rate_B / rate_A at the frozen native P99, per detector.
  Verdict from the 97.5% interval (two detectors): `HOLDS` if the interval is inside [0.5, 2]; `DRIFT` if it is entirely
  outside; `NOT_RESOLVED` otherwise.
- **E2 (secondary).** As E1 at the 90th percentile of the stored O4a calibration scores, 95% interval.
- **E3, benchmark form, four methods (secondary).** For the native score and for each energy statistic: threshold = 99th
  (and 90th) percentile of the O4a arm; R = rate_B(threshold) / nominal, with the threshold re-estimated in every O4a
  resample; 95% interval, same labels.
- **E4, known glitch period (secondary).** Difference rate(E2) - rate(E1 and E3 together, weighted), per detector, for the
  native score at the frozen P99 and for each method at its O4a-arm P99 (and P90); 95% interval with the threshold fixed.
  Written prediction: H1 positive, L1 compatible with zero. Label per method: `CONFIRMED` (H1 interval above zero, L1 not),
  `NOT_SPECIFIC` (both above zero), `NOT_CONFIRMED` (H1 not above zero).
- **E5, score against energy (descriptive).** Spearman correlation of the native score with each energy statistic, per run
  and detector, with file-bootstrap interval; overlap of the windows above each method's own 99th percentile.

## What each outcome would mean
- E1 `HOLDS` in both detectors: the O4a-calibrated threshold can be used on O4b within a factor two in rate.
- E1 `DRIFT`: a threshold calibrated on O4a does not transfer; a per-run calibration is required (arm B).
- E0 far from 0.01: the calibrated rate applies to candidate-free background only, and must be reported as such.
- E4 `CONFIRMED` for energy and not for the native score, or the reverse: stated as found.

## Limits known in advance
CAT1 does not remove glitches: every rate includes real transients. A2 compares two runs: noise, calibration and population
change together, so a drift does not identify a cause. E2 boundaries come from a report published after the fact. H1
conclusions hold in the presence of continuous-wave hardware injections. The CPU chain differs from the production GPU
chain by at most a few 1e-07 in score.
