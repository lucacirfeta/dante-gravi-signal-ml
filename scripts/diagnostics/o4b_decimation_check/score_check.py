import sys, os, json, csv, hashlib, numpy as np, yaml
REPO, cache, out, IDX, THR, CAND = sys.argv[1:7]
sys.path.insert(0, REPO); os.chdir(REPO)
import torch, timm, h5py, fsspec
from scipy.signal import firwin, resample_poly
from gwpy.timeseries import TimeSeries
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from PIL import Image
from src.core.preprocessor import whiten_context, extract_clean_subwindow, generate_qtransform
torch.manual_seed(0); torch.set_num_threads(8)
K = int(yaml.safe_load(open("config.yaml"))["patch_novelty"]["k_baseline"])
with np.load(IDX, allow_pickle=False) as z: C = np.asarray(z["embeddings"], dtype=np.float32)
C = torch.nn.functional.normalize(torch.from_numpy(C), dim=-1); print("index", tuple(C.shape), "k", K, flush=True)
T = json.load(open(THR)); T = T.get("thresholds", T)
TAPS = firwin(1025, 1950, window=("kaiser", 12.0), fs=16384)
model = timm.create_model("vit_small_patch14_reg4_dinov2.lvd142m", pretrained=True).eval()
MEAN, STD = np.array([0.485, 0.456, 0.406], np.float32), np.array([0.229, 0.224, 0.225], np.float32)
CM = plt.get_cmap("cividis")
def rgb_of(x, t0, s):
    w, pad = whiten_context(TimeSeries(x, sample_rate=4096, t0=t0), s, s + 32, pad=4.0)
    assert pad["effective_left"] > 3.99 and pad["effective_right"] > 3.99, pad
    sp = np.asarray(generate_qtransform(extract_clean_subwindow(w, s, s + 32), save_path=None, cmap="cividis"))
    return (CM(sp)[:, :, :3] * 255).astype(np.uint8)
def score(rgbs):
    xs = [((np.asarray(Image.fromarray(r).resize((518, 518), Image.BILINEAR), dtype=np.float32) / 255.0 - MEAN) / STD).transpose(2, 0, 1) for r in rgbs]
    with torch.no_grad():
        p = torch.nn.functional.normalize(model.forward_features(torch.from_numpy(np.stack(xs)).float())[:, model.num_prefix_tokens:, :], dim=-1)
        a = 1.0 - (p @ C.T).max(dim=-1).values
        return torch.topk(a, K, dim=-1).values.mean(dim=-1).numpy().astype(float)
def side(det, s): return int(s > T[det]["ci_lower"]) + int(s > T[det]["p99"]) + int(s > T[det]["ci_upper"])
# 1. validation on known O4a candidates
fs = fsspec.filesystem("https", block_size=4 * 2**20); val = []; seen = {"H1": 0, "L1": 0}
for line in open(CAND):
    r = json.loads(line); det = r["detector"]
    if seen[det] >= 3 or len(r["context_sources"]) != 1: continue
    f0 = int(r["context_sources"][0]["block_interval"][0]); g = float(r["gps_start"]); off = int(round(g - f0))
    url = f"https://gwosc.org/archive/data/O4a_4KHZ_R1/{(f0 >> 20) << 20}/{det[0]}-{det}_GWOSC_O4a_4KHZ_R1-{f0}-4096.hdf5"
    with fs.open(url, "rb") as fh, h5py.File(fh, "r") as h: x = h["strain/Strain"][(off - 4) * 4096:(off + 36) * 4096]
    img = rgb_of(x, g - 4, g); s = float(score([img])[0]); seen[det] += 1
    val.append(dict(det=det, gps=g, native_score=r["native_score"], cpu_score=s, abs_diff=abs(s - r["native_score"]), native_class=r["native_class"],
                    image_sha256_match=hashlib.sha256(img.tobytes()).hexdigest() == r["image_sha256"]))
    print("VAL", val[-1], flush=True)
    if all(v >= 3 for v in seen.values()): break
# 2. O4b A vs B
rows = []
for rec in json.load(open(os.path.join(cache, "manifest.json"))):
    z = np.load(rec["npz"]); x4, x16, t0 = z["x4"], z["x16"], float(z["t0"]); s = t0 + 4; det = rec["det"]
    xb = resample_poly(x16, 1, 4, window=TAPS); xb2 = TimeSeries(x16, sample_rate=16384, t0=t0).resample(4096).value
    sA, sB, sB2, sN = score([rgb_of(x4, t0, s), rgb_of(xb, t0, s), rgb_of(xb2, t0, s), rgb_of(x4, t0, s + 64)])
    rows.append(dict(det=det, epoch=rec["epoch"], gps=int(s), sA=sA, sB=sB, sB2=sB2, sN=sN, dAB=abs(sA - sB), dAB2=abs(sA - sB2), dAN=abs(sA - sN),
                     side_A=side(det, sA), side_B=side(det, sB)))
    print(det, rec["epoch"], int(s), "sA %.6f sB %.6f dAB %.2e dAN %.2e" % (sA, sB, abs(sA - sB), abs(sA - sN)), flush=True)
with open(os.path.join(out, "score_per_window.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
S = {"k": K, "index_shape": list(C.shape), "validation": val, "validation_max_abs_diff": max(v["abs_diff"] for v in val), "detectors": {}}
for det in ("H1", "L1"):
    R = [r for r in rows if r["det"] == det]
    S["detectors"][det] = dict(n=len(R), max_dAB=max(r["dAB"] for r in R), median_dAB=float(np.median([r["dAB"] for r in R])), max_dAB2=max(r["dAB2"] for r in R),
        median_dAN=float(np.median([r["dAN"] for r in R])), side_changes_AB=sum(r["side_A"] != r["side_B"] for r in R),
        score_A_min=min(r["sA"] for r in R), score_A_median=float(np.median([r["sA"] for r in R])), score_A_max=max(r["sA"] for r in R), thresholds=T[det])
json.dump(S, open(os.path.join(out, "score_summary.json"), "w"), indent=1); print(json.dumps({k: v for k, v in S.items() if k != "validation"}, indent=1))
