"""Recall by class and Omicron SNR (figure of REPORT.md), plain matplotlib. Usage: python plot_recall.py [summary.json] [out.png]"""
import sys, json, pathlib, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
here = pathlib.Path(__file__).parent; src = sys.argv[1] if len(sys.argv) > 1 else here / "summary.json"; out = sys.argv[2] if len(sys.argv) > 2 else here / "recall_by_class_snr.png"
plt.rcParams.update({"font.size": 9, "axes.titlesize": 9, "axes.labelsize": 9, "legend.fontsize": 8, "xtick.labelsize": 7, "ytick.labelsize": 7, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titlelocation": "left", "legend.frameon": False, "savefig.dpi": 400, "savefig.bbox": "tight"})
S = json.load(open(src)); BINS = ["7.5-10", "10-15", "15-30", "30-100", "100+"]; EDGE = ["7.5", "10", "15", "30", "100"]
CLASSES = [("Blip", "Blip"), ("Blip_Low_Frequency", "Low-frequency\nblip"), ("Tomte", "Tomte"), ("Koi_Fish", "Koi fish"), ("Scattered_Light", "Slow\nscattering"), ("Fast_Scattering", "Fast\nscattering")]
METHODS = [("native_score", "DANTE native score", "o", "#0072B2"), ("peak", "peak energy", "s", "#A89060"), ("topk", "top-k patch energy", "^", "#4F7F70"), ("mean", "mean energy", "D", "#7F7F7F")]
fig, axes = plt.subplots(2, 6, figsize=(8.0, 3.9), sharex=True, sharey=True, gridspec_kw=dict(wspace=0.06, hspace=0.16))
for r, det in enumerate(("H1", "L1")):
    D = S["detectors"][det]["cells"]
    for c, (key, title) in enumerate(CLASSES):
        ax = axes[r, c]
        for j, (m, name, mk, col) in enumerate(METHODS):
            xs = [i for i, b in enumerate(BINS) if f"{key}|{b}" in D]
            if not xs: continue
            X = [D[f"{key}|{BINS[i]}"]["methods"][m] for i in xs]; y = np.array([x["recall"] for x in X]); lo = np.array([x["ci95"][0] for x in X]); hi = np.array([x["ci95"][1] for x in X])
            xo = np.array(xs) + (j - 1.5) * 0.11; focal = m == "native_score"
            ax.errorbar(xo, y, yerr=[np.clip(y - lo, 0, None), np.clip(hi - y, 0, None)], color=col, lw=0.7, ls="none", zorder=2 + 3 * focal)
            ax.plot(xo, y, color=col, marker=mk, ms=4.4 if focal else 3.4, lw=1.6 if focal else 0.9, zorder=3 + 3 * focal, label=name, mec="white", mew=0.4)
        ax.set_xlim(-0.5, 4.5); ax.set_ylim(-0.04, 1.04); ax.set_xticks(range(5)); ax.set_xticklabels(EDGE); ax.set_yticks([0, 0.5, 1])
        if r == 0: ax.set_title(title)
        if c == 0: ax.set_ylabel(f"{det}\nrecall at 1% false alarms")
h, l = axes[1, 0].get_legend_handles_labels(); fig.legend(h, l, loc="lower center", bbox_to_anchor=(0.5, 0.995), ncol=4, handlelength=1.6, columnspacing=1.6)
fig.supxlabel("Omicron SNR of the loudest catalogued trigger (lower edge of bin)", fontsize=9, y=-0.02); fig.savefig(out)
