"""Centred multiscale arm on Gravity Spy O3b glitches: the five A1 endpoints (32 s and centred crops of 0.5, 1, 2, 4 s) per window,
with the frozen O4a references (native index and short-scale indices) and three energy statistics per endpoint. Nothing is fitted.

Usage:
  python centred.py validate REPO ASSETS OUT N   gate on O4a: N joint-null calibration windows per detector, five native scores against the stored ones
  python centred.py run      REPO ASSETS OUT LIST  score a frozen list (jsonl with run, detector, gps_start on the 1/4096 s grid); resumable;
                                                 TIME_BUDGET_S, NPROC, FETCHERS, MAX_PENDING as in scripts/diagnostics/o4b_a2/o4b_a2.py; JOB_SIZE and DRAIN_ON_BUDGET for chunked execution
ASSETS: patch_compressed_index_o4a_q4-64_detector_aware_v1.npz, {H1,L1}_short_scale_{0.5,1,2,4}s_index.npz and, for validate,
joint_null.jsonl and calib_cohort.jsonl of the A1 joint null.
"""
import sys, os, json, time, hashlib, numpy as np
MODE, REPO, ASSETS, OUT, ARG = sys.argv[1:6]
sys.path.insert(0, REPO); os.chdir(REPO)
from multiprocessing import Pool
import yaml
FS = 4096
CFG = json.load(open(os.path.join(REPO, "config/dante_multiscale_efficiency_v2.json"))); REP, PRE = CFG["representation"], CFG["preprocessing"]; CM_ = REP["conditional_multiscale"]
K = int(yaml.safe_load(open(os.path.join(REPO, "config.yaml")))["patch_novelty"]["k_baseline"])
Q32, QS, FR = tuple(REP["discovery"]["qrange"]), tuple(CM_["qrange"]), tuple(REP["frequency_range_hz"]); DUR, PAD = float(PRE["analysis_duration_s"]), float(PRE["whitening_pad_s"])
SCALES = [float(s) for s in CM_["scales_s"]]; LABELS = ("0.5", "1", "2", "4"); ENDPOINTS = ("primary_32",) + LABELS
IMG = tuple(REP["image_shape"][:2]); ENC = int(REP["encoder_input_size"]); NPATCH = int(REP["patch_tokens_per_image"]); SIDE = int(round(NPATCH ** 0.5)); PX = ENC // SIDE
assert int(PRE["sample_rate_hz"]) == FS and K == int(REP["discovery"]["top_k"]) == int(CM_["top_k"]) and SIDE * SIDE == NPATCH and SIDE * PX == ENC and DUR == 32.0 and PAD == 4.0 and SCALES == [0.5, 1.0, 2.0, 4.0]
NCTX = int((DUR + 2 * PAD) * FS)
def sha(a): return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()
def url(run, det, f0): return f"https://gwosc.org/archive/data/{run}_4KHZ_R1/{(f0 >> 20) << 20}/{det[0]}-{det}_GWOSC_{run}_4KHZ_R1-{f0}-4096.hdf5"
def first_sample(g):
    s = (float(g) - PAD) * FS; a = int(round(s)); assert abs(s - a) < 1e-3, f"gps_start not on the sample grid: {g}"; return a
def file_of(g): return (first_sample(g) // (4096 * FS)) * 4096
G = {}
def init():
    import torch, timm, warnings; warnings.filterwarnings("ignore")
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    torch.manual_seed(0); torch.set_num_threads(1); G["torch"] = torch; G["C"] = {}
    def load(path):
        with np.load(path, allow_pickle=False) as z: return torch.nn.functional.normalize(torch.from_numpy(np.asarray(z["embeddings"], dtype=np.float32)), dim=-1)
    G["C"]["primary_32"] = load(os.path.join(ASSETS, "patch_compressed_index_o4a_q4-64_detector_aware_v1.npz"))
    for det in ("H1", "L1"):
        for lab in LABELS: G["C"][(det, lab)] = load(os.path.join(ASSETS, f"{det}_short_scale_{lab}s_index.npz"))
    G["model"] = timm.create_model("vit_small_patch14_reg4_dinov2.lvd142m", pretrained=True).eval(); G["cm"] = plt.get_cmap("cividis")
def read_ctx(strain, a):
    """40 s of raw strain from absolute sample index a (may span two 4096 s files)."""
    out = []; s = a
    while s < a + NCTX:
        f0 = (s // (4096 * FS)) * 4096; e = min(a + NCTX, (f0 + 4096) * FS); out.append(strain(f0)[s - f0 * FS:e - f0 * FS]); s = e
    return np.ascontiguousarray(np.concatenate(out))
def fetch(job):
    import h5py, fsspec
    jobid, run, det, windows = job; fs = fsspec.filesystem("https", block_size=2**20); handles = {}; out = []
    def strain(f0):
        if f0 not in handles: handles[f0] = h5py.File(fs.open(url(run, det, f0), "rb"), "r")["strain/Strain"]
        return handles[f0]
    for w in windows:
        x = err = None
        for attempt in range(4):
            try: x = read_ctx(strain, first_sample(w["gps_start"])); err = None; break
            except Exception as exc:
                handles.clear(); err = repr(exc)[:200]; time.sleep(2 + 3 * attempt)
        out.append((w, x, err))
    return jobid, run, det, out
def work(item):
    from PIL import Image
    from scipy.ndimage import zoom
    from gwpy.timeseries import TimeSeries
    from src.core.preprocessor import whiten_context, extract_clean_subwindow, generate_qtransform
    torch, model, CM = G["torch"], G["model"], G["cm"]; MEAN, STD = np.array([0.485, 0.456, 0.406], np.float32), np.array([0.229, 0.224, 0.225], np.float32)
    jobid, run, det, pre = item; out = []; grids = []
    def patch_grid(qmap):
        m = np.array(qmap, dtype=np.float64); m = zoom(m, (IMG[0] / m.shape[0], IMG[1] / m.shape[1]), order=1)
        u = zoom(m, (ENC / m.shape[0], ENC / m.shape[1]), order=1); assert u.shape == (ENC, ENC)
        return u.reshape(SIDE, PX, SIDE, PX).mean(axis=(1, 3)).ravel()
    for w, x, err in pre:
        g = float(w["gps_start"]); base = dict(detector=det, gps_start=g, error="", excluded="")
        try:
            if x is None: raise RuntimeError(err)
            assert x.shape == (NCTX,)
            if not np.isfinite(x).all(): out.append({**base, "excluded": "nonfinite_strain"}); continue
            a = first_sample(g); wh, pad = whiten_context(TimeSeries(x, sample_rate=FS, t0=a / FS, name=f"{det}:GWOSC-16KHZ_R1_STRAIN"), g, g + DUR, pad=PAD)
            assert pad["effective_left"] > PAD - 1 / FS and pad["effective_right"] > PAD - 1 / FS, pad
            clean = extract_clean_subwindow(wh, g, g + DUR); assert len(clean) == int(DUR * FS), len(clean)
            if not np.isfinite(clean.value).all(): out.append({**base, "excluded": "nonfinite_whitened"}); continue
            c = g + DUR / 2; shorts = [clean.crop(c - s / 2, c + s / 2) for s in SCALES]
            for s, sh in zip(SCALES, shorts): assert len(sh) == int(s * FS), (s, len(sh))
            sps = [np.asarray(generate_qtransform(clean, save_path=None, cmap="cividis"))] + [np.asarray(generate_qtransform(sh, qrange=QS, frange=FR, output_size=IMG, save_path=None, cmap="cividis")) for sh in shorts]
            rgbs = [np.ascontiguousarray((CM(sp)[:, :, :3] * 255).astype(np.uint8)) for sp in sps]
            xin = np.stack([((np.asarray(Image.fromarray(rgb).resize((ENC, ENC), Image.BILINEAR), dtype=np.float32) / 255.0 - MEAN) / STD).transpose(2, 0, 1) for rgb in rgbs])
            with torch.no_grad():
                p = torch.nn.functional.normalize(model.forward_features(torch.from_numpy(xin).float())[:, model.num_prefix_tokens:, :], dim=-1); assert p.shape[1] == NPATCH
                native = {e: float(torch.topk(1.0 - (p[i] @ G["C"]["primary_32" if e == "primary_32" else (det, e)].T).max(dim=-1).values, K).values.mean()) for i, e in enumerate(ENDPOINTS)}
            maps = [clean.q_transform(qrange=Q32, frange=FR, logf=True, whiten=False).value] + [sh.q_transform(qrange=QS, frange=FR, logf=True, whiten=False).value for sh in shorts]
            GR = np.stack([patch_grid(m) for m in maps]); assert GR.shape == (len(ENDPOINTS), NPATCH) and np.isfinite(GR).all(); srt = np.sort(GR, axis=1); grids.append(GR.astype(np.float32))
            out.append({**base, "native": native, "peak": dict(zip(ENDPOINTS, (float(np.asarray(m).max()) for m in maps))), "topk": dict(zip(ENDPOINTS, map(float, srt[:, -K:].mean(axis=1)))),
                        "mean": dict(zip(ENDPOINTS, map(float, GR.mean(axis=1)))), "image_sha256": dict(zip(ENDPOINTS, map(sha, rgbs))), "raw_context_sha256": sha(x), "grid_file": jobid + ".npy", "grid_row": len(grids) - 1,
                        **{k: w[k] for k in w if k not in ("detector", "gps_start")}})
        except Exception as exc:
            out.append({**base, "error": repr(exc)[:200]})
    if grids:
        path = os.path.join(OUT, "grids", jobid + ".npy"); np.save(path + ".tmp.npy", np.stack(grids)); os.replace(path + ".tmp.npy", path)
    return out
def work_direct(job): return work(fetch(job))
if __name__ == "__main__":
    os.makedirs(os.path.join(OUT, "grids"), exist_ok=True); t0 = time.time()
    if MODE == "validate":
        cohort = {r["identity_digest"]: r for r in map(json.loads, open(os.path.join(ASSETS, "calib_cohort.jsonl")))}; stored = [json.loads(l) for l in open(os.path.join(ASSETS, "joint_null.jsonl"))]; jobs = []
        for det in ("H1", "L1"):
            rows = sorted((r for r in stored if r["detector"] == det), key=lambda r: hashlib.sha256(f"centred-validate|{r['identity_digest']}".encode()).hexdigest())[:int(ARG)]
            for r in rows: jobs.append((f"val_{r['identity_digest'][:16]}", "O4a", det, [dict(gps_start=cohort[r["identity_digest"]]["gps_start"], identity_digest=r["identity_digest"], stored_scores=r["scores"], stored_primary_image_sha256=r["primary_image_sha256"], stored_raw_context_sha256=r["raw_context_sha256"])]))
        with Pool(int(os.environ.get("NPROC", "2")), initializer=init) as pool: res = [r for out in pool.imap_unordered(work_direct, jobs) for r in out]
        ok = [r for r in res if not r["error"] and not r["excluded"]]
        S = dict(requested=len(jobs), computed=len(ok), errors=[r["error"] for r in res if r["error"]], primary_image_sha256_equal=sum(r["image_sha256"]["primary_32"] == r["stored_primary_image_sha256"] for r in ok),
                 raw_context_sha256_equal=sum(r["raw_context_sha256"] == r["stored_raw_context_sha256"] for r in ok),
                 max_abs_score_difference={e: max(abs(r["native"][e] - r["stored_scores"][e]) for r in ok) for e in ENDPOINTS}, seconds=round(time.time() - t0, 1), seconds_per_window=round((time.time() - t0) / max(1, len(ok)), 2), k=K)
        json.dump(dict(summary=S, rows=res), open(os.path.join(OUT, "validation_o4a.json"), "w"), indent=1); print(json.dumps(S, indent=1))
    else:
        import threading
        wins = [json.loads(l) for l in open(ARG)]; res_path = os.path.join(OUT, "scores.jsonl"); done = set(); BUDGET = float(os.environ.get("TIME_BUDGET_S", "0"))
        if os.path.exists(res_path):
            good = []
            for line in open(res_path):
                try: r = json.loads(line)
                except Exception: continue
                good.append(line if line.endswith("\n") else line + "\n")
                if not r["error"]: done.add((r["detector"], float(r["gps_start"])))
            with open(res_path + ".tmp", "w") as fh: fh.writelines(good)
            os.replace(res_path + ".tmp", res_path)
        JS = int(os.environ.get("JOB_SIZE", "4"))   # windows per job: execution only, the per-window computation does not depend on it
        groups = {}
        for w in wins:
            if (w["detector"], float(w["gps_start"])) not in done: groups.setdefault((w["run"], w["detector"], file_of(w["gps_start"])), []).append(w)
        jobs = [(hashlib.sha1(f"{time.time_ns()}|{r}|{d}|{f}|{i}".encode()).hexdigest()[:16], r, d, v[i:i + JS]) for (r, d, f), v in sorted(groups.items(), key=lambda kv: hashlib.sha256(str(kv[0]).encode()).hexdigest()) for i in range(0, len(v), JS)]
        print("windows", sum(len(j[3]) for j in jobs), "jobs", len(jobs), "already done", len(done), flush=True); n = 0
        sem = threading.Semaphore(int(os.environ.get("MAX_PENDING", "10"))); pending = []; stop = False
        with Pool(int(os.environ.get("FETCHERS", "4"))) as io, Pool(int(os.environ.get("NPROC", "2")), initializer=init) as pool, open(res_path, "a") as fh:
            def drain(block):
                k = 0
                for r in list(pending):
                    if block or r.ready():
                        out = r.get(); pending.remove(r); sem.release()
                        for row in out: fh.write(json.dumps(row) + "\n")
                        fh.flush(); k += len(out)
                return k
            for item in io.imap_unordered(fetch, jobs):
                while not sem.acquire(timeout=0.2): n += drain(False)
                pending.append(pool.apply_async(work, (item,))); n += drain(False)
                if BUDGET and time.time() - t0 > BUDGET: stop = True; break
            if stop and os.environ.get("DRAIN_ON_BUDGET"):   # stop feeding, let the jobs already submitted finish
                io.terminate(); n += drain(True); print("budget reached, drained", n, round(time.time() - t0), "s", flush=True)
            elif stop:
                n += drain(False); print("budget reached", n, round(time.time() - t0), "s", flush=True); io.terminate(); pool.terminate()
            else: n += drain(True); print("finished", n, round(time.time() - t0), "s", flush=True)
