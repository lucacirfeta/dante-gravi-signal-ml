# Decimation check: GWOSC 4 kHz product vs clean decimation of the 16 kHz product (O4b)

Written 2026-12-05 before any data was read. Diagnostic only: no pipeline code, config or threshold is changed.

## Question
The DANTE chain reads the GWOSC 4096 Hz product, whitens, band-passes 20-2000 Hz and builds Q images whose
effective frequency axis is 20-1291 Hz. GWOSC warns that its 4096 Hz product is corrupted near Nyquist
(use 16 kHz above ~1700 Hz). Does that corruption change the images / DINOv2 patch embeddings below 1291 Hz?

## Data (fixed in advance)
- Run O4b, detectors H1 and L1, public GWOSC R1 files, both sample rates.
- Three epochs: first 4096 s file at or after 2024-08-15, 2024-10-15, 2025-01-15 12:00 UTC (GPS 1407758418,
  1413028818, 1420977618) for which both products exist and DQ bit CBC_CAT1 is set over offsets 500-2700 s.
- Five 32 s windows per file at offsets 512, 1024, 1536, 2048, 2560 s -> 30 windows.

## Arms
- A: GWOSC 4 kHz product -> repo preprocessing (whiten_context pad 4 s, bandpass, generate_qtransform, cividis).
- B: GWOSC 16 kHz product decimated x4 with a zero-phase Kaiser FIR (1025 taps, beta 12, -6 dB at 1950 Hz:
  flat to ~1890 Hz, >100 dB down above ~2010 Hz) -> same preprocessing.
- B2: same 16 kHz data decimated with gwpy TimeSeries.resample(4096) (decimator-choice floor).
- N (yardstick): arm A on the window 64 s later in the same file (independent noise realization).

## Metrics
- Image: mean absolute difference of the normalized 256x256 spectrogram.
- Embedding: cosine distance between L2-normalized DINOv2 ViT-S/14-reg patch tokens (1369 per image, 518 px
  input), same patch position. Weights: timm/vit_small_patch14_reg4_dinov2.lvd142m from the Hugging Face hub
  (the published checkpoint; not the hash-verified local copy used in production).
- R_emb = median over windows of [median over patches d(A,B)] / median over windows of [median over patches d(A,N)].
- R_worst = max over windows of [P99 over patches d(A,B)] / the same denominator.

## Decision rule (fixed in advance, per detector)
- NEGLIGIBLE: R_emb < 0.01 and R_worst < 0.05.
- SMALL: otherwise, if R_emb < 0.1 -> needs a score-level check with the VQ index (not in the repository).
- NOT NEGLIGIBLE: R_emb >= 0.1.
The VQ index and thresholds are not available here, so no statement about MIL scores or dispositions is made.

## Addendum: score-level check (written 2026-12-05 before any score was computed)

Inputs staged from the author's machine: corrected O4a native index (K=1216, detector-aware v1), its thresholds
(P99 and block-bootstrap CI per detector) and the corrected candidate table. k from `config.yaml` patch_novelty.k_baseline.

1. Validation of this CPU chain (timm/HF weights) against production: the first three single-source candidates per
   detector in table order are re-fetched from the public GWOSC O4a 4 kHz product and re-scored; report |score - native_score|.
   The chain counts as validated for this purpose if all six differ by < 1e-3.
2. O4b windows (same 30): MIL score for arms A, B, B2, N against the O4a index.
   NEGLIGIBLE if max |sA - sB| < 1e-3 and no window changes side of tau_lo, P99 or tau_hi between A and B;
   otherwise report as an effect. Yardsticks recorded in the repository for the same score: numerical repeatability
   2.7e-7, median between-noise-realization difference 2.03e-2.
The O4b windows are scored against an O4a reference only to measure A-B differences; no O4b disposition is claimed.
