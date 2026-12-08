"""Exploratory tool (not pre-registered): pixel-level integrated energy statistics on the maps of the centred arm, without the encoder.
For every window and endpoint it rebuilds the normalized-energy map exactly as centred.py does, resizes it to the encoder image
(256 x 256) and stores: the peak of the native map (to check the chain against the committed scores), the mean of the N largest
pixels (N = 16, 64, 256, 1024) and, for thresholds T = 3, 4, 6, 9, the largest summed excess (pixel minus 1) over an 8-connected
group of pixels above T.
Usage: python pixel_energy.py REPO OUT LIST.jsonl      appends to OUT/pixel_energy.jsonl; windows already there are skipped.
Environment: NPROC (default 2), JOB_SIZE (default 8)."""
import sys, os, json, time, numpy as np
from multiprocessing import Pool
REPO, OUT, LIST = sys.argv[1:4]; sys.path.insert(0, REPO); os.makedirs(OUT, exist_ok=True); FS = 4096
CFG = json.load(open(os.path.join(REPO, "config/dante_multiscale_efficiency_v2.json"))); REP, PRE = CFG["representation"], CFG["preprocessing"]; CM_ = REP["conditional_multiscale"]
Q32, QS, FR = tuple(REP["discovery"]["qrange"]), tuple(CM_["qrange"]), tuple(REP["frequency_range_hz"]); DUR, PAD = float(PRE["analysis_duration_s"]), float(PRE["whitening_pad_s"])
SCALES = [float(s) for s in CM_["scales_s"]]; ENDPOINTS = ("primary_32", "0.5", "1", "2", "4"); IMG = tuple(REP["image_shape"][:2]); NCTX = int((DUR + 2 * PAD) * FS)
TOPN = (16, 64, 256, 1024); THR = (3.0, 4.0, 6.0, 9.0); ST = np.ones((3, 3))
def url(run, det, f0): return f"https://gwosc.org/archive/data/{run}_4KHZ_R1/{(f0 >> 20) << 20}/{det[0]}-{det}_GWOSC_{run}_4KHZ_R1-{f0}-4096.hdf5"
def first_sample(g): return int(round((float(g) - PAD) * FS))   # the 40 s context starts PAD seconds before the window, as in centred.py
def work(job):
    import h5py, fsspec, warnings; warnings.filterwarnings("ignore")
    from scipy import ndimage
    from gwpy.timeseries import TimeSeries
    from src.core.preprocessor import whiten_context, extract_clean_subwindow
    run, det, windows = job; fs = fsspec.filesystem("https", block_size=2**20); handles = {}; out = []
    def strain(f0):
        if f0 not in handles: handles[f0] = h5py.File(fs.open(url(run, det, f0), "rb"), "r")["strain/Strain"]
        return handles[f0]
    def read_ctx(a):
        parts = []; s = a
        while s < a + NCTX:
            f0 = (s // (4096 * FS)) * 4096; e = min(a + NCTX, (f0 + 4096) * FS); parts.append(strain(f0)[s - f0 * FS:e - f0 * FS]); s = e
        return np.ascontiguousarray(np.concatenate(parts))
    for w in windows:
        g = float(w["gps_start"]); row = dict(detector=det, gps_start=g, error="")
        try:
            x = None
            for attempt in range(4):
                try: x = read_ctx(first_sample(g)); break
                except Exception as exc:
                    handles.clear(); err = repr(exc)[:200]; time.sleep(2 + 3 * attempt)
            if x is None: raise RuntimeError(err)
            if not np.isfinite(x).all(): raise RuntimeError("nonfinite_strain")
            wh, pad = whiten_context(TimeSeries(x, sample_rate=FS, t0=first_sample(g) / FS, name=f"{det}:GWOSC-16KHZ_R1_STRAIN"), g, g + DUR, pad=PAD)
            clean = extract_clean_subwindow(wh, g, g + DUR); c = g + DUR / 2; shorts = [clean.crop(c - s / 2, c + s / 2) for s in SCALES]
            maps = [clean.q_transform(qrange=Q32, frange=FR, logf=True, whiten=False).value] + [sh.q_transform(qrange=QS, frange=FR, logf=True, whiten=False).value for sh in shorts]
            row["peak"] = {}; row["top"] = {}; row["cluster"] = {}
            for e, m0 in zip(ENDPOINTS, maps):
                m0 = np.asarray(m0, dtype=np.float64); m = ndimage.zoom(m0, (IMG[0] / m0.shape[0], IMG[1] / m0.shape[1]), order=1); srt = np.sort(m.ravel())
                row["peak"][e] = float(m0.max()); row["top"][e] = {str(n): float(srt[-n:].mean()) for n in TOPN}; row["cluster"][e] = {}
                for t in THR:
                    lab, n = ndimage.label(m > t, structure=ST); row["cluster"][e][f"{t:g}"] = float(ndimage.sum(m - 1.0, lab, index=np.arange(1, n + 1)).max()) if n else 0.0
        except Exception as exc:
            row["error"] = repr(exc)[:200]
        out.append(row)
    return out
if __name__ == "__main__":
    path = os.path.join(OUT, "pixel_energy.jsonl"); done = set()
    if os.path.exists(path): done = {(r["detector"], float(r["gps_start"])) for r in map(json.loads, open(path)) if not r["error"]}
    todo = [w for w in map(json.loads, open(LIST)) if (w["detector"], float(w["gps_start"])) not in done]; JS = int(os.environ.get("JOB_SIZE", "8")); jobs = []
    for det in ("H1", "L1"):
        ws = sorted((w for w in todo if w["detector"] == det), key=lambda w: w["gps_start"]); jobs += [(ws[0]["run"], det, ws[i:i + JS]) for i in range(0, len(ws), JS)] if ws else []
    print(f"{len(done)} done, {len(todo)} to do in {len(jobs)} jobs", flush=True); t0 = time.time(); n = 0
    with Pool(int(os.environ.get("NPROC", "2"))) as pool, open(path, "a") as f:
        for out in pool.imap_unordered(work, jobs):
            for r in out: f.write(json.dumps(r) + "\n")
            f.flush(); n += len(out); print(f"{n} windows, {time.time() - t0:.0f} s", flush=True)
