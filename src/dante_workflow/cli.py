"""Installed and checkout-compatible DANTE workflow controller."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import sys

from .adapters import AdapterError, WorkflowPaths, build_adapter
from .input_preflight import inspect_input_binding
from .input_coverage import inspect_input_coverage
from .calibration_inputs import inspect_calibration_inputs
from .orchestrator import OrchestrationError, WorkflowOrchestrator
from .reporting import WorkflowReportingError, write_workflow_report
from .run_profiles import DEFAULT_REGISTRY_RELATIVE, RunProfileError, load_run_registry
from .schema import load_workflow_spec
from .state import WorkflowStateError
from .verification import (
    RELEASE_RECEIPT_NAME,
    WorkflowVerificationError,
    verify_release_receipt,
    verify_workflow,
)


DEFAULT_CONFIG_RELATIVE = Path("config/dante_workflow_productization_v1.json")


def _add_common(
    parser: argparse.ArgumentParser,
    *,
    default_repository_root: Path,
) -> None:
    parser.add_argument(
        "--config",
        type=Path,
        help="Workflow contract; defaults to <repository-root>/config/...",
    )
    parser.add_argument(
        "--repository-root",
        type=Path,
        default=default_repository_root,
        help="Complete DANTE source checkout containing config/ and scripts/",
    )
    parser.add_argument("--raw-root", type=Path, default=Path("E:/o4a"))
    parser.add_argument(
        "--cache-root", type=Path, default=Path("E:/dante_cache/dante_light")
    )
    parser.add_argument("--workflow-root", type=Path)
    parser.add_argument(
        "--worker-python",
        default=sys.executable,
        help="Scientific-stage Python executable; defaults to controller Python",
    )
    parser.add_argument(
        "--expected-run-key", help="Reject a changed UI launch identity"
    )
    parser.add_argument(
        "--observing-run", help="Explicit public-run profile (no fallback)"
    )
    parser.add_argument(
        "--detectors", nargs="+", help="Explicit H1/L1/V1 profile scope"
    )
    parser.add_argument(
        "--run-registry", type=Path, help="Versioned run profile registry"
    )


def _parser(
    *,
    default_repository_root: Path | None = None,
) -> argparse.ArgumentParser:
    repository_root = (default_repository_root or Path.cwd()).resolve()
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    doctor = commands.add_parser(
        "doctor",
        help="Diagnose real scientific imports/resources; no run or data access",
    )
    doctor.add_argument("--repository-root", type=Path, default=repository_root)
    doctor.add_argument("--worker-python", default=sys.executable)
    doctor.add_argument("--timeout-seconds", type=float, default=30)
    for name in (
        "plan",
        "preflight",
        "run",
        "resume",
        "adopt-verified",
        "status",
        "verify",
        "report",
        "runs",
        "run-readiness",
        "input-readiness",
        "coverage-readiness",
        "calibration-readiness",
    ):
        command = commands.add_parser(name)
        _add_common(command, default_repository_root=repository_root)
        if name in {"run", "resume"}:
            selection = command.add_mutually_exclusive_group()
            selection.add_argument("--through-stage")
            selection.add_argument("--repair-stage")
        elif name == "adopt-verified":
            command.add_argument("--through-stage")
        elif name == "calibration-readiness":
            command.add_argument("--acquisition-manifest", type=Path)
            command.add_argument("--acquisition-sha256")
            command.add_argument("--recovery-admission", type=Path)
            command.add_argument("--recovery-admission-sha256")
    return parser


def _orchestrator(args: argparse.Namespace) -> WorkflowOrchestrator:
    repository_root = args.repository_root.resolve()
    if args.detectors is not None and args.observing_run is None:
        raise RunProfileError("--detectors requires --observing-run")
    if args.run_registry is not None and args.observing_run is None:
        raise RunProfileError("--run-registry requires --observing-run")
    config = (
        args.config.resolve()
        if args.config is not None
        else repository_root / DEFAULT_CONFIG_RELATIVE
    )
    if args.observing_run is not None:
        registry = _registry(args)
        selected_config = registry.resolve_workflow(args.observing_run, args.detectors)
        if args.config is not None and config != selected_config:
            raise RunProfileError(
                "--config differs from the selected frozen run profile"
            )
        config = selected_config
    spec = load_workflow_spec(config, root=repository_root)
    worker_python = shutil.which(args.worker_python)
    if worker_python is None:
        raise ValueError(f"worker Python is not executable: {args.worker_python!r}")
    return WorkflowOrchestrator.from_spec(
        spec=spec,
        paths=WorkflowPaths(
            repository_root=repository_root,
            raw_root=args.raw_root,
            cache_root=args.cache_root,
        ),
        workflow_root=args.workflow_root,
        # abspath retains a venv interpreter symlink; resolving its target could
        # select the base environment instead. Never treat this as shell text.
        python_executable=os.path.abspath(worker_python),
    )


def _registry(args: argparse.Namespace):
    root = args.repository_root.resolve()
    path = (
        args.run_registry.resolve()
        if args.run_registry
        else root / DEFAULT_REGISTRY_RELATIVE
    )
    return load_run_registry(path, root=root)


def main(
    argv: list[str] | None = None,
    *,
    default_repository_root: Path | None = None,
) -> int:
    """Run the administrative controller against an explicit source checkout."""

    args = _parser(default_repository_root=default_repository_root).parse_args(argv)
    try:
        if args.command == "doctor":
            from .runtime_diagnostics import inspect_scientific_runtime

            result = inspect_scientific_runtime(
                repository_root=args.repository_root,
                worker_python=args.worker_python,
                timeout_seconds=args.timeout_seconds,
            )
            print(json.dumps(result, indent=2, sort_keys=True))
            print(result["status"], file=sys.stderr)
            return 2 if result["blockers"] else 0
        if args.command in {
            "input-readiness",
            "coverage-readiness",
            "calibration-readiness",
        }:
            if args.observing_run is None:
                raise RunProfileError(
                    f"{args.command} requires an explicit run/detectors"
                )
            registry = _registry(args)
            selected = registry.resolve_workflow(args.observing_run, args.detectors)
            if args.config is not None and args.config.resolve() != selected:
                raise RunProfileError(
                    "--config differs from the selected frozen run profile"
                )
            if args.expected_run_key:
                raise RunProfileError(
                    f"{args.command} does not create a workflow run key"
                )
            spec = load_workflow_spec(selected, root=args.repository_root.resolve())
            inspector = (
                inspect_input_coverage
                if args.command == "coverage-readiness"
                else inspect_input_binding
            )
            if args.command == "calibration-readiness":
                if (args.recovery_admission is None) != (
                    args.recovery_admission_sha256 is None
                ):
                    raise ValueError(
                        "recovery admission path and SHA required together"
                    )
                if args.recovery_admission is not None:
                    if args.acquisition_manifest or args.acquisition_sha256:
                        raise ValueError("historical and recovery receipts cannot mix")
                    from .calibration_admission import inspect_admitted_inputs

                    result = inspect_admitted_inputs(
                        spec,
                        build_adapter(spec),
                        root=args.repository_root.resolve(),
                        receipt_path=args.recovery_admission,
                        receipt_sha=args.recovery_admission_sha256,
                    )
                else:
                    result = inspect_calibration_inputs(
                        spec,
                        build_adapter(spec),
                        root=args.repository_root.resolve(),
                        acquisition_manifest=args.acquisition_manifest,
                        acquisition_sha256=args.acquisition_sha256,
                    )
            else:
                result = inspector(
                    spec, build_adapter(spec), root=args.repository_root.resolve()
                )
            print(json.dumps(result, indent=2, sort_keys=True))
            print(result["status"], file=sys.stderr)
            return 2 if result["blockers"] else 0
        if args.command in {"runs", "run-readiness"}:
            if args.config is not None:
                raise RunProfileError(
                    "catalogue commands accept --run-registry, not --config"
                )
            registry = _registry(args)
            if args.command == "runs":
                if args.observing_run is not None or args.detectors is not None:
                    raise RunProfileError(
                        "use run-readiness for an explicit run/detector selection"
                    )
                result = registry.describe()
            else:
                result = registry.readiness(args.observing_run, args.detectors)
            print(json.dumps(result, indent=2, sort_keys=True))
            print(result["status"], file=sys.stderr)
            return 2 if result.get("blockers") else 0
        orchestrator = _orchestrator(args)
        if args.expected_run_key and args.expected_run_key != orchestrator.run_key:
            raise OrchestrationError(
                "requested run key differs from current source or paths"
            )
        if args.command == "plan":
            result = orchestrator.plan()
        elif args.command == "status":
            result = orchestrator.status()
        elif args.command == "verify":
            result = verify_workflow(orchestrator)
        elif args.command == "preflight":
            result = orchestrator.execute(through_stage="PREFLIGHT")
        elif args.command == "adopt-verified":
            result = orchestrator.adopt_verified_existing(
                through_stage=args.through_stage
            )
        elif args.command == "report":
            if orchestrator.spec.retained_only:
                report_path = write_workflow_report(orchestrator)
                result = verify_release_receipt(
                    orchestrator.run_dir / RELEASE_RECEIPT_NAME
                )
                result["derived_report_path"] = str(report_path)
            else:
                result = orchestrator.execute(through_stage="REPORT")
            if (
                not orchestrator.spec.retained_only
                and result["status"] != "WORKFLOW_EXECUTION_STOPPED"
                and orchestrator.ledger.next_incomplete_stage() is None
                and not any(
                    item.get("status") == "FAILED" for item in result["results"]
                )
            ):
                result["derived_report_path"] = str(write_workflow_report(orchestrator))
        else:
            result = orchestrator.execute(
                through_stage=args.through_stage,
                repair_stage=args.repair_stage,
            )
        print(json.dumps(result, indent=2, sort_keys=True))
        print(f"{result['status']}: {orchestrator.run_key}", file=sys.stderr)
        if any(
            item.get("status") == "FAILED"
            for item in result.get("results", [])
            if isinstance(item, dict)
        ):
            return 1
        if result.get("verdict") == "FAIL":
            return 1
        return 0
    except (
        AdapterError,
        OrchestrationError,
        WorkflowReportingError,
        WorkflowStateError,
        WorkflowVerificationError,
        ValueError,
    ) as exc:
        print(
            json.dumps(
                {
                    "schema_version": 1,
                    "status": "WORKFLOW_ERROR",
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                },
                indent=2,
                sort_keys=True,
            )
        )
        print(f"WORKFLOW_ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
