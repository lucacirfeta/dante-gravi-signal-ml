"""Arm A2 at 4096 Hz (O4b evaluation and matched O4a sample): native DANTE score against the frozen corrected O4a index, plus energy statistics, per window.

Usage:
  python o4b_a2.py validate REPO ASSETS OUT N      recompute N O4a native-calibration windows per detector (gate)
  python o4b_a2.py run      REPO ASSETS OUT LIST   score a frozen window list (jsonl with run, detector, gps_start, file_start, stratum); resumable;
                                                 TIME_BUDGET_S stops cleanly after that many seconds (chunked execution);
                                                 FETCHERS=N reads the contexts in N separate processes (same bytes, same scoring)
ASSETS holds the frozen O4a artefacts (native index npz, native calibration jsonl). Nothing is fitted here.
"""
import sys, os, json, time, hashlib, numpy as np
MODE, REPO, ASSETS, OUT, ARG = sys.argv[1:6]
sys.path.insert(0, REPO); os.chdir(REPO)
from multiprocessing import Pool
import yaml
FS = 4096
CFG = json.load(open(os.path.join(REPO, "config/dante_multiscale_efficiency_v2.json"))); REP, PRE = CFG["representation"], CFG["preprocessing"]
K = int(yaml.safe_load(open(os.path.join(REPO, "config.yaml")))["patch_novelty"]["k_baseline"])
QR, FR = tuple(REP["discovery"]["qrange"]), tuple(REP["frequency_range_hz"]); DUR, PAD = float(PRE["analysis_duration_s"]), float(PRE["whitening_pad_s"])
IMG = tuple(REP["image_shape"][:2]); ENC = int(REP["encoder_input_size"]); NPATCH = int(REP["patch_tokens_per_image"]); SIDE = int(round(NPATCH ** 0.5)); PX = ENC // SIDE
assert int(PRE["sample_rate_hz"]) == FS and K == int(REP["discovery"]["top_k"]) and SIDE * SIDE == NPATCH and SIDE * PX == ENC and DUR == 32.0 and PAD == 4.0
INDEX = os.path.join(ASSETS, "patch_compressed_index_o4a_q4-64_detector_aware_v1.npz")
def sha(a): return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()
def url(run, det, f0): return f"https://gwosc.org/archive/data/{run}_4KHZ_R1/{(f0 >> 20) << 20}/{det[0]}-{det}_GWOSC_{run}_4KHZ_R1-{f0}-4096.hdf5"
G = {}
def init():
    import torch, timm, warnings; warnings.filterwarnings("ignore")
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    torch.manual_seed(0); torch.set_num_threads(1)
    with np.load(INDEX, allow_pickle=False) as z: C = np.asarray(z["embeddings"], dtype=np.float32)
    G["C"] = torch.nn.functional.normalize(torch.from_numpy(C), dim=-1); G["torch"] = torch
    G["model"] = timm.create_model("vit_small_patch14_reg4_dinov2.lvd142m", pretrained=True).eval(); G["cm"] = plt.get_cmap("cividis")
def fetch(job):
    """Read the raw 40 s contexts of one job (network only, no model): used when FETCHERS > 0."""
    import h5py, fsspec
    jobid, run, det, windows = job; fs = fsspec.filesystem("https", block_size=2**20); handles = {}; out = []
    def strain(f0):
        if f0 not in handles: handles[f0] = h5py.File(fs.open(url(run, det, f0), "rb"), "r")["strain/Strain"]
        return handles[f0]
    for w in windows:
        g = float(w["gps_start"]); a, b = int(round(g - PAD)), int(round(g + DUR + PAD)); x = err = None
        for attempt in range(4):
            try: x = np.ascontiguousarray(np.concatenate([strain(f)[(max(a, f) - f) * FS:(min(b, f + 4096) - f) * FS] for f in range((a // 4096) * 4096, b, 4096)])); err = None; break
            except Exception as exc:
                handles.clear(); err = repr(exc)[:200]; time.sleep(2 + 3 * attempt)
        out.append((w, x, err))
    return jobid, run, det, out
def work(job, pre=None):
    import h5py, fsspec
    from PIL import Image
    from scipy.ndimage import zoom
    from gwpy.timeseries import TimeSeries
    from src.core.preprocessor import whiten_context, extract_clean_subwindow, generate_qtransform
    torch, model, C, CM = G["torch"], G["model"], G["C"], G["cm"]; MEAN, STD = np.array([0.485, 0.456, 0.406], np.float32), np.array([0.229, 0.224, 0.225], np.float32)
    jobid, run, det, windows = job; fs = fsspec.filesystem("https", block_size=2**20); handles = {}; out = []; grids = []
    pre = {float(w["gps_start"]): (x, err) for w, x, err in pre} if pre is not None else None
    def strain(f0):
        if f0 not in handles: handles[f0] = h5py.File(fs.open(url(run, det, f0), "rb"), "r")["strain/Strain"]
        return handles[f0]
    def read(a, b):
        for attempt in range(4):
            try: return np.ascontiguousarray(np.concatenate([strain(f)[(max(a, f) - f) * FS:(min(b, f + 4096) - f) * FS] for f in range((a // 4096) * 4096, b, 4096)]))
            except Exception:
                handles.clear()
                if attempt == 3: raise
                time.sleep(2 + 3 * attempt)
    def patch_grid(qmap):
        m = np.array(qmap, dtype=np.float64); m = zoom(m, (IMG[0] / m.shape[0], IMG[1] / m.shape[1]), order=1)
        u = zoom(m, (ENC / m.shape[0], ENC / m.shape[1]), order=1); assert u.shape == (ENC, ENC)
        return u.reshape(SIDE, PX, SIDE, PX).mean(axis=(1, 3)).ravel()
    for w in windows:
        g = float(w["gps_start"]); a, b = int(round(g - PAD)), int(round(g + DUR + PAD)); base = dict(detector=det, gps_start=g, error="", excluded="")
        try:
            if pre is None: x = read(a, b)
            else:
                x, err = pre[g]
                if x is None: raise RuntimeError(err)
            assert x.shape == ((b - a) * FS,)
            if not np.isfinite(x).all(): out.append({**base, "excluded": "nonfinite_strain"}); continue
            wh, pad = whiten_context(TimeSeries(x, sample_rate=FS, t0=float(a)), g, g + DUR, pad=PAD); assert pad["effective_left"] > PAD - 0.01 and pad["effective_right"] > PAD - 0.01, pad
            clean = extract_clean_subwindow(wh, g, g + DUR)
            if not np.isfinite(clean.value).all(): out.append({**base, "excluded": "nonfinite_whitened"}); continue
            sp = np.asarray(generate_qtransform(clean, save_path=None, cmap="cividis")); rgb = (CM(sp)[:, :, :3] * 255).astype(np.uint8)
            xin = ((np.asarray(Image.fromarray(rgb).resize((ENC, ENC), Image.BILINEAR), dtype=np.float32) / 255.0 - MEAN) / STD).transpose(2, 0, 1)
            with torch.no_grad():
                p = torch.nn.functional.normalize(model.forward_features(torch.from_numpy(xin[None]).float())[:, model.num_prefix_tokens:, :], dim=-1)
                assert p.shape[1] == NPATCH
                s = float(torch.topk(1.0 - (p @ C.T).max(dim=-1).values, K, dim=-1).values.mean(dim=-1)[0])
            qmap = clean.q_transform(qrange=QR, frange=FR, logf=True, whiten=False).value; gr = patch_grid(qmap); assert np.isfinite(gr).all()
            grids.append(gr.astype(np.float32))
            out.append({**base, "native_score": s, "image_sha256": sha(rgb), "raw_context_sha256": sha(x), "peak": float(np.asarray(qmap).max()),
                        "topk": float(np.sort(gr)[-K:].mean()), "mean": float(gr.mean()), "grid_file": jobid + ".npy", "grid_row": len(grids) - 1, **{k: w[k] for k in w if k not in ("detector", "gps_start")}})
        except Exception as exc:
            out.append({**base, "error": repr(exc)[:200]})
    if grids:
        path = os.path.join(OUT, "grids", jobid + ".npy"); np.save(path + ".tmp.npy", np.stack(grids)); os.replace(path + ".tmp.npy", path)
    return out
def work_pre(item): return work((item[0], item[1], item[2], [w for w, _, _ in item[3]]), pre=item[3])
if __name__ == "__main__":
    os.makedirs(os.path.join(OUT, "grids"), exist_ok=True); t0 = time.time()
    if MODE == "validate":
        jobs = []
        for det in ("H1", "L1"):
            rows = [json.loads(l) for l in open(os.path.join(ASSETS, f"native_calibration_{det}.jsonl"))]
            rows = [r for r in rows if len(r["context_sources"]) == 1]; rows.sort(key=lambda r: hashlib.sha256(f"validate|{det}|{r['gps_start']:.9f}".encode()).hexdigest())
            for r in rows[:int(ARG)]: jobs.append((f"val_{det}_{int(r['gps_start'])}", "O4a", det, [dict(gps_start=r["gps_start"], stored_score=r["native_score"], stored_image_sha256=r["image_sha256"], stored_raw_context_sha256=r["raw_context_sha256"])]))
        with Pool(int(os.environ.get("NPROC", "3")), initializer=init) as pool: res = [r for out in pool.imap_unordered(work, jobs) for r in out]
        ok = [r for r in res if not r["error"] and not r["excluded"]]
        S = dict(requested=len(jobs), computed=len(ok), errors=[r["error"] for r in res if r["error"]], image_sha256_equal=sum(r["image_sha256"] == r["stored_image_sha256"] for r in ok),
                 raw_context_sha256_equal=sum(r["raw_context_sha256"] == r["stored_raw_context_sha256"] for r in ok), max_abs_score_difference=max(abs(r["native_score"] - r["stored_score"]) for r in ok),
                 seconds=round(time.time() - t0, 1), seconds_per_window=round((time.time() - t0) / max(1, len(ok)), 2), k=K)
        json.dump(dict(summary=S, rows=res), open(os.path.join(OUT, "validation_o4a.json"), "w"), indent=1); print(json.dumps(S, indent=1))
    else:
        wins = [json.loads(l) for l in open(ARG)]; res_path = os.path.join(OUT, "scores.jsonl"); done = set(); BUDGET = float(os.environ.get("TIME_BUDGET_S", "0"))
        if os.path.exists(res_path):
            good = []
            for line in open(res_path):
                try: r = json.loads(line)
                except Exception: continue
                good.append(line if line.endswith("\n") else line + "\n")
                if not r["error"]: done.add((r["detector"], float(r["gps_start"])))
            with open(res_path + ".tmp", "w") as fh: fh.writelines(good)   # drop a line cut short by an interrupted call
            os.replace(res_path + ".tmp", res_path)
        groups = {}
        for w in wins:
            if (w["detector"], float(w["gps_start"])) not in done: groups.setdefault((w["run"], w["detector"], int(w["file_start"])), []).append(w)
        jobs = [(hashlib.sha1(f"{time.time_ns()}|{r}|{d}|{f}|{i}".encode()).hexdigest()[:16], r, d, v[i:i + 7]) for (r, d, f), v in sorted(groups.items(), key=lambda kv: hashlib.sha256(str(kv[0]).encode()).hexdigest()) for i in range(0, len(v), 7)]
        print("windows", sum(len(j[3]) for j in jobs), "jobs", len(jobs), "already done", len(done), flush=True); n = 0
        NF = int(os.environ.get("FETCHERS", "0"))
        if NF:   # network readers decoupled from the scoring processes (latency-bound links)
            import threading
            sem = threading.Semaphore(int(os.environ.get("MAX_PENDING", "10"))); pending = []; stop = False
            with Pool(NF) as io, Pool(int(os.environ.get("NPROC", "3")), initializer=init) as pool, open(res_path, "a") as fh:
                def drain(block):
                    global_n = 0
                    for r in list(pending):
                        if block or r.ready():
                            out = r.get(); pending.remove(r); sem.release()
                            for row in out: fh.write(json.dumps(row) + "\n")
                            fh.flush(); global_n += len(out)
                    return global_n
                for item in io.imap_unordered(fetch, jobs):
                    while not sem.acquire(timeout=0.2): n += drain(False)
                    pending.append(pool.apply_async(work_pre, (item,))); n += drain(False)
                    if n and n % 140 < 7: print(n, round(time.time() - t0), "s", flush=True)
                    if BUDGET and time.time() - t0 > BUDGET: stop = True; break
                if stop:
                    n += drain(False); print("budget reached", n, round(time.time() - t0), "s", flush=True); io.terminate(); pool.terminate()
                else: n += drain(True); print("finished", n, round(time.time() - t0), "s", flush=True)
            sys.exit(0)
        with Pool(int(os.environ.get("NPROC", "3")), initializer=init) as pool, open(res_path, "a") as fh:
            for out in pool.imap_unordered(work, jobs):
                for r in out: fh.write(json.dumps(r) + "\n")
                fh.flush(); n += len(out)
                if n % 70 < 7: print(n, round(time.time() - t0), "s", flush=True)
                if BUDGET and time.time() - t0 > BUDGET: print("budget reached", n, round(time.time() - t0), "s", flush=True); pool.terminate(); break
            else: print("finished", n, round(time.time() - t0), "s", flush=True)
