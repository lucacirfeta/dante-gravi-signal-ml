import sys, os, json, numpy as np, pandas as pd
from scipy.stats import spearmanr, rankdata
OUT, CACHE = sys.argv[1:3]
S = pd.read_csv(os.path.join(OUT, "sample.csv"))
B = pd.read_json(os.path.join(OUT, "baseline_values.jsonl"), lines=True).drop_duplicates(["detector", "gps_start"])
W = pd.read_csv(os.path.join(CACHE, "windows.csv.gz"), usecols=["detector", "is_candidate"])
C = pd.read_json(os.path.join(CACHE, "candidates.jsonl"), lines=True)[["detector", "gps_start", "native_class", "native_score"]]; C["gps_start"] = C.gps_start.astype(int)
D = S.merge(B, on=["detector", "gps_start"], how="left").merge(C, on=["detector", "gps_start"], how="left")
assert len(D) == 6000 and D.base_max.notna().sum() + (D.error.fillna("") != "").sum() >= 6000 - D.base_max.isna().sum()
n_missing = int(D.base_max.isna().sum()); print("rows", len(D), "without baseline", n_missing)
D["file"] = ((D.gps_start - 4) // 4096) * 4096; D.to_csv(os.path.join(OUT, "sample_with_baseline.csv"), index=False)
D = D[D.base_max.notna()].reset_index(drop=True)
def auc(x, y):  # P(x > y) with ties at 1/2
    r = rankdata(np.concatenate([x, y])); return float((r[:len(x)].sum() - len(x) * (len(x) + 1) / 2) / (len(x) * len(y)))
def stats(d, f, key):
    R, Cc = d[d.stratum == "R"], d[d.stratum == "C"]
    bstar = np.quantile(R[key], 1 - f); rb = Cc[Cc.native_class == "ROBUST"][key].to_numpy(); bg = Cc[Cc.native_class == "BACKGROUND"][key].to_numpy()
    return dict(rho=float(spearmanr(R.primary_score, R[key]).statistic), bstar=float(bstar), overlap=float((Cc[key] > bstar).mean()),
                rho_native=float(spearmanr(Cc.native_score, Cc[key]).statistic), auc_robust_vs_background=auc(rb, bg) if len(rb) and len(bg) else float("nan"))
out = {"rows_without_baseline": n_missing, "detectors": {}}; rng = np.random.default_rng(20261206)
for det in ("H1", "L1"):
    d = D[D.detector == det].reset_index(drop=True); f = float(W[W.detector == det].is_candidate.mean())
    groups = [g.index.to_numpy() for _, g in d.groupby("file")]; res = {"n_R": int((d.stratum == "R").sum()), "n_C": int((d.stratum == "C").sum()), "candidate_fraction": f, "n_files": len(groups)}
    for key in ("base_max", "base_top1"):
        pt = stats(d, f, key); boot = {k: [] for k in pt}
        for _ in range(2000):
            idx = np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))]); s = stats(d.iloc[idx], f, key)
            for k in pt: boot[k].append(s[k])
        res[key] = {k: dict(value=pt[k], ci95=[float(np.nanpercentile(boot[k], 2.5)), float(np.nanpercentile(boot[k], 97.5))]) for k in pt}
    R = d[d.stratum == "R"]; above = R[R.base_max > res["base_max"]["bstar"]["value"]]
    res["R_above_bstar"] = dict(n=int(len(above)), candidates=int(above.is_candidate.sum()))
    res["class_counts_C"] = d[d.stratum == "C"].native_class.value_counts().to_dict()
    rho, ov = res["base_max"]["rho"]["value"], res["base_max"]["overlap"]["value"]
    res["reading_rule"] = "INTENSITY" if rho > 0.9 and ov > 0.80 else ("DIFFERENT_INFORMATION" if rho < 0.5 and ov < 0.30 else "NO_LABEL")
    out["detectors"][det] = res
json.dump(out, open(os.path.join(OUT, "summary.json"), "w"), indent=1); print(json.dumps(out, indent=1))
