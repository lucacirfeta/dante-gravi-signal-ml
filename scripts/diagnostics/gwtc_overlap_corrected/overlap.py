import os, sys, json, glob, numpy as np, pandas as pd
REPO, OUT = sys.argv[1:3]; sys.path.insert(0, REPO); os.chdir(REPO)
from src.pipeline_v2_production import catalog_cross_match as ccm
ev = pd.read_csv("data/production/aggregated/catalog_cross_match_events_circular_shift_v2_idxq4-64_queryq4-64_o4a.csv")
hist = json.load(open("data/production/aggregated/catalog_cross_match_circular_shift_v2_idxq4-64_queryq4-64_o4a.json"))
bounds = tuple(hist["circular_shift_null"]["run_bounds_gps"]); print("events", len(ev), "bounds", bounds)
W = pd.read_csv("/mnt/user-data/uploads/dante-gravi-signal-ml/output/_claude_transfer/o4a_corrected_primary_scan_windows.csv.gz")
C = pd.read_json(glob.glob("/mnt/user-data/uploads/dante_light/o4a_corrected_native_classification_v1/*/native_classified_candidates.jsonl")[0], lines=True)[["detector", "gps_start", "native_class", "native_score"]]
print("windows", len(W), W.groupby("detector").is_candidate.agg(["size", "sum"]).to_dict(), "candidates", len(C))
ck = set(zip(C.detector, C.gps_start.astype(int))); wk = set(zip(W[W.is_candidate == 1].detector, W[W.is_candidate == 1].gps_start.astype(int)))
print("candidate identities equal to ledger is_candidate:", ck == wk, len(ck), len(wk))
step = W.sort_values(["detector", "gps_start"]).groupby("detector").gps_start.diff().dropna(); print("window spacing counts:", step.value_counts().head(4).to_dict())
cov = {d: ccm.merge_intervals([(float(g), float(g) + 32.0) for g in W[W.detector == d].gps_start]) for d in ("H1", "L1")}
cand = {d: ccm.merge_intervals([(float(g), float(g) + 32.0) for g in C[C.detector == d].gps_start]) for d in ("H1", "L1")}
print("coverage days:", {d: round(sum(b - a for a, b in cov[d]) / 86400, 2) for d in cov}, "merged intervals:", {d: len(cov[d]) for d in cov})
t = ev.gps.to_numpy(float); E = ccm._evaluate(t, cov, cand); obs = E["counts"]; print("observed", obs)
null, summ = ccm._circular_shift_null(t, cov, cand, run_bounds=bounds, observed_any=obs["overlap_any"], observed_both=obs["overlap_both"], n_shifts=10000, seed=42, minimum_shift_s=86400.0)
print(json.dumps({k: summ[k] for k in ("overlap_any", "overlap_both")}, indent=1))
rows = []
for d in ("H1", "L1"):
    w = W[W.detector == d].sort_values("gps_start"); g = w.gps_start.to_numpy(float); sc = w.primary_score.to_numpy(float); order = np.sort(sc)
    cd = C[C.detector == d]; cd = cd.set_index(cd.gps_start.astype(int))
    for name, gps, snr in zip(ev.name, ev.gps, ev.snr):
        i = np.searchsorted(g, gps, side="right") - 1
        if i < 0 or gps > g[i] + 32: continue
        k = int(g[i]); isc = k in cd.index
        rows.append(dict(event=name, gps=gps, snr=snr, detector=d, window_gps=k, primary_score=sc[i], primary_percentile=100 * np.searchsorted(order, sc[i], side="right") / len(order),
                         is_candidate=bool(isc), native_class=cd.loc[k, "native_class"] if isc else "", native_score=float(cd.loc[k, "native_score"]) if isc else np.nan))
R = pd.DataFrame(rows); R.to_csv(os.path.join(OUT, "event_windows.csv"), index=False); null.to_csv(os.path.join(OUT, "null_circular_shift.csv"), index=False)
S = dict(events=len(ev), observed=obs, null=summ, candidate_fraction_of_windows={d: float(W[W.detector == d].is_candidate.mean()) for d in ("H1", "L1")},
         covered_event_windows={d: int((R.detector == d).sum()) for d in ("H1", "L1")}, event_windows_that_are_candidates={d: int(R[R.detector == d].is_candidate.sum()) for d in ("H1", "L1")},
         primary_percentile_of_event_windows={d: {str(q): float(np.percentile(R[R.detector == d].primary_percentile, q)) for q in (25, 50, 75)} for d in ("H1", "L1")},
         coverage_days={d: sum(b - a for a, b in cov[d]) / 86400 for d in cov},
         historical_published=dict(observed=hist["observed"], overlap_any=hist["circular_shift_null"]["overlap_any"]))
json.dump(S, open(os.path.join(OUT, "summary.json"), "w"), indent=1)
print(json.dumps({k: S[k] for k in ("candidate_fraction_of_windows", "covered_event_windows", "event_windows_that_are_candidates", "primary_percentile_of_event_windows")}, indent=1))
pd.set_option("display.width", 250)
print(R[R.is_candidate].to_string(index=False)); print("Loudest events:"); print(R.sort_values("snr", ascending=False).head(10).to_string(index=False))
