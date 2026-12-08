# Benchmark paper, draft v0 (started 2026-12-08)

Working title: *A validation protocol for unsupervised transient-noise detectors on public LIGO data, and a negative result for
foundation-model embeddings.* Target: Physical Review D, regular article, subscription route (no publication charge; the text stays
open on arXiv). Second choice: Classical and Quantum Gravity.

- `tools/make_figures.py`: all figures, from the committed summaries and scores only.
- `figures/`: `fig_recall_32s.png`, `fig_recall_centred.png`, `fig_peak_vs_omicron.png`.
- `sections/results.tex`: first draft of the Results section.
- `tools/check_results_numbers.py`: recomputes every number quoted in the Results from the committed summaries, cell tables and scores
  (131 checks, all passing on 2026-12-08). Run it after any change to the text or to the data.
- `sections/methods.tex`: first draft of Data, Statistics under test and Protocol.
- `sections/ai_use_disclosure.tex`: draft of the disclosure required by APS, with the items the author must make true before signing.

- `sections/introduction.tex`, `sections/discussion.tex`, `sections/release.tex`: first drafts (2026-12-08). The Discussion quotes no number
  that is not in the Results. Items marked `TODO(author)` need the author.
- `main.tex`, `references.bib`: REVTeX 4.2 main file and bibliography; 32 entries, each resolved at Crossref or arXiv on 2026-12-08
  (one, Holm 1979, has no DOI and is marked UNVERIFIED). Build: `pdflatex main && bibtex main && pdflatex main && pdflatex main`.

- Added 2026-12-08: `figures/fig_protocol.png`, `fig_injection_scale.png`, `fig_threshold_transfer.png`; exploratory Sec. V.F on the
  amplitude scale of the injections and the extent of the transient; the checker now has 131 checks.

- Release: `BENCHMARK_RELEASE.md` at the repository root and `scripts/diagnostics/benchmark_entry/evaluate_entry.py` (entry tool,
  validated by reproducing the committed summaries from the committed DANTE scores).

To do: Zenodo record and its DOI in the text; acknowledgments and data availability statement.

Required by the journal, to prepare: data availability statement (public GWOSC strain, Gravity Spy catalogue on Zenodo, window lists,
per-window scores and code in this repository and a Zenodo archive); disclosure of the use of AI tools, which were used throughout
this work for code, analysis and drafting (APS policy on appropriate use of AI tools: read it before writing the statement).
