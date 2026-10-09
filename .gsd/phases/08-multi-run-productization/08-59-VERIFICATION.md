# 08.59 verification evidence

## Terminal transport failure, observed 2026-10-09

Durable supervisor: A1_SELECTIVE_COMMON_CLI_EXIT_CODE=1 at
2026-10-08T21:02:56.5616258Z. Common stdout: phaseverify/INPUT_ACQUIRE/FAILED.
attempts.jsonl terminal: ATTEMPT_FINISHED exit_status1/verifier_verdictFAIL,
attempt38b5074a8d6f4e259288f220ed9baf29, timestamp21:02:56.477574Z.
The frozen orchestrator dispatches verify only after run_result.exit_status0;
thus acquisitionOS0 is controller-gate evidence, not a separately logged exit.

verify.stderr.txt records TimeoutError followed by HTTP503, then:
RangeTransportError HTTP503 Service Unavailable; attempts=4; no stage retry.
URL https://gwosc.org/archive/data/O4a_16KHZ_R1/1379926016/L-L1_GWOSC_O4a_16KHZ_R1-1380315136-4096.hdf5
range bytes206569472-207618047. Other pending readers also logged timeout/503.
verify.stdout.txt empty. This exception is safely serialized across the spawned
pool; no numerical/provenance mismatch was reported before transport failure.
No number of successfully verified contexts can be recovered from these logs.

Read-only terminal inventory:1294NPY/1294receiptJSON, progress1294/1294,
zero partial/tmp/lock; no failure.json (verifier is read-only), and no saved
verification.json (success verdict is stdout, absent here). Summary status
A1_SELECTIVE_CONTEXTS_COMPLETE_NOT_YET_VERIFIED remains unchanged.
Summary fileSHA494082be294d6ea7c370a3971997e140c6261d235a4d1a08a87982d5b0420975;
summary seal2b9b5a94a98afa6c61705d848767bfb9cc07c5436bc389d8fdc882d265feb53d.
Windows23156/32296 absent; no matching Linux common/selective/spawn processes.
Worker sourceSHA3d89e6fb7dd7f201cd43cae2e578f83c95808897520c735b156ca923ec3d8c22
still matches frozen transport pin. No scientific stage, test/download/retry,
source/config edit, historical evidence rewrite, push or monitor restart.
Only documentation changed; pre-run211tests below are NOT post-run validation.

## Pre-run

Actual WSL command:

```
/home/atafe/miniconda/envs/dante_env/bin/python -B -m pytest -q tests/test_dante_a1_selective_inputs.py tests/test_dante_a1_inputs.py tests/test_dante_a1_reference_method.py tests/test_dante_a1_inputs_adapter.py tests/test_dante_workflow_schema_v2.py tests/test_dante_workflow_schema.py tests/test_dante_workflow_cli.py --tb=short
```

211passed,11upstreamGWpy/matplotlibwarnings in78.75s, actualOS0.
RuffcheckPASS and format3filesPASS. New v2 context namespace absent.

Unchanged raw SHA256:
- A1method ff100d8b89d33a8573e4b24ad36d19cee56f4d078e6427cc7a7106dd09b12131
- rawreader a1050655fee87552e1763500d3439b967845ac42f4e183a322997af573b53bfe
- oldworker cd64066de804bcdec255fa88df82fc8d91b5203b1be6d6b56fed80b2c5bac192
- v1transport 7bf7842f94ba88db1bbd679ecefb2a47170077f5512145c6cc252716c4fa3095
- v1workflow d151e0389b48a85b9d5fff171e904b245aabf2c772762e023755e9729db37704

v2 transport seal62d549f3147408280f4b847b3a74dfe86a28290a8995413fdd8375a32773e722.
v2 workflowcontract9d96fd335f4932cfe1c4b01ff37188ed592d2c7be6f0d53491154ae29447c118.
Same catalogueSHA4173350d8f18a0cb0fb3cfef102304886a9983b6b5ee00eb0d465fdb609293de.
No acquisition or verifier PASS yet. Pre-run tests cannot stand in for replay.

## Launch

Freeze bb42fc0c446dc4f107720e43e6e43093eb7333e8. Fresh planOS0; one INPUT_ACQUIRE.
Runkey82416fe607fdbbf3acad3df4131899b7f2ba0831b01d57525c2784d3bd14f956,
runcommand756d621abde734cc61d041782cc8ff39f18cfe2a105df9e20ed13b996ec03ba8,
verifycommandbb317b476673a326bbb66a64860904e376a372b7249d211695d055a48f524f02.
New v2 contexts absent before launch; no matching active controller/worker.
Linuxext4available823622868992B, physicalC313538940928B/E572622766080B.
PowerShell launcher parser0errors; hidden independent CIMreturn0 at17:20:15UTC,
Windows23156/WSL32296/common442 observed. No completion inferred from launch.
