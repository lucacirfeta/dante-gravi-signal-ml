"""Pre-registered analysis of the matched-support comparison (see PROTOCOL.md).

Usage: python analyze_matched.py REPO CACHE OUT
Uses the repository's own A1 functions for the joint statistic and the block bootstrap.
"""
import sys, os, json, collections, numpy as np, pandas as pd
from scipy.stats import binomtest
REPO, CACHE, OUT = sys.argv[1:4]
sys.path.insert(0, REPO); os.chdir(REPO)
from src.pipeline_v3_multiscale.efficiency_v2_a1_runner import joint_surprise, ENDPOINT_LABELS
from src.pipeline_v3_multiscale.efficiency_v2_reference import raw_block_bootstrap_p99
SPEC = json.load(open(os.path.join(REPO, "config/dante_multiscale_efficiency_v2_a1.json")))["joint_null_calibration"]
BOOT = dict(n_resamples=int(SPEC["bootstrap_resamples"]), seed=int(SPEC["bootstrap_seed"]), confidence=float(SPEC["bootstrap_confidence"]), percentile=float(SPEC["percentile"]))
DETS = ("H1", "L1")
def rd(name): return [json.loads(l) for l in open(os.path.join(CACHE, name))]
def mcnemar(x, y):
    b, c = int((x & ~y).sum()), int((~x & y).sum())
    return b, c, (float(binomtest(min(b, c), b + c, 0.5).pvalue) if b + c else 1.0)
def holm(p):
    p = np.asarray(p, float); order = np.argsort(p); adj = np.empty(len(p)); run = 0.0
    for rank, i in enumerate(order): run = max(run, min(1.0, (len(p) - rank) * p[i])); adj[i] = run
    return adj
raw = [json.loads(l) for l in open(os.path.join(OUT, "baseline_endpoints.jsonl"))]
n_err = sum(bool(r["error"]) for r in raw); good = {}
for r in raw:
    if not r["error"]: good[(r["kind"], r["identity"], r["trial_id"])] = r
B = list(good.values()); kinds = collections.Counter(r["kind"] for r in B)
gate = {k: dict(true=sum(r[k] is True for r in B), false=sum(r[k] is False for r in B)) for k in ("raw_ok", "unit_ok", "scaled_ok", "injected_ok")}
chk = [abs(r["e"]["primary_32"] - r["e32_prev"]) / r["e32_prev"] for r in B if r["e32_recomputed"] and r["e32_prev"] is not None]
gate["primary_32_recomputed_and_compared"] = len(chk); gate["primary_32_max_relative_difference"] = float(max(chk)) if chk else None
gate["primary_32_reused"] = sum(r["e32_recomputed"] is False for r in B); gate["rows"] = dict(kinds); gate["error_rows_superseded_or_open"] = n_err
complete = (kinds["calib"] == 10000 and kinds["cohort"] == 2280 and kinds["trial"] == 7440 and all(gate[k]["false"] == 0 for k in ("raw_ok", "unit_ok", "scaled_ok", "injected_ok"))
            and gate["raw_ok"]["true"] == 19720 and gate["injected_ok"]["true"] == 7440 and len(chk) > 0 and max(chk) <= 1e-6 and all(np.isfinite(list(r["e"].values())).all() for r in B))
print("gate", json.dumps(gate)); print("COMPLETE_AND_GATE_PASS", complete)
if not complete: sys.exit("gate not passed: analysis stopped")
block = {j["identity_digest"]: j["raw_source_sha256"] for j in rd("joint_null.jsonl")}
cal = {d: [r for r in B if r["kind"] == "calib" and r["detector"] == d] for d in DETS}; lookup, thr, thr32, caljoint = {}, {}, {}, {}
for d in DETS:
    lookup[d] = {ep: np.sort(np.asarray([r["e"][ep] for r in cal[d]], float)) for ep in ENDPOINT_LABELS}
    caljoint[d] = np.asarray([joint_surprise(r["e"], lookup[d], heldout=False)[0] for r in cal[d]]); labels = [block[r["identity"]] for r in cal[d]]
    thr[d] = raw_block_bootstrap_p99(caljoint[d], labels, **BOOT); thr32[d] = raw_block_bootstrap_p99([r["e"]["primary_32"] for r in cal[d]], labels, **BOOT)
    thr[d]["calibration_fraction_above_point"] = float((caljoint[d] > thr[d]["point_p99"]).mean())
    thr[d]["endpoint_quantiles_50_99"] = {ep: [float(np.percentile(lookup[d][ep], q)) for q in (50, 99)] for ep in ENDPOINT_LABELS}
def score(r):
    s, p = joint_surprise(r["e"], lookup[r["detector"]], heldout=True)
    return dict(joint=s, driver=min(p, key=p.get), **{"p_" + ep: p[ep] for ep in ENDPOINT_LABELS}, **{"e_" + ep: r["e"][ep] for ep in ENDPOINT_LABELS})
def dante(rec):
    e = rec["endpoint"]; p = e["tail_probability_by_endpoint"]
    return dict(a1=bool(e["a1_recovered"]), s32=bool(e["baseline_32_recovered"]), dante_joint=float(e["joint_surprise"]), dante_driver=min(p, key=p.get))
C = pd.DataFrame([dict(identity=r["identity"], detector=r["detector"], **score(r)) for r in B if r["kind"] == "cohort"])
C = C.merge(pd.DataFrame([dict(identity=c["identity_digest"], **dante(c)) for c in rd("controls.jsonl")]), on="identity", validate="one_to_one")
T = pd.DataFrame([dict(trial_id=r["trial_id"], **score(r)) for r in B if r["kind"] == "trial"])
T = pd.DataFrame([dict(trial_id=t["trial_id"], detector=t["detector"], morphology=t["morphology"], snr=int(t["target_snr"]), **dante(t)) for t in rd("trials.jsonl")]).merge(T, on="trial_id", validate="one_to_one")
assert len(C) == 2280 and len(T) == 7440
def decide(df, t): return np.array([j > t[d] for j, d in zip(df.joint, df.detector)])
point = {d: thr[d]["point_p99"] for d in DETS}
C["base"] = decide(C, point); T["base"] = decide(T, point)
C["base32"] = [e > thr32[d]["point_p99"] for e, d in zip(C.e_primary_32, C.detector)]; T["base32"] = [e > thr32[d]["point_p99"] for e, d in zip(T.e_primary_32, T.detector)]
rate = {}
for d in DETS:
    h = C[C.detector == d]; b, c, p = mcnemar(h.base, h.a1); b2, c2, p2 = mcnemar(h.base32, h.s32)
    rate[d] = dict(n=len(h), baseline_joint=int(h.base.sum()), a1=int(h.a1.sum()), both=int((h.base & h.a1).sum()), baseline_only=b, a1_only=c, mcnemar_p=p,
                   baseline_32=int(h.base32.sum()), single32=int(h.s32.sum()), both_32=int((h.base32 & h.s32).sum()), mcnemar_p_32=p2,
                   primary32_energy_of_a1_flagged=np.round(np.sort(h.e_primary_32[h.a1]), 0).tolist(), primary32_energy_of_baseline_flagged=np.round(np.sort(h.e_primary_32[h.base]), 0).tolist(),
                   driver_of_baseline_flagged=dict(collections.Counter(h.driver[h.base])), driver_of_a1_flagged=dict(collections.Counter(h.dante_driver[h.a1])))
def cells(df, x, y, name_x, name_y):
    out = []
    for (d, m, s), g in df.groupby(["detector", "morphology", "snr"]):
        b, c, p = mcnemar(g[x], g[y]); out.append(dict(detector=d, morphology=m, snr=s, n=len(g), **{name_x: int(g[x].sum()), name_y: int(g[y].sum())}, x_only=b, y_only=c, p=p))
    K = pd.DataFrame(out); K["p_holm"] = holm(K.p); K["sig"] = np.where(K.p_holm < 0.05, np.where(K.x_only > K.y_only, name_x.upper(), name_y.upper()), ""); return K
def verdicts(K, name_x, name_y):
    out = {}
    for (d, m), g in K.groupby(["detector", "morphology"]):
        x, y = (g.sig == name_x.upper()).any(), (g.sig == name_y.upper()).any()
        out[f"{d}|{m}"] = "DANTE_ADDS_SENSITIVITY" if (y and not x) else "BASELINE_DOMINATES" if (x and not y) else "NOT_RESOLVED"
    return out
K = cells(T, "base", "a1", "baseline", "a1"); V = verdicts(K, "baseline", "a1")
K32 = cells(T, "base32", "s32", "baseline", "a1").rename(columns={"baseline": "baseline_32", "a1": "single32", "x_only": "baseline_only", "y_only": "single32_only"})
K32["sig"] = K32.sig.replace({"BASELINE": "BASELINE_32", "A1": "SINGLE32"})
robust = {}
for tag, key in (("lower", "ci_lower"), ("upper", "ci_upper")):
    t = {d: thr[d][key] for d in DETS}; Tr = T.assign(base=decide(T, t)); Kr = cells(Tr, "base", "a1", "baseline", "a1")
    robust[tag] = dict(threshold=t, clean_flagged={d: int(decide(C[C.detector == d], t).sum()) for d in DETS}, verdicts=verdicts(Kr, "baseline", "a1"), baseline_recovered_total=int(Tr.base.sum()))
stable = {k: (V[k] if robust["lower"]["verdicts"][k] == robust["upper"]["verdicts"][k] == V[k] else "UNSTABLE") for k in V}
matched = None
if any(rate[d]["mcnemar_p"] < 0.05 for d in DETS):
    t = {}
    for d in DETS:
        j = np.sort(C.joint[C.detector == d].to_numpy())[::-1]; k = rate[d]["a1"]; t[d] = float(j[k]) if rate[d]["mcnemar_p"] < 0.05 else point[d]
    Tm = T.assign(base=decide(T, t)); Km = cells(Tm, "base", "a1", "baseline", "a1"); Km.to_csv(os.path.join(OUT, "cells_matched_rate.csv"), index=False)
    matched = dict(threshold=t, clean_flagged={d: int(decide(C[C.detector == d], t).sum()) for d in DETS}, verdicts=verdicts(Km, "baseline", "a1"), baseline_recovered_total=int(Tm.base.sum()))
K = K.rename(columns={"x_only": "baseline_only", "y_only": "a1_only"})
K.to_csv(os.path.join(OUT, "cells.csv"), index=False); K32.to_csv(os.path.join(OUT, "cells_32.csv"), index=False)
T.to_csv(os.path.join(OUT, "trials_matched.csv"), index=False); C.to_csv(os.path.join(OUT, "clean_matched.csv"), index=False)
drivers = {f"{d}|{m}": dict(baseline=dict(collections.Counter(g.driver[g.base])), a1=dict(collections.Counter(g.dante_driver[g.a1]))) for (d, m), g in T.groupby(["detector", "morphology"])}
S = dict(gate=gate, complete_and_gate_pass=bool(complete), bootstrap=BOOT, joint_threshold=thr, primary32_threshold=thr32, clean_rate=rate, reading_rule=V, reading_rule_stable_over_threshold_interval=stable,
         robustness_threshold_interval=robust, robustness_matched_rate=matched, significant_cells=dict(collections.Counter(K.sig)), significant_cells_32=dict(collections.Counter(K32.sig)),
         totals=dict(trials=len(T), baseline=int(T.base.sum()), a1=int(T.a1.sum()), baseline_32=int(T.base32.sum()), single32=int(T.s32.sum()), baseline_only=int((T.base & ~T.a1).sum()), a1_only=int((~T.base & T.a1).sum())),
         driver_endpoint_of_recovered_trials=drivers)
json.dump(S, open(os.path.join(OUT, "summary.json"), "w"), indent=1)
print(json.dumps({k: S[k] for k in ("joint_threshold", "primary32_threshold", "clean_rate", "reading_rule", "reading_rule_stable_over_threshold_interval", "robustness_matched_rate", "significant_cells", "significant_cells_32", "totals")}, indent=1))
print({k: dict(clean=v["clean_flagged"], total=v["baseline_recovered_total"]) for k, v in robust.items()})
pd.set_option("display.width", 250)
for d in DETS:
    k = K[K.detector == d].assign(cell=lambda x: x.baseline.astype(str) + "/" + x.a1.astype(str) + np.where(x.sig != "", "*", ""))
    print(d, "joint: baseline / A1   (* Holm-significant)"); print(k.pivot(index="morphology", columns="snr", values="cell").assign(n=k.groupby("morphology").n.first()).to_string())
    k = K32[K32.detector == d].assign(cell=lambda x: x.baseline_32.astype(str) + "/" + x.single32.astype(str) + np.where(x.sig != "", "*", ""))
    print(d, "32 s only: baseline / single-scale DANTE"); print(k.pivot(index="morphology", columns="snr", values="cell").to_string())
