import sys, json, os, numpy as np, h5py, fsspec
cache = sys.argv[1]; only = sys.argv[2] if len(sys.argv) > 2 else None
EPOCHS = {"2024-08-15": 1407758418, "2024-10-15": 1413028818, "2025-01-15": 1420977618}
OFFS = [512, 1024, 1536, 2048, 2560]
def url(det, f0, khz):
    return f"https://gwosc.org/archive/data/O4b_{khz}KHZ_R1/{(f0 >> 20) << 20}/{det[0]}-{det}_GWOSC_O4b_{khz}KHZ_R1-{f0}-4096.hdf5"
fs = fsspec.filesystem("https", block_size=4 * 2**20)
manifest = []
for det in ("H1", "L1"):
    for ep, g in EPOCHS.items():
        f0 = ((g + 4095) // 4096) * 4096; chosen = None
        for k in range(700):  # up to ~33 days after the epoch
            c = f0 + 4096 * k
            u4, u16 = url(det, c, 4), url(det, c, 16)
            try:
                if not (fs.exists(u4) and fs.exists(u16)): continue
                with fs.open(u4, "rb") as fh, h5py.File(fh, "r") as h:
                    dq = h["quality/simple/DQmask"][500:2700]
                if np.all((dq >> 1) & 1): chosen = c; break
            except Exception as e:
                print("skip", det, c, repr(e)[:120], flush=True)
        if chosen is None: print("NO FILE", det, ep, flush=True); continue
        print("file", det, ep, chosen, "skipped", k, flush=True)
        hs = {}
        for khz in (4, 16):
            fh = fs.open(url(det, chosen, khz), "rb"); hs[khz] = h5py.File(fh, "r")
        for off in OFFS:
            out = os.path.join(cache, f"{det}_{ep}_{off}.npz")
            rec = {"det": det, "epoch": ep, "file_gps": chosen, "offset": off, "gps": chosen + off, "npz": out}
            if not os.path.exists(out):
                x4 = hs[4]["strain/Strain"][(off - 4) * 4096:(off + 100) * 4096]
                x16 = hs[16]["strain/Strain"][(off - 4) * 16384:(off + 100) * 16384]
                assert np.isfinite(x4).all() and np.isfinite(x16).all(), "non-finite strain"
                np.savez(out, x4=x4, x16=x16, t0=chosen + off - 4)
            manifest.append(rec); print("ok", det, ep, off, flush=True)
            if only: break
        if only: break
    if only: break
if not only: json.dump(manifest, open(os.path.join(cache, "manifest.json"), "w"), indent=1)
