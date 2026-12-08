"""Exploratory (not pre-registered): catalogued Whistles of the centred arm that the centred crops do not see, by catalogue peak frequency.
Uses the committed scores only. Usage: python explore_unseen_whistles.py REPO > exploratory_unseen_whistles.txt"""
import sys, json, gzip, numpy as np
R = sys.argv[1] + "/scripts/diagnostics/gspy_o3b_centred"
sc = {(r["detector"], r["gps_start"]): r for r in map(json.loads, gzip.open(R + "/scores.jsonl.gz", "rt"))}; P = [json.loads(l) for l in open(R + "/windows_positive.jsonl")]
print("ratio = sqrt(2 x largest peak energy over the four centred crops) / catalogue SNR of the target")
for det in ("H1", "L1"):
    w = [x for x in P if x["detector"] == det and x["cell"].startswith("Whistle")]; snr = np.array([x["target"]["snr"] for x in w]); pf = np.array([x["target"]["peak_frequency"] for x in w])
    ratio = np.sqrt(2 * np.array([max(sc[(det, x["gps_start"])]["peak"][e] for e in ("0.5", "1", "2", "4")) for x in w])) / snr
    print(f"{det} Whistle n={len(w)}: fraction with ratio < 0.5 = {np.mean(ratio < 0.5):.2f}; catalogue peak frequency quartiles {np.percentile(pf, [25, 50, 75]).round(0)} Hz")
    for lo, hi in ((0, 512), (512, 1024), (1024, 1536), (1536, 1800), (1800, 2049)):
        s = (pf >= lo) & (pf < hi)
        if s.sum(): print(f"   peak frequency {lo:4d}-{hi:4d} Hz: n={s.sum():3d}  median ratio {np.median(ratio[s]):.2f}  fraction with ratio < 0.5: {np.mean(ratio[s] < 0.5):.2f}  median SNR {np.median(snr[s]):.1f}")
    for b in ("7.5-10", "10-15", "15-30", "30-100"):
        s = np.array([x["cell"].endswith(b) for x in w])
        if s.any(): print(f"   SNR {b}: n={s.sum():3d}  fraction with ratio < 0.5: {np.mean(ratio[s] < 0.5):.2f}")
