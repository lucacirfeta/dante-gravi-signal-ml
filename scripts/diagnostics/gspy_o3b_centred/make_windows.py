"""Build the frozen window lists of the centred multiscale arm from metadata and the public catalogue only: no strain, no score.

Usage: python make_windows.py REPO CATALOGUE_DIR OUT_DIR
Writes windows_background.jsonl (quiet calibration and held-out windows), windows_positive.jsonl, windows_run.jsonl, windows_summary.json.
"""
import sys, os, json, csv, hashlib, bisect, collections
import numpy as np, pandas as pd
REPO, CAT, OUT = sys.argv[1:4]
C = json.load(open(os.path.join(REPO, "config/dante_gspy_o3b_centred_v1.json"))); P0 = json.load(open(os.path.join(REPO, "config/dante_gspy_o3b_control_v1.json")))
K, BG, PO = P0["common"], C["background"], C["positives"]; SEED = C["common"]["seed"]; assert SEED == K["seed"]
W, PAD, FILE, CG, RUN, FS = int(K["window_s"]), int(K["whitening_pad_s"]), int(K["file_duration_s"]), int(K["catalogue_guard_s"]), K["run"], 4096
BINS = [float("inf") if b is None else float(b) for b in PO["snr_bins"]]; NAMES = PO["snr_bin_names"]
def h(*a): return hashlib.sha256("|".join(str(x) for x in (SEED,) + a).encode()).hexdigest()
def md5(p):
    m = hashlib.md5()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 22), b""): m.update(b)
    return m.hexdigest()
def inter(a, b):
    out, i, j = [], 0, 0
    while i < len(a) and j < len(b):
        s, e = max(a[i][0], b[j][0]), min(a[i][1], b[j][1])
        if e > s: out.append((s, e))
        if a[i][1] < b[j][1]: i += 1
        else: j += 1
    return out
X = K["exclusions"]; G = float(X["guard_s"])
guard = sorted({float(r["gps"]) for key in ("prior_use_from", "gw_events_from") for r in csv.DictReader(open(os.path.join(REPO, X[key])))})
def guarded(g):
    i = bisect.bisect_right(guard, g - G); return i < len(guard) and guard[i] < g + G
def reserve(det, f0): return int(h("o3b-role", det, f0)[:2], 16) % 2 == 1
M = os.path.join(REPO, K["metadata_dir"]); summary = {"contract_id": C["contract_id"], "detectors": {}}; bg_rows, pos_rows = [], []
for det in K["detectors"]:
    F = P0["catalogue"]["files"][det]; path = os.path.join(CAT, F["name"]); assert os.path.getsize(path) == F["bytes"] and md5(path) == F["md5"], path
    d = pd.read_csv(path, usecols=["event_time", "snr", "gravityspy_id", "ml_label", "ml_confidence", "peak_frequency", "duration"])
    d = d.sort_values(["event_time", "snr", "gravityspy_id"], ascending=[True, False, True], kind="mergesort").drop_duplicates("event_time").reset_index(drop=True)
    t, snr, lab, conf, gid, pf, du = (d[c].values for c in ("event_time", "snr", "ml_label", "ml_confidence", "gravityspy_id", "peak_frequency", "duration"))
    seg = None
    for flag in K["dq_flags"]:
        s = sorted((int(a), int(b)) for a, b in json.load(open(os.path.join(M, f"{det}_{flag}.json")))["segments"]); seg = s if seg is None else inter(seg, s)
    starts = np.array([s for s, e in seg]); ends = np.array([e for s, e in seg]); fileset = set(json.load(open(os.path.join(M, f"{det}_strain_file_starts.json")))["gps_starts"])
    # quiet background on the 32 s grid, reserve files
    quiet = {}
    for s, e in seg:
        g = -(-(s + PAD) // W) * W
        while g + W + PAD <= e:
            f0 = (g - PAD) // FILE * FILE
            if g + W + PAD <= f0 + FILE and f0 in fileset and reserve(det, f0) and not guarded(g) and np.searchsorted(t, g - CG) == np.searchsorted(t, g + W + CG): quiet.setdefault(f0, []).append(g)
            g += W
    n_file, n_win, n_cal = int(BG["files_per_detector"]), int(BG["windows_per_file"]), int(BG["calibration_files_per_detector"])
    elig = sorted((f for f in quiet if len(quiet[f]) >= n_win), key=lambda f: h("centred-file", det, f)); chosen = elig[:n_file]; assert len(chosen) == n_file, (det, len(elig))
    for i, f in enumerate(chosen):
        for g in sorted(sorted(quiet[f], key=lambda g: h("centred-window", det, g))[:n_win]):
            bg_rows.append(dict(run=RUN, detector=det, gps_start=float(g), file_start=f, stratum="background", role="calibration" if i < n_cal else "heldout"))
    # positives centred on the catalogued trigger
    TG, SEP = float(PO["target_guard_s"]), float(PO["min_separation_s"]); cand = collections.defaultdict(list)
    wanted = {c["label"]: c for c in PO["classes"]}
    for k in range(len(t)):
        if lab[k] not in wanted or conf[k] < float(PO["min_ml_confidence"]): continue
        g = round((t[k] - W / 2) * FS) / FS; a, b = g - PAD, g + W + PAD; i = np.searchsorted(starts, a, side="right") - 1
        if i < 0 or b > ends[i]: continue
        f0 = int(np.floor(a)) // FILE * FILE
        if b > f0 + FILE or f0 not in fileset or not reserve(det, f0) or guarded(g): continue
        lo, hi = np.searchsorted(t, t[k] - TG), np.searchsorted(t, t[k] + TG)
        if snr[lo:hi].max() > snr[k]: continue
        cand[(lab[k], NAMES[bisect.bisect_right(BINS, snr[k]) - 1])].append(dict(run=RUN, detector=det, gps_start=float(g), file_start=f0, stratum="positive", role=wanted[lab[k]]["role"], cell=f"{lab[k]}|{NAMES[bisect.bisect_right(BINS, snr[k]) - 1]}",
            target=dict(gravityspy_id=str(gid[k]), ml_label=str(lab[k]), ml_confidence=float(conf[k]), snr=float(snr[k]), event_time=float(t[k]), peak_frequency=float(pf[k]), duration=float(du[k])),
            n_triggers_within_guard=int(hi - lo), n_labels_within_guard=len(set(lab[lo:hi]))))
    taken = []; cs = {}
    for c in PO["classes"]:
        for bname in NAMES:
            v = sorted(cand.get((c["label"], bname), []), key=lambda r: h("centred-pos", det, c["label"], r["target"]["gravityspy_id"])); per = collections.Counter(); take = []
            for r in v:
                if len(take) >= int(c["max_windows_per_cell"]): break
                if per[r["file_start"]] >= int(c["max_windows_per_file_and_cell"]): continue
                te = r["target"]["event_time"]; j = bisect.bisect_left(taken, te - SEP)
                if (j < len(taken) and taken[j] < te + SEP) or any(abs(x["target"]["event_time"] - te) < SEP for x in take): continue
                per[r["file_start"]] += 1; take.append(r)
            ok = len(take) >= int(PO["min_windows_per_cell"])
            if v: cs[f"{c['label']}|{bname}"] = dict(role=c["role"], eligible=len(v), selected=len(take) if ok else 0, files=len({r["file_start"] for r in take}) if ok else 0, status="evaluated" if ok else "insufficient")
            if ok:
                pos_rows += take
                for r in take: bisect.insort(taken, r["target"]["event_time"])
    summary["detectors"][det] = dict(triggers_after_deduplication=len(d), reserve_files_with_quiet_windows=len(quiet), quiet_windows_available=sum(map(len, quiet.values())), background_files_eligible=len(elig),
        background=dict(calibration=n_cal * n_win, heldout=(n_file - n_cal) * n_win), cells=cs, positive_windows=sum(x["selected"] for x in cs.values()))
def dump(name, rows):
    rows = sorted(rows, key=lambda r: (r["detector"], r["gps_start"])); p = os.path.join(OUT, name)
    with open(p, "w") as fh:
        for r in rows: fh.write(json.dumps(r, sort_keys=True) + "\n")
    return hashlib.sha256(open(p, "rb").read()).hexdigest()
keys = [(r["detector"], r["gps_start"]) for r in bg_rows + pos_rows]; assert len(keys) == len(set(keys))
summary["lists"] = dict(background=dict(windows=len(bg_rows), sha256=dump("windows_background.jsonl", bg_rows)), positive=dict(windows=len(pos_rows), sha256=dump("windows_positive.jsonl", pos_rows)),
                        run=dict(windows=len(bg_rows) + len(pos_rows), sha256=dump("windows_run.jsonl", [dict(run=r["run"], detector=r["detector"], gps_start=r["gps_start"], file_start=r["file_start"], stratum=r["stratum"]) for r in bg_rows + pos_rows])))
json.dump(summary, open(os.path.join(OUT, "windows_summary.json"), "w"), indent=1); print(json.dumps(summary["lists"]))
for det, S in summary["detectors"].items():
    print(det, {k: v for k, v in S.items() if k != "cells"})
    for c, x in S["cells"].items(): print("   ", c, x)
