# Injection efficiency: excess-power baseline vs DANTE on the held-out A1 trials

Written 2026-12-06 before any baseline value on these windows was computed. Design approved by the author in chat ("procedi").
Diagnostic only: no pipeline code, config or threshold is changed. DANTE outcomes are read from the stored A1 held-out run, not recomputed.

## Data
- The 7,440 stored held-out trials (2 detectors x [100 primary rows x 5 morphologies + 40 secondary rows x 3 morphologies] x 6 target SNR)
  and their 2,280 clean cohort windows (per detector: 1,000 background, 100 + 40 injection hosts).
- Injections are regenerated with the repository generator from the stored seed and stored unit SNR on public GWOSC O4a 4 kHz strain.
- Gate: raw-context, unit-waveform, scaled-waveform and injected-context SHA-256 must equal the stored values. Any mismatch stops the run.

## Baseline
Maximum normalized Q-tile energy on the whitened 32 s window (same definition as `scripts/diagnostics/baseline_o4a`).

## Threshold
Per detector, the 99th percentile (nominal false-positive rate 0.01, as in the A1 contract) of the baseline on 2,000 windows drawn
(seed 20261206) from the 5,000 short-scale calibration windows used for the DANTE joint null. Realized rate measured on the 1,140
held-out clean windows per detector and compared with the stored DANTE decisions on the same windows (exact McNemar).

## Endpoints
- Recovery: injected statistic above threshold (same definition as the stored DANTE endpoints `a1_recovered`, `baseline_32_recovered`).
- Primary: per cell (detector x morphology x SNR, 96 cells), exact McNemar test of baseline vs multiscale A1 on the paired trials,
  Holm-adjusted over the 96 cells at 0.05. Single-scale DANTE reported descriptively.

## Reading rule (fixed in advance, per detector and morphology)
- DANTE_ADDS_SENSITIVITY: A1 significantly better in at least one SNR cell and significantly worse in none.
- BASELINE_DOMINATES: baseline significantly better in at least one SNR cell and significantly worse in none.
- NOT_RESOLVED: otherwise.
