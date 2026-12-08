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
def fig_injection_scale(repo):
    """Injection recall against the peak scale sqrt(2 E_peak) (exploratory_scale_cells.csv), A1 and joint peak statistic."""
    import csv; R = list(csv.DictReader(open(f"{repo}/scripts/diagnostics/injection_efficiency_matched/exploratory_scale_cells.csv")))
    fams = [("Blip", "Blip"), ("ScatteredLight", "Slow scattering"), ("NarrowChirp", "Narrow chirp"), ("Whistle", "Whistle")]
    fig, axes = plt.subplots(2, 4, figsize=(7.2, 3.6), sharex=True, sharey=True, gridspec_kw=dict(wspace=0.06, hspace=0.16))
    for r, det in enumerate(("H1", "L1")):
        for c, (key, title) in enumerate(fams):
            ax = axes[r, c]; g = sorted((x for x in R if x["detector"] == det and x["morphology"] == key), key=lambda x: int(x["injected_snr"]))
            x = np.array([float(v["median_peak_scale"]) for v in g]); ax.axvspan(5, 7.5, color="0.92", lw=0, zorder=0)
            ax.plot(x, [float(v["recall_peak"]) for v in g], color=COL["peak"], marker="s", ms=3.4, lw=0.9, mec="white", mew=0.4, label="joint peak energy", zorder=3)
            ax.plot(x, [float(v["recall_a1"]) for v in g], color=COL["dante"], marker="o", ms=4.4, lw=1.6, mec="white", mew=0.4, label="DANTE multiscale (A1)", zorder=5)
            ax.set_xscale("log"); ax.set_xlim(5, 45); ax.set_ylim(-0.04, 1.04); ax.set_xticks([7.5, 10, 20, 40]); ax.set_xticklabels(["7.5", "10", "20", "40"]); ax.minorticks_off(); ax.set_yticks([0, 0.5, 1])
            if r == 0: ax.set_title(f"{title}\nratio {np.median([float(v['ratio']) for v in R if v['morphology'] == key and int(v['injected_snr']) >= 24]):.2f}")
            if c == 0: ax.set_ylabel(det)
    axes[1, 3].text(16, 0.16, "grey band: below\nthe catalogue\nthreshold of 7.5", fontsize=7, color="0.35", ha="left", va="center")
    fig.supylabel("recall at 1% false alarms", fontsize=9, x=0.03)
    h, l = axes[0, 0].get_legend_handles_labels(); fig.legend(h[::-1], l[::-1], loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, handlelength=1.6, columnspacing=1.6)
    fig.supxlabel(r"median $\sqrt{2\,\times\,\mathrm{peak\ energy}}$ of the injected windows (Omicron-equivalent SNR)", fontsize=9, y=-0.03); return fig
def fig_threshold_transfer(repo):
    """Frozen O4a threshold of the native score: flagged fraction on unselected O4a windows, and O4b to O4a ratio."""
    A = json.load(open(f"{repo}/scripts/diagnostics/o4b_a2/summary.json")); fig, (a, b) = plt.subplots(1, 2, figsize=(7.2, 2.5), gridspec_kw=dict(wspace=0.42))
    for i, det in enumerate(("H1", "L1")):
        e = A["E0"][f"{det}|p99"]; y = 100 * e["rate"]; lo, hi = (100 * v for v in e["ci95"]); a.errorbar([i], [y], yerr=[[y - lo], [hi - y]], color=COL["dante"], marker="o", ms=5, lw=1.2, capsize=2.5)
        a.annotate(f"{y:.2f}%", (i, y), xytext=(9, 0), textcoords="offset points", va="center", fontsize=8)
        e = A["E1"][det]; lo, hi = e["interval"]; b.errorbar([i], [e["ratio"]], yerr=[[e["ratio"] - lo], [hi - e["ratio"]]], color=COL["dante"], marker="o", ms=5, lw=1.2, capsize=2.5)
        b.annotate(f"{e['ratio']:.2f}", (i, e["ratio"]), xytext=(9, 0), textcoords="offset points", va="center", fontsize=8)
    a.axhline(1, color="0.35", lw=0.8, ls="--"); a.text(1.45, 1.06, "nominal 1%", fontsize=7, color="0.35", ha="right", va="bottom"); a.set_ylim(0, 5); a.set_ylabel("O4a windows flagged (%)"); a.set_title("Unselected O4a windows")
    b.axhspan(0.5, 2, color="0.92", lw=0, zorder=0); b.axhline(1, color="0.35", lw=0.8, ls="--"); b.text(1.45, 2.04, "pre-registered range", fontsize=7, color="0.35", ha="right", va="bottom")
    b.set_yscale("log"); b.set_ylim(0.4, 2.6); b.set_yticks([0.5, 1, 2]); b.set_yticklabels(["0.5", "1", "2"]); b.minorticks_off(); b.set_ylabel("flagged fraction, O4b / O4a"); b.set_title("Same threshold on O4b")
    for ax in (a, b): ax.set_xlim(-0.5, 1.5); ax.set_xticks([0, 1]); ax.set_xticklabels(["H1", "L1"])
    return fig
def fig_protocol(repo=None):
    """Schematic of the validation protocol (no data)."""
    from matplotlib.patches import FancyBboxPatch
    fig, ax = plt.subplots(figsize=(7.2, 3.3)); ax.set_xlim(0, 100); ax.set_ylim(0, 46); ax.axis("off")
    cols = [(1, "1  Before any strain is read", COL["mean"], ["Public metadata: segments,\nGravity Spy catalogue", "Window lists by hash:\nquiet, positives per class\nand SNR bin, held-out files", "Frozen contract: rules,\ntests, written predictions"]),
            (35, "2  Scoring", COL["dante"], ["One time-frequency map\nper window", "Method under test\n(here: DANTE scores)", "Energy on the same map:\npeak, top-$k$, mean"]),
            (69, "3  Reading", COL["topk"], ["Threshold at 1% of quiet\nwindows; rate check on\nheld-out quiet windows", "Recall per class and SNR\nbin; paired exact tests,\nHolm correction", "Label per class; stability\nat threshold bounds;\ncross-machine check"])]
    for x0, head, col, boxes in cols:
        ax.text(x0 + 15, 44.5, head, ha="center", va="center", fontsize=9, color=col, fontweight="bold")
        for i, t in enumerate(boxes):
            y0 = 29.5 - i * 14.2; ax.add_patch(FancyBboxPatch((x0, y0), 30, 11.6, boxstyle="round,pad=0,rounding_size=1.2", fc="white", ec=col, lw=1.0)); ax.text(x0 + 15, y0 + 5.8, t, ha="center", va="center", fontsize=8, linespacing=1.25)
            if i < 2: ax.annotate("", xy=(x0 + 15, y0 - 2.3), xytext=(x0 + 15, y0 - 0.3), arrowprops=dict(arrowstyle="-|>", color=col, lw=0.9, shrinkA=0, shrinkB=0))
    for x in (31.6, 65.6): ax.annotate("", xy=(x + 2.8, 21), xytext=(x, 21), arrowprops=dict(arrowstyle="-|>", color="0.35", lw=1.1, shrinkA=0, shrinkB=0))
    return fig
FIGURES = {"fig_protocol.png": fig_protocol, "fig_injection_scale.png": fig_injection_scale, "fig_threshold_transfer.png": fig_threshold_transfer, "fig_recall_32s.png": fig_recall_32s, "fig_recall_centred.png": fig_recall_centred, "fig_peak_vs_omicron.png": fig_peak_vs_omicron}
if __name__ == "__main__":
    matplotlib.use("Agg"); repo = sys.argv[1]; out = pathlib.Path(sys.argv[2] if len(sys.argv) > 2 else repo + "/paper_draft/benchmark_v1/figures"); out.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.size": 9, "axes.titlesize": 9, "axes.labelsize": 9, "legend.fontsize": 8, "xtick.labelsize": 7, "ytick.labelsize": 7, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.titlelocation": "left", "legend.frameon": False, "savefig.dpi": 400, "savefig.bbox": "tight"})
    for name, f in FIGURES.items(): fig = f(repo); fig.savefig(out / name); plt.close(fig); print(out / name)
