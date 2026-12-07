"""Energy baseline on the five A1 endpoints (32 s and centred crops) for calibration, held-out clean windows and trials.

Usage: python matched.py REPO CACHE OUT PREV LIMIT
  REPO  checkout of the repository (science branch)        CACHE  folder with the A1 ledgers (jsonl)
  OUT   output folder (resumable: baseline_endpoints.jsonl) PREV   baseline_values.jsonl of the first comparison
  LIMIT 0 = everything; N = first N file groups, at most 3 windows each (smoke test)
"""
import sys, os, json, time, hashlib, numpy as np
REPO, CACHE, OUT, PREV, LIMIT = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5])
sys.path.insert(0, REPO); os.chdir(REPO)
from multiprocessing import Pool
FS = 4096
CFG = json.load(open(os.path.join(REPO, "config/dante_multiscale_efficiency_v2.json")))
REP, PRE = CFG["representation"], CFG["preprocessing"]
SCALES = [float(s) for s in REP["conditional_multiscale"]["scales_s"]]; LABELS = ["0.5", "1", "2", "4"]
Q32, QS, FR = tuple(REP["discovery"]["qrange"]), tuple(REP["conditional_multiscale"]["qrange"]), tuple(REP["frequency_range_hz"])
DUR, PAD = float(PRE["analysis_duration_s"]), float(PRE["whitening_pad_s"])
assert int(PRE["sample_rate_hz"]) == FS and len(SCALES) == len(LABELS) and all(float(l) == s for l, s in zip(LABELS, SCALES))
def rd(name): return [json.loads(l) for l in open(os.path.join(CACHE, name))]
def url(det, f0): return f"https://gwosc.org/archive/data/O4a_4KHZ_R1/{(f0 >> 20) << 20}/{det[0]}-{det}_GWOSC_O4a_4KHZ_R1-{f0}-4096.hdf5"
def sha(a): return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()
def recheck(key): return key.startswith("0")   # fixed subset whose 32 s value is recomputed although stored
PREV32 = {}
def work(group):
    import h5py, fsspec, warnings; warnings.filterwarnings("ignore")
    from gwpy.timeseries import TimeSeries
    from src.core.preprocessor import whiten_context, extract_clean_subwindow
    from src.core.injection import InjectionEngine
    from src.pipeline_v3_multiscale.efficiency_v2_runner import _generate_unit_waveform
    det, tasks = group; fs = fsspec.filesystem("https", block_size=2**20); handles = {}; out = []
    def strain(f0):
        if f0 not in handles:
            for attempt in range(4):
                try: handles[f0] = h5py.File(fs.open(url(det, f0), "rb"), "r")["strain/Strain"]; break
                except Exception:
                    if attempt == 3: raise
                    time.sleep(2 + 3 * attempt)
        return handles[f0]
    def read(a, b):
        for attempt in range(4):
            try: return np.ascontiguousarray(np.concatenate([strain(f)[(max(a, f) - f) * FS:(min(b, f + 4096) - f) * FS] for f in range((a // 4096) * 4096, b, 4096)]))
            except Exception:
                handles.clear()
                if attempt == 3: raise
                time.sleep(2 + 3 * attempt)
    def energies(series, g, prev_key):
        w, pad = whiten_context(series, g, g + DUR, pad=PAD); assert pad["effective_left"] > PAD - 1 / FS and pad["effective_right"] > PAD - 1 / FS
        clean = extract_clean_subwindow(w, g, g + DUR); assert np.isfinite(clean.value).all(); c = g + DUR / 2; e = {}
        for label, s in zip(LABELS, SCALES):
            e[label] = float(np.asarray(clean.crop(c - s / 2, c + s / 2).q_transform(qrange=QS, frange=FR, logf=True, whiten=False).value).max())
        prev = PREV32.get(prev_key); redo = prev is None or recheck(prev_key[-1])
        e["primary_32"] = float(np.asarray(clean.q_transform(qrange=Q32, frange=FR, logf=True, whiten=False).value).max()) if redo else prev
        return e, prev, redo
    for kind, row, extra in tasks:
        ident = row["identity_digest"]; g = float(row["gps_start"]); a, b = (int(round(v)) for v in row["context_interval"])
        blank = dict(kind=kind, detector=det, identity=ident, trial_id="", e=None, e32_prev=None, e32_recomputed=None, raw_ok=None, unit_ok=None, scaled_ok=None, injected_ok=None, error="")
        try:
            x = read(a, b); assert x.shape == ((b - a) * FS,) and np.isfinite(x).all()
            raw_ok = sha(x) == extra["raw_context_sha256"]
            series = TimeSeries(x, t0=float(a), sample_rate=FS, name=f"{det}:GWOSC-16KHZ_R1_STRAIN")
            e, prev, redo = energies(series, g, (kind, ident, "")); rows = []
            if extra["trials"]:
                engine = InjectionEngine(sample_rate=FS); units = {}
                for t in extra["trials"]:
                    m = t["morphology"]
                    if m not in units: units[m] = _generate_unit_waveform(morphology=m, duration_s=float(t["duration_s"]), sample_rate_hz=FS, seed=int(t["waveform_seed"]))
                    unit = units[m]; scaled = np.ascontiguousarray(unit * (float(t["target_snr"]) / float(t["unit_snr"])))
                    inj = engine.inject(series.copy(), scaled, g + DUR / 2); v = np.ascontiguousarray(inj.value); assert np.isfinite(v).all()
                    et, pt, rt = energies(inj, g, ("trial", ident, t["trial_id"]))
                    rows.append({**blank, "kind": "trial", "trial_id": t["trial_id"], "e": et, "e32_prev": pt, "e32_recomputed": rt, "raw_ok": raw_ok,
                                 "unit_ok": sha(unit) == t["unit_waveform_sha256"], "scaled_ok": sha(scaled) == t["scaled_waveform_sha256"], "injected_ok": sha(v) == t["injected_raw_context_sha256"]})
            out += rows + [{**blank, "e": e, "e32_prev": prev, "e32_recomputed": redo, "raw_ok": raw_ok}]   # host row last: marks the window complete
        except Exception as exc:
            out.append({**blank, "error": repr(exc)[:200]})
    return out
if __name__ == "__main__":
    cohort, trials, controls, jn, cal = rd("cohort.jsonl"), rd("trials.jsonl"), rd("controls.jsonl"), rd("joint_null.jsonl"), rd("calib_cohort.jsonl")
    keep = ("trial_id", "morphology", "duration_s", "waveform_seed", "target_snr", "unit_snr", "unit_waveform_sha256", "scaled_waveform_sha256", "injected_raw_context_sha256")
    tr = {}
    for t in trials: tr.setdefault(t["identity_digest"], []).append({k: t[k] for k in keep})
    craw = {c["identity_digest"]: c["raw_context_sha256"] for c in controls}; jraw = {j["identity_digest"]: j["raw_context_sha256"] for j in jn}
    assert len(cal) == 10000 and len(jraw) == 10000 and len(cohort) == 2280 and len(trials) == 7440
    for line in open(PREV):
        r = json.loads(line)
        if not r["error"]: PREV32[(r["kind"], r["identity"], r["trial_id"])] = float(r["base_max"])
    tasks = [("cohort", c, dict(raw_context_sha256=craw[c["identity_digest"]], trials=tr.get(c["identity_digest"], []))) for c in cohort]
    tasks += [("calib", c, dict(raw_context_sha256=jraw[c["identity_digest"]], trials=[])) for c in cal]
    res = os.path.join(OUT, "baseline_endpoints.jsonl"); done = set()
    if os.path.exists(res):
        for line in open(res):
            try: r = json.loads(line)
            except Exception: continue
            if r["trial_id"] == "" and not r["error"]: done.add((r["kind"], r["identity"]))
    tasks = [t for t in tasks if (t[0], t[1]["identity_digest"]) not in done]; groups = {}
    for t in tasks: groups.setdefault((t[1]["detector"], (int(round(t[1]["context_interval"][0])) // 4096) * 4096, bool(t[2]["trials"])), []).append(t)
    groups = sorted(groups.items(), key=lambda kv: (not kv[0][2], -len(kv[1])))   # windows with trials first
    if LIMIT: groups = [(k, v[:3]) for k, v in groups[:LIMIT // 2] + groups[-(LIMIT - LIMIT // 2):]]
    # split big groups so progress is written often and work is balanced
    jobs = [(k[0], v[i:i + (2 if k[2] else 12)]) for k, v in groups for i in range(0, len(v), 2 if k[2] else 12)]
    print("windows", sum(len(j[1]) for j in jobs), "jobs", len(jobs), "reusable 32 s values", len(PREV32), flush=True); t0 = time.time(); n = 0
    with Pool(int(os.environ.get("NPROC", "6"))) as pool, open(res, "a") as fh:
        for out in pool.imap_unordered(work, jobs):
            for r in out: fh.write(json.dumps(r) + "\n")
            fh.flush(); n += sum(r["trial_id"] == "" for r in out)
            print(n, round(time.time() - t0), "s", flush=True)
    print("finished", n, round(time.time() - t0), "s", flush=True)
