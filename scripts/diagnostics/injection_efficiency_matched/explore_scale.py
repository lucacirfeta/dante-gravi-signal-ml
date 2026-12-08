"""Exploratory (not pre-registered): amplitude scale of the injections. The injected signal-to-noise ratio is the optimal matched-filter
value of the whole waveform (src/core/injection.py, compute_snr); the catalogue value is that of the loudest Omicron tile, which the
peak statistic reproduces as sqrt(2 E_peak). This script expresses the stored injection trials in the second scale.
Usage: python explore_scale.py REPO > exploratory_scale.txt     also writes exploratory_scale_cells.csv next to this file."""
import sys, csv, gzip, os, numpy as np
D = sys.argv[1] + "/scripts/diagnostics/injection_efficiency_matched"; CR = ("e_0.5", "e_1", "e_2", "e_4")
def load(name): return list(csv.DictReader(gzip.open(os.path.join(D, name), "rt")))
T, C = load("trials_matched.csv.gz"), load("clean_matched.csv.gz"); pk = lambda r: float(np.sqrt(2 * max(float(r[k]) for k in CR)))
print("sqrt(2 E_peak), largest over the four centred crops. Windows without injection:")
for det in ("H1", "L1"):
    x = np.array([pk(r) for r in C if r["detector"] == det]); print(f"  {det} n={len(x)} median {np.median(x):.2f}  90th percentile {np.percentile(x, 90):.2f}  99th percentile {np.percentile(x, 99):.2f}")
rows = []; print("\ndetector morphology injected_snr n | median sqrt(2 E_peak) | ratio to injected | recall A1 | recall joint peak")
for det in ("H1", "L1"):
    for mor in sorted({r["morphology"] for r in T}):
        for snr in sorted({float(r["snr"]) for r in T}):
            g = [r for r in T if r["detector"] == det and r["morphology"] == mor and float(r["snr"]) == snr]; x = np.array([pk(r) for r in g])
            row = dict(detector=det, morphology=mor, injected_snr=int(snr), n=len(g), median_peak_scale=round(float(np.median(x)), 3), ratio=round(float(np.median(x / snr)), 3),
                       recall_a1=round(float(np.mean([r["a1"] == "True" for r in g])), 3), recall_peak=round(float(np.mean([r["base"] == "True" for r in g])), 3)); rows.append(row)
            print(f"  {det} {mor:14s} {int(snr):3d} {len(g):4d} | {row['median_peak_scale']:6.2f} | {row['ratio']:.2f} | {row['recall_a1']:.2f} | {row['recall_peak']:.2f}")
w = csv.DictWriter(open(os.path.join(D, "exploratory_scale_cells.csv"), "w", newline=""), fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print("\nmedian ratio at injected SNR 24 and above, both detectors:")
for mor in sorted({r["morphology"] for r in rows}): print(f"  {mor:14s} {np.median([r['ratio'] for r in rows if r['morphology'] == mor and r['injected_snr'] >= 24]):.2f}")
