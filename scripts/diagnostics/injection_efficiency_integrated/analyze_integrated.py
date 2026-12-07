"""Pre-registered analysis of the integrated-energy baselines (see PROTOCOL.md).

Usage: python analyze_integrated.py REPO CACHE OUT MATCHED
  MATCHED = folder of the matched-support comparison (baseline_endpoints.jsonl for the peak gate, summary.json for the peak verdicts)
Uses the repository's own A1 functions for the joint statistic and the block bootstrap.
"""
import sys, os, json, collections, numpy as np, pandas as pd
from scipy.stats import binomtest
REPO, CACHE, OUT, MATCHED = sys.argv[1:5]
sys.path.insert(0, REPO); os.chdir(REPO)
from src.pipeline_v3_multiscale.efficiency_v2_a1_runner import joint_surprise, ENDPOINT_LABELS
from src.pipeline_v3_multiscale.efficiency_v2_reference import raw_block_bootstrap_p99
SPEC = json.load(open(os.path.join(REPO, "config/dante_multiscale_efficiency_v2_a1.json")))["joint_null_calibration"]
BOOT = dict(n_resamples=int(SPEC["bootstrap_resamples"]), seed=int(SPEC["bootstrap_seed"]), confidence=float(SPEC["bootstrap_confidence"]), percentile=float(SPEC["percentile"]))
DETS = ("H1", "L1"); STATS = ("topk", "mean")
def rd(name): return [json.loads(l) for l in open(os.path.join(CACHE, name))]
def mcnemar(x, y):
    b, c = int((x & ~y).sum()), int((~x & y).sum())
    return b, c, (float(binomtest(min(b, c), b + c, 0.5).pvalue) if b + c else 1.0)
def holm(p):
    p = np.asarray(p, float); order = np.argsort(p); adj = np.empty(len(p)); run = 0.0
    for rank, i in enumerate(order): run = max(run, min(1.0, (len(p) - rank) * p[i])); adj[i] = run
    return adj
good = {}; n_err = 0
for l in open(os.path.join(OUT, "integrated_endpoints.jsonl")):
    r = json.loads(l)
    if r["error"]: n_err += 1
    else: good[(r["kind"], r["identity"], r["trial_id"])] = r
B = list(good.values()); kinds = collections.Counter(r["kind"] for r in B)
prev = {}
for l in open(os.path.join(MATCHED, "baseline_endpoints.jsonl")):
    r = json.loads(l)
    if not r["error"]: prev[(r["kind"], r["identity"], r["trial_id"])] = r["e"]
diffs = [abs(r["peak"][ep] - prev[k][ep]) / prev[k][ep] for k, r in good.items() if k in prev for ep in ENDPOINT_LABELS]
gate = {k: dict(true=sum(r[k] is True for r in B), false=sum(r[k] is False for r in B)) for k in ("raw_ok", "unit_ok", "scaled_ok", "injected_ok")}
gate["peak_rows_compared_with_matched_run"] = sum(k in prev for k in good); gate["peak_max_relative_difference"] = float(max(diffs)) if diffs else None
gate["rows"] = dict(kinds); gate["error_rows_superseded_or_open"] = n_err
complete = (kinds["calib"] == 10000 and kinds["cohort"] == 2280 and kinds["trial"] == 7440 and all(gate[k]["false"] == 0 for k in ("raw_ok", "unit_ok", "scaled_ok", "injected_ok"))
            and gate["raw_ok"]["true"] == 19720 and gate["injected_ok"]["true"] == 7440 and gate["peak_rows_compared_with_matched_run"] == 19720 and max(diffs) <= 1e-6
            and all(np.isfinite(list(r[s].values())).all() for r in B for s in STATS))
print("gate", json.dumps(gate)); print("COMPLETE_AND_GATE_PASS", complete)
if not complete: sys.exit("gate not passed: analysis stopped")
block = {j["identity_digest"]: j["raw_source_sha256"] for j in rd("joint_null.jsonl")}
controls, trials = rd("controls.jsonl"), rd("trials.jsonl")
def dante(rec):
    e = rec["endpoint"]; p = e["tail_probability_by_endpoint"]
    return dict(a1=bool(e["a1_recovered"]), dante_driver=min(p, key=p.get))
def cells(df):
    out = []
    for (d, m, s), g in df.groupby(["detector", "morphology", "snr"]):
        b, c, p = mcnemar(g.base, g.a1); out.append(dict(detector=d, morphology=m, snr=s, n=len(g), baseline=int(g.base.sum()), a1=int(g.a1.sum()), baseline_only=b, a1_only=c, p=p))
    K = pd.DataFrame(out); K["p_holm"] = holm(K.p); K["sig"] = np.where(K.p_holm < 0.05, np.where(K.baseline_only > K.a1_only, "BASELINE", "A1"), ""); return K
def verdicts(K):
    out = {}
    for (d, m), g in K.groupby(["detector", "morphology"]):
        x, y = (g.sig == "BASELINE").any(), (g.sig == "A1").any()
        out[f"{d}|{m}"] = "DANTE_ADDS_SENSITIVITY" if (y and not x) else "BASELINE_DOMINATES" if (x and not y) else "NOT_RESOLVED"
    return out
def decide(df, t): return np.array([j > t[d] for j, d in zip(df.joint, df.detector)])
def analyze(stat):
    cal = {d: [r for r in B if r["kind"] == "calib" and r["detector"] == d] for d in DETS}; lookup, thr = {}, {}
    for d in DETS:
        lookup[d] = {ep: np.sort(np.asarray([r[stat][ep] for r in cal[d]], float)) for ep in ENDPOINT_LABELS}
        cj = np.asarray([joint_surprise(r[stat], lookup[d], heldout=False)[0] for r in cal[d]])
        thr[d] = raw_block_bootstrap_p99(cj, [block[r["identity"]] for r in cal[d]], **BOOT); thr[d]["calibration_fraction_above_point"] = float((cj > thr[d]["point_p99"]).mean())
        thr[d]["endpoint_quantiles_50_99"] = {ep: [float(np.percentile(lookup[d][ep], q)) for q in (50, 99)] for ep in ENDPOINT_LABELS}
    def score(r):
        s, p = joint_surprise(r[stat], lookup[r["detector"]], heldout=True); return dict(joint=s, driver=min(p, key=p.get))
    C = pd.DataFrame([dict(identity=r["identity"], detector=r["detector"], **score(r)) for r in B if r["kind"] == "cohort"])
    C = C.merge(pd.DataFrame([dict(identity=c["identity_digest"], **dante(c)) for c in controls]), on="identity", validate="one_to_one")
    T = pd.DataFrame([dict(trial_id=r["trial_id"], **score(r)) for r in B if r["kind"] == "trial"])
    T = pd.DataFrame([dict(trial_id=t["trial_id"], detector=t["detector"], morphology=t["morphology"], snr=int(t["target_snr"]), **dante(t)) for t in trials]).merge(T, on="trial_id", validate="one_to_one")
    assert len(C) == 2280 and len(T) == 7440
    point = {d: thr[d]["point_p99"] for d in DETS}; C["base"] = decide(C, point); T["base"] = decide(T, point); rate = {}
    for d in DETS:
        h = C[C.detector == d]; b, c, p = mcnemar(h.base, h.a1)
        rate[d] = dict(n=len(h), baseline=int(h.base.sum()), a1=int(h.a1.sum()), both=int((h.base & h.a1).sum()), baseline_only=b, a1_only=c, mcnemar_p=p, driver_of_baseline_flagged=dict(collections.Counter(h.driver[h.base])))
    K = cells(T); V = verdicts(K); robust = {}
    for tag, key in (("lower", "ci_lower"), ("upper", "ci_upper")):
        t = {d: thr[d][key] for d in DETS}; Tr = T.assign(base=decide(T, t))
        robust[tag] = dict(threshold=t, clean_flagged={d: int(decide(C[C.detector == d], t).sum()) for d in DETS}, verdicts=verdicts(cells(Tr)), baseline_recovered_total=int(Tr.base.sum()))
    stable = {k: (V[k] if robust["lower"]["verdicts"][k] == robust["upper"]["verdicts"][k] == V[k] else "UNSTABLE") for k in V}; matched = None
    if any(rate[d]["mcnemar_p"] < 0.05 for d in DETS):
        t = {}
        for d in DETS:
            j = np.sort(C.joint[C.detector == d].to_numpy())[::-1]; t[d] = float(j[rate[d]["a1"]]) if rate[d]["mcnemar_p"] < 0.05 else point[d]
        Tm = T.assign(base=decide(T, t)); Km = cells(Tm); Km.to_csv(os.path.join(OUT, f"cells_{stat}_matched_rate.csv"), index=False)
        matched = dict(threshold=t, clean_flagged={d: int(decide(C[C.detector == d], t).sum()) for d in DETS}, verdicts=verdicts(Km), baseline_recovered_total=int(Tm.base.sum()), significant_cells=dict(collections.Counter(Km.sig)))
    K.to_csv(os.path.join(OUT, f"cells_{stat}.csv"), index=False)
    drivers = {f"{d}|{m}": dict(collections.Counter(g.driver[g.base])) for (d, m), g in T.groupby(["detector", "morphology"])}
    S = dict(joint_threshold=thr, clean_rate=rate, reading_rule=V, reading_rule_stable_over_threshold_interval=stable, robustness_threshold_interval=robust, robustness_matched_rate=matched,
             reported_verdicts=(matched["verdicts"] if matched else V), significant_cells=dict(collections.Counter(K.sig)),
             totals=dict(trials=len(T), baseline=int(T.base.sum()), a1=int(T.a1.sum()), both=int((T.base & T.a1).sum()), baseline_only=int((T.base & ~T.a1).sum()), a1_only=int((~T.base & T.a1).sum())),
             driver_endpoint_of_recovered_trials=drivers)
    return S, K, T[["trial_id", "detector", "morphology", "snr", "a1", "base", "joint", "driver"]].rename(columns={"base": stat, "joint": "joint_" + stat, "driver": "driver_" + stat})
res, tables, per_trial = {}, {}, None
for stat in STATS:
    res[stat], tables[stat], t = analyze(stat)
    per_trial = t if per_trial is None else per_trial.merge(t.drop(columns=["detector", "morphology", "snr", "a1"]), on="trial_id", validate="one_to_one")
pk = pd.read_csv(os.path.join(MATCHED, "trials_matched.csv"))[["trial_id", "base"]].rename(columns={"base": "peak"})
per_trial = per_trial.merge(pk, on="trial_id", validate="one_to_one"); per_trial.to_csv(os.path.join(OUT, "trials_integrated.csv"), index=False)
peak_verdicts = json.load(open(os.path.join(MATCHED, "summary.json")))["reading_rule"]; combined = {}
for k in peak_verdicts:
    vs = [peak_verdicts[k]] + [res[s]["reported_verdicts"][k] for s in STATS]
    combined[k] = "DANTE_ADDS_OVER_ENERGY" if all(v == "DANTE_ADDS_SENSITIVITY" for v in vs) else "ENERGY_AT_LEAST_AS_GOOD" if any(v == "BASELINE_DOMINATES" for v in vs) else "NOT_SHOWN"
ov = per_trial.groupby(["detector", "morphology"]).apply(lambda x: pd.Series(dict(n=len(x), a1=int(x.a1.sum()), peak=int(x.peak.sum()), topk=int(x.topk.sum()), mean=int(x["mean"].sum()),
        any_energy=int((x.peak | x.topk | x["mean"]).sum()), a1_not_any_energy=int((x.a1 & ~(x.peak | x.topk | x["mean"])).sum()), any_energy_not_a1=int(((x.peak | x.topk | x["mean"]) & ~x.a1).sum())))).reset_index()
ov.to_csv(os.path.join(OUT, "descriptive_overlap_by_morphology.csv"), index=False)
S = dict(gate=gate, complete_and_gate_pass=bool(complete), bootstrap=BOOT, statistics=res, peak_verdicts_from_matched_run=peak_verdicts, combined_label=combined,
         totals_all=dict(a1=int(per_trial.a1.sum()), peak=int(per_trial.peak.sum()), topk=int(per_trial.topk.sum()), mean=int(per_trial["mean"].sum())))
json.dump(S, open(os.path.join(OUT, "summary.json"), "w"), indent=1)
pd.set_option("display.width", 250)
for stat in STATS:
    r = res[stat]; print("=====", stat)
    print(json.dumps({k: r[k] for k in ("clean_rate", "reading_rule", "reading_rule_stable_over_threshold_interval", "robustness_matched_rate", "significant_cells", "totals")}, indent=1))
    print({d: {k: round(v, 3) for k, v in r["joint_threshold"][d].items() if k in ("point_p99", "ci_lower", "ci_upper", "calibration_fraction_above_point")} for d in DETS})
    print({d: {ep: [round(x, 3) for x in q] for ep, q in r["joint_threshold"][d]["endpoint_quantiles_50_99"].items()} for d in DETS})
    print({k: dict(clean=v["clean_flagged"], total=v["baseline_recovered_total"]) for k, v in r["robustness_threshold_interval"].items()})
    for d in DETS:
        k = tables[stat][tables[stat].detector == d].assign(cell=lambda x: x.baseline.astype(str) + "/" + x.a1.astype(str) + np.where(x.sig != "", "*", ""))
        print(d, stat, "baseline / A1   (* Holm-significant)"); print(k.pivot(index="morphology", columns="snr", values="cell").to_string())
print("===== combined"); print(json.dumps(dict(combined_label=combined, totals_all=S["totals_all"]), indent=1)); print(ov.to_string(index=False))
