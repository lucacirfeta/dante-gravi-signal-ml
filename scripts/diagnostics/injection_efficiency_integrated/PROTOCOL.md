# Injection efficiency at matched support: integrated-energy baselines vs DANTE multiscale A1

Written 2026-12-06 before any integrated-energy value was computed. Approved by the author in chat ("chiudiamo prima").
Closes the limit stated in the matched-support comparison (`../injection_efficiency_matched/`), which tested only the peak
of the energy map. Diagnostic only: no pipeline code, config or threshold is changed. DANTE outcomes are read from the
stored A1 run.

## Question
At matched support, calibration and decision rule, does the DINOv2 patch-novelty score still recover more NarrowChirp,
Whistle and ScatteredLight injections when the energy baseline integrates over the time-frequency plane instead of taking
its peak?

## Baseline statistics
For each A1 endpoint, the energy map is the one the DANTE image is rendered from (same gwpy call, resized to the image shape
with the same `zoom` call, before the min-max normalization). The map is resized to the encoder input size and averaged over
the encoder's patch grid, giving one mean energy per patch (grid and sizes read from `config/dante_multiscale_efficiency_v2.json`:
image shape, encoder input size, patch tokens per image). Two statistics, no free parameter chosen here:
- `topk`: mean of the k largest patch energies, with k = the `top_k` of the DANTE patch-novelty score in the same config.
  It is the DANTE aggregator applied to patch energy instead of patch novelty.
- `mean`: mean of all patch energies, i.e. the total energy of the map (excess power over the whole crop and band).
The peak statistic of the previous comparison is recomputed only as a gate.

## Data, calibration, decision rule
Identical to the matched-support comparison: 5,000 calibration windows per detector, 2,280 held-out clean windows, 7,440
trials; per-endpoint empirical tail probability, joint statistic and 99th-percentile threshold with the repository
functions and the contract parameters; recovered = statistic > threshold.

## Gates (any failure stops the analysis)
Raw-context SHA-256 for every window; unit, scaled and injected SHA-256 for every trial; the recomputed peak of every
endpoint of every row must equal the value stored by the matched-support comparison (relative difference <= 1e-6).

## Endpoints, separately for `topk` and `mean`
- Rate check on the 1,140 held-out clean windows per detector vs stored A1 (exact McNemar).
- Primary: per cell (detector x morphology x SNR, 96 cells), exact McNemar baseline vs A1, Holm over the 96 cells at 0.05.
- Reading rule per detector and morphology, as before: DANTE_ADDS_SENSITIVITY / BASELINE_DOMINATES / NOT_RESOLVED.
- Robustness as before: threshold at both bounds of its bootstrap interval; matched-rate repetition if the rate check
  gives p < 0.05, and in that case the matched-rate verdicts are the ones reported first.

## Combined label (fixed in advance), per detector and morphology, over the three energy statistics (peak, topk, mean)
- DANTE_ADDS_OVER_ENERGY: DANTE_ADDS_SENSITIVITY against all three.
- ENERGY_AT_LEAST_AS_GOOD: BASELINE_DOMINATES for at least one of the three.
- NOT_SHOWN: otherwise.
Choosing the best of three baselines per morphology favours the baselines; the label is therefore conservative for DANTE.

## Stopping rule
This is the last baseline variant run on these trials for the paper. The patch-energy grids are stored so that any further
statistic is a post-processing step, to be labelled exploratory.

## Descriptive
Recovered totals and overlaps between the three baselines and A1; which endpoint drives a recovery.
