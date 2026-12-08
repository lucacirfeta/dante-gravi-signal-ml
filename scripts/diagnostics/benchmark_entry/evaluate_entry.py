"""Evaluate another method on the two O3b experiments of the benchmark, with the frozen analysis code unchanged.

Usage: python evaluate_entry.py REPO ARM ENTRY.csv OUT_DIR
  ARM = control   32 s windows, glitch at its natural position. ENTRY.csv columns: detector,gps_start,score
  ARM = centred   glitch centred, five endpoints.              ENTRY.csv columns: detector,gps_start,score_primary_32,score_0.5,score_1,score_2,score_4
One row for every window of scripts/diagnostics/gspy_o3b_<ARM>/windows_run.jsonl, with gps_start written exactly as in that list.
Larger score = more anomalous. The script puts the entry in the place of the DANTE score in a copy of the committed score file and runs
the frozen analysis (analyze_control.py or analyze_centred.py) on it, so thresholds, cells, intervals, tests and labels are those of the
paper. In the printed tables and in OUT_DIR/summary.json the entry is the method that the frozen code calls "native_score" / "native".
Environment: GSPY_BOOT (control arm, default 10000) number of bootstrap replicates.
"""
import sys, os, csv, gzip, json, subprocess
REPO, ARM, ENTRY, OUT = sys.argv[1:5]; assert ARM in ("control", "centred"), "ARM must be control or centred"
D = os.path.join(REPO, "scripts/diagnostics", f"gspy_o3b_{ARM}"); END = ("primary_32", "0.5", "1", "2", "4"); os.makedirs(OUT, exist_ok=True)
entry = {}
for r in csv.DictReader(open(ENTRY)):
    entry[(r["detector"], float(r["gps_start"]))] = float(r["score"]) if ARM == "control" else {e: float(r[f"score_{e}"]) for e in END}
run = [json.loads(l) for l in open(os.path.join(D, "windows_run.jsonl"))]; missing = [w for w in run if (w["detector"], float(w["gps_start"])) not in entry]
if missing: sys.exit(f"{len(missing)} windows of windows_run.jsonl have no row in the entry file; first: {missing[0]['detector']} {missing[0]['gps_start']!r}")
n = 0
with open(os.path.join(OUT, "scores.jsonl"), "w") as f:
    for l in gzip.open(os.path.join(D, "scores.jsonl.gz"), "rt"):
        r = json.loads(l); k = (r["detector"], float(r["gps_start"]))
        if not r.get("error") and k in entry: r["native_score" if ARM == "control" else "native"] = entry[k]; n += 1
        f.write(json.dumps(r) + "\n")
print(f"entry scores placed on {n} windows; running the frozen analysis"); sys.stdout.flush()
subprocess.run([sys.executable, os.path.join(D, f"analyze_{ARM}.py"), REPO, OUT], check=True, stdout=open(os.path.join(OUT, "analysis_stdout.txt"), "w"))
S = json.load(open(os.path.join(OUT, "summary.json"))); key = "native_score" if ARM == "control" else "native"
def table(det, cells, labels):
    print(f"\n{det}: recall at 1% false alarms on quiet windows [95% interval] | entry | peak energy | entry-only / peak-only discordant windows, Holm p")
    for c, x in cells.items():
        m = x["methods"]; cmp_ = (x.get("comparisons") or {}).get("peak", {}); a = cmp_.get("native_only", cmp_.get("n10", "")); b = cmp_.get("energy_only", cmp_.get("n01", "")); p = cmp_.get("p_holm", "")
        print(f"  {c:28s} n={x['n']:3d} | {m[key]['recall']:.2f} [{m[key]['ci95'][0]:.2f}, {m[key]['ci95'][1]:.2f}] | {m['peak']['recall']:.2f} | {a} / {b}" + (f", p {p:.3g}" if p != "" else ""))
    print("  labels (entry against each energy statistic):", json.dumps({k: (v.get("combined"), v.get("per_statistic")) for k, v in labels.items()}))
if ARM == "control":
    for det, d in S["detectors"].items(): table(det, d["cells"], d["labels"])
else:
    for det in S["detectors"]:
        which = S["reported_first"][det]; d = S[which][det]; print(f"\n{det} is read at: {which}"); table(det, d["cells"] if which == "point_threshold" else d.get("matched_rate_cells", d["cells"]), d["labels"])
print(f"\nfull output: {os.path.join(OUT, 'summary.json')}")
