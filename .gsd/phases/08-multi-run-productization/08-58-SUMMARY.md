# 08.58 - Selective A1 execution FAILED, not verified

Actual launch 2026-10-08T17:06:15UTC via the common CLI. Source freeze
b66d27233b9224f38503ad3aeaf41bda595dc384, branch science/o3-transfer-readiness.
Fresh plan observed OS0, contract
eb3fd8205cbcc5eac04c52e902959f677e18bba3f6d69e8d18b1dbd411d71662,
runkey 8c4d33c161874e62d328b06db423d2b318cfd0e29d0748c48732b43c7c6b3898.

Hidden independent supervisor Windows29180, WSLlauncher19528,
commoncontroller432, acquireworker470, four spawned readers487/490/491/492.
Worker-owned context lock470 observed, no failure at first process check.
At17:08:19UTC workerOS1/commonCLI1 actually observed; common ledger says
verifier NOT_RUN. Five complete NPY and five receipts retained; worker/common
locks absent, no partial/tmp files or active processes at final audit.

Original pool traceback shows HTTP502 Proxy Error. Serializing urllib.HTTPError
back to parent fails because its response includes an unpicklable BufferedReader,
masking the original network cause in failure.json as TypeError. Local no-network
reproduction actualOS0/PASS confirms this error-reporting bug. No numeric or
provenance mismatch observed. No fix/retry/resume/new scientific run in08.58.

Durable launcher/claim/logs:
E:/dante_cache/dante_workflow/a1_selective_20261008/acquire_8c4d33c1.
Complete contexts on Linux:
/home/atafe/dante_bench/a1_inputs_20261008/profile_v1/a1_selective_inputs_v1/contexts.
Common workflow under /home/atafe/dante_bench/a1_selective_20261008/acquisition_workflow.
No old raw reuse/deletion or old run retry; monitor remains paused, O4b excluded.

08.57's 194PASS/Ruff are preparation evidence, not post-run evidence.
Acquisition completion/verifierPASS remain blocked. Next technical increment:
safe serialized error reporting with regression tests/freeze; a new acquisition
must use a new isolated output namespace, preserving this failed run exactly.
HTTP502 cannot be assumed resolved; no silent automatic retry policy was added.
No ETA inferred from the earlier single-context feasibility probe.
