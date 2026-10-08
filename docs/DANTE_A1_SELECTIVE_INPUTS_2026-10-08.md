# Selective A1 native inputs

## Current v2 correction (2026-10-08)

v1 real acquisition failed after5contexts on HTTP502; the pool then masked the
HTTP exception because its response stream is not picklable. Failed v1 outputs
and contracts remain intact. v2 uses new opt-in transport/workflow/graph files
with the `_v2.json` suffix and Linux `a1_selective_inputs_v2/contexts`.

Four configured attempts per identical range with500ms exponential backoff
handle only transient HTTP408/429/500/502/503/504 and connection/read errors.
Nontransient HTTP, TLS certificate, content-range/encoding/body/validator and
scientific metadata/numerical failures remain fatal. All attempts charge the
same bounded per-context request/byte budgets, never a full-body fallback.
Serializable errors preserve the HTTP cause; retry diagnostics are on stderr.
Successful range/value provenance and exact replay criteria are unchanged.
No stage retry/resume; exhausted failures preserved in their isolated namespace.

Current pre-run211WSLPASS/11warnings/78.75s/OS0, Ruff3lint/formatPASS. This is
not actual acquisition/replay completion. No changes to population/method/native
primitive, v1 retained artifacts/default registry or scientific acceptance.

## Historical v1 preparation (before its recorded failed launch)

Author approved preparing/testing this mode after explicitly stopping the full
frame acquisition. The interrupted run,73 complete originals, one partial,
failure and logs remain unchanged. This does not resume or reinterpret that run.

## Same science, new transport boundary

The unchanged approved A1 method and original catalogue determine every
identity, order, detector, release, native rate and padded context. The catalogue
SHA remains4173350d8f18a0cb0fb3cfef102304886a9983b6b5ee00eb0d465fdb609293de:
1294contexts/1196containingframes. No new metadata fetch or population selection.

An explicit opt-in common CLI profile,
`config/dante_workflow_a1_selective_inputs_v1.json`, invokes INPUT_ACQUIRE with
the new selective worker and a standalone fresh-replay verifier. It leaves the
full-original profile, default registry and scientific engine unchanged.
The worker uses the SAME frozen `calibration_recovery.samples_from_frames`
primitive and released-channel checks, not a new scientific reader algorithm.
No whitening, Q-transform, veto, DINO, reference fitting, score or O4b here.

`config/dante_a1_selective_transport_v1.json` binds source hashes and the retained
catalogue. HTTPS requests must return exact206 ranges, identity encoding,
expected body length and unchanged validators when supplied. Redirects and
full-body fallbacks are refused. Read-ahead/cache/budgets/timeouts and four
spawned readers are operational versioned settings, not scientific parameters.
Parallel readers retain cohort order and have bounded in-flight work/memory;
they do not change numerical precision, sample ordering or population size.

Only complete finite native float64 contexts and transport/identity/SHA receipts
are retained under the Linux cache `a1_selective_inputs_v1/contexts`. The E raw
argument is retained for common CLI compatibility, but this worker never writes,
removes, resumes or substitutes the existing E originals. It refuses an existing
output directory and preserves failure/interruption evidence. No automatic retry.

## What the verifier establishes

The standalone verifier is read-only for retained outputs. It freshly retrieves
ALL approved contexts, re-dispatches the same scientific primitive, and requires
exact float64 equality, retained file/value SHA, identity/order/cardinality and
compressed-range provenance equality. No sampling, new tolerance or scientific
acceptance threshold is introduced. Failure/lock/partial/tmp/extra files refuse
verification; verifier generators close on error without extending the queue.

Verdict: `PASS_VERIFIED_A1_SELECTIVE_CONTEXT_REPLAY_ONLY`.
Both whole-file MD5 verification and scientific-reference verification are
explicitly false. Known official full-object MD5 values remain catalogue
provenance ONLY: neither HTTPS nor our locally calculated context SHA verifies
that official whole-file digest without reading all bytes. An upstream object
version is not proven where the server supplies neither ETag nor Last-Modified.
Fresh exact replay establishes repeatable context content, not physical DQ,
sensor safety, historical scientific equivalence or full reference qualification.

## Observed preparation checks

- Final WSL scoped regressions:194passed/11upstreamwarnings/97.77s/actualOS0,
  including33new selective tests. H1/L1, gzip cross-frame contexts, same native
  primitive equality, real spawned fixture pool and ordering, malformed HTTP,
  bounds/no fallback, changed validators, channel/grid/dtype/nonfinite refusal,
  tamper/incomplete refusal, exact fresh read-only replay and interruption.
- Ruff lint on five changed Python files PASS; format checked separately.
- Original preprocessor, approved method, full-frame worker and CLI retain
  their exact frozen raw source hashes. No science/default config changed.
- Read-only real catalogue binding:1294identities/1294contexts/1196frames,
  SAME planSHA, actualOS0; this reads metadata, not strain or model output.
- Earlier real single-context feasibility probe (not this full acquisition):
  5012084B instead of512416852B, exact655360sample equality. That probe's
  56requests/60.87s does NOT measure the new cached/parallel mode's runtime.

Initial setup/lint issues were fixed before the final green suite: unused
imports, test-package import and cross-platform generated config path. Three
misplaced newly generated config copies were removed and correctly regenerated;
no user inputs were removed. Earlier33test suite and27test suite passed but are
not substituted for the final194test regression result.

No real selective acquisition, verifier, install rebuild, scientific stage or
monitor was launched. Next: separately authorize one new isolated common CLI
INPUT_ACQUIRE, followed automatically by its one fresh verifier after runOS0.
Report observed bytes/runtime; do not promise a speedup from payload reduction.
