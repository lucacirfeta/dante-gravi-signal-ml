# Installing the DANTE workflow controller

## Scope

The installable `dante-workflow` distribution contains the content-addressed
orchestration library and its CLI/UI controllers. A complete DANTE source
checkout remains required because scientific stage commands, frozen contracts,
and the bounded public replay live under root `scripts/`, `config/`, and
`main.py`.

The wheel does not contain strain data, reference indices, model weights,
corrected-O4a artifacts, or the historical CUDA environment. Installing the
controller is therefore not a scientific recomputation or verification result.

## Base controller

Use Python 3.11 in an isolated environment:

```shell
git clone https://github.com/lucacirfeta/dante-gravi-signal-ml.git
cd dante-gravi-signal-ml
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install .
dante-workflow --help
```

The base package has no third-party runtime dependencies. It supports schema,
state, planning, status, verification, and orchestration APIs. Commands that
execute scientific stages require the corresponding scientific environment.

## Check the scientific environment without launching a run

Use the common controller's `doctor` command before scientific execution:

```shell
dante-workflow doctor --repository-root /path/to/dante-gravi-signal-ml \
  --worker-python /path/to/scientific/environment/bin/python
```

Without `--worker-python`, the probe uses the controller's interpreter. A clean
base installation will therefore report missing scientific dependencies, not
silently install them or claim that scientific execution is ready. On Windows,
use a native scientific Python or invoke this command inside the intended WSL
environment; `--worker-python` accepts an executable, not a shell command.

The probe imports the actual checkout reader, preprocessor, PatchProducer,
encoder and PatchScorer in an isolated subprocess. It reports exact module
origins, dependency versions, CPU count/affinity, Torch thread settings, CUDA
availability and visible GPU names. It does not instantiate a model/scorer,
open raw samples/indices/weights, fetch strain or create workflow state. Thread
counts are settings, not measured utilization or an automatic tuning choice.

Exit0/`PASS_ENGINE_IMPORT_DIAGNOSTIC_ONLY` means imports/resource inspection
succeeded. Exit2 reports missing imports, wrong checkout, worker launch failure
or timeout. `--timeout-seconds` defaults to30 and applies only to this disposable
diagnostic subprocess. CPU-only imports are allowed; this does not qualify a
CPU numerical runtime for a CUDA-frozen scientific contract. Driver/library
versions are observations, never a replacement for numerical replay.

The source wrapper exposes exactly the same diagnostic:

```shell
python scripts/run_dante_workflow.py doctor --repository-root .
```

This is an installation diagnostic, not scientific preflight or multi-run
release qualification. Existing run-specific method/input/calibration/null
contracts and standalone verifiers remain mandatory; O4b is not enabled by it.

Observed8October2026: fresh offline wheel/base installation with explicit WSL
scientific worker passed the import diagnostic; base-only environment reported
missing scientific dependencies as intended. Installed/source CLI/probe bytes
matched. 73affected regressions PASS; no scientific numerical replay performed.
Evidence: `artifacts/dante_workflow/common_runtime_diagnostic_20261008/qualification_v1.json`.

Always identify the checkout explicitly when invoking an installed controller
from another directory:

```shell
dante-workflow plan \
  --repository-root /path/to/dante-gravi-signal-ml \
  --raw-root /path/to/o4a \
  --cache-root /path/to/dante-cache
```

## Connect a base controller to the scientific worker

The official CLI now accepts `--worker-python` on workflow commands, not just
on `doctor`. This allows the installed dependency-free controller to route
existing stage and verifier commands to a separate scientific environment:

```shell
dante-workflow plan \
  --repository-root /path/to/dante-gravi-signal-ml \
  --worker-python /path/to/scientific/environment/bin/python \
  --raw-root /path/to/raw \
  --cache-root /path/to/dante-cache \
  --workflow-root /path/to/workflows
```

Use the same explicit worker and paths for `run`, `resume`, `status`, `verify`
and `report`. Without the option, the historical default remains the
controller's Python. The executable must exist and be executable; a missing
explicit worker fails before workflow state creation, with no fallback to the
base interpreter. Pass one executable path or a command name on PATH, never
shell commands such as `wsl python ...`. Venv interpreter symlinks are retained
because resolving them to the base Python can select a different environment.

Changing the worker changes the existing command digests and run identity. It
does not change scientific arguments, config values, adapters or populations.
Plan success does not import the engine, validate its numerical runtime, launch
stages, or admit new run profiles. Run `doctor` for imports/resources and honor
the profile's scientific preflight and independent numerical verifier before
execution. Catalogue/readiness commands do not launch the selected worker.
As before, `plan` persists an administrative run contract/ledger under the
chosen workflow root; this is not scientific output or a started stage.

The UI already exposes its own `--worker-python` setting. The common CLI now
uses the orchestrator's same explicit-interpreter interface; this is not a new
scientific engine. Native16k A1/A2/B and O4b remain unavailable until their
method, input, calibration and validation contracts are complete and approved.

Observed8October2026: fresh offline wheel/basevenv planning from outside the
checkout matched the source CLI exactly; all30run/verifier commands in the
15-stage existing workflow bound to the explicit scientific interpreter.
Missing worker was rejected without state/fallback; O4b remained blocked.
Only planning was exercised, not numerical scientific execution. Evidence:
`artifacts/dante_workflow/common_worker_routing_20261008/qualification_v1.json`.

Run keys include the selected checkout, its Git state, the workflow contract,
environment-dependent worker command, and configured paths. Changing those
inputs is expected to produce a different identity.

## Portable CPU replay and optional UI

For the bounded public technical smoke, install the pinned CPU environment and
the UI extra into the same environment:

```shell
python -m pip install -r requirements-cpu.txt
python -m pip install ".[ui]"
dante-workflow-ui --repository-root . --public-smoke
```

Open <http://127.0.0.1:8765>. The checkout must be tracked-clean; otherwise the
smoke fails closed because its evidence binds to Git source identity. Detailed
operation, retry, log, receipt, and report instructions are in
[`DANTE_WORKFLOW_QUICKSTART.md`](DANTE_WORKFLOW_QUICKSTART.md).

The source compatibility command remains available:

```shell
python scripts/run_dante_workflow_ui.py --public-smoke
```

Both UI launchers use the same package controller. The UI launches the
checkout's exact worker script and does not translate scientific parameters.

## Full corrected-O4a workflow

The complete 15-stage workflow additionally requires the frozen scientific
runtime, full raw archive, reference artifacts, and cache roots documented by
the workflow contract. It is not a portable demonstration command. Use the
installed controller or compatibility script with the same explicit paths:

```shell
dante-workflow plan --repository-root . --worker-python <science-python> --raw-root <raw-root> --cache-root <cache-root>
python scripts/run_dante_workflow.py plan --worker-python <science-python> --raw-root <raw-root> --cache-root <cache-root>
```

With the same Python executable and arguments, these two forms must emit the
same plan and run key. Do not proceed from `plan` to execution unless the
required scientific inputs and environment are available and verified.

## Development installation

Contributors may use an editable installation:

```shell
python -m pip install -e .
python -m pytest -q tests/test_dante_workflow_packaging.py
```

The package metadata is prepared for release `3.8.1`. The immutable tag,
GitHub Release, and Zenodo archive must be created only from the final verified
commit at the explicit release checkpoint. The reserved 3.8.1 version DOI is
`10.5281/zenodo.22763556`; it becomes registered only when Zenodo publishes
the archive. Version 3.8.1 must not inherit either the historical 3.7.0 DOI or
the 3.8.0 version DOI.
