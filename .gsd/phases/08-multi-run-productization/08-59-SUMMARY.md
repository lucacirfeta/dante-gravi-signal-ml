# 08.59 - Acquisition complete; exact fresh replay failed on HTTP503

## Terminal observation (2026-10-09)

- Common CLI exited1 at2026-10-08T21:02:56.5616258Z (23:02:56 Europe/Rome).
  Ledger terminal event at21:02:56.477574Z: exit_status1/verifier_verdictFAIL;
  common stdout records INPUT_ACQUIRE phaseverify FAILED.
- All1294contextNPY+1294receiptJSON retained; progress1294/1294.
  Summary A1_SELECTIVE_CONTEXTS_COMPLETE_NOT_YET_VERIFIED; no admitted PASS.
  No partial/tmp/lock or active Windows launcher/Linux controller/spawn pool.
- Verifier timed out, then received HTTP503 Service Unavailable, exhausting
  four attempts of the same HTTPS range. HTTPError propagation worked; no
  pickle crash or numerical/provenance mismatch reported before termination.
  This is an external transport failure, not a complete scientific check.
- AcquisitionOS0 is implied by the inspected frozen common controller gate
  before verifier launch, not recorded in a standalone durable exit marker.
  VerificationOS1 is observed in the common terminal ledger; commonCLI1 is
  separately observed in the durable supervisor. No post-run PASS suite claimed.
- Historical attempt, contexts, receipts and logs untouched. Only checkpoint
  documentation updated; no code/config change or new execution. A separate
  verifier attempt needs author approval; do not resume/reinterpret this FAIL,
  reacquire data or reduce the full exact replay requirement.

## Historical preparation and launch

Author: proceed until final result, defined here as verified selective A1 inputs,
not O4b/reference/scoring. v1 failure and old full-frame interruption unchanged.

Diagnosed HTTPError's BufferedReader cannot be pickled across a spawned pool.
v2 raises message-only RangeTransportError; bounded same-range request retries
for configured transient statuses/timeouts. TLS/integrity/metadata failures are
not retried. All attempted requests/range bytes count against original bounds;
only fully validated successful bytes populate cache and compressed provenance.
Retries logged on stderr, not compared as scientific content. No stage retry.

v2 transport/profile/graph and output a1_selective_inputs_v2/contexts are new;
v1 config bytes/failure/history preserved. Same1294contexts/647H1+647L1,
same1196catalogueframes/native16384Hz/pad/order/scientific reader and exact
full-context fresh replay criterion. No default promotion/scientific stage.

Pre-run WSL211passed/11upstreamwarnings/78.75s/actualOS0;17new regressions,
including actual spawned HTTPError propagation, transient retry recovery,
bounded exhaustion, nontransient refusal, resource close, TLS failure and
attempt budget. Ruff3fileslintPASS/formatPASS. Initial test-only expectation
mistakenly compared transferred block length with full fixture length (6fail,
44pass); corrected assertion to bounded requested block, no reader relaxation.

Frozen legacy method/raw-reader/full-frame worker and v1 contracts unchanged.
Source freeze bb42fc0c446dc4f107720e43e6e43093eb7333e8. Fresh postcommit
common CLI plan actualOS0/runkey82416fe607fdbbf3acad3df4131899b7f2ba0831b01d57525c2784d3bd14f956.
Actual launch17:20:15UTC: hidden independent supervisorWindows23156,
WSLlauncher32296/commoncontroller442. Durable archivedlauncher/logs under
E:/dante_cache/dante_workflow/a1_selective_20261008/acquire_v2_82416fe6.
Linux v2 work under same retained cataloguecache; at launch no terminal exit/PASS.
No other stage/verifier/monitor launch or source/config edit while active.

An empty stale .git/index.lock blocked freeze staging. Windows/Linux process
audit found no live Git process; removed only the verified exact0byte Git lock,
not any scientific controller/worker lock. Freeze commit then succeeded.
