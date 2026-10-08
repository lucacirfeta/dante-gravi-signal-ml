# 08.58 launch and FAILED execution evidence (NOT admission)

- Fresh post-commit common CLI plan: actualOS0, only INPUT_ACQUIRE.
- Runkey 8c4d33c161874e62d328b06db423d2b318cfd0e29d0748c48732b43c7c6b3898.
- Pre-launch tracked Git diff empty; untracked output/ and public_smoke preserved.
- New selective context namespace absent, no matching live controller.
- Linux ext4 free823649984512B; physical C313506439168B at preliminary check.
  Required context allocation6789586944B plus10737418240B operational reserve.
- PowerShell launcher parser PASS0errors. Archived launcher SHA256
  564dbcbe07248efa86dc8744d5a47da0076640fb0031b3cb965cc3da60ff66f6.
- CIM launch return0; Windows29180/WSL19528; actualLinuxcommon432 -> worker470
  -> spawned487/490/491/492, plus resource tracker486 (not duplicate controller).
- controller.lock470 observed and failure absent. No completion inferred.

## Terminal observation

- Supervisor durable A1_SELECTIVE_COMMON_CLI_EXIT_CODE=1 at17:08:19.460UTC.
- Ledger attempt48482c1d04724420ae0d4c9c108dfdb6 finishes exit_status1,
  verifier_verdictNOT_RUN at17:08:19.441UTC; common stdout stageFAILED/phaseRUN.
- Retained5NPY+5receipt, progress5/1294. failure.json typeTypeError,
  error `cannot pickle '_io.BufferedReader' object`, automatic_retryfalse.
- Run traceback retains underlying `HTTP Error 502: Proxy Error`, followed by
  processpool exception serialization failure. No numeric/seal mismatch shown.
- Local Python HTTPError with existing /dev/null BufferedReader reproduces same
  pickle TypeError; actualOS0/LOCAL_HTTP_ERROR_PICKLE_REPRODUCTION_PASS. No GET.
- No matching Linux common/worker/spawn processes or Windows29180/19528 alive.
  Worker-owned controller.lock and common worker.lock absent; no partial/tmp.
- No standalone verifier or acquisition retry launched; failed namespace intact.

Proportional verification: launcher parserPASS, fresh CLIplanOS0, actual process/
ledger/log/cardinality checks and one local error reproduction; gitdiffcheckPASS.
194 prior tests remain preparation evidence, not post-run population admission.

Common CLI invokes verifier only after acquisition runOS0. Standalone verifier
does not create progress.verify or verification.json; its verdict is retained
in common attempt verify.stdout.txt and sealed stage receipt. Read that evidence
and actual ledger exit statuses after completion, never launch a second verifier.
No score/outcome inspection, new tests, scientific/config changes or HEAD change.
