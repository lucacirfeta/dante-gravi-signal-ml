"""Exploratory follow-up of the failed positive control E4 (after unblinding; not part of the protocol).

Usage: python explore_segments.py REPO OUT      (OUT holds scores.jsonl)
1. Public DATA-segment statistics of O4b by period: segment ends per live day, duty cycle, segment length.
2. Rates of flagged windows against the time to the end (and from the start) of the observing segment.
3. Stratum E2 split at the first NPRO replacement.
"""
import sys, json, bisect, numpy as np, pandas as pd
REPO, OUT = sys.argv[1:3]; D = REPO + "/scripts/diagnostics/o4b_a2"; C = json.load(open(REPO + "/config/dante_o4b_a2_4k_population_v1.json"))
seg = {(run, det): sorted((int(a), int(b)) for a, b in json.load(open(f"{D}/metadata_{run.lower()}/{det}_DATA.json"))["segments"]) for run in ("O4a", "O4b") for det in ("H1", "L1")}
periods = [("E1 start-Jul12", 1396796418, 1404864018), ("E1 Aug24-Sep13", 1408492818, 1410220818), ("E2a Sep13-Oct23 (first NPRO)", 1410220818, 1413676818),
           ("E2b Oct29-Nov22 (O3 spare)", 1414195218, 1416268818), ("E3 Nov22-Jan28", 1416268818, 1422118818)]
rows = []
for det in ("H1", "L1"):
    for name, a, b in periods:
        live = sum(min(e, b) - max(s, a) for s, e in seg[("O4b", det)] if e > a and s < b); ends = sum(a <= e < b for s, e in seg[("O4b", det)])
        L = np.array([e - s for s, e in seg[("O4b", det)] if a <= s < b], float)
        rows.append(dict(detector=det, period=name, days=round((b - a) / 86400, 1), live_days=round(live / 86400, 1), duty=round(live / (b - a), 3), segment_ends=ends,
                         ends_per_live_day=round(ends / (live / 86400), 2), median_segment_h=round(float(np.median(L)) / 3600, 2), frac_segments_under_1h=round(float((L < 3600).mean()), 2)))
pd.DataFrame(rows).to_csv(OUT + "/exploratory_segments_by_period.csv", index=False); pd.set_option("display.width", 250); print(pd.DataFrame(rows).to_string(index=False))
R = pd.DataFrame([json.loads(l) for l in open(OUT + "/scores.jsonl")])
def pos(run, det, g):
    ss = seg[(run, det)]; s, e = ss[bisect.bisect_right(ss, (g, 10**12)) - 1]; assert s <= g and g + 32 <= e; return e - (g + 32), g - s
te = [pos(r, d, int(g)) for r, d, g in zip(R.run, R.detector, R.gps_start)]; R["to_end"] = [x[0] for x in te]; R["from_start"] = [x[1] for x in te]
T99 = C["frozen_inputs"]["native_p99"]; R["native_p99"] = [s > T99[d] for s, d in zip(R.native_score, R.detector)]
for q in (99, 90):
    t = {d: float(np.percentile(R[(R.run == "O4a") & (R.detector == d)].peak, q)) for d in ("H1", "L1")}; R[f"peak_p{q}"] = [p > t[d] for p, d in zip(R.peak, R.detector)]
R["bin_end"] = pd.cut(R.to_end, [-1, 300, 1800, 10**9], labels=["<5 min to end", "5-30 min", ">30 min"]); R["bin_start"] = pd.cut(R.from_start, [-1, 1800, 10**9], labels=["first 30 min", "later"])
R["sub"] = np.where(R.stratum != "E2", R.stratum, np.where(R.gps_start < 1413676818, "E2a", np.where(R.gps_start >= 1414195218, "E2b", "E2swap")))
def tab(by):
    return R.groupby(["run", "detector"] + by, observed=True).agg(n=("native_p99", "size"), native_p99_n=("native_p99", "sum"), peak_p99_n=("peak_p99", "sum"), peak_p90_n=("peak_p90", "sum"),
                                                                   median_native=("native_score", "median"), median_peak=("peak", "median")).reset_index()
A = tab(["bin_end"]); A.to_csv(OUT + "/exploratory_rate_vs_time_to_segment_end.csv", index=False); print(A.to_string(index=False)); print(tab(["bin_start"]).to_string(index=False))
print(tab(["stratum", "bin_end"])[lambda x: (x.run == "O4b") & (x.detector == "H1")].to_string(index=False)); print(tab(["sub"])[lambda x: x.run == "O4b"].to_string(index=False))
