# Third benchmark entry: PCA reconstruction error on the stored energy grids

Written 2026-12-07. Frozen by the commit that adds this file, the contract `config/dante_pca_entry_v1.json` and `pca_entry.py`,
**before any PCA score is computed**. The script was run only on random stand-in grids to check that it executes. The
computation starts after the author has approved this contract. No strain is read: the inputs are the per-window scores and
patch-energy grids stored by the two O3b arms (`gspy_o3b_control`, `gspy_o3b_centred`).

## Why
With the DANTE scores and three hand-made energy statistics only, the benchmark has two families of methods. A reviewer will
ask for a learned conventional baseline, and an earlier preprint of this project (arXiv:2606.09933) states that conventional
unsupervised baselines fail in this regime without having tested one against energy. This entry is the simplest learned model:
a linear subspace fitted on quiet windows, scored by what it cannot reconstruct. **Descriptive: no confirmatory hypothesis.**

## Method (all values from the contract)
- Feature: logarithm of the 37 x 37 patch-energy grid (floor 1e-6), 1,369 values; standardised per feature on the training windows.
- Model: principal components of the training matrix, per detector (and per endpoint in the centred arm). Number of components:
  smallest k reaching 90% of the training variance, between 2 and 64. Score: mean squared residual after projection.
- Cross-fitting, 5 folds by 4096 s file: a training window is scored by the model fitted on the other four folds; every other
  window by the model fitted on all training windows. No window contributes to the model that scores it.
- Training windows: catalogue-quiet background windows (32 s arm); calibration quiet windows (centred arm).
- Decision: exactly as for the other methods of each arm. 32 s arm: 99th percentile of the quiet windows. Centred arm: per-endpoint
  tail probabilities, joint statistic, 99th percentile of the calibration windows, rate check on the held-out quiet windows; the
  point-threshold and the matched-rate tables are both written, and each detector is read first as in the arm's own report unless
  the rate check, with Holm over the five methods, now fails where it did not.

## Outputs
Recall per cell for the five methods (native or A1, peak, top-k, mean, PCA) with file-bootstrap intervals at fixed thresholds
(2,000 resamples); exact McNemar for native against PCA and for peak against PCA, Holm over the cells of an arm; per-class labels
`X_ABOVE_Y` / `NOT_RESOLVED`. Sensitivity: the same tables with k fixed at 8 and at 32, never used to choose.
The recalls of the four existing methods in the 32 s arm are recomputed with the same thresholds as in the arm's report; their
intervals differ slightly because here the thresholds are not re-estimated inside the bootstrap.

## Predictions written before the data
1. Extremely_Loud: PCA recall above 0.9 in both arms.
2. PCA at or below peak energy for short glitches (Blip, Tomte, Koi_Fish): the grid averages the map over encoder patches.
3. PCA at or above the native score for scattering in H1, where the energy statistics were far better than the DANTE scores.
4. No prediction for Whistle.

## Limits known in advance
1. The grids have the resolution of the encoder patches (37 x 37), not of the Q-transform map: a model on the full map could do better.
2. One linear model with one rule for k; a different learned baseline (autoencoder, density model) is not tested.
3. Models are fitted on 1,500 to 4,000 windows of 1,369 values.
4. Everything known in advance for the two arms still holds: Omicron selection, machine labels, O4a references for the DANTE scores.
