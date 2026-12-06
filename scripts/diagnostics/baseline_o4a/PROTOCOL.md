# Excess-power baseline vs DANTE scores on corrected O4a

Written 2026-12-06 before any baseline value was computed. Design approved by the author in chat the same day.
Diagnostic only: no pipeline code, config or threshold is changed.

## Question
Does the DANTE primary score carry information beyond how loud the loudest time-frequency tile is?

## Baseline
On the same whitened, band-passed 32 s window the pipeline uses (`whiten_context` pad 4 s, `extract_clean_subwindow`),
compute gwpy `q_transform` with the repository qrange/frange, logf=True, whiten=False (as in `generate_qtransform`),
before any image normalization. Primary baseline: maximum normalized tile energy. Secondary: mean of the top 1% of pixels.

## Sample (seed 20261206, numpy default_rng, per detector, from the exact ledger of 811,251 scored windows)
- R: 2,000 windows drawn without replacement from all scored windows.
- C: 1,000 windows drawn without replacement from the candidates not already in R.
Strain: public GWOSC O4a 4 kHz product.

## Measures (per detector)
1. Spearman rank correlation between primary score and baseline on R.
2. Overlap: fraction of C whose baseline exceeds b*, the (1 - f) quantile of the baseline on R, where f is the detector's
   candidate fraction in the ledger. Also reported: fraction of R windows above b* that are candidates.
3. Among C: Spearman between native score and baseline; AUC of the baseline for ROBUST vs BACKGROUND.
Intervals: 95% cluster bootstrap over 4096 s source files, 2,000 resamples.

## Reading rule (fixed in advance, per detector, on measures 1 and 2 with the primary baseline)
- rho > 0.9 and overlap > 0.80: the primary score is in practice an intensity measure.
- rho < 0.5 and overlap < 0.30: it carries different information.
- otherwise: report the numbers without a label.
