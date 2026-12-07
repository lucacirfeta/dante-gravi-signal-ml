"""Figures of the benchmark paper, from the committed summaries and scores only. Plain matplotlib.
Usage: python make_figures.py REPO [OUT_DIR]      (default OUT_DIR: paper_draft/benchmark_v1/figures)"""
import sys, json, gzip, pathlib, numpy as np, matplotlib
import matplotlib.pyplot as plt
BINS = ["7.5-10", "10-15", "15-30", "30-100", "100+"]; EDGE = ["7.5", "10", "15", "30", "100"]
COL = {"dante": "#0072B2", "peak": "#A89060", "topk": "#4F7F70", "mean": "#7F7F7F"}
def _jl(p): return [json.loads(l) for l in (gzip.open(p, "rt") if str(p).endswith(".gz") else open(p))]
def recall_grid(rows, classes, methods, ylabel="recall at 1% false alarms"):
    """rows: [(row label, cells)], cells[f"{class}|{bin}"]["methods"][key] = {recall, ci95}; methods: [(key, name, marker, colour, focal)]."""
    fig, axes = plt.subplots(len(rows), len(classes), figsize=(8.0, 3.9), sharex=True, sharey=True, gridspec_kw=dict(wspace=0.06, hspace=0.16), squeeze=False)
    for r, (rlab, D) in enumerate(rows):
        for c, (key, title) in enumerate(classes):
            ax = axes[r, c]
            for j, (m, name, mk, col, focal) in enumerate(methods):
                xs = [i for i, b in enumerate(BINS) if f"{key}|{b}" in D]
                if not xs: continue
                X = [D[f"{key}|{BINS[i]}"]["methods"][m] for i in xs]; y = np.array([x["recall"] for x in X]); lo = np.array([x["ci95"][0] for x in X]); hi = np.array([x["ci95"][1] for x in X])
                xo = np.array(xs) + (j - (len(methods) - 1) / 2) * 0.11
                ax.errorbar(xo, y, yerr=[np.clip(y - lo, 0, None), np.clip(hi - y, 0, None)], color=col, lw=0.7, ls="none", zorder=2 + 3 * focal)
                ax.plot(xo, y, color=col, marker=mk, ms=4.4 if focal else 3.4, lw=1.6 if focal else 0.9, zorder=3 + 3 * focal, label=name, mec="white", mew=0.4)
            ax.set_xlim(-0.5, 4.5); ax.set_ylim(-0.04, 1.04); ax.set_xticks(range(5)); ax.set_xticklabels(EDGE); ax.set_yticks([0, 0.5, 1])
            if r == 0: ax.set_title(title)
            if c == 0: ax.set_ylabel(f"{rlab}\n{ylabel}")
    h, l = axes[-1, 0].get_legend_handles_labels(); fig.legend(h, l, loc="lower center", bbox_to_anchor=(0.5, 0.995), ncol=len(methods), handlelength=1.6, columnspacing=1.6)
    fig.supxlabel("Omicron SNR of the catalogued trigger (lower edge of bin)", fontsize=9, y=-0.02); return fig
def fig_recall_32s(repo):
    S = json.load(open(f"{repo}/scripts/diagnostics/gspy_o3b_control/summary.json"))["detectors"]
    classes = [("Blip", "Blip"), ("Blip_Low_Frequency", "Low-frequency\nblip"), ("Tomte", "Tomte"), ("Koi_Fish", "Koi fish"), ("Scattered_Light", "Slow\nscattering"), ("Fast_Scattering", "Fast\nscattering")]
    methods = [("native_score", "DANTE native score", "o", COL["dante"], True), ("peak", "peak energy", "s", COL["peak"], False), ("topk", "top-k patch energy", "^", COL["topk"], False), ("mean", "mean energy", "D", COL["mean"], False)]
    return recall_grid([("H1", S["H1"]["cells"]), ("L1", S["L1"]["cells"])], classes, methods)
def fig_recall_centred(repo):
    S = json.load(open(f"{repo}/scripts/diagnostics/gspy_o3b_centred/summary.json"))
    classes = [("Whistle", "Whistle\n(confirmatory)"), ("Blip", "Blip"), ("Tomte", "Tomte"), ("Koi_Fish", "Koi fish"), ("Scattered_Light", "Slow\nscattering"), ("Fast_Scattering", "Fast\nscattering")]
    methods = [("native", "DANTE A1 (multiscale)", "o", COL["dante"], True), ("peak", "peak energy", "s", COL["peak"], False), ("topk", "top-k patch energy", "^", COL["topk"], False), ("mean", "mean energy", "D", COL["mean"], False)]
    first = S["reported_first"]; lab = {"matched_rate": " (matched rate)", "point_threshold": ""}
    return recall_grid([(det + lab[first[det]], S[first[det]][det]["cells"]) for det in ("H1", "L1")], classes, methods)
def fig_peak_vs_omicron(repo):
    R = f"{repo}/scripts/diagnostics/gspy_o3b_centred"; sc = {(r["detector"], r["gps_start"]): r for r in _jl(R + "/scores.jsonl.gz")}; P = _jl(R + "/windows_positive.jsonl")
    groups = [("Extremely loud", ("Extremely_Loud",), "#B0B0B0", "D"), ("Slow and fast scattering", ("Scattered_Light", "Fast_Scattering"), "#009E73", "^"), ("Blip, Tomte, Koi fish", ("Blip", "Tomte", "Koi_Fish"), "#E69F00", "s"), ("Whistle", ("Whistle",), COL["dante"], "o")]
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.4), sharex=True, sharey=True, gridspec_kw=dict(wspace=0.06))
    for ax, det in zip(axes, ("H1", "L1")):
        w = [x for x in P if x["detector"] == det]; snr = np.array([x["target"]["snr"] for x in w]); cls = np.array([x["cell"].split("|")[0] for x in w])
        y = np.sqrt(2 * np.array([max(sc[(det, x["gps_start"])]["peak"][e] for e in ("0.5", "1", "2", "4")) for x in w]))
        lim = (min(snr.min(), y.min()) / 1.25, max(snr.max(), y.max()) * 1.25); ax.plot(lim, lim, color="0.35", lw=0.8, ls="--", zorder=1)
        for name, members, col, mk in groups:
            s = np.isin(cls, members); ax.scatter(snr[s], y[s], s=7, color=col, marker=mk, alpha=0.55, lw=0, label=name, rasterized=True, zorder=2 + (name == "Whistle"))
        ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlim(*lim); ax.set_ylim(*lim); ax.set_title(det); ax.set_xlabel("Omicron SNR in the Gravity Spy catalogue")
        ax.set_xticks([10, 100, 1000, 10000]); ax.set_xticklabels(["10", "100", "1k", "10k"]); ax.set_yticks([10, 100, 1000, 10000]); ax.set_yticklabels(["10", "100", "1k", "10k"])
    axes[0].set_ylabel(r"$\sqrt{2\,\times\,\mathrm{peak\ energy}}$ of the centred crops"); axes[1].annotate("equal", xy=(2500, 2500), xytext=(600, 4500), fontsize=8, color="0.35", arrowprops=dict(arrowstyle="-", color="0.35", lw=0.6))
    h, l = axes[0].get_legend_handles_labels(); leg = fig.legend(h[::-1], l[::-1], loc="lower center", bbox_to_anchor=(0.5, 0.97), ncol=4, handletextpad=0.2, columnspacing=1.4, markerscale=1.8)
    for lh in leg.legend_handles: lh.set_alpha(1)
    return fig
FIGURES = {"fig_recall_32s.png": fig_recall_32s, "fig_recall_centred.png": fig_recall_centred, "fig_peak_vs_omicron.png": fig_peak_vs_omicron}
if __name__ == "__main__":
    matplotlib.use("Agg"); repo = sys.argv[1]; out = pathlib.Path(sys.argv[2] if len(sys.argv) > 2 else repo + "/paper_draft/benchmark_v1/figures"); out.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.size": 9, "axes.titlesize": 9, "axes.labelsize": 9, "legend.fontsize": 8, "xtick.labelsize": 7, "ytick.labelsize": 7, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.titlelocation": "left", "legend.frameon": False, "savefig.dpi": 400, "savefig.bbox": "tight"})
    for name, f in FIGURES.items(): fig = f(repo); fig.savefig(out / name); plt.close(fig); print(out / name)
