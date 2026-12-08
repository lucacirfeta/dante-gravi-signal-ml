"""Exploratory (not pre-registered): (1) does the difference between the multiscale statistic A1 and the joint peak statistic on centred
catalogued glitches depend on the extent of the trigger in the catalogue (duration, bandwidth)? (2) what distinguishes the catalogued
L1 Whistles without excess power in the public strain? Uses the committed scores and the Gravity Spy O3b catalogue files only.
Usage: python explore_extent.py REPO CATALOGUE_DIR > exploratory_extent.txt     CATALOGUE_DIR holds H1_O3b.csv and L1_O3b.csv (Zenodo 5649212)."""
import sys, os, json, gzip, csv, numpy as np
from scipy.stats import spearmanr, mannwhitneyu
REPO, CAT = sys.argv[1:3]; sys.path.insert(0, REPO)
from src.pipeline_v3_multiscale.efficiency_v2_a1_runner import joint_surprise, ENDPOINT_LABELS
D = REPO + "/scripts/diagnostics/gspy_o3b_centred"; S = json.load(open(D + "/summary.json")); E4 = ("0.5", "1", "2", "4")
rows = {(r["detector"], float(r["gps_start"])): r for r in map(json.loads, gzip.open(D + "/scores.jsonl.gz", "rt")) if not r["error"] and not r["excluded"]}
BG = [json.loads(l) for l in open(D + "/windows_background.jsonl")]; PO = [json.loads(l) for l in open(D + "/windows_positive.jsonl")]
def get(ws): return [(w, rows[(w["detector"], float(w["gps_start"]))]) for w in ws if (w["detector"], float(w["gps_start"])) in rows]
for det in ("H1", "L1"):
    cat = {}
    for r in csv.DictReader(open(os.path.join(CAT, f"{det}_O3b.csv"))): cat.setdefault(r["gravityspy_id"], r)
    cal = get([w for w in BG if w["detector"] == det and w["role"] == "calibration"]); pos = get([w for w in PO if w["detector"] == det]); fl = {}
    for m in ("native", "peak"):
        cbe = {e: np.sort(np.array([r[m][e] for _, r in cal], float)) for e in ENDPOINT_LABELS}
        thr = S["detectors"][det]["methods"][m]["threshold"]["point_p99"]; fl[m] = np.array([joint_surprise(r[m], cbe, heldout=True)[0] for _, r in pos]) > thr
    cls = np.array([w["cell"].split("|")[0] for w, _ in pos]); snr = np.array([w["target"]["snr"] for w, _ in pos]); dur = np.array([w["target"]["duration"] for w, _ in pos])
    bw = np.array([float(cat[w["target"]["gravityspy_id"]]["bandwidth"]) for w, _ in pos]); q = np.array([float(cat[w["target"]["gravityspy_id"]]["q_value"]) for w, _ in pos])
    pf = np.array([w["target"]["peak_frequency"] for w, _ in pos]); t = np.array([w["target"]["event_time"] for w, _ in pos])
    pk4 = np.array([max(r["peak"][e] for e in E4) for _, r in pos]); pk32 = np.array([r["peak"]["primary_32"] for _, r in pos]); ratio = np.sqrt(2 * pk4) / snr
    print(f"== {det}: point-threshold flags recomputed from the committed scores; recall check Whistle 7.5-10: A1 {fl['native'][(cls == 'Whistle') & (snr < 10)].mean():.2f} peak {fl['peak'][(cls == 'Whistle') & (snr < 10)].mean():.2f}")
    print("(1) discordant windows by catalogue duration, SNR below 15 (where the methods are not at ceiling)")
    for c in ("Whistle", "Blip", "Tomte", "Scattered_Light", "Fast_Scattering"):
        s = (cls == c) & (snr < 15)
        if s.sum() < 40: continue
        med = np.median(dur[s]); line = f"  {c:16s} n={s.sum():3d} median duration {med:.3f} s |"
        for name, g in (("short", s & (dur <= med)), ("long", s & (dur > med))):
            a, p = fl["native"][g], fl["peak"][g]; line += f" {name}: n={g.sum():3d} A1 {a.mean():.2f} peak {p.mean():.2f} A1-only {int((a & ~p).sum()):2d} peak-only {int((~a & p).sum()):2d} |"
        d = fl["native"][s].astype(int) - fl["peak"][s].astype(int)
        print(line + f" Spearman(A1 minus peak, duration) {spearmanr(d, dur[s])[0]:+.2f} (bandwidth {spearmanr(d, bw[s])[0]:+.2f}, duration x bandwidth {spearmanr(d, dur[s] * bw[s])[0]:+.2f})")
    w = cls == "Whistle"; lo = w & (ratio < 0.5); hi = w & (ratio >= 0.5)
    print(f"(2) Whistles: {lo.sum()} of {w.sum()} with sqrt(2 peak of centred crops)/SNR below 0.5")
    if lo.sum() >= 10:
        print(f"    same windows, 32 s map: median sqrt(2 peak_32)/SNR {np.median(np.sqrt(2 * pk32[lo]) / snr[lo]):.2f} (with power: {np.median(np.sqrt(2 * pk32[hi]) / snr[hi]):.2f})")
        for name, x in (("catalogue SNR", snr), ("duration s", dur), ("bandwidth Hz", bw), ("peak frequency Hz", pf), ("Q", q)):
            print(f"    {name:18s} without power: median {np.median(x[lo]):8.2f} [16-84%: {np.percentile(x[lo], 16):.2f}, {np.percentile(x[lo], 84):.2f}]   with power: {np.median(x[hi]):8.2f} [{np.percentile(x[hi], 16):.2f}, {np.percentile(x[hi], 84):.2f}]   Mann-Whitney p {mannwhitneyu(x[lo], x[hi]).pvalue:.1e}")
        day = ((t - 1256655618) // 86400).astype(int); dl, dh = set(day[lo]), set(day[hi])
        print(f"    days with Whistles without power: {len(dl)}; with power: {len(dh)}; in common: {len(dl & dh)}; share of the without-power windows in the 5 busiest of their days: {sum(sorted(np.bincount(day[lo])[np.bincount(day[lo]) > 0], reverse=True)[:5]) / lo.sum():.2f}")
        print(f"    A1 flags {fl['native'][lo].mean():.2f} of the windows without power, peak flags {fl['peak'][lo].mean():.2f}; channel values in the catalogue for these triggers: {sorted(set(cat[wd['target']['gravityspy_id']]['channel'] for (wd, _), k in zip(pos, lo) if k))}")
