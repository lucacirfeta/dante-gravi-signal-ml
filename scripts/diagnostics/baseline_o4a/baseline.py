import sys, os, json, time, numpy as np, pandas as pd
REPO, CACHE, OUT, LIMIT = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
sys.path.insert(0, REPO); os.chdir(REPO)
from multiprocessing import Pool
SEED = 20261206
# Pool size raised from 6 to 12 after the first 415 windows (IO-bound run); sample and analysis unchanged.
def make_sample():
    p = os.path.join(OUT, "sample.csv")
    if os.path.exists(p): return pd.read_csv(p)
    W = pd.read_csv(os.path.join(CACHE, "windows.csv.gz")).sort_values(["detector", "gps_start"]).reset_index(drop=True)
    rng = np.random.default_rng(SEED); parts = []
    for det in ("H1", "L1"):
        w = W[W.detector == det].reset_index(drop=True)
        r = w.iloc[np.sort(rng.choice(len(w), 2000, replace=False))].assign(stratum="R")
        c = w[(w.is_candidate == 1) & ~w.gps_start.isin(r.gps_start)].reset_index(drop=True)
        c = c.iloc[np.sort(rng.choice(len(c), 1000, replace=False))].assign(stratum="C")
        parts += [r, c]
    S = pd.concat(parts, ignore_index=True); S["gps_start"] = S.gps_start.astype(int); S.to_csv(p, index=False); return S
def url(det, f0): return f"https://gwosc.org/archive/data/O4a_4KHZ_R1/{(f0 >> 20) << 20}/{det[0]}-{det}_GWOSC_O4a_4KHZ_R1-{f0}-4096.hdf5"
def work(task):
    det, f0, gpss = task
    import h5py, fsspec
    from gwpy.timeseries import TimeSeries
    from src.core.preprocessor import whiten_context, extract_clean_subwindow, _PREPROC
    fs = fsspec.filesystem("https", block_size=2**20); hs = {}; out = []
    def strain(a, b):  # [a, b) GPS seconds, stitched across files
        xs = []
        for f in range((a // 4096) * 4096, b, 4096):
            if f not in hs: hs[f] = h5py.File(fs.open(url(det, f), "rb"), "r")
            lo, hi = max(a, f) - f, min(b, f + 4096) - f
            xs.append(hs[f]["strain/Strain"][lo * 4096:hi * 4096])
        return np.concatenate(xs)
    for g in gpss:
        try:
            x = strain(g - 4, g + 36); assert len(x) == 40 * 4096 and np.isfinite(x).all()
            w, pad = whiten_context(TimeSeries(x, sample_rate=4096, t0=g - 4), g, g + 32, pad=4.0)
            assert pad["effective_left"] > 3.99 and pad["effective_right"] > 3.99
            q = extract_clean_subwindow(w, g, g + 32).q_transform(qrange=tuple(_PREPROC["qrange"]), frange=tuple(_PREPROC["frange"]), logf=True, whiten=False)
            v = np.asarray(q.value, dtype=np.float64).ravel(); k = max(1, len(v) // 100)
            out.append(dict(detector=det, gps_start=g, base_max=float(v.max()), base_top1=float(np.partition(v, -k)[-k:].mean()), error=""))
        except Exception as e:
            out.append(dict(detector=det, gps_start=g, base_max=float("nan"), base_top1=float("nan"), error=repr(e)[:150]))
    return out
if __name__ == "__main__":
    S = make_sample(); res = os.path.join(OUT, "baseline_values.jsonl"); done = set()
    if os.path.exists(res):
        for line in open(res):
            r = json.loads(line); done.add((r["detector"], r["gps_start"]))
    todo = S[[(d, g) not in done for d, g in zip(S.detector, S.gps_start)]]
    if LIMIT: todo = todo.groupby("detector").head(LIMIT // 2)
    tasks = [(det, int(f0), [int(g) for g in grp.gps_start]) for (det, f0), grp in todo.assign(f0=((todo.gps_start - 4) // 4096) * 4096).groupby(["detector", "f0"])]
    print("sample", len(S), "done", len(done), "todo", len(todo), "file groups", len(tasks), flush=True); t = time.time(); n = 0
    with Pool(12) as pool, open(res, "a") as fh:
        for out in pool.imap_unordered(work, tasks):
            for r in out: fh.write(json.dumps(r) + "\n")
            fh.flush(); n += len(out)
            if n % 500 < len(out): print(n, round(time.time() - t), "s", flush=True)
    print("finished", n, round(time.time() - t), "s", flush=True)
