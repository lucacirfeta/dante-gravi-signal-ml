"""Exploratory (not pre-registered): energy statistics that integrate over part of the map, computed from the stored patch-energy
grids of the centred O3b arm, against the multiscale statistic A1 and the peak statistic. Two families, each read exactly like the
other statistics (tail probability per endpoint against the quiet calibration windows, joint statistic over the five endpoints,
threshold at the block-bootstrap 99th percentile of the calibration windows):
  cluster_qXX  largest summed excess (patch mean minus 1) over an 8-connected group of patches above the XX-th percentile of the
               patch values of the calibration windows of that detector and endpoint;
  topK         mean of the K largest patch means (the committed top-k statistic has K = 68).
Usage: python explore_cluster_energy.py REPO DATA_CENTRED > exploratory_cluster_energy.txt
  DATA_CENTRED holds scores_pc.jsonl, scores_cloud.jsonl and the grid files they name (the layout used by pca_entry.py)."""
import sys, os, json, numpy as np
from scipy import ndimage
REPO, DATA = sys.argv[1:3]; sys.path.insert(0, REPO)
from src.pipeline_v3_multiscale.efficiency_v2_a1_runner import joint_surprise, ENDPOINT_LABELS
from src.pipeline_v3_multiscale.efficiency_v2_reference import raw_block_bootstrap_p99
D = REPO + "/scripts/diagnostics/gspy_o3b_centred"; A1 = json.load(open(REPO + "/config/dante_multiscale_efficiency_v2_a1.json"))["joint_null_calibration"]
rows, cache = {}, {}
for name in ("scores_pc.jsonl", "scores_cloud.jsonl"):
    for l in open(os.path.join(DATA, name)):
        r = json.loads(l)
        if r.get("error") or r.get("excluded"): continue
        if r["grid_file"] not in cache: cache[r["grid_file"]] = np.load(os.path.join(DATA, r["grid_file"]), mmap_mode="r")
        r["grid"] = np.asarray(cache[r["grid_file"]][r["grid_row"]], dtype=np.float64); rows[(r["detector"], float(r["gps_start"]))] = r
BG = [json.loads(l) for l in open(D + "/windows_background.jsonl")]; PO = [json.loads(l) for l in open(D + "/windows_positive.jsonl")]
get = lambda ws: [(w, rows[(w["detector"], float(w["gps_start"]))]) for w in ws if (w["detector"], float(w["gps_start"])) in rows]
r0 = next(iter(rows.values())); order = [int(np.argmin([abs(r0["grid"][i].mean() - r0["mean"][e]) for i in range(5)])) for e in ENDPOINT_LABELS]; assert sorted(order) == [0, 1, 2, 3, 4]
assert max(abs(r0["grid"][order[j]].mean() - r0["mean"][e]) for j, e in enumerate(ENDPOINT_LABELS)) < 1e-3, "grid rows do not match the stored mean statistic"
ST = np.ones((3, 3)); TOPK = (4, 8, 16, 32); QS = (99.0, 99.9)
def cluster(g, thr):
    m = g.reshape(37, 37); lab, n = ndimage.label(m > thr, structure=ST); return float(ndimage.sum(m - 1.0, lab, index=np.arange(1, n + 1)).max()) if n else 0.0
for det in ("H1", "L1"):
    cal = get([w for w in BG if w["detector"] == det and w["role"] == "calibration"]); held = get([w for w in BG if w["detector"] == det and w["role"] == "heldout"]); pos = get([w for w in PO if w["detector"] == det])
    thr = {q: {e: float(np.percentile(np.concatenate([r["grid"][order[j]] for _, r in cal]), q)) for j, e in enumerate(ENDPOINT_LABELS)} for q in QS}
    def stats(r):
        out = {"A1": r["native"], "peak": r["peak"], "top68": r["topk"]}
        for k in TOPK: out[f"top{k}"] = {e: float(np.sort(r["grid"][order[j]])[-k:].mean()) for j, e in enumerate(ENDPOINT_LABELS)}
        for q in QS: out[f"cluster_q{q:g}"] = {e: cluster(r["grid"][order[j]], thr[q][e]) for j, e in enumerate(ENDPOINT_LABELS)}
        return out
    sc, sh, sp = [stats(r) for _, r in cal], [stats(r) for _, r in held], [stats(r) for _, r in pos]; M = list(sc[0]); fl = {}; rate = {}
    for m in M:
        cbe = {e: np.sort(np.array([s[m][e] for s in sc], float)) for e in ENDPOINT_LABELS}
        t = raw_block_bootstrap_p99(np.array([joint_surprise(s[m], cbe, heldout=False)[0] for s in sc]), [str(w["file_start"]) for w, _ in cal], n_resamples=int(A1["bootstrap_resamples"]), seed=int(A1["bootstrap_seed"]), confidence=float(A1["bootstrap_confidence"]), percentile=float(A1["percentile"]))["point_p99"]
        fl[m] = np.array([joint_surprise(s[m], cbe, heldout=True)[0] for s in sp]) > t; rate[m] = float(np.mean(np.array([joint_surprise(s[m], cbe, heldout=True)[0] for s in sh]) > t))
    cell = np.array([w["cell"] for w, _ in pos]); cls = np.array([c.split("|")[0] for c in cell]); snr = np.array([w["target"]["snr"] for w, _ in pos]); dur = np.array([w["target"]["duration"] for w, _ in pos])
    print(f"== {det}  held-out quiet windows flagged (nominal 0.01): " + "  ".join(f"{m} {rate[m]:.3f}" for m in M))
    wl = (cls == "Whistle") & (snr < 15); med = np.median(dur[wl]); groups = [("Whistle long, SNR<15", wl & (dur > med)), ("Whistle short, SNR<15", wl & (dur <= med))] + [(c, cell == c) for c in dict.fromkeys(cell) if c.split("|")[0] in ("Whistle", "Scattered_Light", "Fast_Scattering", "Blip")]
    print(f"{'group':28s}   n | " + " ".join(f"{m:>13s}" for m in M) + " | A1-only/other-only against: " + ", ".join(M[1:]))
    for name, g in groups:
        if g.sum() < 30: continue
        print(f"{name:28s} {g.sum():3d} | " + " ".join(f"{fl[m][g].mean():13.2f}" for m in M) + " | " + "  ".join(f"{int((fl['A1'][g] & ~fl[m][g]).sum())}/{int((~fl['A1'][g] & fl[m][g]).sum())}" for m in M[1:]))
