"""Build the frozen window lists of the Gravity Spy O3b positive control from metadata and the public catalogue only:
no strain is read and no score is computed.

Usage: python make_windows.py REPO CATALOGUE_DIR OUT_DIR
  CATALOGUE_DIR holds H1_O3b.csv and L1_O3b.csv from Zenodo record 5649212 (checked against the md5 in the contract).
Writes windows_background.jsonl, windows_positive.jsonl, windows_run.jsonl (their union, one row per window) and
windows_summary.json.
"""
import sys, os, json, csv, hashlib, bisect, collections
import numpy as np, pandas as pd
REPO, CAT, OUT = sys.argv[1:4]
C = json.load(open(os.path.join(REPO, "config/dante_gspy_o3b_control_v1.json"))); K, BG, PO = C["common"], C["background"], C["positives"]; SEED = K["seed"]
W, PAD, FILE, CG, RUN = int(K["window_s"]), int(K["whitening_pad_s"]), int(K["file_duration_s"]), int(K["catalogue_guard_s"]), K["run"]
BINS = [float("inf") if b is None else float(b) for b in PO["snr_bins"]]; NAMES = PO["snr_bin_names"]; assert len(NAMES) == len(BINS) - 1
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
M = os.path.join(REPO, K["metadata_dir"]); summary = {"contract_id": C["contract_id"], "detectors": {}}; bg_rows, pos_rows = [], []
for det in K["detectors"]:
    F = C["catalogue"]["files"][det]; path = os.path.join(CAT, F["name"]); assert os.path.getsize(path) == F["bytes"] and md5(path) == F["md5"], path
    d = pd.read_csv(path, usecols=["event_time", "snr", "gravityspy_id", "ml_label", "ml_confidence", "peak_frequency", "duration"]); n_raw = len(d)
    d = d.sort_values(["event_time", "snr", "gravityspy_id"], ascending=[True, False, True], kind="mergesort").drop_duplicates("event_time").reset_index(drop=True)
    t, snr, lab, conf, gid, pf, du = (d[c].values for c in ("event_time", "snr", "ml_label", "ml_confidence", "gravityspy_id", "peak_frequency", "duration"))
    seg = None
    for flag in K["dq_flags"]:
        s = sorted((int(a), int(b)) for a, b in json.load(open(os.path.join(M, f"{det}_{flag}.json")))["segments"]); seg = s if seg is None else inter(seg, s)
    fileset = set(json.load(open(os.path.join(M, f"{det}_strain_file_starts.json")))["gps_starts"]); adm = {}; n_adm = n_guard = 0
    for s, e in seg:
        g = -(-(s + PAD) // W) * W
        while g + W + PAD <= e:
            f0 = (g - PAD) // FILE * FILE
            if g + W + PAD <= f0 + FILE and f0 in fileset:
                n_adm += 1
                if guarded(g): n_guard += 1
                else: adm.setdefault(f0, []).append(g)
            g += W
    ev = sorted(f for f in adm if int(h("o3b-role", det, f)[:2], 16) % 2 == 0)
    def content(g):
        a, b = np.searchsorted(t, g - CG), np.searchsorted(t, g + W + CG)
        if a == b: return dict(n_triggers=0, quiet=True)
        k = a + int(np.argmax(snr[a:b]))   # first of the largest snr
        return dict(n_triggers=int(b - a), quiet=False, n_labels=len(set(lab[a:b])), loudest=dict(gravityspy_id=str(gid[k]), ml_label=str(lab[k]), ml_confidence=float(conf[k]), snr=float(snr[k]),
                    event_time=float(t[k]), offset_s=float(t[k] - g), peak_frequency=float(pf[k]), duration=float(du[k])))
    # background: catalogue not used for the selection, only for the annotation
    elig = sorted((f for f in ev if len(adm[f]) >= int(BG["windows_per_file"])), key=lambda f: h("o3b-file", det, f)); chosen = elig[:int(BG["files_per_detector"])]; nq = 0
    for f in chosen:
        for g in sorted(sorted(adm[f], key=lambda g: h("o3b-window", det, g))[:int(BG["windows_per_file"])]):
            c = content(g); nq += c["quiet"]; bg_rows.append(dict(run=RUN, detector=det, gps_start=float(g), file_start=f, stratum="background", **c))
    # positives
    cells = collections.defaultdict(list); n_nonquiet = n_multi = 0
    for f in ev:
        for g in adm[f]:
            c = content(g)
            if c["quiet"]: continue
            n_nonquiet += 1
            if c["n_labels"] > 1: n_multi += 1; continue
            L = c["loudest"]
            if L["ml_label"] in PO["excluded_labels"] or L["ml_confidence"] < float(PO["min_ml_confidence"]) or not (PO["core_margin_s"] <= L["offset_s"] < W - PO["core_margin_s"]): continue
            b = NAMES[bisect.bisect_right(BINS, L["snr"]) - 1]; cells[(L["ml_label"], b)].append((g, f, c))
    cs = {}
    for (label, b), v in sorted(cells.items()):
        v.sort(key=lambda x: h("o3b-pos", det, label, x[0])); per = collections.Counter(); take = []
        for g, f, c in v:
            if per[f] < int(PO["max_windows_per_file_and_cell"]) and len(take) < int(PO["max_windows_per_cell"]): per[f] += 1; take.append((g, f, c))
        ok = len(take) >= int(PO["min_windows_per_cell"])
        cs[f"{label}|{b}"] = dict(eligible=len(v), eligible_files=len({f for _, f, _ in v}), selected=len(take) if ok else 0, status="evaluated" if ok else "insufficient")
        if ok:
            for g, f, c in take: pos_rows.append(dict(run=RUN, detector=det, gps_start=float(g), file_start=f, stratum="positive", cell=f"{label}|{b}", **c))
    summary["detectors"][det] = dict(catalogue_rows=n_raw, triggers_after_deduplication=len(d), segments=len(seg), files_listed=len(fileset), admissible_windows=n_adm, removed_by_guard=n_guard,
        files_with_admissible_windows=len(adm), files_evaluation_role=len(ev), background=dict(files_eligible=len(elig), files_chosen=len(chosen), windows=len(chosen) * int(BG["windows_per_file"]), quiet=int(nq)),
        positives=dict(non_quiet_windows_in_evaluation_files=n_nonquiet, more_than_one_label=n_multi, cells=cs, cells_evaluated=sum(x["status"] == "evaluated" for x in cs.values()), windows=sum(x["selected"] for x in cs.values())))
def dump(name, rows):
    rows = sorted(rows, key=lambda r: (r["detector"], r["gps_start"], r["stratum"])); p = os.path.join(OUT, name)
    with open(p, "w") as fh:
        for r in rows: fh.write(json.dumps(r, sort_keys=True) + "\n")
    return hashlib.sha256(open(p, "rb").read()).hexdigest()
run = {}
for r in bg_rows + pos_rows:
    k = (r["detector"], r["gps_start"]); x = run.setdefault(k, dict(run=RUN, detector=r["detector"], gps_start=r["gps_start"], file_start=r["file_start"], stratum="", in_background=False, in_positive=False))
    x["in_" + r["stratum"]] = True
for x in run.values(): x["stratum"] = "+".join(s for s in ("background", "positive") if x["in_" + s])
summary["lists"] = dict(background=dict(windows=len(bg_rows), sha256=dump("windows_background.jsonl", bg_rows)), positive=dict(windows=len(pos_rows), sha256=dump("windows_positive.jsonl", pos_rows)),
                        run=dict(windows=len(run), in_both=sum(x["in_background"] and x["in_positive"] for x in run.values()), sha256=dump("windows_run.jsonl", list(run.values()))))
json.dump(summary, open(os.path.join(OUT, "windows_summary.json"), "w"), indent=1)
print(json.dumps(summary["lists"], indent=1))
for det, S in summary["detectors"].items():
    print(det, {k: v for k, v in S.items() if k != "positives"}); P = S["positives"]; print("  positives", {k: v for k, v in P.items() if k != "cells"})
    for c, x in P["cells"].items(): print("    ", c, x)
