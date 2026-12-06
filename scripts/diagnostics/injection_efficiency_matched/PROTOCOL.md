# Injection efficiency at matched support: energy baseline on the A1 endpoints vs DANTE multiscale A1

Written 2026-12-06 before any short-scale baseline value was computed. Approved by the author in chat ("Procedi") after the
first comparison (`../injection_efficiency_baseline/`) was found not to be like for like: its baseline spanned 32 s while the
A1 short endpoints are crops centred on the injection time.
Diagnostic only: no pipeline code, config or threshold is changed. DANTE outcomes are read from the stored A1 run.

## Question
With the same five images, the same calibration windows and the same joint decision rule as multiscale A1, does the DINOv2
patch-novelty score recover more injections than the maximum energy of the map the image is rendered from?

## Baseline statistic (one value per endpoint)
For each A1 endpoint (`primary_32`, `0.5`, `1`, `2`, `4`), the maximum of the Q-transform energy map from which the DANTE
image of that endpoint is rendered, before the per-image min-max normalization:
- `primary_32`: whitened 32 s window, discovery Q range;
- short endpoints: crop of the whitened 32 s window centred on its midpoint, conditional-multiscale Q range.
Scales, Q ranges and frequency range are read from `config/dante_multiscale_efficiency_v2.json`. Same gwpy call as
`generate_qtransform` (`logf=True, whiten=False`).
Known asymmetry, accepted: the baseline uses absolute energy, which the min-max images given to DANTE do not carry.

## Data
- Calibration: all 5,000 `short_scale_calibration` windows per detector, the population of the A1 joint null.
- Held-out: the 2,280 clean cohort windows and the 7,440 trials of the stored A1 run, regenerated as in the first comparison.
- Gates (any failure stops the analysis): raw-context SHA-256 for every window; unit, scaled and injected SHA-256 for every
  trial; the `primary_32` value must equal the value stored by the first comparison wherever both exist. `primary_32` values
  already stored by the first comparison are reused; a fixed subset (identity digest starting with `0`) is recomputed and
  must agree to within 1e-6 relative.

## Decision rule (identical to A1, using the repository functions)
Per detector: empirical upper-tail probability per endpoint against the calibration values, joint statistic = maximum
negative log10 tail probability (`joint_surprise`), threshold = point 99th percentile of the joint statistic on calibration
(`raw_block_bootstrap_p99` with the contract's percentile, resamples, seed and confidence), recovered = statistic > threshold.

## Endpoints
- Check of the rate: flagged held-out clean windows (1,140 per detector), baseline vs stored A1, exact McNemar.
- Primary: per cell (detector x morphology x SNR, 96 cells), exact McNemar on paired trials, joint baseline vs multiscale A1,
  Holm over the 96 cells at 0.05.
- Secondary, descriptive: `primary_32` baseline alone (99th percentile of the 5,000 calibration values) vs stored
  single-scale DANTE; which clean windows each method flags; per-endpoint tail probabilities.

## Reading rule (fixed in advance, per detector and morphology)
- DANTE_ADDS_SENSITIVITY: A1 significantly better in at least one SNR cell and significantly worse in none.
- BASELINE_DOMINATES: baseline significantly better in at least one SNR cell and significantly worse in none.
- NOT_RESOLVED: otherwise.

## Robustness (fixed in advance)
1. The primary analysis is repeated with the baseline threshold at the lower and at the upper bound of its bootstrap
   interval. A verdict is called stable only if it is the same at both bounds.
2. If the rate check gives p < 0.05, the primary analysis is also repeated with the baseline threshold moved to the value
   that flags the same number of held-out clean windows as A1, and the verdicts at that threshold are the ones reported first.

## What each outcome would mean
- Baseline equal or better: at 1% per window, the stored A1 efficiency is explained by energy in centred crops; the
  embedding is not shown to add sensitivity for these morphologies.
- A1 better: the patch-novelty score extracts information beyond the peak of the energy map on those morphologies.
