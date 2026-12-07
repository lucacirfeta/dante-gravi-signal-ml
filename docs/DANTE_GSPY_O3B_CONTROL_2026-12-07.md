# Gravity Spy O3b positive control (2026-12-07)

Contract `config/dante_gspy_o3b_control_v1.json`, protocol and full report in `scripts/diagnostics/gspy_o3b_control/`
(`PROTOCOL.md`, `REPORT.md`, `summary.json`, `scores.jsonl.gz`). Frozen before any O3b strain was read; approved by the author
(PR #23); analysis code unchanged since the freeze.

- 14,378 windows of 32 s (H1, L1, GWOSC O3b 4 kHz), 0 errors; frozen O4a native index, nothing fitted on O3b except the
  per-method threshold (99th percentile of catalogue-quiet windows).
- **Control valid**: `Extremely_Loud` (SNR >= 100) recall 1.00 for the native score and for the three energy statistics, both
  detectors.
- **Peak energy at least as good as the native score** in every class with enough power, both detectors; stable in H1.
  Example, H1 Blip at SNR 30-100: native 0.40, peak 0.97.
- Native score against integrated energies (top-k, mean): mixed; better in L1 Tomte, worse in H1 scattering at low SNR.
- **One exception, not stable**: L1 Whistle at SNR 7.5-10 (n = 52), native 0.27 against 0.02-0.06; opposite sign in H1 against
  peak; AUC favours energy. A lead for the centred multiscale arm, not a result.
- Fraction of catalogued glitches seen by the native score and by no energy statistic: at most 0.05 in 49 of 50 cells.
- Limit: positives are Omicron triggers, so the selection favours energy, and peak energy most of all.
