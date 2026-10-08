# 08.59 verification evidence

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
