# 08.60 - Evidence

## Terminal evidence, observed2026-10-09

Standalone stdout newattemptc25eb807f0244b64b345420affd5eafa:
status PASS_VERIFIED_A1_SELECTIVE_CONTEXT_REPLAY_ONLY, identities1294,
summary_sha256494082be294d6ea7c370a3971997e140c6261d235a4d1a08a87982d5b0420975,
whole_file_md5_verifiedfalse/scientific_reference_verifiedfalse.

Common receipt observedSHA4bd312c101219f3c2ef0b7e6f5b355e8e5d027ace83c6b69929b1de87f0a36c9:
execution_modeADOPTED_VERIFIED_EXISTING, run_command_executedfalse,
run_exit_statusnull/verify_exit_status0. All4recordedlogSHA verified.
Ledger ATTEMPT_FINISHED at08:18:12.423525UTC, exit_status0/verifier_verdictPASS.

Durable supervisor:
08:18:12.4419394UTC VERIFY_EXIT_CODE=0 (commonCLIactualexit)
08:18:12.7906875UTC FULL_CONTEXT_EXACT_REPLAY_ADOPTED; RETAINED_SUMMARY_UNCHANGED; SOURCE_PINS_PASS=7
08:19:58.6561892UTC POSTRUN_TESTS_EXIT_CODE=0
08:19:59.0038547UTC COMPLETE_VERIFIED_A1_SELECTIVE_INPUTS_AND_POSTRUN_TESTS; NO_REFERENCE_FIT_OR_O4B
Postrunstdout211passed/11upstreamwarnings in103.93s; no repeated suite.

Terminal audit actualOS0/PASS: receiptSHA+4logs+1294NPY+1294receipts+
summarySHA+parent+7sourcepins+7configrefs+historicalFAIL. H1/L1each647.
No context partial/tmp/lock/failure; no active controller/pool/test/launcher.
Verifierstderr includes recovered boundedHTTP502retry messages; not empty.
No numeric/provenance criterion, sample population or contract change.
Old08.59terminal verifierFAIL/exit1 remains preserved, not retroactivelyPASS.
Completion automation PAUSED toolresult/diskverified, old2alsoPAUSED.
Only administrative docs change after terminal work; no new scientific stage.

## Prelaunch and real launch

WSL pytest targeted existing routing/adoption/failure fixtures:
tests/test_dante_workflow_cli.py::test_adopt_verified_command_never_routes_to_execute
tests/test_dante_workflow_orchestrator.py::test_adopt_verified_existing_replays_only_verifiers_and_records_mode
tests/test_dante_workflow_orchestrator.py::test_adoption_verifier_failure_stops_fail_closed
Observed3passed/1.76s/OS0. No scientific code/config edits; source7SHA pinsPASS.
PowerShell archived launcher parserPASS; launch refuses existing log/ledger,
duplicate controllers, changed HEAD/source/summary or incomplete inventory.
Postrun source/summary guards repeat; no automatic stage retry in supervisor.

Observed durable supervisor lines:
2026-10-09T06:10:47.3895736Z CIM_RETURN_VALUE=0 SUPERVISOR_PID=23092
2026-10-09T06:11:18.5000750Z PLAN_EXIT_CODE=0
2026-10-09T06:11:18.5040764Z RUN_KEY=4e1401e40e209c99eb4ee09de9e8c014ba2a552fb93dd6b3088a65034183db8c MODE=ADOPT_VERIFIED_EXISTING NO_ACQUISITION_RUN
2026-10-09T06:11:18.5195949Z VERIFY_LAUNCHER_PID=14676

One common2450, standaloneverify2457, expected4spawn readers2459/2462/2463/2464.
At launch no terminalPASS or exit. Never infer successful run/verifier from launch.
Pre-run fixture3PASS is not full-context replay or post-run211regression evidence.
Full verifier stdout is captured to the NEW common attempt after completion.
Retained summarySHA494082be294d6ea7c370a3971997e140c6261d235a4d1a08a87982d5b0420975.

## Terminal criteria (satisfied by evidence above)

VERIFY_EXIT_CODE0 and newledger PASS_VERIFIED_A1_SELECTIVE_CONTEXT_REPLAY_ONLY,
identities1294; common ADOPTED_VERIFIED_EXISTING with run_exit_statusnull and
verify_exit_status0; summary/context cardinality/source/parent coherent;
POSTRUN_TESTS_EXIT_CODE0 with observed counts. Failed08.59ledger remainsFAIL.
Only then docs/localcommit and pause completamento-input-a1-verificati.
