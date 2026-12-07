"""Patch-energy grids and integrated-energy statistics on the five A1 endpoints, for calibration, clean windows and trials.

Usage: python integrated.py REPO CACHE OUT LIMIT
  REPO  checkout of the repository (science branch)   CACHE  folder with the A1 ledgers (jsonl)
  OUT   output folder (resumable): integrated_endpoints.jsonl and grids/*.npy (float32, rows x 5 endpoints x patches)
  LIMIT 0 = everything; N = first N file groups, at most 3 windows each (smoke test)
"""
import sys, os, json, time, hashlib, numpy as np
REPO, CACHE, OUT, LIMIT = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
sys.path.insert(0, REPO); os.chdir(REPO)
from multiprocessing import Pool
FS = 4096
CFG = json.load(open(os.path.join(REPO, "config/dante_multiscale_efficiency_v2.json")))
REP, PRE = CFG["representation"], CFG["preprocessing"]
SCALES = [float(s) for s in REP["conditional_multiscale"]["scales_s"]]; LABELS = ["0.5", "1", "2", "4"]; ENDPOINTS = ["primary_32"] + LABELS
Q32, QS, FR = tuple(REP["discovery"]["qrange"]), tuple(REP["conditional_multiscale"]["qrange"]), tuple(REP["frequency_range_hz"])
DUR, PAD = float(PRE["analysis_duration_s"]), float(PRE["whitening_pad_s"])
IMG = tuple(REP["image_shape"][:2]); ENC = int(REP["encoder_input_size"]); NPATCH = int(REP["patch_tokens_per_image"]); SIDE = int(round(NPATCH ** 0.5)); PX = ENC // SIDE
K = int(REP["conditional_multiscale"]["top_k"])
assert int(PRE["sample_rate_hz"]) == FS and all(float(l) == s for l, s in zip(LABELS, SCALES)) and SIDE * SIDE == NPATCH and SIDE * PX == ENC and K == int(REP["discovery"]["top_k"]) and IMG[0] == IMG[1]
def rd(name): return [json.loads(l) for l in open(os.path.join(CACHE, name))]
def url(det, f0): return f"https://gwosc.org/archive/data/O4a_4KHZ_R1/{(f0 >> 20) << 20}/{det[0]}-{det}_GWOSC_O4a_4KHZ_R1-{f0}-4096.hdf5"
def sha(a): return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()
def work(job):
    import h5py, fsspec, warnings; warnings.filterwarnings("ignore")
    from scipy.ndimage import zoom
    from gwpy.timeseries import TimeSeries
    from src.core.preprocessor import whiten_context, extract_clean_subwindow
    from src.core.injection import InjectionEngine
    from src.pipeline_v3_multiscale.efficiency_v2_runner import _generate_unit_waveform
    jobid, det, tasks = job; fs = fsspec.filesystem("https", block_size=2**20); handles = {}; out = []; grids = []
    def strain(f0):
        if f0 not in handles: handles[f0] = h5py.File(fs.open(url(det, f0), "rb"), "r")["strain/Strain"]
        return handles[f0]
    def read(a, b):
        for attempt in range(4):
            try: return np.ascontiguousarray(np.concatenate([strain(f)[(max(a, f) - f) * FS:(min(b, f + 4096) - f) * FS] for f in range((a // 4096) * 4096, b, 4096)]))
            except Exception:
                handles.clear()
                if attempt == 3: raise
                time.sleep(2 + 3 * attempt)
    def patch_grid(qmap):
        m = np.array(qmap, dtype=np.float64); m = zoom(m, (IMG[0] / m.shape[0], IMG[1] / m.shape[1]), order=1)   # same resize as generate_qtransform
        u = zoom(m, (ENC / m.shape[0], ENC / m.shape[1]), order=1); assert u.shape == (ENC, ENC)
        return u.reshape(SIDE, PX, SIDE, PX).mean(axis=(1, 3)).ravel()
    def stats(series, g):
        w, pad = whiten_context(series, g, g + DUR, pad=PAD); assert pad["effective_left"] > PAD - 1 / FS and pad["effective_right"] > PAD - 1 / FS
        clean = extract_clean_subwindow(w, g, g + DUR); assert np.isfinite(clean.value).all(); c = g + DUR / 2
        maps = [clean.q_transform(qrange=Q32, frange=FR, logf=True, whiten=False).value]
        maps += [clean.crop(c - s / 2, c + s / 2).q_transform(qrange=QS, frange=FR, logf=True, whiten=False).value for s in SCALES]
        G = np.stack([patch_grid(m) for m in maps]); assert G.shape == (len(ENDPOINTS), NPATCH) and np.isfinite(G).all()
        srt = np.sort(G, axis=1)
        return (dict(zip(ENDPOINTS, (float(np.asarray(m).max()) for m in maps))), dict(zip(ENDPOINTS, map(float, srt[:, -K:].mean(axis=1)))), dict(zip(ENDPOINTS, map(float, G.mean(axis=1)))), G.astype(np.float32))
    def row(kind, ident, trial_id, st, **flags):
        grids.append(st[3])
        return dict(kind=kind, detector=det, identity=ident, trial_id=trial_id, peak=st[0], topk=st[1], mean=st[2], grid_file=jobid + ".npy", grid_row=len(grids) - 1, error="", **flags)
    for kind, r, extra in tasks:
        ident = r["identity_digest"]; g = float(r["gps_start"]); a, b = (int(round(v)) for v in r["context_interval"]); mark = len(grids)
        try:
            x = read(a, b); assert x.shape == ((b - a) * FS,) and np.isfinite(x).all()
            raw_ok = sha(x) == extra["raw_context_sha256"]
            series = TimeSeries(x, t0=float(a), sample_rate=FS, name=f"{det}:GWOSC-16KHZ_R1_STRAIN"); rows = []
            if extra["trials"]:
                engine = InjectionEngine(sample_rate=FS); units = {}
                for t in extra["trials"]:
                    m = t["morphology"]
                    if m not in units: units[m] = _generate_unit_waveform(morphology=m, duration_s=float(t["duration_s"]), sample_rate_hz=FS, seed=int(t["waveform_seed"]))
                    unit = units[m]; scaled = np.ascontiguousarray(unit * (float(t["target_snr"]) / float(t["unit_snr"])))
                    inj = engine.inject(series.copy(), scaled, g + DUR / 2); v = np.ascontiguousarray(inj.value); assert np.isfinite(v).all()
                    rows.append(row("trial", ident, t["trial_id"], stats(inj, g), raw_ok=raw_ok, unit_ok=sha(unit) == t["unit_waveform_sha256"],
                                    scaled_ok=sha(scaled) == t["scaled_waveform_sha256"], injected_ok=sha(v) == t["injected_raw_context_sha256"]))
            rows.append(row(kind, ident, "", stats(series, g), raw_ok=raw_ok, unit_ok=None, scaled_ok=None, injected_ok=None))   # host row last: marks the window complete
            out += rows
        except Exception as exc:
            del grids[mark:]
            out.append(dict(kind=kind, detector=det, identity=ident, trial_id="", peak=None, topk=None, mean=None, grid_file=None, grid_row=None, error=repr(exc)[:200], raw_ok=None, unit_ok=None, scaled_ok=None, injected_ok=None))
    if grids:
        path = os.path.join(OUT, "grids", jobid + ".npy"); np.save(path + ".tmp.npy", np.stack(grids)); os.replace(path + ".tmp.npy", path)
    return out
if __name__ == "__main__":
    cohort, trials, controls, jn, cal = rd("cohort.jsonl"), rd("trials.jsonl"), rd("controls.jsonl"), rd("joint_null.jsonl"), rd("calib_cohort.jsonl")
    keep = ("trial_id", "morphology", "duration_s", "waveform_seed", "target_snr", "unit_snr", "unit_waveform_sha256", "scaled_waveform_sha256", "injected_raw_context_sha256")
    tr = {}
    for t in trials: tr.setdefault(t["identity_digest"], []).append({k: t[k] for k in keep})
    craw = {c["identity_digest"]: c["raw_context_sha256"] for c in controls}; jraw = {j["identity_digest"]: j["raw_context_sha256"] for j in jn}
    assert len(cal) == 10000 and len(jraw) == 10000 and len(cohort) == 2280 and len(trials) == 7440
    tasks = [("cohort", c, dict(raw_context_sha256=craw[c["identity_digest"]], trials=tr.get(c["identity_digest"], []))) for c in cohort]
    tasks += [("calib", c, dict(raw_context_sha256=jraw[c["identity_digest"]], trials=[])) for c in cal]
    os.makedirs(os.path.join(OUT, "grids"), exist_ok=True); res = os.path.join(OUT, "integrated_endpoints.jsonl"); done = set()
    if os.path.exists(res):
        for line in open(res):
            try: r = json.loads(line)
            except Exception: continue
            if r["trial_id"] == "" and not r["error"]: done.add((r["kind"], r["identity"]))
    tasks = [t for t in tasks if (t[0], t[1]["identity_digest"]) not in done]; groups = {}
    for t in tasks: groups.setdefault((t[1]["detector"], (int(round(t[1]["context_interval"][0])) // 4096) * 4096, bool(t[2]["trials"])), []).append(t)
    groups = sorted(groups.items(), key=lambda kv: (not kv[0][2], -len(kv[1])))   # windows with trials first
    if LIMIT: groups = [(k, v[:3]) for k, v in groups[:LIMIT // 2] + groups[-(LIMIT - LIMIT // 2):]]
    jobs = []
    for k, v in groups:
        step = 2 if k[2] else 12
        for i in range(0, len(v), step):
            chunk = v[i:i + step]; jobs.append((hashlib.sha1((str(time.time_ns()) + chunk[0][1]["identity_digest"]).encode()).hexdigest()[:16], k[0], chunk))
    print("windows", sum(len(j[2]) for j in jobs), "jobs", len(jobs), "k", K, "grid", SIDE, flush=True); t0 = time.time(); n = 0
    with Pool(int(os.environ.get("NPROC", "14"))) as pool, open(res, "a") as fh:
        for out in pool.imap_unordered(work, jobs):
            for r in out: fh.write(json.dumps(r) + "\n")
            fh.flush(); n += sum(r["trial_id"] == "" for r in out)
            if n % 50 < 12: print(n, round(time.time() - t0), "s", flush=True)
    print("finished", n, round(time.time() - t0), "s", flush=True)
