"""Pre-registered analysis of arm A2 (see PROTOCOL.md).

Usage: python analyze_a2.py REPO OUT [O4a|all]
  OUT holds scores.jsonl (and validation_o4a.json). With "O4a" only the within-run endpoint E0 and the O4a part of E5 are
  computed (the O4b arm has not been run yet); with "all" every endpoint.
"""
import sys, os, json, csv, hashlib, numpy as np
from scipy.stats import spearmanr
REPO, OUT = sys.argv[1:3]; SCOPE = sys.argv[3] if len(sys.argv) > 3 else "all"
D = os.path.join(REPO, "scripts/diagnostics/o4b_a2"); C = json.load(open(os.path.join(REPO, "config/dante_o4b_a2_4k_population_v1.json")))
WS = json.load(open(os.path.join(D, "windows_summary.json"))); DETS = C["common"]["detectors"]; METHODS = ("native_score", "peak", "topk", "mean"); B, SEED = int(os.environ.get("A2_BOOT", "10000")), 20261207
RUNS = ("O4a",) if SCOPE == "O4a" else ("O4a", "O4b")
gate = {"window_list_sha256_equal": {r: hashlib.sha256(open(os.path.join(D, f"windows_{r}.jsonl"), "rb").read()).hexdigest() == WS["runs"][r]["window_list_sha256"] for r in ("O4a", "O4b")}}
listed = {r: {(w["detector"], float(w["gps_start"])): w for w in map(json.loads, open(os.path.join(D, f"windows_{r}.jsonl")))} for r in RUNS}
rows = {}; n_err = 0
for l in open(os.path.join(OUT, "scores.jsonl")):
    r = json.loads(l)
    if r["error"]: n_err += 1; continue
    rows[(r["detector"], float(r["gps_start"]))] = r
cal = {d: [] for d in DETS}
for r in csv.DictReader(open(os.path.join(D, "o4a_native_calibration_scores.csv"))): cal[r["detector"]].append(float(r["native_score"]))
T99 = C["frozen_inputs"]["native_p99"]; T90 = {d: float(np.percentile(cal[d], 90)) for d in DETS}
gate["frozen_p99_equals_calibration_percentile"] = {d: bool(abs(np.percentile(cal[d], 99) - T99[d]) < 1e-12) for d in DETS}
V = json.load(open(os.path.join(OUT, "validation_o4a.json")))["summary"]
gate["chain_validation"] = dict(computed=V["computed"], image_sha256_equal=V["image_sha256_equal"], raw_context_sha256_equal=V["raw_context_sha256_equal"], max_abs_score_difference=V["max_abs_score_difference"])
data = {}; cov = {}
for run in RUNS:
    for det in DETS:
        ws = [w for k, w in listed[run].items() if k[0] == det]; got = [rows.get((det, float(w["gps_start"]))) for w in ws]
        missing = sum(g is None for g in got); excl = [g for g in got if g is not None and g["excluded"]]; ok = [g for g in got if g is not None and not g["excluded"]]
        cov[f"{run}|{det}"] = dict(listed=len(ws), scored=len(ok), excluded_nonfinite=len(excl), missing=missing)
        for st in {w["stratum"] for w in ws}:
            n_l = sum(w["stratum"] == st for w in ws); n_x = sum(g["stratum"] == st for g in excl); cov[f"{run}|{det}"][f"nonfinite_fraction_{st}"] = n_x / n_l
            sel = [g for g in ok if g["stratum"] == st]; files = sorted({g["file_start"] for g in sel})
            data[(run, det, st)] = {m: [np.array([g[m] for g in sel if g["file_start"] == f], float) for f in files] for m in METHODS}
gate["coverage"] = cov; gate["error_rows_open_or_superseded"] = n_err
complete = (all(gate["window_list_sha256_equal"].values()) and all(gate["frozen_p99_equals_calibration_percentile"].values()) and all(c["missing"] == 0 for c in cov.values())
            and V["computed"] == V["image_sha256_equal"] == V["raw_context_sha256_equal"] and V["max_abs_score_difference"] < 1e-5
            and all(np.isfinite(np.concatenate(v)).all() for d in data.values() for v in d.values()))
print("gate", json.dumps(gate)); print("COMPLETE_AND_GATE_PASS", complete)
if not complete: sys.exit("gate not passed: analysis stopped")
flags = [f"{k}: non-finite exclusions above 2% in a stratum" for k, c in cov.items() if any(v > 0.02 for kk, v in c.items() if kk.startswith("nonfinite_fraction_"))]
rng = np.random.default_rng(SEED); STR_B = [s["id"] for s in C["populations"]["O4b"]["strata"]]
Wt = {d: np.array([WS["runs"]["O4b"]["detectors"][d]["strata"][s]["admissible_windows"] for s in STR_B], float) for d in DETS}
def cat(x): return np.concatenate(x)
def resample(files): return [files[i] for i in rng.integers(0, len(files), len(files))]
def rate(files, t): v = cat(files); return float((v > t).mean())
def rate_b(det, m, t, boot=False):
    r = np.array([rate(resample(data[("O4b", det, s)][m]) if boot else data[("O4b", det, s)][m], t) for s in STR_B]); return float((Wt[det] * r).sum() / Wt[det].sum()), r
def ci(x, level=95):
    x = np.asarray(x, float); a = (100 - level) / 2; return [float(np.nanpercentile(x, a)), float(np.nanpercentile(x, 100 - a))]
def label(c): return "HOLDS" if (c[0] >= 0.5 and c[1] <= 2) else "DRIFT" if (c[1] < 0.5 or c[0] > 2) else "NOT_RESOLVED"
S = dict(gate=gate, flags=flags, bootstrap=dict(resamples=B, seed=SEED, unit="4096 s file, within strata for O4b"), frozen_thresholds=dict(p99=T99, p90_of_calibration=T90), E0={}, E5={})
for det in DETS:
    A = data[("O4a", det, "O4A")]; nA = len(cat(A["native_score"]))
    for name, t in (("p99", T99[det]), ("p90", T90[det])):
        bs = [rate(resample(A["native_score"]), t) for _ in range(B)]
        S["E0"][f"{det}|{name}"] = dict(threshold=t, n=nA, files=len(A["native_score"]), exceedances=int((cat(A["native_score"]) > t).sum()), rate=rate(A["native_score"], t), ci95=ci(bs), nominal=0.01 if name == "p99" else 0.10)
def spearman_block(run, det, strata):
    files = {m: sum((data[(run, det, s)][m] for s in strata), []) for m in METHODS}; out = {}
    for m in METHODS[1:]:
        x, y = cat(files["native_score"]), cat(files[m]); bs = []
        for _ in range(1000):
            idx = rng.integers(0, len(files[m]), len(files[m])); bs.append(spearmanr(cat([files["native_score"][i] for i in idx]), cat([files[m][i] for i in idx])).statistic)
        tx, ty = np.percentile(x, 99), np.percentile(y, 99)
        out[m] = dict(spearman=float(spearmanr(x, y).statistic), ci95=ci(bs), n=len(x), above_native_p99=int((x > tx).sum()), above_both_own_p99=int(((x > tx) & (y > ty)).sum()))
    return out
for det in DETS: S["E5"][f"O4a|{det}"] = spearman_block("O4a", det, ["O4A"])
if SCOPE != "O4a":
    S.update(E1={}, E2={}, E3={}, E4={})
    for det in DETS:
        A = data[("O4a", det, "O4A")]
        for key, t, level in (("E1", T99[det], 97.5), ("E2", T90[det], 95)):
            ra, (rb, per) = rate(A["native_score"], t), rate_b(det, "native_score", t); bs = []
            for _ in range(B):
                a = rate(resample(A["native_score"]), t); bs.append(rate_b(det, "native_score", t, True)[0] / a if a > 0 else np.nan)
            c = ci(bs, level); S[key][det] = dict(threshold=t, rate_o4a=ra, rate_o4b=rb, rate_o4b_by_stratum=dict(zip(STR_B, map(float, per))), ratio=(rb / ra if ra > 0 else None),
                                                 interval_level=level, interval=c, ci95=ci(bs), undefined_resamples=int(np.isnan(bs).sum()), verdict=label(c))
        for m in METHODS:
            for q in (99, 90):
                t = float(np.percentile(cat(A[m]), q)); nom = 1 - q / 100; rb, per = rate_b(det, m, t); bs = []
                for _ in range(B):
                    tb = float(np.percentile(cat(resample(A[m])), q)); bs.append(rate_b(det, m, tb, True)[0] / nom)
                c = ci(bs); S["E3"][f"{det}|{m}|p{q}"] = dict(threshold_from_o4a_arm=t, rate_o4b=rb, rate_o4b_by_stratum=dict(zip(STR_B, map(float, per))), ratio_to_nominal=rb / nom, ci95=c, verdict=label(c))
        thr = {"native_frozen_p99": ("native_score", T99[det])}
        for m in METHODS:
            for q in (99, 90): thr[f"{m}_o4a_arm_p{q}"] = (m, float(np.percentile(cat(A[m]), q)))
        w13 = Wt[det][[0, 2]]
        for name, (m, t) in thr.items():
            def diff(boot):
                r = [rate(resample(data[("O4b", det, s)][m]) if boot else data[("O4b", det, s)][m], t) for s in STR_B]; return r[1] - float((w13 * np.array([r[0], r[2]])).sum() / w13.sum()), r
            d0, r0 = diff(False); bs = [diff(True)[0] for _ in range(B)]; c = ci(bs)
            S["E4"][f"{det}|{name}"] = dict(threshold=t, rate_by_stratum=dict(zip(STR_B, map(float, r0))), difference_E2_minus_others=d0, ci95=c, excess=bool(c[0] > 0))
        S["E5"][f"O4b|{det}"] = spearman_block("O4b", det, STR_B)
    S["E4_labels"] = {}
    for name in sorted({k.split("|", 1)[1] for k in S["E4"]}):
        h1, l1 = S["E4"][f"H1|{name}"]["excess"], S["E4"][f"L1|{name}"]["excess"]; S["E4_labels"][name] = "CONFIRMED" if (h1 and not l1) else "NOT_SPECIFIC" if (h1 and l1) else "NOT_CONFIRMED"
json.dump(S, open(os.path.join(OUT, "summary_O4a_arm.json" if SCOPE == "O4a" else "summary.json"), "w"), indent=1)
print(json.dumps({k: v for k, v in S.items() if k != "gate"}, indent=1))
