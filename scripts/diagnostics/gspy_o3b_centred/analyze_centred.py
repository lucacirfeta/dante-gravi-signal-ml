"""Pre-registered analysis of the centred multiscale arm (see PROTOCOL.md). Written and frozen before any O3b score exists.

Usage: python analyze_centred.py REPO OUT      OUT holds scores.jsonl written by centred.py on windows_run.jsonl; writes OUT/summary.json.
"""
import sys, os, json, hashlib, numpy as np
from scipy.stats import binomtest
REPO, OUT = sys.argv[1:3]; sys.path.insert(0, REPO)
from src.pipeline_v3_multiscale.efficiency_v2_a1_runner import joint_surprise, ENDPOINT_LABELS
from src.pipeline_v3_multiscale.efficiency_v2_reference import raw_block_bootstrap_p99
D = os.path.join(REPO, "scripts/diagnostics/gspy_o3b_centred"); C = json.load(open(os.path.join(REPO, "config/dante_gspy_o3b_centred_v1.json")))
A1 = json.load(open(os.path.join(REPO, "config/dante_multiscale_efficiency_v2_a1.json"))); JN = A1["joint_null_calibration"]; assert tuple(A1["joint_statistic"]["endpoints"]) == tuple(ENDPOINT_LABELS)
WS = json.load(open(os.path.join(D, "windows_summary.json"))); DETS = ("H1", "L1"); METHODS = ("native", "peak", "topk", "mean"); ENERGY = METHODS[1:]; FA = 1 - float(JN["percentile"]) / 100; ALPHA = 0.05; B = int(JN["bootstrap_resamples"]); SEED = int(JN["bootstrap_seed"])
def load(name): return [json.loads(l) for l in open(os.path.join(D, name))]
gate = {"list_sha256_equal": {k: hashlib.sha256(open(os.path.join(D, f"windows_{k}.jsonl"), "rb").read()).hexdigest() == WS["lists"][k]["sha256"] for k in ("background", "positive", "run")}}
BG, PO = load("windows_background.jsonl"), load("windows_positive.jsonl"); rows = {}; n_err = 0
for l in open(os.path.join(OUT, "scores.jsonl")):
    r = json.loads(l)
    if r["error"]: n_err += 1; continue
    rows[(r["detector"], float(r["gps_start"]))] = r
got = [rows.get((w["detector"], float(w["gps_start"]))) for w in BG + PO]
gate["coverage"] = dict(listed=len(got), scored=sum(g is not None and not g["excluded"] for g in got), excluded_nonfinite=sum(g is not None and bool(g["excluded"]) for g in got), missing=sum(g is None for g in got), error_rows_open_or_superseded=n_err)
V = json.load(open(os.path.join(D, "validation_o4a.json")))["summary"]; gate["chain_validation_o4a"] = V
complete = all(gate["list_sha256_equal"].values()) and gate["coverage"]["missing"] == 0 and V["computed"] == V["requested"] == V["primary_image_sha256_equal"] == V["raw_context_sha256_equal"] and max(V["max_abs_score_difference"].values()) < 1e-5
print("gate", json.dumps(gate)); print("COMPLETE_AND_GATE_PASS", complete)
if not complete: json.dump(dict(gate=gate, complete=False), open(os.path.join(OUT, "summary.json"), "w"), indent=1); sys.exit(1)
def ok(ws): return [(w, rows[(w["detector"], float(w["gps_start"]))]) for w in ws if not rows[(w["detector"], float(w["gps_start"]))]["excluded"]]
def holm(p):
    p = np.asarray(p, float); o = np.argsort(p); adj = np.empty(len(p)); run = 0.0
    for i, k in enumerate(o): run = max(run, min(1.0, (len(p) - i) * p[k])); adj[k] = run
    return adj
def mcnemar(a, b):
    n10, n01 = int((a & ~b).sum()), int((~a & b).sum()); return n10, n01, (1.0 if n10 + n01 == 0 else float(binomtest(n10, n10 + n01, 0.5).pvalue))
def verdict(n10, n01, padj): return "NOT_SIGNIFICANT" if padj >= ALPHA else ("NATIVE_BETTER" if n10 > n01 else "ENERGY_BETTER")
def rule(v): return "DANTE_ADDS_SENSITIVITY" if "NATIVE_BETTER" in v and "ENERGY_BETTER" not in v else ("BASELINE_DOMINATES" if "ENERGY_BETTER" in v and "NATIVE_BETTER" not in v else "NOT_RESOLVED")
def combine(per): return "DANTE_ADDS_OVER_ENERGY" if all(x == "DANTE_ADDS_SENSITIVITY" for x in per.values()) else ("ENERGY_AT_LEAST_AS_GOOD" if "BASELINE_DOMINATES" in per.values() else "NOT_SHOWN")
S = {"contract_id": C["contract_id"], "gate": gate, "complete": True, "false_alarm_rate": FA, "detectors": {}}; J = {}
for det in DETS:
    cal = ok([w for w in BG if w["detector"] == det and w["role"] == "calibration"]); held = ok([w for w in BG if w["detector"] == det and w["role"] == "heldout"]); pos = ok([w for w in PO if w["detector"] == det])
    Dd = {"calibration_windows": len(cal), "heldout_windows": len(held), "positive_windows": len(pos), "methods": {}}; jp = {}; jh = {}; T = {}; drv = {}
    for m in METHODS:
        cbe = {e: np.sort(np.array([r[m][e] for _, r in cal], float)) for e in ENDPOINT_LABELS}
        jc = np.array([joint_surprise(r[m], cbe, heldout=False)[0] for _, r in cal]); thr = raw_block_bootstrap_p99(jc, [str(w["file_start"]) for w, _ in cal], n_resamples=B, seed=SEED, confidence=float(JN["bootstrap_confidence"]), percentile=float(JN["percentile"]))
        jh[m] = np.array([joint_surprise(r[m], cbe, heldout=True)[0] for _, r in held]); res = [joint_surprise(r[m], cbe, heldout=True) for _, r in pos]; jp[m] = np.array([x[0] for x in res]); drv[m] = [min(x[1], key=x[1].get) for x in res]
        k = int((jh[m] > thr["point_p99"]).sum()); T[m] = dict(point=thr["point_p99"], lo=thr["ci_lower"], hi=thr["ci_upper"], matched=float(np.percentile(jh[m], float(JN["percentile"]))))
        Dd["methods"][m] = dict(threshold=thr, heldout_flagged=k, heldout_rate=k / len(held), heldout_p_one_sided_greater=float(binomtest(k, len(held), FA, alternative="greater").pvalue), matched_rate_threshold=T[m]["matched"])
    for m, padj in zip(METHODS, holm([Dd["methods"][m]["heldout_p_one_sided_greater"] for m in METHODS])): Dd["methods"][m]["heldout_p_holm_over_methods"] = float(padj)
    Dd["rate_check_failed"] = bool(any(v["heldout_p_holm_over_methods"] < ALPHA for v in Dd["methods"].values())); J[det] = dict(pos=pos, jp=jp, T=T, drv=drv); S["detectors"][det] = Dd
def evaluate(kind):   # kind: "point" or "matched"
    tests = []; out = {}
    for det in DETS:
        pos, jp, T, drv = (J[det][k] for k in ("pos", "jp", "T", "drv")); cells = {}; fl = {m: jp[m] > T[m][kind] for m in METHODS}; anyE = fl["peak"] | fl["topk"] | fl["mean"]
        cidx = np.array([w["cell"] for w, _ in pos]); files = np.array([w["file_start"] for w, _ in pos]); rng = np.random.default_rng(SEED + DETS.index(det))
        for c in sorted(set(cidx), key=lambda c: [x for x in WS["detectors"][det]["cells"]].index(c)):
            sel = np.flatnonzero(cidx == c); uf = np.unique(files[sel]); groups = [sel[files[sel] == f] for f in uf]; X = {"n": int(len(sel)), "files": int(len(uf)), "role": pos[sel[0]][0]["role"], "methods": {}}
            draws = [np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))]) for _ in range(B)]
            for m in METHODS:
                bs = [fl[m][dr].mean() for dr in draws]; X["methods"][m] = dict(recall=float(fl[m][sel].mean()), ci95=[float(v) for v in np.percentile(bs, [2.5, 97.5])])
            X["native_only"] = float((fl["native"] & ~anyE)[sel].mean()); X["energy_only"] = float((anyE & ~fl["native"])[sel].mean())
            X["native_driving_endpoint"] = {e: int(sum(drv["native"][i] == e and fl["native"][i] for i in sel)) for e in ENDPOINT_LABELS}; X["comparisons"] = {}
            for e in ENERGY:
                n10, n01, p = mcnemar(fl["native"][sel], fl[e][sel]); rob = []
                if kind == "point":
                    for tn in (T["native"]["lo"], T["native"]["hi"]):
                        for te in (T[e]["lo"], T[e]["hi"]): rob.append(mcnemar(jp["native"][sel] > tn, jp[e][sel] > te))
                X["comparisons"][e] = dict(native_only=n10, energy_only=n01, p=p, robustness=[dict(native_only=a, energy_only=b, p=q) for a, b, q in rob]); tests.append((det, c, e, X["role"]))
            cells[c] = X
        out[det] = dict(cells=cells)
    for fam in ("confirmatory", "descriptive", "validity"):   # Holm inside each family, separately for each energy statistic
        for e in ENERGY:
            idx = [t for t in tests if t[2] == e and t[3] == fam]
            if not idx: continue
            cmp_ = [out[d]["cells"][c]["comparisons"][e] for d, c, _, _ in idx]
            for x, a in zip(cmp_, holm([x["p"] for x in cmp_])): x["p_holm"] = float(a); x["verdict"] = verdict(x["native_only"], x["energy_only"], a)
            for j in range(4 if kind == "point" else 0):
                rj = [x["robustness"][j] for x in cmp_]
                for x, a in zip(rj, holm([x["p"] for x in rj])): x["verdict"] = verdict(x["native_only"], x["energy_only"], a)
    for det in DETS:
        cells = out[det]["cells"]; L = {}
        for label in dict.fromkeys(c.split("|")[0] for c in cells):
            cs = [c for c in cells if c.split("|")[0] == label]; per = {e: rule([cells[c]["comparisons"][e]["verdict"] for c in cs]) for e in ENERGY}; comb = combine(per)
            robc = [combine({e: rule([cells[c]["comparisons"][e]["robustness"][j]["verdict"] for c in cs]) for e in ENERGY}) for j in range(4)] if kind == "point" else []
            L[label] = dict(role=cells[cs[0]]["role"], snr_bins=[c.split("|")[1] for c in cs], per_statistic=per, combined=comb, stable=(bool(all(x == comb for x in robc)) if robc else None), combined_at_threshold_bounds=robc)
        out[det]["labels"] = L
        v = cells.get("Extremely_Loud|100+"); out[det]["control_validity"] = {m: dict(recall=v["methods"][m]["recall"], ci95=v["methods"][m]["ci95"], valid=bool(v["methods"][m]["ci95"][0] >= 0.8)) for m in METHODS} if v else None
    return out
S["point_threshold"] = evaluate("point"); S["matched_rate"] = evaluate("matched")
S["reported_first"] = {det: ("matched_rate" if S["detectors"][det]["rate_check_failed"] else "point_threshold") for det in DETS}
json.dump(S, open(os.path.join(OUT, "summary.json"), "w"), indent=1)
for det in DETS:
    Dd = S["detectors"][det]; R = S[S["reported_first"][det]][det]
    print(f"\n{det}: calibration {Dd['calibration_windows']}, held-out {Dd['heldout_windows']}, positives {Dd['positive_windows']}; reported first: {S['reported_first'][det]}")
    print("  held-out rate", {m: (round(v["heldout_rate"], 4), round(v["heldout_p_one_sided_greater"], 3)) for m, v in Dd["methods"].items()}); print("  validity", json.dumps(R["control_validity"]))
    print(f"  {'cell':26s}{'n':>4s}" + "".join(f"{m:>8s}" for m in METHODS) + "  native-only energy-only")
    for c, X in R["cells"].items(): print(f"  {c:26s}{X['n']:4d}" + "".join(f"{X['methods'][m]['recall']:8.2f}" for m in METHODS) + f"{X['native_only']:10.2f}{X['energy_only']:12.2f}")
    for label, x in R["labels"].items(): print("   ", label, x["role"], x["combined"], x["stable"], x["per_statistic"])
