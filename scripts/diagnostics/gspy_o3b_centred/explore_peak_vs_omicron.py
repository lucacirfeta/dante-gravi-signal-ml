"""Exploratory (not pre-registered): how closely the peak-energy statistic tracks the catalogued Omicron SNR on the positive windows
of the two O3b arms. Uses the committed scores only. Usage: python explore_peak_vs_omicron.py REPO > exploratory_peak_vs_omicron.txt"""
import sys, json, gzip, numpy as np
from scipy.stats import spearmanr
R = sys.argv[1] + "/scripts/diagnostics"
def load(p): return [json.loads(l) for l in (gzip.open(p, "rt") if p.endswith(".gz") else open(p))]
def line(name, pk, nat, snr):
    r = np.sqrt(2 * pk) / snr; return f"{name:22s} n={len(snr):4d}  rho(peak,SNR) {spearmanr(pk, snr)[0]:.2f}  rho(native,SNR) {spearmanr(nat, snr)[0]:.2f}  sqrt(2 peak)/SNR median {np.median(r):.2f} [16-84%: {np.percentile(r, 16):.2f}, {np.percentile(r, 84):.2f}]"
sc = {(r["detector"], r["gps_start"]): r for r in load(R + "/gspy_o3b_control/scores.jsonl.gz")}; P = load(R + "/gspy_o3b_control/windows_positive.jsonl")
print("32 s control, glitch at natural position: peak of the 32 s map and native score against the catalogue SNR of the loudest trigger")
for det in ("H1", "L1"):
    w = [x for x in P if x["detector"] == det]; snr = np.array([x["loudest"]["snr"] for x in w]); cls = np.array([x["cell"].split("|")[0] for x in w])
    pk = np.array([sc[(det, x["gps_start"])]["peak"] for x in w]); nat = np.array([sc[(det, x["gps_start"])]["native_score"] for x in w]); print(" ", det, line("all", pk, nat, snr))
    for c in sorted(set(cls)):
        s = cls == c
        if s.sum() >= 50: print("    ", line(c, pk[s], nat[s], snr[s]))
sc = {(r["detector"], r["gps_start"]): r for r in load(R + "/gspy_o3b_centred/scores.jsonl.gz")}; P = load(R + "/gspy_o3b_centred/windows_positive.jsonl"); E = ("0.5", "1", "2", "4")
print("\ncentred arm: largest value over the four centred crops against the catalogue SNR of the target")
for det in ("H1", "L1"):
    w = [x for x in P if x["detector"] == det]; snr = np.array([x["target"]["snr"] for x in w]); cls = np.array([x["cell"].split("|")[0] for x in w])
    pk = np.array([max(sc[(det, x["gps_start"])]["peak"][e] for e in E) for x in w]); nat = np.array([max(sc[(det, x["gps_start"])]["native"][e] for e in E) for x in w]); print(" ", det, line("all", pk, nat, snr))
    for c in sorted(set(cls)):
        s = cls == c; print("    ", line(c, pk[s], nat[s], snr[s]))
