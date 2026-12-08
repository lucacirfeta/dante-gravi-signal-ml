"""Check every number quoted in sections/results.tex against the committed summaries, cell tables and scores.
Usage: python check_results_numbers.py REPO      exit status 1 if any check fails."""
import sys, json, csv, gzip, numpy as np
from scipy.stats import spearmanr
R = sys.argv[1]; D = R + "/scripts/diagnostics"; J = lambda p: json.load(open(D + p)); checks = []
def chk(label, got, quoted, tol=0.005): checks.append((label, got, quoted, abs(float(got) - float(quoted)) <= tol))
def eq(label, got, quoted): checks.append((label, got, quoted, got == quoted))
# 1. injections at matched support
I = J("/injection_efficiency_integrated/summary.json"); M = list(csv.DictReader(open(D + "/injection_efficiency_matched/cells.csv")))
for k, v in (("a1", 2695), ("peak", 2364), ("topk", 2268), ("mean", 2137)): eq(f"injections recovered, {k}", I["totals_all"][k], v)
eq("injections, trials", J("/injection_efficiency_matched/summary.json")["totals"]["trials"], 7440)
def cell(det, mor, snr): return next(x for x in M if x["detector"] == det and x["morphology"] == mor and float(x["snr"]) == snr)
T = {k: list(csv.DictReader(open(D + f"/injection_efficiency_integrated/cells_{k}.csv"))) for k in ("topk", "mean")}
def best_energy(det, mor, snr): return max([int(cell(det, mor, snr)["baseline"])] + [int(next(x for x in T[k] if x["detector"] == det and x["morphology"] == mor and float(x["snr"]) == snr)["baseline"]) for k in T])
for det, mor, snr, a1, en in (("H1", "Whistle", 32, 100, 18), ("L1", "Whistle", 32, 100, 40), ("H1", "NarrowChirp", 16, 43, 5), ("L1", "NarrowChirp", 16, 30, 4)):
    eq(f"injection {det} {mor} {snr} A1", int(cell(det, mor, snr)["a1"]), a1); eq(f"injection {det} {mor} {snr} best energy", best_energy(det, mor, snr), en)
for det, pk, a1 in (("H1", 94, 60), ("L1", 98, 56)): eq(f"injection {det} Blip 16 peak", int(cell(det, "Blip", 16)["baseline"]), pk); eq(f"injection {det} Blip 16 A1", int(cell(det, "Blip", 16)["a1"]), a1)
eq("classes with DANTE_ADDS_OVER_ENERGY at injections", sorted(k for k, v in I["combined_label"].items() if v == "DANTE_ADDS_OVER_ENERGY"), ["H1|NarrowChirp", "H1|ScatteredLight", "H1|Whistle", "L1|NarrowChirp", "L1|Whistle"])
eq("injected families with NOT_SHOWN in both detectors", sorted({k.split("|")[1] for k, v in I["combined_label"].items() if v == "NOT_SHOWN"} - {k.split("|")[1] for k, v in I["combined_label"].items() if v != "NOT_SHOWN"}), ["HarmonicComb", "NoiseBlob", "WallOfLines"])
# 2. threshold transfer
A = J("/o4b_a2/summary.json")
for det, r, lo, hi in (("H1", 1.25, 0.91, 1.63), ("L1", 2.98, 1.85, 4.33)):
    e = A["E0"][f"{det}|p99"]; chk(f"A2 E0 {det} rate %", 100 * e["rate"], r); chk(f"A2 E0 {det} lower %", 100 * e["ci95"][0], lo); chk(f"A2 E0 {det} upper %", 100 * e["ci95"][1], hi); eq(f"A2 E0 {det} n", e["n"], 5040)
for det, r, lo, hi in (("H1", 1.28, 0.86, 1.98), ("L1", 0.89, 0.53, 1.61)):
    e = A["E1"][det]; chk(f"A2 E1 {det} ratio", e["ratio"], r); chk(f"A2 E1 {det} lower", e["interval"][0], lo); chk(f"A2 E1 {det} upper", e["interval"][1], hi); eq(f"A2 E1 {det} verdict", e["verdict"], "HOLDS")
# 3. 32 s control
C = J("/gspy_o3b_control/summary.json")["detectors"]; rec = lambda det, c, m: C[det]["cells"][c]["methods"][m]["recall"]
eq("32 s positives", C["H1"]["positive_windows"] + C["L1"]["positive_windows"], 4483)
for det in ("H1", "L1"):
    for m in ("native_score", "peak", "topk", "mean"): chk(f"32 s {det} Extremely_Loud {m}", rec(det, "Extremely_Loud|100+", m), 1.0, 0)
for c, pk, nat in (("Blip|30-100", 0.97, 0.40), ("Tomte|10-15", 1.00, 0.30), ("Scattered_Light|7.5-10", 0.97, 0.15)): chk(f"32 s H1 {c} peak", rec("H1", c, "peak"), pk); chk(f"32 s H1 {c} native", rec("H1", c, "native_score"), nat)
no = [x["native_only"]["fraction"] for det in C for x in C[det]["cells"].values()]; eq("32 s cells", len(no), 50); eq("32 s cells with native-only <= 0.05", sum(v <= 0.05 for v in no), 49)
auc = [C[det]["cells"]["Blip|7.5-10"]["methods"][m]["auc_vs_quiet"] for det in C for m in ("native_score", "peak", "topk", "mean")]; chk("32 s Blip 7.5-10 AUC min", min(auc), 0.44); chk("32 s Blip 7.5-10 AUC max", max(auc), 0.59)
eq("32 s H1 classes where peak dominates and stable", sorted(k for k, v in C["H1"]["labels"].items() if v["per_statistic"]["peak"] == "BASELINE_DOMINATES" and v["stable"]), ["Blip", "Blip_Low_Frequency", "Fast_Scattering", "Koi_Fish", "Repeating_Blips", "Scattered_Light", "Tomte"])
# 4. centred arm
S = J("/gspy_o3b_centred/summary.json"); pt, mr = S["point_threshold"], S["matched_rate"]; eq("centred reading first", S["reported_first"], {"H1": "matched_rate", "L1": "point_threshold"})
w = pt["L1"]["cells"]["Whistle|7.5-10"]; chk("centred L1 Whistle 7.5-10 A1", w["methods"]["native"]["recall"], 0.63); chk("... lower", w["methods"]["native"]["ci95"][0], 0.54); chk("... upper", w["methods"]["native"]["ci95"][1], 0.71)
chk("centred L1 Whistle 7.5-10 peak", w["methods"]["peak"]["recall"], 0.52); chk("... lower", w["methods"]["peak"]["ci95"][0], 0.42); chk("... upper", w["methods"]["peak"]["ci95"][1], 0.61)
eq("centred L1 Whistle 7.5-10 discordant vs peak", (w["comparisons"]["peak"]["native_only"], w["comparisons"]["peak"]["energy_only"]), (28, 12)); chk("... Holm p", w["comparisons"]["peak"]["p_holm"], 0.10)
eq("... discordant vs topk, mean", [(w["comparisons"][e]["native_only"], w["comparisons"][e]["energy_only"]) for e in ("topk", "mean")], [(70, 1), (67, 3)])
x = mr["L1"]["cells"]["Whistle|7.5-10"]["comparisons"]["peak"]; eq("centred L1 Whistle 7.5-10 matched rate discordant", (x["native_only"], x["energy_only"]), (20, 19))
h = mr["H1"]["cells"]["Whistle|7.5-10"]; chk("centred H1 Whistle 7.5-10 matched peak", h["methods"]["peak"]["recall"], 0.57); chk("centred H1 Whistle 7.5-10 matched A1", h["methods"]["native"]["recall"], 0.40); chk("... Holm p", h["comparisons"]["peak"]["p_holm"], 0.004, 0.0005)
h = pt["H1"]["cells"]["Whistle|7.5-10"]; chk("centred H1 Whistle 7.5-10 point peak", h["methods"]["peak"]["recall"], 0.57); chk("centred H1 Whistle 7.5-10 point A1", h["methods"]["native"]["recall"], 0.53)
eq("centred Whistle labels", (pt["L1"]["labels"]["Whistle"]["combined"], pt["L1"]["labels"]["Whistle"]["stable"], mr["H1"]["labels"]["Whistle"]["combined"]), ("NOT_SHOWN", False, "ENERGY_AT_LEAST_AS_GOOD"))
eq("centred H1 rate check failing method", [m for m, v in S["detectors"]["H1"]["methods"].items() if v["heldout_p_holm_over_methods"] < 0.05], ["mean"])
h = mr["H1"]["cells"]["Scattered_Light|10-15"]["methods"]; eq("centred H1 slow scattering 10-15", [round(h[m]["recall"], 2) for m in ("peak", "topk", "mean", "native")], [1.0, 0.95, 0.92, 0.18])
P = [json.loads(l) for l in open(D + "/gspy_o3b_centred/windows_positive.jsonl")]; sc = {(r["detector"], r["gps_start"]): r for r in map(json.loads, gzip.open(D + "/gspy_o3b_centred/scores.jsonl.gz", "rt"))}; eq("centred positives", len(P), 2851)
def arr(det, classes):
    w = [x for x in P if x["detector"] == det and x["cell"].split("|")[0] in classes]; snr = np.array([x["target"]["snr"] for x in w])
    return w, snr, np.sqrt(2 * np.array([max(sc[(det, x["gps_start"])]["peak"][e] for e in ("0.5", "1", "2", "4")) for x in w]))
for det, med, rho in (("H1", 1.02, 0.18), ("L1", 1.09, 0.44)):
    w, snr, y = arr(det, {x["cell"].split("|")[0] for x in P}); chk(f"peak/Omicron median ratio {det}", np.median(y / snr), med); w, snr, y = arr(det, {"Whistle"}); chk(f"peak-Omicron Spearman Whistle {det}", spearmanr(y, snr)[0], rho)
    for c in ("Blip", "Tomte", "Koi_Fish"): w, snr, y = arr(det, {c}); checks.append((f"peak-Omicron Spearman {c} {det} in [0.97, 1.00]", round(float(spearmanr(y, snr)[0]), 3), "0.97-1.00", 0.965 <= spearmanr(y, snr)[0] <= 1.0))
w, snr, y = arr("L1", {"Whistle"}); b = np.array([x["cell"].split("|")[1] for x in w])
for name, frac in (("15-30", 0.47), ("30-100", 0.24)): chk(f"L1 Whistle {name} unseen fraction", np.mean((y / snr)[b == name] < 0.5), frac)
# 5. PCA entry
Pc = J("/pca_entry/summary.json"); ev = [Pc["arm_32s"]["rule"][d]["model"]["explained_full"] for d in ("H1", "L1")] + [v["explained_full"] for d in ("H1", "L1") for v in Pc["arm_centred"]["rule"][d]["model"].values()]
chk("PCA explained variance min", min(ev), 0.21); chk("PCA explained variance max", max(ev), 0.34); eq("PCA k at the cap everywhere", {Pc["arm_32s"]["rule"][d]["model"]["k_full"] for d in ("H1", "L1")} | {v["k_full"] for d in ("H1", "L1") for v in Pc["arm_centred"]["rule"][d]["model"].values()}, {64})
c = Pc["arm_centred"]["rule"]["L1"]["cells"]; eq("PCA centred L1 Blip 15-30", [round(c["Blip|15-30"]["methods"][m]["recall"], 2) for m in ("native", "pca")], [1.0, 0.12]); eq("PCA centred L1 Whistle 7.5-10", [round(c["Whistle|7.5-10"]["methods"][m]["recall"], 2) for m in ("native", "pca")], [0.63, 0.4])
eq("PCA centred H1 matched rate recovers nothing", max(x["methods"]["pca"]["recall"] for x in Pc["arm_centred"]["rule"]["H1"]["matched_rate_cells"].values()), 0.0)
# 7. amplitude scale of the injections (exploratory), recomputed from the stored trials
import os; sys.path.insert(0, R)
MT = list(csv.DictReader(gzip.open(D + "/injection_efficiency_matched/trials_matched.csv.gz", "rt"))); MC = list(csv.DictReader(gzip.open(D + "/injection_efficiency_matched/clean_matched.csv.gz", "rt")))
pks = lambda r: float(np.sqrt(2 * max(float(r[k]) for k in ("e_0.5", "e_1", "e_2", "e_4")))); cellsS = {}
for r in MT: cellsS.setdefault((r["detector"], r["morphology"], float(r["snr"])), []).append(r)
medS = {k: float(np.median([pks(r) for r in v])) for k, v in cellsS.items()}; ratS = {k: float(np.median([pks(r) / k[2] for r in v])) for k, v in cellsS.items()}
for mor, q in (("Blip", 0.79), ("ScatteredLight", 0.45), ("NarrowChirp", 0.40), ("Whistle", 0.30), ("HarmonicComb", 0.20), ("NoiseBlob", 0.20), ("WallOfLines", 0.20)): chk(f"scale ratio {mor}", np.median([v for k, v in ratS.items() if k[1] == mor and k[2] >= 24]), q)
for det, m, p99 in (("H1", 6.4, 11.8), ("L1", 6.2, 10.5)):
    x = [pks(r) for r in MC if r["detector"] == det]; chk(f"quiet sqrt(2 peak) median {det}", np.median(x), m, 0.05); chk(f"quiet sqrt(2 peak) 99th percentile {det}", np.percentile(x, 99), p99, 0.05)
chk("Whistle injected at 32, peak scale H1", medS[("H1", "Whistle", 32.0)], 9.8, 0.05); chk("Whistle injected at 32, peak scale L1", medS[("L1", "Whistle", 32.0)], 9.7, 0.05)
lead = [medS[k] for k, v in cellsS.items() if np.mean([r["a1"] == "True" for r in v]) - np.mean([r["base"] == "True" for r in v]) >= 0.2]; eq("cells where A1 leads by 0.2 lie in [7.5, 14]", bool(lead) and min(lead) >= 7.5 and max(lead) <= 14, True)
# 8. extent of catalogued Whistles and the L1 Whistles without power (exploratory), recomputed from the committed scores
from src.pipeline_v3_multiscale.efficiency_v2_a1_runner import joint_surprise, ENDPOINT_LABELS
CD = D + "/gspy_o3b_centred"; crow = {(r["detector"], float(r["gps_start"])): r for r in map(json.loads, gzip.open(CD + "/scores.jsonl.gz", "rt")) if not r["error"] and not r["excluded"]}
cBG = [json.loads(l) for l in open(CD + "/windows_background.jsonl")]; cPO = [json.loads(l) for l in open(CD + "/windows_positive.jsonl")]; gt = lambda ws: [(w, crow[(w["detector"], float(w["gps_start"]))]) for w in ws if (w["detector"], float(w["gps_start"])) in crow]
for det, md, lng, sht, nlo, nw in (("H1", 0.39, (0.79, 0.70, 22, 11), (0.37, 0.52, 7, 24), 8, 225), ("L1", 0.29, (0.83, 0.71, 23, 5), (0.50, 0.50, 8, 8), 123, 586)):
    cal = gt([w for w in cBG if w["detector"] == det and w["role"] == "calibration"]); pos = gt([w for w in cPO if w["detector"] == det and w["cell"].startswith("Whistle|")]); fl = {}
    for m in ("native", "peak"):
        cbe = {e: np.sort(np.array([r[m][e] for _, r in cal], float)) for e in ENDPOINT_LABELS}; fl[m] = np.array([joint_surprise(r[m], cbe, heldout=True)[0] for _, r in pos]) > S["detectors"][det]["methods"][m]["threshold"]["point_p99"]
    snr = np.array([w["target"]["snr"] for w, _ in pos]); dur = np.array([w["target"]["duration"] for w, _ in pos]); pf = np.array([w["target"]["peak_frequency"] for w, _ in pos]); tt = np.array([w["target"]["event_time"] for w, _ in pos])
    low = snr < 15; med = np.median(dur[low]); chk(f"Whistle median duration {det}", med, md)
    for name, g, q in (("long", low & (dur > med), lng), ("short", low & (dur <= med), sht)):
        a, b = fl["native"][g], fl["peak"][g]; chk(f"Whistle {name} {det} A1", a.mean(), q[0]); chk(f"Whistle {name} {det} peak", b.mean(), q[1]); eq(f"Whistle {name} {det} discordant", (int((a & ~b).sum()), int((~a & b).sum())), (q[2], q[3]))
    ratio = np.sqrt(2 * np.array([max(r["peak"][e] for e in ("0.5", "1", "2", "4")) for _, r in pos])) / snr; lo = ratio < 0.5; eq(f"Whistles without power {det}", (int(lo.sum()), len(pos)), (nlo, nw))
    if det == "L1":
        for q, a, b in ((16, 995, 514), (84, 1038, 1636)): chk(f"L1 peak frequency p{q} without power", np.percentile(pf[lo], q), a, 0.5); chk(f"L1 peak frequency p{q} with power", np.percentile(pf[~lo], q), b, 0.5)
        chk("L1 duration without power", np.median(dur[lo]), 0.14); chk("L1 duration with power", np.median(dur[~lo]), 0.38, 0.0051)
        day = ((tt[lo] - 1256655618) // 86400).astype(int); cnt = sorted(np.bincount(day)[np.bincount(day) > 0], reverse=True); chk("L1 share of windows without power in five days", sum(cnt[:5]) / lo.sum(), 0.76)
        chk("L1 without power, 32 s map ratio", np.median(np.sqrt(2 * np.array([r["peak"]["primary_32"] for (_, r), k in zip(pos, lo) if k])) / snr[lo]), 0.34)
# 9. pixel-level integrated energy on a third of the calibration windows (exploratory), recomputed from the committed pixel file
from src.pipeline_v3_multiscale.efficiency_v2_reference import raw_block_bootstrap_p99
JN = json.load(open(R + "/config/dante_multiscale_efficiency_v2_a1.json"))["joint_null_calibration"]; px = {(r["detector"], float(r["gps_start"])): r for r in map(json.loads, gzip.open(CD + "/exploratory_pixel_energy.jsonl.gz", "rt")) if not r["error"]}
eq("pixel file windows", len(px), 1765); kk = lambda w: (w["detector"], float(w["gps_start"]))
for det, lw, sl in (("H1", (0.75, 0.77, 12, 14, 0.23), (0.97, 0.87, 0.18)), ("L1", (0.80, 0.77, 12, 7, 0.48), (0.77, 0.43, 0.18))):
    cal = [w for w in cBG if w["detector"] == det and w["role"] == "calibration" and kk(w) in px and kk(w) in crow]; pos = [w for w in cPO if w["detector"] == det and kk(w) in px and kk(w) in crow]; eq(f"pixel calibration windows {det}", len(cal), 500)
    st = lambda w: {"A1": crow[kk(w)]["native"], "peak": crow[kk(w)]["peak"], "cl3": {e: px[kk(w)]["cluster"][e]["3"] for e in ENDPOINT_LABELS}}; sc_, sp_ = [st(w) for w in cal], [st(w) for w in pos]; fl = {}
    for m in ("A1", "peak", "cl3"):
        cbe = {e: np.sort(np.array([s[m][e] for s in sc_], float)) for e in ENDPOINT_LABELS}
        t = raw_block_bootstrap_p99(np.array([joint_surprise(s[m], cbe, heldout=False)[0] for s in sc_]), [str(w["file_start"]) for w in cal], n_resamples=int(JN["bootstrap_resamples"]), seed=int(JN["bootstrap_seed"]), confidence=float(JN["bootstrap_confidence"]), percentile=float(JN["percentile"]))["point_p99"]
        fl[m] = np.array([joint_surprise(s[m], cbe, heldout=True)[0] for s in sp_]) > t
    cl = np.array([w["cell"] for w in pos]); snr = np.array([w["target"]["snr"] for w in pos]); dur = np.array([w["target"]["duration"] for w in pos]); wl = np.char.startswith(cl, "Whistle|") & (snr < 15); g = wl & (dur > np.median(dur[wl]))
    chk(f"subset long Whistle {det} A1", fl["A1"][g].mean(), lw[0]); chk(f"subset long Whistle {det} peak", fl["peak"][g].mean(), lw[1]); eq(f"subset long Whistle {det} discordant", (int((fl["A1"][g] & ~fl["peak"][g]).sum()), int((~fl["A1"][g] & fl["peak"][g]).sum())), (lw[2], lw[3])); chk(f"subset long Whistle {det} cluster", fl["cl3"][g].mean(), lw[4])
    g = cl == "Scattered_Light|7.5-10"; chk(f"slow scattering 7.5-10 {det} cluster", fl["cl3"][g].mean(), sl[0]); chk(f"... peak", fl["peak"][g].mean(), sl[1]); chk(f"... A1", fl["A1"][g].mean(), sl[2])
bad = [c for c in checks if not c[3]]
for label, got, quoted, ok in checks: print("ok  " if ok else "FAIL", label, "| computed", got, "| quoted", quoted)
print(f"\n{len(checks) - len(bad)} of {len(checks)} checks pass"); sys.exit(1 if bad else 0)
