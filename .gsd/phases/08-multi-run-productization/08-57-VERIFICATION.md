# 08.57 preparation verification

Actual WSL command:

```
/home/atafe/miniconda/envs/dante_env/bin/python -m pytest -q tests/test_dante_a1_selective_inputs.py tests/test_dante_a1_inputs.py tests/test_dante_a1_reference_method.py tests/test_dante_a1_inputs_adapter.py tests/test_dante_workflow_schema_v2.py tests/test_dante_workflow_schema.py tests/test_dante_workflow_cli.py --tb=short
```

Observed:194passed,11warnings in97.77s (0:01:37), terminalOS0.
Warnings are upstreamGWpy/matplotlib PendingDeprecationWarnings.
New selective-only final scope33tests is included, not an independent extra
population or scientific result. Real spawned fixture pool tested with two
workers; versioned production transport setting is four bounded workers.

Ruff checkPASS on worker, CLI, new adapter, adapter dispatch and new tests.
Original rawSHA unchanged:

- preprocessor e31a9b618482cfb4db09048f350bd9084849ff27cf1f88dd94088bf912736fc2
- full-frame worker cd64066de804bcdec255fa88df82fc8d91b5203b1be6d6b56fed80b2c5bac192
- full-frame CLI d73432f82a37e2542798f20acae13ecbd1bf96760c533598b9a1aa0ff257f723
- approved method ff100d8b89d33a8573e4b24ad36d19cee56f4d078e6427cc7a7106dd09b12131
- full-frame workflow 92aa523d42d0efbb60465b31db9865aaff8a759b1d2ab25c4f5ddeb10bf7877f

Actual retained metadata binding print:

```
PRESERVED_CATALOGUE_BINDING_PASS identities=1294 frames=1196 contexts=1294
SAME_PLAN_SHA=4173350d8f18a0cb0fb3cfef102304886a9983b6b5ee00eb0d465fdb609293de
```

Does not fetch metadata/strain or certify real selective acquisition. No new
production input verdict, scientific PASS, installed qualification or O4b.

Actual common CLI `plan` for the opt-in config returnedWORKFLOW_PLAN/OS0,
one INPUT_ACQUIRE with distinct run/verifier command digests. Administrative
pre-commit runkey297fc61ed8e6f6a66fa068fa5c6a76cb2f90c08b159cb916003285094b9114ca;
workflowcontracteb3fd8205cbcc5eac04c52e902959f677e18bba3f6d69e8d18b1dbd411d71662.
No run attempt started. A later actual invocation must freshly plan/bind the
post-commit source identity, not reuse this pre-commit administrative runkey.
