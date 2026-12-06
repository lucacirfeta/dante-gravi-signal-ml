import sys, os, json, numpy as np, pandas as pd
from scipy.stats import binomtest
OUT, CACHE = sys.argv[1:3]
def rd(name): return [json.loads(l) for l in open(os.path.join(CACHE, name))]
B = pd.read_json(os.path.join(OUT, "baseline_values.jsonl"), lines=True).drop_duplicates(["kind", "identity", "trial_id"])
gate = {k: dict(true=int((B[k] == True).sum()), false=int((B[k] == False).sum())) for k in ("raw_ok", "unit_ok", "scaled_ok", "injected_ok")}
gate["errors"] = int((B.error != "").sum()); gate["rows"] = B.kind.value_counts().to_dict(); print("gate", gate)
complete = gate["rows"].get("trial", 0) == 7440 and gate["rows"].get("cohort", 0) == 2280 and gate["rows"].get("calib", 0) == 4000 and gate["errors"] == 0 and all(gate[k]["false"] == 0 for k in ("raw_ok", "unit_ok", "scaled_ok", "injected_ok"))
print("COMPLETE_AND_GATE_PASS", complete)
cal = {c["identity_digest"]: c for c in rd("calib_cohort.jsonl")}; C = B[B.kind == "calib"].copy(); C["block"] = [cal[i]["raw_block"]["gps_start"] for i in C.identity]
rng = np.random.default_rng(20261206); thr = {}
for det in ("H1", "L1"):
    c = C[C.detector == det]; groups = [g.base_max.to_numpy() for _, g in c.groupby("block")]
    boot = [np.percentile(np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))]), 99) for _ in range(2000)]
    thr[det] = dict(p99=float(np.percentile(c.base_max, 99)), ci95=[float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))], n=int(len(c)), blocks=len(groups), median=float(c.base_max.median()))
ctrl = pd.DataFrame([dict(identity=c["identity_digest"], a1=bool(c["endpoint"]["a1_recovered"]), s32=bool(c["endpoint"]["baseline_32_recovered"])) for c in rd("controls.jsonl")])
H = B[B.kind == "cohort"].merge(ctrl, on="identity"); fpr = {}
for det in ("H1", "L1"):
    h = H[H.detector == det]; base = h.base_max > thr[det]["p99"]; b, c = int((base & ~h.a1).sum()), int((~base & h.a1).sum())
    fpr[det] = dict(n=int(len(h)), baseline=int(base.sum()), a1=int(h.a1.sum()), single32=int(h.s32.sum()), mcnemar_p_baseline_vs_a1=float(binomtest(min(b, c), b + c, 0.5).pvalue) if b + c else 1.0)
T = pd.DataFrame([dict(trial_id=t["trial_id"], detector=t["detector"], morphology=t["morphology"], snr=float(t["target_snr"]), role=t["role"], a1=bool(t["endpoint"]["a1_recovered"]), s32=bool(t["endpoint"]["baseline_32_recovered"])) for t in rd("trials.jsonl")])
T = T.merge(B[B.kind == "trial"][["trial_id", "base_max"]], on="trial_id", how="left"); T["base"] = [bm > thr[d]["p99"] for bm, d in zip(T.base_max, T.detector)]
T.to_csv(os.path.join(OUT, "trials_with_baseline.csv"), index=False); cells = []
for (det, m, s), g in T.groupby(["detector", "morphology", "snr"]):
    b, c = int((g.base & ~g.a1).sum()), int((~g.base & g.a1).sum())
    cells.append(dict(detector=det, morphology=m, snr=s, n=len(g), baseline=int(g.base.sum()), a1=int(g.a1.sum()), single32=int(g.s32.sum()), base_only=b, a1_only=c, p=float(binomtest(min(b, c), b + c, 0.5).pvalue) if b + c else 1.0))
K = pd.DataFrame(cells); order = np.argsort(K.p.to_numpy()); m = len(K); adj = np.empty(m); run = 0.0
for rank, i in enumerate(order): run = max(run, min(1.0, (m - rank) * K.p.iloc[i])); adj[i] = run
K["p_holm"] = adj; K["sig"] = np.where(K.p_holm < 0.05, np.where(K.base_only > K.a1_only, "BASELINE", "A1"), ""); K.to_csv(os.path.join(OUT, "cells.csv"), index=False)
rule = {}
for (det, mo), g in K.groupby(["detector", "morphology"]):
    a, b = (g.sig == "A1").any(), (g.sig == "BASELINE").any()
    rule[f"{det}|{mo}"] = "DANTE_ADDS_SENSITIVITY" if a and not b else ("BASELINE_DOMINATES" if b and not a else "NOT_RESOLVED")
S = dict(gate=gate, complete_and_gate_pass=bool(complete), thresholds=thr, clean_false_positives=fpr, reading_rule=rule, n_cells=m)
json.dump(S, open(os.path.join(OUT, "summary.json"), "w"), indent=1)
print(json.dumps(dict(thresholds=thr, clean_false_positives=fpr, reading_rule=rule), indent=1))
pd.set_option("display.width", 250)
for det in ("H1", "L1"):
    k = K[K.detector == det]; print(det, "recovered out of n: baseline / A1 / single32")
    print(k.assign(v=k.baseline.astype(str) + "/" + k.a1.astype(str) + "/" + k.single32.astype(str) + " (" + k.n.astype(str) + ")" + np.where(k.sig != "", "*", "")).pivot(index="morphology", columns="snr", values="v").to_string())
