# Benchmark paper, draft v0 (started 2026-12-08)

Working title: *A validation protocol for unsupervised transient-noise detectors on public LIGO data, and a negative result for
foundation-model embeddings.* Target: Physical Review D, regular article, subscription route (no publication charge; the text stays
open on arXiv). Second choice: Classical and Quantum Gravity.

- `tools/make_figures.py`: all figures, from the committed summaries and scores only.
- `figures/`: `fig_recall_32s.png`, `fig_recall_centred.png`, `fig_peak_vs_omicron.png`.
- `sections/results.tex`: first draft of the Results section. Every number is copied from a report in `scripts/diagnostics/*/REPORT.md`
  or `docs/`; none has yet been checked by a claims script (to do before submission, as for v6).

To do: Methods, Introduction, Discussion; protocol schematic; injection and threshold-transfer figures; claims checker; release package.

Required by the journal, to prepare: data availability statement (public GWOSC strain, Gravity Spy catalogue on Zenodo, window lists,
per-window scores and code in this repository and a Zenodo archive); disclosure of the use of AI tools, which were used throughout
this work for code, analysis and drafting (APS policy on appropriate use of AI tools: read it before writing the statement).
