"""Pre-registered analysis of the Gravity Spy O3b positive control (see PROTOCOL.md). Written and frozen before any score exists.

Usage: python analyze_control.py REPO OUT
  OUT holds scores.jsonl written by scripts/diagnostics/o4b_a2/o4b_a2.py (mode run) on windows_run.jsonl; writes OUT/summary.json.
Environment: GSPY_BOOT (default 10000) number of file-block bootstrap replicates.
"""
import sys, os, json, hashlib, numpy as np
from scipy.stats import binomtest
REPO, OUT = sys.argv[1:3]
D = os.path.join(REPO, "scripts/diagnostics/gspy_o3b_control"); C = json.load(open(os.path.join(REPO, "config/dante_gspy_o3b_control_v1.json")))
WS = json.load(open(os.path.join(D, "windows_summary.json"))); DETS = C["common"]["detectors"]; METHODS = ("native_score", "peak", "topk", "mean"); ENERGY = METHODS[1:]
B, SEED, W = int(os.environ.get("GSPY_BOOT", "10000")), int(C["common"]["seed"]), float(C["common"]["window_s"]); FA = 0.01; ALPHA = 0.05; BAND_LOW_HZ = 20.0
def load(name): return [json.loads(l) for l in open(os.path.join(D, name))]
gate = {"list_sha256_equal": {k: hashlib.sha256(open(os.path.join(D, f"windows_{k}.jsonl"), "rb").read()).hexdigest() == WS["lists"][k]["sha256"] for k in ("background", "positive", "run")}}
BG, PO, RUNL = load("windows_background.jsonl"), load("windows_positive.jsonl"), load("windows_run.jsonl")
rows = {}; n_err = 0
for l in open(os.path.join(OUT, "scores.jsonl")):
    r = json.loads(l)
    if r["error"]: n_err += 1; continue
    rows[(r["detector"], float(r["gps_start"]))] = r
got = [rows.get((w["detector"], float(w["gps_start"]))) for w in RUNL]
gate["coverage"] = dict(listed=len(RUNL), scored=sum(g is not None and not g["excluded"] for g in got), excluded_nonfinite=sum(g is not None and bool(g["excluded"]) for g in got), missing=sum(g is None for g in got), error_rows_open_or_superseded=n_err)
def ok(w):
    r = rows.get((w["detector"], float(w["gps_start"]))); return r if r is not None and not r["excluded"] else None
complete = all(gate["list_sha256_equal"].values()) and gate["coverage"]["missing"] == 0 and all(np.isfinite([r[m] for m in METHODS]).all() for r in rows.values() if not r["excluded"])
print("gate", json.dumps(gate)); print("COMPLETE_AND_GATE_PASS", complete)
if not complete: json.dump(dict(gate=gate, complete=False), open(os.path.join(OUT, "summary.json"), "w"), indent=1); sys.exit(1)
def holm(p):
    p = np.asarray(p, float); o = np.argsort(p); adj = np.empty(len(p)); run = 0.0
    for i, k in enumerate(o): run = max(run, min(1.0, (len(p) - i) * p[k])); adj[k] = run
    return adj
def mcnemar(a, b):   # a, b boolean arrays: exact two-sided test on the discordant pairs
    n10, n01 = int((a & ~b).sum()), int((~a & b).sum()); return n10, n01, (1.0 if n10 + n01 == 0 else float(binomtest(n10, n10 + n01, 0.5).pvalue))
def ci(x, q=(2.5, 97.5)): return [float(v) for v in np.percentile(x, q)]
S = {"contract_id": C["contract_id"], "bootstrap_replicates": B, "false_alarm_rate": FA, "gate": gate, "complete": True, "detectors": {}}
tests = []   # (det, cell, method, n_native_only, n_energy_only, p)
for det in DETS:
    bg = [(w, ok(w)) for w in BG if w["detector"] == det]; bg = [(w, r) for w, r in bg if r]; po = [(w, ok(w)) for w in PO if w["detector"] == det]; po = [(w, r) for w, r in po if r]
    cells = sorted({w["cell"] for w, _ in po}); cidx = np.array([cells.index(w["cell"]) for w, _ in po]); files = sorted({w["file_start"] for w, _ in bg} | {w["file_start"] for w, _ in po}); fi = {f: i for i, f in enumerate(files)}
    fb = np.array([fi[w["file_start"]] for w, _ in bg]); fp = np.array([fi[w["file_start"]] for w, _ in po]); quiet = np.array([w["quiet"] for w, _ in bg])
    sb = {m: np.array([r[m] for _, r in bg]) for m in METHODS}; sp = {m: np.array([r[m] for _, r in po]) for m in METHODS}
    TQ = {m: float(np.percentile(sb[m][quiet], 100 * (1 - FA))) for m in METHODS}; TB = {m: float(np.percentile(sb[m], 100 * (1 - FA))) for m in METHODS}
    flag = {m: sp[m] > TQ[m] for m in METHODS}; ncell = np.bincount(cidx, minlength=len(cells))
    def auc(pos, neg, wp=None, wn=None):
        o = np.argsort(neg); cw = np.concatenate([[0.0], np.cumsum(np.ones(len(neg)) if wn is None else wn[o])]); frac = cw[np.searchsorted(neg[o], pos, side="left")] / cw[-1]
        return float(np.average(frac, weights=wp)) if wp is None or wp.sum() > 0 else np.nan
    # file-block bootstrap: files resampled with replacement, thresholds re-estimated in every replicate
    rng = np.random.default_rng(SEED + DETS.index(det)); bT = {m: np.empty(B) for m in METHODS}; bR = {m: np.empty((B, len(cells))) for m in METHODS}; bA = {m: np.empty((B, len(cells))) for m in METHODS}
    bOnlyN = np.empty((B, len(cells))); bOnlyE = np.empty((B, len(cells))); qi = np.flatnonzero(quiet)
    for b in range(B):
        cnt = np.bincount(rng.integers(0, len(files), len(files)), minlength=len(files)); wq = cnt[fb[qi]]; wp = cnt[fp].astype(float); den = np.bincount(cidx, weights=wp, minlength=len(cells)); fl = {}
        for m in METHODS:
            t = float(np.percentile(np.repeat(sb[m][qi], wq), 100 * (1 - FA))); bT[m][b] = t; fl[m] = sp[m] > t
            with np.errstate(invalid="ignore", divide="ignore"): bR[m][b] = np.bincount(cidx, weights=wp * fl[m], minlength=len(cells)) / den
            for k in range(len(cells)):
                sel = cidx == k; bA[m][b, k] = auc(sp[m][sel], sb[m][qi], wp[sel], wq.astype(float))
        anyE = fl["peak"] | fl["topk"] | fl["mean"]
        with np.errstate(invalid="ignore", divide="ignore"):
            bOnlyN[b] = np.bincount(cidx, weights=wp * (fl["native_score"] & ~anyE), minlength=len(cells)) / den; bOnlyE[b] = np.bincount(cidx, weights=wp * (anyE & ~fl["native_score"]), minlength=len(cells)) / den
    TI = {m: ci(bT[m]) for m in METHODS}; anyE = flag["peak"] | flag["topk"] | flag["mean"]
    Dd = {"background_windows": len(bg), "quiet_windows": int(quiet.sum()), "positive_windows": len(po), "files": len(files), "threshold_quiet_p99": TQ, "threshold_quiet_p99_ci95": TI, "threshold_random_p99": TB,
          "rate_random_background_above_quiet_threshold": {m: float((sb[m] > TQ[m]).mean()) for m in METHODS},
          "frozen_o4a_native_p99_rate": dict(threshold=C["frozen_inputs"]["native_p99_o4a_descriptive_only"][det], random_background=float((sb["native_score"] > C["frozen_inputs"]["native_p99_o4a_descriptive_only"][det]).mean()),
                                             quiet=float((sb["native_score"][quiet] > C["frozen_inputs"]["native_p99_o4a_descriptive_only"][det]).mean())),
          "quiet_flag_overlap": {m: dict(flagged=int((sb[m][quiet] > TQ[m]).sum()), also_native=int(((sb[m][quiet] > TQ[m]) & (sb["native_score"][quiet] > TQ["native_score"])).sum())) for m in METHODS}, "cells": {}}
    off = np.array([w["loudest"]["offset_s"] for w, _ in po]); ntr = np.array([w["n_triggers"] for w, _ in po]); pf = np.array([w["loudest"]["peak_frequency"] for w, _ in po])
    for k, c in enumerate(cells):
        sel = cidx == k; X = {"n": int(ncell[k]), "files": int(len(set(fp[sel]))), "methods": {}}
        for m in METHODS:
            lo, hi = np.nanpercentile(bR[m][:, k], [2.5, 97.5]); r = float(flag[m][sel].mean())
            X["methods"][m] = dict(recall=r, ci95=[float(lo), float(hi)], above_false_alarm=bool(lo > FA), recall_at_random_p99=float((sp[m][sel] > TB[m]).mean()), auc_vs_quiet=auc(sp[m][sel], sb[m][quiet]), auc_ci95=[float(v) for v in np.nanpercentile(bA[m][:, k], [2.5, 97.5])],
                                   recall_by_offset_third={n: (float(flag[m][sel & s].mean()) if (sel & s).any() else None) for n, s in (("first", off < W / 3), ("middle", (off >= W / 3) & (off < 2 * W / 3)), ("last", off >= 2 * W / 3))},
                                   recall_single_trigger=(float(flag[m][sel & (ntr == 1)].mean()) if (sel & (ntr == 1)).any() else None), recall_several_triggers=(float(flag[m][sel & (ntr > 1)].mean()) if (sel & (ntr > 1)).any() else None),
                                   recall_peak_below_band=(float(flag[m][sel & (pf < BAND_LOW_HZ)].mean()) if (sel & (pf < BAND_LOW_HZ)).any() else None), recall_peak_in_band=(float(flag[m][sel & (pf >= BAND_LOW_HZ)].mean()) if (sel & (pf >= BAND_LOW_HZ)).any() else None))
        X["n_single_trigger"] = int((sel & (ntr == 1)).sum()); X["n_peak_below_band"] = int((sel & (pf < BAND_LOW_HZ)).sum())
        X["native_only"] = dict(fraction=float((flag["native_score"] & ~anyE)[sel].mean()), ci95=[float(v) for v in np.nanpercentile(bOnlyN[:, k], [2.5, 97.5])]); X["energy_only"] = dict(fraction=float((anyE & ~flag["native_score"])[sel].mean()), ci95=[float(v) for v in np.nanpercentile(bOnlyE[:, k], [2.5, 97.5])])
        X["comparisons"] = {}
        for e in ENERGY:
            n10, n01, p = mcnemar(flag["native_score"][sel], flag[e][sel]); tests.append([det, c, e, n10, n01, p]); rob = []
            for tn in TI["native_score"]:
                for te in TI[e]: a, bb = sp["native_score"][sel] > tn, sp[e][sel] > te; rob.append(mcnemar(a, bb))
            X["comparisons"][e] = dict(native_only=n10, energy_only=n01, p=p, robustness=[dict(native_only=x[0], energy_only=x[1], p=x[2]) for x in rob])
        Dd["cells"][c] = X
    Dd["control_validity"] = {m: (lambda x: None if x is None else dict(recall=x["recall"], ci95=x["ci95"], valid=bool(x["ci95"][0] >= 0.8)))(Dd["cells"].get("Extremely_Loud|100+", {}).get("methods", {}).get(m)) for m in METHODS}
    S["detectors"][det] = Dd
# Holm over all cells of both detectors, separately for each energy statistic; same for the four robustness threshold combinations
for e in ENERGY:
    idx = [i for i, t in enumerate(tests) if t[2] == e]; adj = holm([tests[i][5] for i in idx])
    for i, a in zip(idx, adj):
        det, c, _, n10, n01, p = tests[i]; X = S["detectors"][det]["cells"][c]["comparisons"][e]; X["p_holm"] = float(a); X["verdict"] = "NOT_SIGNIFICANT" if a >= ALPHA else ("NATIVE_BETTER" if n10 > n01 else "ENERGY_BETTER")
    for j in range(4):
        pj = [S["detectors"][tests[i][0]]["cells"][tests[i][1]]["comparisons"][e]["robustness"][j] for i in idx]; aj = holm([x["p"] for x in pj])
        for x, a in zip(pj, aj): x["verdict"] = "NOT_SIGNIFICANT" if a >= ALPHA else ("NATIVE_BETTER" if x["native_only"] > x["energy_only"] else "ENERGY_BETTER")
def rule(v): return "DANTE_ADDS_SENSITIVITY" if "NATIVE_BETTER" in v and "ENERGY_BETTER" not in v else ("BASELINE_DOMINATES" if "ENERGY_BETTER" in v and "NATIVE_BETTER" not in v else "NOT_RESOLVED")
def combine(per): return "DANTE_ADDS_OVER_ENERGY" if all(x == "DANTE_ADDS_SENSITIVITY" for x in per.values()) else ("ENERGY_AT_LEAST_AS_GOOD" if "BASELINE_DOMINATES" in per.values() else "NOT_SHOWN")
for det in DETS:
    Dd = S["detectors"][det]; L = {}
    for label in sorted({c.split("|")[0] for c in Dd["cells"]}):
        cs = [c for c in Dd["cells"] if c.split("|")[0] == label]; per = {e: rule([Dd["cells"][c]["comparisons"][e]["verdict"] for c in cs]) for e in ENERGY}; comb = combine(per)
        robc = [combine({e: rule([Dd["cells"][c]["comparisons"][e]["robustness"][j]["verdict"] for c in cs]) for e in ENERGY}) for j in range(4)]
        L[label] = dict(snr_bins=[c.split("|")[1] for c in cs], per_statistic=per, combined=comb, stable=bool(all(x == comb for x in robc)), combined_at_threshold_bounds=robc)
    Dd["labels"] = L
json.dump(S, open(os.path.join(OUT, "summary.json"), "w"), indent=1)
for det in DETS:
    Dd = S["detectors"][det]; print(f"\n{det}: background {Dd['background_windows']} (quiet {Dd['quiet_windows']}), positives {Dd['positive_windows']}; control validity {json.dumps(Dd['control_validity'])}")
    print(f"{'cell':34s}{'n':>4s}" + "".join(f"{m[:6]:>8s}" for m in METHODS) + "  native-only  energy-only")
    for c, X in Dd["cells"].items(): print(f"{c:34s}{X['n']:4d}" + "".join(f"{X['methods'][m]['recall']:8.2f}" for m in METHODS) + f"{X['native_only']['fraction']:11.2f}{X['energy_only']['fraction']:13.2f}")
    for label, x in Dd["labels"].items(): print("  ", label, x["combined"], "stable" if x["stable"] else "not stable", x["per_statistic"])
