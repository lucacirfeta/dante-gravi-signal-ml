"""Post-hoc descriptive tables (NOT part of the pre-registered protocol).

Usage: python descriptive.py OUT CACHE
Reads baseline_values.jsonl, trials_with_baseline.csv, summary.json in OUT and controls.jsonl in CACHE.
Writes descriptive_paired_energy.csv and descriptive_clean_overlap.json in OUT.
"""
import sys, os, json, numpy as np, pandas as pd
OUT, CACHE = sys.argv[1:3]
rows = pd.DataFrame([json.loads(l) for l in open(os.path.join(OUT, "baseline_values.jsonl"))])
t = pd.read_csv(os.path.join(OUT, "trials_with_baseline.csv"))
S = json.load(open(os.path.join(OUT, "summary.json")))
cal, coh = rows[rows.kind == "calib"], rows[rows.kind == "cohort"]
q = [50, 90, 95, 97.5, 99, 99.5]
quant = {d: dict(zip(map(str, q), np.round(np.percentile(cal[cal.detector == d].base_max.values, q), 1).tolist())) for d in ("H1", "L1")}
print("calibration quantiles", json.dumps(quant))
# injected statistic against the statistic of the same host window without injection
tr = rows[rows.kind == "trial"].merge(t[["trial_id", "morphology", "snr", "a1", "s32", "base"]], on="trial_id")
tr = tr.join(coh.set_index(["detector", "identity"]).base_max.rename("host_max"), on=["detector", "identity"])
tr["ratio"] = tr.base_max / tr.host_max
calv = {d: np.sort(cal[cal.detector == d].base_max.values) for d in ("H1", "L1")}
out = []
for (d, m, s), g in tr.groupby(["detector", "morphology", "snr"]):
    med = g.base_max.median()
    out.append(dict(detector=d, morphology=m, snr=int(s), n=len(g), med_injected=round(med, 1), med_host=round(g.host_max.median(), 1),
                    frac_raised_10pct=round((g.ratio > 1.1).mean(), 2), frac_doubled=round((g.ratio > 2).mean(), 2),
                    cal_tail_at_median=round(float(1 - np.searchsorted(calv[d], med, side="left") / len(calv[d])), 3),
                    a1=int(g.a1.sum()), single32=int(g.s32.sum()), baseline=int(g.base.sum())))
pd.DataFrame(out).to_csv(os.path.join(OUT, "descriptive_paired_energy.csv"), index=False)
# which held-out clean windows each method flags
ctrl = pd.DataFrame([dict(identity=c["identity_digest"], a1=bool(c["endpoint"]["a1_recovered"]), s32=bool(c["endpoint"]["baseline_32_recovered"]))
                     for c in map(json.loads, open(os.path.join(CACHE, "controls.jsonl")))])
H = coh.merge(ctrl, on="identity"); ov = {"calibration_quantiles": quant}
for d in ("H1", "L1"):
    h = H[H.detector == d].copy(); h["base"] = h.base_max > S["thresholds"][d]["p99"]
    ov[d] = dict(n=len(h), baseline=int(h.base.sum()), a1=int(h.a1.sum()), single32=int(h.s32.sum()),
                 baseline_and_a1=int((h.base & h.a1).sum()), baseline_and_single32=int((h.base & h.s32).sum()), a1_and_single32=int((h.a1 & h.s32).sum()),
                 energy_of_a1_flagged=np.round(np.sort(h.base_max[h.a1].values), 0).tolist(),
                 energy_of_single32_flagged=np.round(np.sort(h.base_max[h.s32].values), 0).tolist(),
                 baseline_flagged=[dict(energy=round(e), a1=bool(a), single32=bool(s)) for e, a, s in sorted(zip(h.base_max[h.base], h.a1[h.base], h.s32[h.base]))])
    print(d, {k: v for k, v in ov[d].items() if not isinstance(v, list)})
json.dump(ov, open(os.path.join(OUT, "descriptive_clean_overlap.json"), "w"), indent=1)
