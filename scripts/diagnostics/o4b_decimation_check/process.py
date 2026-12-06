import sys, os, json, csv, numpy as np
REPO, cache, out = sys.argv[1:4]
sys.path.insert(0, REPO); os.chdir(REPO)
import torch, timm
from scipy.signal import firwin, resample_poly
from gwpy.timeseries import TimeSeries
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from PIL import Image
from src.core.preprocessor import whiten_context, extract_clean_subwindow, generate_qtransform
torch.manual_seed(0); torch.set_num_threads(8)
TAPS = firwin(1025, 1950, window=("kaiser", 12.0), fs=16384)
BANDS = [(20, 1291), (1291, 1700), (1700, 1900), (1900, 2040)]
def spec(x, t0, s):
    ts = TimeSeries(x, sample_rate=4096, t0=t0)
    w, pad = whiten_context(ts, s, s + 32, pad=4.0)
    assert pad["effective_left"] > 3.99 and pad["effective_right"] > 3.99, pad
    return np.asarray(generate_qtransform(extract_clean_subwindow(w, s, s + 32), save_path=None, cmap="cividis"))
def band_rel(xa, xb):  # relative spectral difference of raw strain by band, Hann window
    n = len(xa); w = np.hanning(n); fa = np.fft.rfft(xa * w); fb = np.fft.rfft(xb * w); f = np.fft.rfftfreq(n, 1 / 4096)
    return [float(np.sqrt((np.abs(fa - fb)[(f >= lo) & (f < hi)] ** 2).sum() / (np.abs(fa)[(f >= lo) & (f < hi)] ** 2).sum())) for lo, hi in BANDS]
model = timm.create_model("vit_small_patch14_reg4_dinov2.lvd142m", pretrained=True).eval()
MEAN, STD = np.array([0.485, 0.456, 0.406], np.float32), np.array([0.229, 0.224, 0.225], np.float32)
CM = plt.get_cmap("cividis")
def emb(specs):
    xs = []
    for sp in specs:
        rgb = (CM(sp)[:, :, :3] * 255).astype(np.uint8)
        a = np.asarray(Image.fromarray(rgb).resize((518, 518), Image.BILINEAR), dtype=np.float32) / 255.0
        xs.append(((a - MEAN) / STD).transpose(2, 0, 1))
    with torch.no_grad():
        f = model.forward_features(torch.from_numpy(np.stack(xs)).float())
    return torch.nn.functional.normalize(f[:, model.num_prefix_tokens:, :], dim=-1).numpy()
def cosd(a, b):
    d = 1.0 - (a * b).sum(-1); return float(np.median(d)), float(np.percentile(d, 99)), float(d.max())
rows = []
for rec in json.load(open(os.path.join(cache, "manifest.json"))):
    z = np.load(rec["npz"]); x4, x16, t0 = z["x4"], z["x16"], float(z["t0"]); s = t0 + 4
    xb = resample_poly(x16, 1, 4, window=TAPS)
    xb2 = TimeSeries(x16, sample_rate=16384, t0=t0).resample(4096).value
    assert len(xb) == len(x4) == len(xb2)
    sA, sB, sB2, sN = spec(x4, t0, s), spec(xb, t0, s), spec(xb2, t0, s), spec(x4, t0, s + 64)
    eA, eB, eB2, eN = emb([sA, sB, sB2, sN])
    assert eA.shape == (1369, 384)
    i0, i1 = 0, 40 * 4096
    r = dict(det=rec["det"], epoch=rec["epoch"], gps=int(s), img_AB=float(np.abs(sA - sB).mean()), img_AB2=float(np.abs(sA - sB2).mean()),
             img_BB2=float(np.abs(sB - sB2).mean()), img_AN=float(np.abs(sA - sN).mean()))
    for name, (u, v) in dict(AB=(eA, eB), AB2=(eA, eB2), BB2=(eB, eB2), AN=(eA, eN)).items():
        r[f"emb_{name}_med"], r[f"emb_{name}_p99"], r[f"emb_{name}_max"] = cosd(u, v)
    for (lo, hi), v in zip(BANDS, band_rel(x4[i0:i1], xb[i0:i1])): r[f"raw_rel_AB_{lo}_{hi}"] = v
    for (lo, hi), v in zip(BANDS, band_rel(xb2[i0:i1], xb[i0:i1])): r[f"raw_rel_B2B_{lo}_{hi}"] = v
    rows.append(r); print(r["det"], r["epoch"], r["gps"], "emb AB %.3e AN %.3e img AB %.3e AN %.3e" % (r["emb_AB_med"], r["emb_AN_med"], r["img_AB"], r["img_AN"]), flush=True)
with open(os.path.join(out, "per_window.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
summary = {"n_windows": len(rows), "weights": "timm/vit_small_patch14_reg4_dinov2.lvd142m", "detectors": {}}
for det in ("H1", "L1"):
    R = [r for r in rows if r["det"] == det]
    if not R: continue
    den = float(np.median([r["emb_AN_med"] for r in R]))
    d = {"n": len(R), "epochs": sorted({r["epoch"] for r in R}), "emb_AN_median": den}
    for k in ("AB", "AB2", "BB2"):
        d[f"R_emb_{k}"] = float(np.median([r[f"emb_{k}_med"] for r in R])) / den
        d[f"R_worst_{k}"] = float(max(r[f"emb_{k}_p99"] for r in R)) / den
        d[f"R_img_{k}"] = float(np.median([r[f"img_{k}"] for r in R]) / np.median([r["img_AN"] for r in R]))
    for lo, hi in BANDS:
        d[f"raw_rel_AB_{lo}_{hi}_median"] = float(np.median([r[f"raw_rel_AB_{lo}_{hi}"] for r in R]))
        d[f"raw_rel_B2B_{lo}_{hi}_median"] = float(np.median([r[f"raw_rel_B2B_{lo}_{hi}"] for r in R]))
    d["verdict"] = "NEGLIGIBLE" if d["R_emb_AB"] < 0.01 and d["R_worst_AB"] < 0.05 else ("SMALL" if d["R_emb_AB"] < 0.1 else "NOT NEGLIGIBLE")
    summary["detectors"][det] = d
json.dump(summary, open(os.path.join(out, "summary.json"), "w"), indent=1); print(json.dumps(summary, indent=1))
