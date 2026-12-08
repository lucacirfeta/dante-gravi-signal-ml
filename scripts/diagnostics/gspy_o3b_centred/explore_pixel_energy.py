"""Exploratory (not pre-registered): pixel-level integrated energy (output of pixel_energy.py) against the multiscale statistic A1
and the peak statistic, on the windows of the centred O3b arm that pixel_energy.py was run on. Every statistic is read in the same
way and on the same quiet calibration windows (those present in the pixel file): tail probability per endpoint, joint statistic
over the five endpoints, threshold at the block-bootstrap 99th percentile.
Usage: python explore_pixel_energy.py REPO PIXEL_JSONL > exploratory_pixel_energy.txt"""
import sys, json, gzip, numpy as np
REPO, PIX = sys.argv[1:3]; sys.path.insert(0, REPO)
from src.pipeline_v3_multiscale.efficiency_v2_a1_runner import joint_surprise, ENDPOINT_LABELS
from src.pipeline_v3_multiscale.efficiency_v2_reference import raw_block_bootstrap_p99
D = REPO + "/scripts/diagnostics/gspy_o3b_centred"; A1 = json.load(open(REPO + "/config/dante_multiscale_efficiency_v2_a1.json"))["joint_null_calibration"]
sc = {(r["detector"], float(r["gps_start"])): r for r in map(json.loads, gzip.open(D + "/scores.jsonl.gz", "rt")) if not r["error"] and not r["excluded"]}
px = {(r["detector"], float(r["gps_start"])): r for r in map(json.loads, open(PIX)) if not r["error"]}
BG = [json.loads(l) for l in open(D + "/windows_background.jsonl")]; PO = [json.loads(l) for l in open(D + "/windows_positive.jsonl")]
def stats(k):
    out = {"A1": sc[k]["native"], "peak": sc[k]["peak"]}; p = px[k]
    for n in ("16", "64", "256", "1024"): out[f"top{n}px"] = {e: p["top"][e][n] for e in ENDPOINT_LABELS}
    for t in ("3", "4", "6", "9"): out[f"cluster>{t}"] = {e: p["cluster"][e][t] for e in ENDPOINT_LABELS}
    return out
print("largest difference between the recomputed and the committed peak:", max(abs(px[k]["peak"][e] - sc[k]["peak"][e]) for k in px for e in ENDPOINT_LABELS))
for det in ("H1", "L1"):
    key = lambda w: (w["detector"], float(w["gps_start"])); cal = [w for w in BG if w["detector"] == det and w["role"] == "calibration" and key(w) in px and key(w) in sc]; pos = [w for w in PO if w["detector"] == det and key(w) in px and key(w) in sc]
    s_c, s_p = [stats(key(w)) for w in cal], [stats(key(w)) for w in pos]; M = list(s_c[0]); fl = {}
    for m in M:
        cbe = {e: np.sort(np.array([s[m][e] for s in s_c], float)) for e in ENDPOINT_LABELS}
        t = raw_block_bootstrap_p99(np.array([joint_surprise(s[m], cbe, heldout=False)[0] for s in s_c]), [str(w["file_start"]) for w in cal], n_resamples=int(A1["bootstrap_resamples"]), seed=int(A1["bootstrap_seed"]), confidence=float(A1["bootstrap_confidence"]), percentile=float(A1["percentile"]))["point_p99"]
        fl[m] = np.array([joint_surprise(s[m], cbe, heldout=True)[0] for s in s_p]) > t
    cell = np.array([w["cell"] for w in pos]); cls = np.array([c.split("|")[0] for c in cell]); snr = np.array([w["target"]["snr"] for w in pos]); dur = np.array([w["target"]["duration"] for w in pos])
    wl = (cls == "Whistle") & (snr < 15); med = np.median(dur[wl]); groups = [("Whistle long, SNR<15", wl & (dur > med)), ("Whistle short, SNR<15", wl & (dur <= med))] + [(c, cell == c) for c in dict.fromkeys(cell)]
    print(f"== {det}: {len(cal)} quiet calibration windows, {len(pos)} positives; Whistle median duration {med:.3f} s")
    print(f"{'group':26s}   n | " + " ".join(f"{m:>10s}" for m in M) + " | A1-only/other-only against: " + ", ".join(M[1:]))
    for name, g in groups:
        if g.sum() >= 30: print(f"{name:26s} {g.sum():3d} | " + " ".join(f"{fl[m][g].mean():10.2f}" for m in M) + " | " + "  ".join(f"{int((fl['A1'][g] & ~fl[m][g]).sum())}/{int((~fl['A1'][g] & fl[m][g]).sum())}" for m in M[1:]))
