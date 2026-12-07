"""Third benchmark entry: PCA reconstruction error of the stored patch-energy grids, on the two O3b arms (see PROTOCOL.md).
No strain is read. Written and frozen before any PCA score exists.

Usage: python pca_entry.py REPO DATA_32S DATA_CENTRED OUT
  DATA_* hold the per-window outputs as stored on disk: scores_pc.jsonl, scores_cloud.jsonl and the grid files they name.
"""
import sys, os, json, hashlib, numpy as np
from scipy.stats import binomtest
REPO, D32, DCEN, OUT = sys.argv[1:5]; sys.path.insert(0, REPO)
from src.pipeline_v3_multiscale.efficiency_v2_a1_runner import joint_surprise, ENDPOINT_LABELS
from src.pipeline_v3_multiscale.efficiency_v2_reference import raw_block_bootstrap_p99
C = json.load(open(os.path.join(REPO, "config/dante_pca_entry_v1.json"))); M = C["method"]; CF = C["training_and_cross_fitting"]; SEED = int(CF["seed"]); NF = int(CF["folds"])
A1 = json.load(open(os.path.join(REPO, "config/dante_multiscale_efficiency_v2_a1.json")))["joint_null_calibration"]; PCT = float(A1["percentile"]); FA = 1 - PCT / 100; ALPHA = 0.05
B = int(os.environ.get("PCA_BOOT", "2000")); DETS = ("H1", "L1"); PAIRS = [tuple(p) for p in C["comparisons"]]; S = os.path.join(REPO, "scripts/diagnostics")
def jl(p): return [json.loads(l) for l in open(p)]
def load(d):
    rows = {}; cache = {}
    for name in ("scores_pc.jsonl", "scores_cloud.jsonl"):
        for r in jl(os.path.join(d, name)):
            if r["error"] or r["excluded"]: continue
            if r["grid_file"] not in cache: cache[r["grid_file"]] = np.load(os.path.join(d, r["grid_file"]), mmap_mode="r")
            r["grid"] = cache[r["grid_file"]][r["grid_row"]]; rows[(r["detector"], float(r["gps_start"]))] = r
    return rows
def feat(g): return np.log(np.maximum(np.asarray(g, dtype=np.float64), float(M["floor"]))).reshape(-1)
def fold(det, f): return int(hashlib.sha256(f"{SEED}|pca-fold|{det}|{f}".encode()).hexdigest()[:8], 16) % NF
def fit(X, k=None):
    mu = X.mean(0); sd = np.maximum(X.std(0), 1e-6); Z = (X - mu) / sd; _, s, Vt = np.linalg.svd(Z, full_matrices=False); ev = np.cumsum(s ** 2) / np.sum(s ** 2)
    if k is None: k = int(np.clip(np.searchsorted(ev, float(M["explained_variance"])) + 1, int(M["k_min"]), int(M["k_max"])))
    return dict(mu=mu, sd=sd, V=Vt[:k], k=int(k), explained=float(ev[k - 1]))
def score(m, X):
    Z = (X - m["mu"]) / m["sd"]; R = Z - (Z @ m["V"].T) @ m["V"]; return (R ** 2).mean(1)
def crossfit(X, files, det, train, k=None):
    """Scores for all rows: training rows by the model of the other folds, the others by the model of all training rows."""
    f = np.array([fold(det, x) for x in files]); full = fit(X[train], k); out = score(full, X); ks = [full["k"]]
    for j in range(NF):
        te = train & (f == j)
        if te.any(): m = fit(X[train & (f != j)], k); out[te] = score(m, X[te]); ks.append(m["k"])
    return out, dict(k_full=full["k"], explained_full=full["explained"], k_folds=ks[1:], n_train=int(train.sum()))
def holm(p):
    p = np.asarray(p, float); o = np.argsort(p); adj = np.empty(len(p)); run = 0.0
    for i, q in enumerate(o): run = max(run, min(1.0, (len(p) - i) * p[q])); adj[q] = run
    return adj
def mcnemar(a, b):
    n10, n01 = int((a & ~b).sum()), int((~a & b).sum()); return n10, n01, (1.0 if n10 + n01 == 0 else float(binomtest(n10, n10 + n01, 0.5).pvalue))
def table(cells_of, files, flags, methods, rng):
    """Recall per cell with file-bootstrap interval (fixed thresholds) and the pre-registered paired comparisons."""
    out = {}; tests = []
    for c in dict.fromkeys(cells_of):
        sel = np.flatnonzero(cells_of == c); uf = np.unique(files[sel]); groups = [sel[files[sel] == f] for f in uf]; draws = [np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))]) for _ in range(B)]
        X = dict(n=int(len(sel)), files=int(len(uf)), methods={m: dict(recall=float(flags[m][sel].mean()), ci95=[float(v) for v in np.percentile([flags[m][d].mean() for d in draws], [2.5, 97.5])]) for m in methods}, comparisons={})
        for a, b in PAIRS:
            n10, n01, p = mcnemar(flags[a][sel], flags[b][sel]); X["comparisons"][f"{a}_vs_{b}"] = dict(first_only=n10, second_only=n01, p=p); tests.append((c, f"{a}_vs_{b}"))
        out[c] = X
    return out, tests
def finish(R):   # Holm over the cells of an arm (both detectors), separately for each comparison; per-class labels
    for a, b in PAIRS:
        key = f"{a}_vs_{b}"; items = [(det, c) for det in DETS for c in R[det]["cells"]]; adj = holm([R[det]["cells"][c]["comparisons"][key]["p"] for det, c in items])
        for (det, c), q in zip(items, adj):
            x = R[det]["cells"][c]["comparisons"][key]; x["p_holm"] = float(q); x["verdict"] = "NOT_SIGNIFICANT" if q >= ALPHA else (f"{a.upper()}_BETTER" if x["first_only"] > x["second_only"] else f"{b.upper()}_BETTER")
        for det in DETS:
            L = R[det].setdefault("labels", {})
            for label in dict.fromkeys(c.split("|")[0] for c in R[det]["cells"]):
                v = [R[det]["cells"][c]["comparisons"][key]["verdict"] for c in R[det]["cells"] if c.split("|")[0] == label]; up, dn = f"{a.upper()}_BETTER" in v, f"{b.upper()}_BETTER" in v
                L.setdefault(label, {})[key] = f"{a.upper()}_ABOVE_{b.upper()}" if up and not dn else (f"{b.upper()}_ABOVE_{a.upper()}" if dn and not up else "NOT_RESOLVED")
    return R
os.makedirs(OUT, exist_ok=True); SUM = {"contract_id": C["contract_id"], "bootstrap_replicates": B, "arm_32s": {}, "arm_centred": {}}; pca_rows = []
# ---- arm 1: 32 s control ----
rows = load(D32); BG = jl(S + "/gspy_o3b_control/windows_background.jsonl"); PO = jl(S + "/gspy_o3b_control/windows_positive.jsonl"); M32 = ("native", "peak", "topk", "mean", "pca")
for kname, kfix in [("rule", None)] + [(f"k{k}", int(k)) for k in M["sensitivity_k"]]:
    R = {}
    for det in DETS:
        bg = [w for w in BG if w["detector"] == det]; po = [w for w in PO if w["detector"] == det]; uniq = {(w["gps_start"]): w for w in bg + po}; keys = sorted(uniq); pos_of = {g: i for i, g in enumerate(keys)}
        X = np.stack([feat(rows[(det, g)]["grid"]) for g in keys]); files = np.array([uniq[g]["file_start"] for g in keys]); quiet_g = {w["gps_start"] for w in bg if w["quiet"]}; train = np.array([g in quiet_g for g in keys])
        sc, info = crossfit(X, files, det, train, kfix); val = {"native": np.array([rows[(det, g)]["native_score"] for g in keys]), "pca": sc, **{m: np.array([rows[(det, g)][m] for g in keys]) for m in ("peak", "topk", "mean")}}
        T = {m: float(np.percentile(val[m][train], PCT)) for m in M32}; pi = np.array([pos_of[w["gps_start"]] for w in po]); cells_of = np.array([w["cell"] for w in po])
        cells, _ = table(cells_of, files[pi], {m: val[m][pi] > T[m] for m in M32}, M32, np.random.default_rng(SEED + DETS.index(det)))
        R[det] = dict(model=info, thresholds=T, quiet_windows=int(train.sum()), random_background_above_threshold={m: float(np.mean([val[m][pos_of[w["gps_start"]]] > T[m] for w in bg])) for m in M32}, cells=cells)
        if kfix is None: pca_rows += [dict(arm="32s", detector=det, gps_start=g, pca=float(sc[i])) for g, i in pos_of.items()]
    SUM["arm_32s"][kname] = finish(R)
# ---- arm 2: centred multiscale ----
rows = load(DCEN); BG = jl(S + "/gspy_o3b_centred/windows_background.jsonl"); PO = jl(S + "/gspy_o3b_centred/windows_positive.jsonl"); MC = ("native", "peak", "topk", "mean", "pca")
for kname, kfix in [("rule", None)] + [(f"k{k}", int(k)) for k in M["sensitivity_k"]]:
    R = {}
    for det in DETS:
        ws = [w for w in BG + PO if w["detector"] == det]; keys = [w["gps_start"] for w in ws]; files = np.array([w["file_start"] for w in ws]); role = np.array([w["role"] if w["stratum"] == "background" else "positive" for w in ws]); cal = role == "calibration"; held = role == "heldout"; pos = role == "positive"
        val = {m: {e: np.array([rows[(det, g)][m][e] for g in keys]) for e in ENDPOINT_LABELS} for m in MC[:4]}; val["pca"] = {}; info = {}
        for i, e in enumerate(ENDPOINT_LABELS):
            X = np.stack([feat(rows[(det, g)]["grid"][i]) for g in keys]); val["pca"][e], info[e] = crossfit(X, files, det, cal, kfix)
        D = dict(model=info, methods={}); fl = {}; flm = {}
        for m in MC:
            cbe = {e: np.sort(val[m][e][cal]) for e in ENDPOINT_LABELS}; J = np.array([joint_surprise({e: val[m][e][i] for e in ENDPOINT_LABELS}, cbe, heldout=not cal[i])[0] for i in range(len(keys))])
            thr = raw_block_bootstrap_p99(J[cal], [str(f) for f in files[cal]], n_resamples=int(A1["bootstrap_resamples"]), seed=int(A1["bootstrap_seed"]), confidence=float(A1["bootstrap_confidence"]), percentile=PCT)
            k = int((J[held] > thr["point_p99"]).sum()); D["methods"][m] = dict(threshold=thr, heldout_flagged=k, heldout_rate=k / int(held.sum()), heldout_p_one_sided_greater=float(binomtest(k, int(held.sum()), FA, alternative="greater").pvalue))
            fl[m] = J > thr["point_p99"]; flm[m] = J > float(np.percentile(J[held], PCT))
        for m, q in zip(MC, holm([D["methods"][m]["heldout_p_one_sided_greater"] for m in MC])): D["methods"][m]["heldout_p_holm_over_methods"] = float(q)
        D["rate_check_failed"] = bool(any(v["heldout_p_holm_over_methods"] < ALPHA for v in D["methods"].values())); pi = np.flatnonzero(pos); cells_of = np.array([w.get("cell", "") for w in ws])[pi]
        D["cells"], _ = table(cells_of, files[pi], {m: fl[m][pi] for m in MC}, MC, np.random.default_rng(SEED + DETS.index(det))); D["matched_rate_cells"], _ = table(cells_of, files[pi], {m: flm[m][pi] for m in MC}, MC, np.random.default_rng(SEED + DETS.index(det)))
        R[det] = D
        if kfix is None: pca_rows += [dict(arm="centred", detector=det, gps_start=g, pca={e: float(val["pca"][e][i]) for e in ENDPOINT_LABELS}) for i, g in enumerate(keys)]
    R = finish(R); Rm = finish({det: dict(cells=R[det]["matched_rate_cells"]) for det in DETS})
    for det in DETS: R[det]["matched_rate_labels"] = Rm[det]["labels"]
    SUM["arm_centred"][kname] = R
json.dump(SUM, open(os.path.join(OUT, "summary.json"), "w"), indent=1); open(os.path.join(OUT, "pca_scores.jsonl"), "w").write("".join(json.dumps(r) + "\n" for r in pca_rows))
for arm, methods in (("arm_32s", M32), ("arm_centred", MC)):
    for det in DETS:
        D = SUM[arm]["rule"][det]; print(f"\n{arm} {det} model {json.dumps(D['model'])[:160]}"); print(f"  {'cell':26s}{'n':>4s}" + "".join(f"{m:>8s}" for m in methods))
        for c, X in D["cells"].items(): print(f"  {c:26s}{X['n']:4d}" + "".join(f"{X['methods'][m]['recall']:8.2f}" for m in methods))
        for label, x in D["labels"].items(): print("   ", label, x)
