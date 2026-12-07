# Centred multiscale arm on catalogued Gravity Spy glitches, O3b reserve half

Written 2026-12-07. Frozen by the commit that adds this file, the contract `config/dante_gspy_o3b_centred_v1.json`, the
window lists, `centred.py` and `analyze_centred.py`, **before any strain of the O3b reserve half is read and before any O3b
score of this arm exists**. Design choices 1-3 below were approved by the author on 2026-12-07; the scoring starts only after
the author has approved this frozen contract. No pipeline code, config, index or threshold is changed.

## Why
The 32 s control (`../gspy_o3b_control/REPORT.md`) showed that, with the glitch wherever it falls in a 32 s window, the native
score adds almost nothing over the peak of the same map. One cell went the other way (L1 Whistle, SNR 7.5-10, n = 52), not
stable and not replicated in H1. The injection study had A1 above every energy statistic for injected Whistle and NarrowChirp.
This arm tests that single hypothesis on data never read: **Whistle, glitch at the centre, A1 joint statistic**.

## Design choices approved by the author
1. Target rule: the catalogued trigger is the loudest within 24 s on either side; weaker triggers of any class may be present
   (their number and the number of labels are recorded).
2. Scope: Whistle (confirmatory) plus `Extremely_Loud` (validity) and five descriptive classes.
3. Reserve files only. The Whistle cell that produced the lead is in the evaluation half and is not reused.

## What is fixed
- A1 as defined in `config/dante_multiscale_efficiency_v2_a1.json`: endpoints `primary_32`, `0.5`, `1`, `2`, `4`; per endpoint an
  empirical upper-tail probability against calibration scores; joint statistic = largest -log10 tail probability; threshold =
  99th percentile of the joint statistic on the calibration windows (`joint_surprise`, `raw_block_bootstrap_p99` of the repo,
  2,000 resamples of 4096 s files, seed 42).
- References: corrected O4a native index for `primary_32`; the eight O4a short-scale indices of 2026-09-15 (hashes in the
  contract, equal to `reference_summary.json`). **Nothing is fitted on O3b.**
- Energy comparators: the same joint construction with the peak, the top-k patch mean and the mean of the energy map of each
  endpoint (as in the matched-support and integrated injection comparisons).
- From O3b only the null of each method: 1,500 catalogue-quiet calibration windows per detector (150 files x 10) give the tail
  probabilities and the threshold; 750 held-out quiet windows (75 files x 10) check the rate.

## Gate passed before the freeze (O4a only)
`validation_o4a.json`: 24 windows of the A1 joint-null calibration recomputed with `centred.py`; 24/24 primary image hashes and
raw-context hashes equal; largest difference from the stored scores 4.8e-07 (32 s), 2.2e-07, 1.7e-07, 2.3e-07, 3.7e-07
(0.5, 1, 2, 4 s). The frozen A1 chain is reproduced on CPU.
Open provenance note: `config/dante_multiscale_efficiency_v2.json` records sha256 `9b84880c...` for the native index file, the
file in use has `6a24ba02...`; the scores agree to 5e-07 on these 24 windows. The reason for the different file hash has
not been identified.

## Windows (`make_windows.py`, `windows_summary.json`; catalogue and metadata only)
Catalogue, flags, exclusions, file roles and quiet definition as in the parent contract.
- Positives: window start = event_time - 16 s on the 1/4096 s grid, 40 s context in one segment and one file, confidence >= 0.9,
  target rule above; selected targets of one detector are at least 40 s apart.
  - **Whistle (confirmatory)**: up to 150 per cell, at most 5 per file. H1: 7.5-10 (150), 10-15 (75). L1: 7.5-10 (150), 10-15
    (150), 15-30 (150), 30-100 (136). The other H1 cells have fewer than 50 targets and are not evaluated.
  - `Extremely_Loud|100+` (validity): 60 per detector.
  - Descriptive, 60 per cell, at most 2 per file: Blip, Tomte, Koi_Fish, Scattered_Light, Fast_Scattering (14 cells in H1, 18 in L1).
- Totals: 4,500 background and 2,851 positive windows; 7,351 windows, five endpoints each.

## Gates on the run (any failure stops the analysis)
List hashes; every window scored or excluded as non-finite, zero errors; at least 100 windows computed on both machines with
equal image hashes and native-score differences below 1e-5.

## Endpoints
- **D0, validity.** `Extremely_Loud|100+`: recall with file-bootstrap interval; valid if the lower bound is at least 0.8.
  If no method is valid in a detector: stop and diagnose.
- **D1, rate check.** Fraction of held-out quiet windows above threshold, per method; one-sided exact binomial test against
  0.01, Holm over the four methods of a detector. If any adjusted p < 0.05 in a detector, that detector is read first at
  matched rate (threshold of every method = 99th percentile of its held-out joint statistic), and the point-threshold reading
  is given second.
- **D2, confirmatory.** Whistle cells (2 in H1, 4 in L1): exact McNemar, A1 against each energy joint statistic; Holm over the six
  cells, separately for the three statistics. Per detector: `DANTE_ADDS_SENSITIVITY` / `BASELINE_DOMINATES` / `NOT_RESOLVED`
  per statistic; combined `DANTE_ADDS_OVER_ENERGY` (adds against all three) / `ENERGY_AT_LEAST_AS_GOOD` (dominated by at least
  one) / `NOT_SHOWN`. Stability: repeated with the thresholds at the bounds of their bootstrap intervals (four combinations).
  **The hypothesis is confirmed only if the combined label is `DANTE_ADDS_OVER_ENERGY` and stable in L1; H1 is reported as
  replication with two cells.**
- **D3, descriptive.** Same table and labels for the other classes, Holm inside the descriptive family; never pooled across
  classes; labelled descriptive.
- **D4, descriptive.** Fraction recovered by A1 and by no energy statistic, and the reverse; which endpoint gives the largest
  surprise for the windows recovered by A1.

## Predictions written before the data
1. `Extremely_Loud`: recall above 0.9 for A1, peak and top-k.
2. Whistle, L1: A1 above all three energy statistics in at least one SNR cell (injections; lead of the 32 s control). Stated
   confidence: low to moderate. The lead had an AUC that favoured energy.
3. Blip, Tomte, Koi_Fish: peak energy at least as good as A1 (injections: peak 94-98% against 56-60% for blips).
4. Recovered Whistles driven by the 1-4 s crops, not by the 0.5 s crop or the 32 s map.

## What each outcome would mean
- Confirmed in L1 (and not contradicted in H1): a delimited positive result, narrowband sweeping transients at short scales,
  on real data and on a class named in advance. Whistles are reported as almost absent in O4, so the value is methodological.
- `ENERGY_AT_LEAST_AS_GOOD` or `NOT_SHOWN`: with the injections, arm A2 and the 32 s control, no real-data evidence remains that
  the DANTE scores add detection sensitivity over energy on catalogued glitches. The paper is then a benchmark with a negative
  result for this embedding, and says so.

## Limits known in advance
1. Positives are Omicron triggers: the selection favours energy, peak most of all.
2. Whistles start at high frequency and sweep thousands of hertz in a second or two; the data stop at 2048 Hz. The peak time of
   an Omicron cluster is the time of its loudest tile, which need not be the middle of the track.
3. The 32 s endpoint is part of the joint statistic, so other triggers in the window act on every method.
4. O4a references on O3b data: any change of the noise is absorbed only by the O3b null.
5. 1,500 calibration windows fix a 99th percentile with 15 windows above it: the threshold interval is wide, hence the stability
   requirement and the rate check.
6. Machine labels at confidence >= 0.9, not vetted by eye.
