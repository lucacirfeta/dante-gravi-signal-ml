# GWTC overlap on the corrected O4a catalogue

Written 2026-12-06 before the corrected overlap was computed. Re-execution of the published v6 analysis
(`src/pipeline_v2_production/catalog_cross_match.py`: `_evaluate`, `_circular_shift_null`) with three input changes only:
1. Candidates: corrected native classification (10,942 rows), windows [gps_start, gps_start+32] with no +4 s offset
   (corrected gps_start is the clean-window start).
2. Coverage: exact per-window ledger of the corrected primary scan (811,251 scored windows) instead of the raw-block proxy.
3. Events: the same 135 GWTC-4.0/4.1 events as the published ledger
   (`data/production/aggregated/catalog_cross_match_events_circular_shift_v2_idxq4-64_queryq4-64_o4a.csv`).
Null unchanged: 10,000 common-offset circular shifts, seed 42, minimum shift 86,400 s, run bounds from the published summary.
Primary endpoints unchanged: any-detector and both-detector overlap counts with empirical p (>= observed).
Descriptive only (not a test): per-event class/score, and the percentile of the primary score of the window containing each event.
