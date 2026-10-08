# A1 selective transport feasibility — diagnostic only

## Authorized stop

Author explicitly approved stopping the download and probing context-only
reads. SIGINT sent to verified acquisition worker457 at2026-10-08T16:11:36UTC.
Actual worker exit-2 and common CLI exit1 are recorded in the existing
attempts ledger and durable supervisor log. Verifier verdict NOT_RUN.
Controller434, Windows supervisor16712 and launcher8736 no longer active.
Worker's finally block removed its lock; failure.json and KeyboardInterrupt
traceback remain. No resume/retry/deletion/manual lock removal.

Preserved73 completed HDF5 files and one152043520Bpartial;
total34683007848B. This is not verified complete input admission.

## Bounded real-file result

Diagnostic script: `.gsd/debug/a1_range_feasibility_20261008.py`.
Machine-readable receipt: `/home/atafe/dante_bench/a1_range_probe_20261008.json`.
No production scientific sources/configs changed; no preprocessing/scoring.

Selected the first already downloaded official frame and one existing approved
A1 context, not a new population. Source file:
`H-H1_GWOSC_O4a_16KHZ_R1-1369223168-4096.hdf5`.
Full file512416852B; approved context GPS1369226652..1369226692,40s,
655360 native float64 samples. Rate read from versioned StageA parent config.
HDF5 gzip chunks16384samples. HTTPS exact206/Content-Range requests only,
32MiB/80request/time bounds; no redirect or full-body fallback.

Observed terminal OS0/PASS_BOUNDED_SINGLE_CONTEXT_TRANSPORT_PROBE_ONLY:

- 5012084B transferred in56partial requests,60.870179766s.
- 102.236x fewer payload bytes than this full frame (about99.02% reduction).
- Exact remote/local sample equality and all finite.
- Both sample SHA256:
  `fe5635ccff414fbb41d1487a0d4e9cef0b50d3510d59dda976d670fb913dc732`.
- Independently rehashed full local file MD5:
  `8deaccbac8978aa10a7960b2a23608a3`, exact official catalogue match.
- Server returned neither ETag nor Last-Modified in these partial responses.
  Therefore no object-version binding established by those headers.
- Ruff diagnostic check PASS/OS0. Two earlier local setup failures before
  network access were corrected: float slice offsets then config section.

## Meaning and limitations

Partial HDF5 access is demonstrably feasible on this official URL and gives
unchanged samples for this context. It is NOT population-wide qualification,
L1/cross-frame testing, a production adapter, or full-object MD5 verification
of remote partial reads. No projected speedup from byte reduction:56small
requests cost latency. Coalescing/caching may help but was not tested here.

Recommended next checkpoint: authorize a separately versioned selective
transport/admission design with unchanged membership/rate/pad/native-grid
and a clearly declared context integrity/replay boundary. Whole-file official
MD5 cannot be claimed when the whole file is not read. Compare representative
local/remote contexts, detector metadata, boundary-spanning reads, malformed
HTTP responses, object changes and clean interruption before execution.
Do not retrofit/resume the interrupted full-file run or silently waive its
original verification contract. Preserve its downloaded inputs/evidence.

Implementation basis (not production proof):
[h5py file-like object documentation](https://docs.h5py.org/en/stable/high/file.html#python-file-like-objects).
Official data layout context:
[GWOSC bulk-release tutorial](https://gwosc.org/tutorial_get_data2/).
