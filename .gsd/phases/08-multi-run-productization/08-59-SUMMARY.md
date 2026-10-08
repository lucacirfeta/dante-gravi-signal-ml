# 08.59 - Selective transport v2 tested; real acquisition pending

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
Real v2 acquisition/full verifier still pending. No new scientific PASS claim.
