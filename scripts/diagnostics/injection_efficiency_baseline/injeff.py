import sys, os, json, time, hashlib, numpy as np
REPO, CACHE, OUT, LIMIT = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
sys.path.insert(0, REPO); os.chdir(REPO)
from multiprocessing import Pool
SEED = 20261206; FS = 4096
def rd(name): return [json.loads(l) for l in open(os.path.join(CACHE, name))]
def url(det, f0): return f"https://gwosc.org/archive/data/O4a_4KHZ_R1/{(f0 >> 20) << 20}/{det[0]}-{det}_GWOSC_O4a_4KHZ_R1-{f0}-4096.hdf5"
def sha(a): return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()
def work(task):
    kind, row, extra = task
    import h5py, fsspec
    from gwpy.timeseries import TimeSeries
    from src.core.preprocessor import whiten_context, extract_clean_subwindow, _PREPROC
    out = []; det = row["detector"]; g = float(row["gps_start"]); a, b = (int(round(v)) for v in row["context_interval"])
    def base(series):
        w, pad = whiten_context(series, g, g + 32.0, pad=4.0); assert pad["effective_left"] > 3.99 and pad["effective_right"] > 3.99
        q = extract_clean_subwindow(w, g, g + 32.0).q_transform(qrange=tuple(_PREPROC["qrange"]), frange=tuple(_PREPROC["frange"]), logf=True, whiten=False)
        return float(np.asarray(q.value).max())
    try:
        fs = fsspec.filesystem("https", block_size=2**20); xs = []
        for f in range((a // 4096) * 4096, b, 4096):
            with h5py.File(fs.open(url(det, f), "rb"), "r") as h: xs.append(h["strain/Strain"][(max(a, f) - f) * FS:(min(b, f + 4096) - f) * FS])
        x = np.ascontiguousarray(np.concatenate(xs)); assert x.shape == ((b - a) * FS,) and np.isfinite(x).all()
        raw_ok = sha(x) == extra["raw_context_sha256"]
        series = TimeSeries(x, t0=float(a), sample_rate=FS, name=f"{det}:GWOSC-16KHZ_R1_STRAIN")
        out.append(dict(kind=kind, detector=det, identity=row["identity_digest"], trial_id="", base_max=base(series), raw_ok=raw_ok, unit_ok=None, scaled_ok=None, injected_ok=None, error=""))
        if kind == "cohort" and extra["trials"]:
            from src.core.injection import InjectionEngine
            from src.pipeline_v3_multiscale.efficiency_v2_runner import _generate_unit_waveform
            engine = InjectionEngine(sample_rate=FS); units = {}
            for t in extra["trials"]:
                m = t["morphology"]
                if m not in units: units[m] = _generate_unit_waveform(morphology=m, duration_s=float(t["duration_s"]), sample_rate_hz=FS, seed=int(t["waveform_seed"]))
                unit = units[m]; scaled = np.ascontiguousarray(unit * (float(t["target_snr"]) / float(t["unit_snr"])))
                inj = engine.inject(series.copy(), scaled, g + 16.0); v = np.ascontiguousarray(inj.value); assert np.isfinite(v).all()
                out.append(dict(kind="trial", detector=det, identity=row["identity_digest"], trial_id=t["trial_id"], base_max=base(inj), raw_ok=raw_ok,
                                unit_ok=sha(unit) == t["unit_waveform_sha256"], scaled_ok=sha(scaled) == t["scaled_waveform_sha256"], injected_ok=sha(v) == t["injected_raw_context_sha256"], error=""))
    except Exception as e:
        out.append(dict(kind=kind, detector=det, identity=row["identity_digest"], trial_id="", base_max=float("nan"), raw_ok=None, unit_ok=None, scaled_ok=None, injected_ok=None, error=repr(e)[:160]))
    return out
if __name__ == "__main__":
    cohort, trials, controls, jn, cal = rd("cohort.jsonl"), rd("trials.jsonl"), rd("controls.jsonl"), rd("joint_null.jsonl"), rd("calib_cohort.jsonl")
    keep = ("trial_id", "morphology", "duration_s", "waveform_seed", "target_snr", "unit_snr", "unit_waveform_sha256", "scaled_waveform_sha256", "injected_raw_context_sha256")
    tr = {}
    for t in trials: tr.setdefault(t["identity_digest"], []).append({k: t[k] for k in keep})
    craw = {c["identity_digest"]: c["raw_context_sha256"] for c in controls}; jraw = {j["identity_digest"]: j["raw_context_sha256"] for j in jn}
    rng = np.random.default_rng(SEED); sel = []
    for det in ("H1", "L1"):
        rows = sorted([c for c in cal if c["detector"] == det], key=lambda r: int(r["role_index"])); sel += [rows[i] for i in np.sort(rng.choice(len(rows), 2000, replace=False))]
    json.dump([r["identity_digest"] for r in sel], open(os.path.join(OUT, "calibration_sample_identities.json"), "w"))
    tasks = [("cohort", c, dict(raw_context_sha256=craw[c["identity_digest"]], trials=tr.get(c["identity_digest"], []))) for c in cohort]
    tasks += [("calib", c, dict(raw_context_sha256=jraw[c["identity_digest"]], trials=[])) for c in sel]
    res = os.path.join(OUT, "baseline_values.jsonl"); done = set()
    if os.path.exists(res):
        for line in open(res):
            try: r = json.loads(line)
            except Exception: continue
            if r["trial_id"] == "": done.add((r["kind"], r["identity"]))
    tasks = [t for t in tasks if (t[0], t[1]["identity_digest"]) not in done]
    if LIMIT: tasks = [t for t in tasks if t[2]["trials"]][:LIMIT // 2] + [t for t in tasks if t[0] == "calib"][:LIMIT // 2]
    tasks.sort(key=lambda t: -len(t[2]["trials"]))
    print("tasks", len(tasks), "with trials", sum(bool(t[2]["trials"]) for t in tasks), flush=True); t0 = time.time(); n = 0
    with Pool(12) as pool, open(res, "a") as fh:
        for out in pool.imap_unordered(work, tasks):
            # trial rows first, host row last: a host row marks its whole task complete on resume
            for r in sorted(out, key=lambda r: r["trial_id"] == ""): fh.write(json.dumps(r) + "\n")
            fh.flush(); n += 1
            if n % 250 == 0: print(n, round(time.time() - t0), "s", flush=True)
    print("finished", n, round(time.time() - t0), "s", flush=True)
