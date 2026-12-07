"""Build the frozen A2 window lists (O4b evaluation and matched O4a sample) from metadata only: no strain, no scores.

Usage: python make_windows.py REPO OUT_DIR
"""
import sys, os, json, csv, hashlib, bisect
REPO, OUT = sys.argv[1:3]
C = json.load(open(os.path.join(REPO, "config/dante_o4b_a2_4k_population_v1.json"))); K = C["common"]; SEED = K["seed"]
W, PAD, FILE, NW = int(K["window_s"]), int(K["whitening_pad_s"]), int(K["file_duration_s"]), int(K["windows_per_file"])
def h(*a): return hashlib.sha256("|".join(str(x) for x in (SEED,) + a).encode()).hexdigest()
def inter(a, b):
    out, i, j = [], 0, 0
    while i < len(a) and j < len(b):
        s, e = max(a[i][0], b[j][0]), min(a[i][1], b[j][1])
        if e > s: out.append((s, e))
        if a[i][1] < b[j][1]: i += 1
        else: j += 1
    return out
summary = {"contract_id": C["contract_id"], "runs": {}}
for run, P in C["populations"].items():
    X = P["exclusions"]; iv, pts, guard, G = [], {d: set() for d in K["detectors"]}, [], 0
    if "file_intervals_from" in X:
        s = json.load(open(os.path.join(REPO, X["file_intervals_from"])))["selection_contract"]; iv = [tuple(s["tuning_interval_gps"])] + [tuple(b) for b in s["evaluation_blocks_gps"]]
    if "file_points_from" in X:
        for r in csv.DictReader(open(os.path.join(REPO, X["file_points_from"]))):
            for off in (0, 64): pts[r["det"]].add((int(r["gps"]) + off) // FILE * FILE)
    if "window_guard_from" in X:
        guard = sorted({int(r["gps_start"]) for r in csv.DictReader(open(os.path.join(REPO, X["window_guard_from"])))}); G = int(X["window_guard_s"])
    def guarded(g):
        i = bisect.bisect_left(guard, g - G + 1); return i < len(guard) and guard[i] < g + G
    rows = []; S = {"detectors": {}}
    for det in K["detectors"]:
        M = os.path.join(REPO, P["metadata_dir"])
        seg = inter(*[sorted((int(s), int(e)) for s, e in json.load(open(os.path.join(M, f"{det}_{flag}.json")))["segments"]) for flag in K["dq_flags"]])
        fileset = set(json.load(open(os.path.join(M, f"{det}_strain_file_starts.json")))["gps_starts"]); adm = {}; n_guarded = 0
        for s, e in seg:
            g = -(-(s + PAD) // W) * W
            while g + W + PAD <= e:
                f0 = (g - PAD) // FILE * FILE
                if g + W + PAD <= f0 + FILE and f0 in fileset:
                    if guard and guarded(g): n_guarded += 1
                    else: adm.setdefault(f0, []).append(g)
                g += W
        D = {"segments": len(seg), "files_listed": len(fileset), "windows_removed_by_guard": n_guarded, "strata": {}}
        for st in P["strata"]:
            a, b = st["gps"]; inside = [f for f in adm if f >= a and f + FILE <= b]
            excluded = [f for f in inside if f in pts[det] or any(f < y and f + FILE > x for x, y in iv)]
            ev = [f for f in inside if f not in excluded and int(h("role", det, f)[:2], 16) % 2 == 0]
            elig = sorted((f for f in ev if len(adm[f]) >= NW), key=lambda f: h("file", det, f)); chosen = elig[:int(P["files_per_detector_stratum"])]
            for f in chosen:
                for g in sorted(sorted(adm[f], key=lambda g: h("window", det, g))[:NW]):
                    rows.append(dict(run=run, detector=det, gps_start=float(g), file_start=f, stratum=st["id"], role="evaluation"))
            D["strata"][st["id"]] = dict(files_inside=len(inside), admissible_windows=sum(len(adm[f]) for f in inside), files_excluded_prior_use=len(excluded), files_evaluation_role=len(ev),
                                         files_reserve_role=len(inside) - len(excluded) - len(ev), files_eligible=len(elig), files_chosen=len(chosen), windows_chosen=len(chosen) * NW)
        S["detectors"][det] = D
    rows.sort(key=lambda r: (r["detector"], r["gps_start"])); path = os.path.join(OUT, f"windows_{run}.jsonl")
    with open(path, "w") as fh:
        for r in rows: fh.write(json.dumps(r, sort_keys=True) + "\n")
    S["windows"] = len(rows); S["window_list_sha256"] = hashlib.sha256(open(path, "rb").read()).hexdigest(); summary["runs"][run] = S
json.dump(summary, open(os.path.join(OUT, "windows_summary.json"), "w"), indent=1)
for run, S in summary["runs"].items():
    print(run, S["windows"], S["window_list_sha256"])
    for d, v in S["detectors"].items():
        print(" ", d, "guarded", v["windows_removed_by_guard"])
        for e, x in v["strata"].items(): print("    ", e, x)
