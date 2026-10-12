"""Read-only retained C1 inputs; a new full cold verification, never acquisition."""

import argparse
from contextlib import closing
import json
import os
from pathlib import Path

from . import a1_calibration_cached_inputs as parent
from . import a1_calibration_inputs as base
from . import a1_inputs as catalogue_api
from . import a1_selective_inputs as native
from .cached_native_transport_v2 import cached_results
from .calibration_recovery import read_sealed, sealed, write_json
from .schema import canonical_json_sha256, load_workflow_spec

JOB = "config/dante_a1_calibration_verify_inputs_v1.json"
WORKFLOW = "config/dante_workflow_a1_calibration_verify_inputs_v1.json"


def retained_pins(job):
    source = Path(job["retained_root"])
    if source.resolve() != source or not source.is_dir():
        raise ValueError("retained root symlink/missing directory")
    for name, digest in job["retained_pins"].items():
        p = source / name
        if p.resolve() != p or not p.is_file() or catalogue_api._sha(p) != digest:
            raise ValueError("retained metadata pin mismatch: " + name)
    return source


def prepare(root):
    method, cohort, _, options, original_binding, _ = parent.prepare(root)
    job = read_sealed(Path(root) / JOB)
    spec = load_workflow_spec(Path(root) / WORKFLOW, root=root)
    if (
        job["mode"] != "READ_ONLY_EXISTING_FULL_FRESH_VERIFICATION"
        or job["scope"] != base.SCOPE
        or job["automatic_retry"] is not False
        or job["counts_by_detector"] != original_binding["counts_by_detector"]
        or job["identities"] != len(cohort)
        or spec.adapter != "a1_calibration_verify_inputs"
        or job["report_subdirectory"] != "a1_calibration_verify_inputs_v1"
    ):
        raise ValueError("verification-only authority/cardinality mismatch")
    source = retained_pins(job)
    catalogue = source / "catalogue"
    work = source / "contexts"
    plan = base.verify_catalogue(method, cohort, catalogue)
    summary = read_sealed(work / "summary.json")
    binding = {
        **original_binding,
        "catalogue_plan_sha256": catalogue_api._sha(catalogue / "plan.json"),
        "adoption_manifest_sha256": catalogue_api._sha(catalogue / "adoption.json"),
        "work_root": str(work),
    }
    if (
        any(summary.get(k) != v for k, v in binding.items())
        or summary["status"] != base.RUN_PASS
        or len(summary["contexts"]) != len(cohort)
    ):
        raise ValueError("retained original summary binding mismatch")
    return method, cohort, job, options, spec, source, plan, summary


def validate_retained(method, cohort, job, source, plan, summary):
    """Full local integrity before HTTP; not a remote verification or run PASS."""
    import numpy as np

    retained_pins(job)
    work = source / "contexts"
    expected = {Path(n).name for n in job["retained_pins"] if n.startswith("contexts/")}
    for row in plan["contexts"]:
        expected.update(
            (
                f"context_{row['cohort_index']:06d}.npy",
                f"receipt_{row['cohort_index']:06d}.json",
            )
        )
    if (
        len(plan["contexts"]) != len(cohort)
        or {p.name for p in work.iterdir()} != expected
        or any(p.is_symlink() or not p.is_file() for p in work.iterdir())
        or work.resolve() != work
    ):
        raise ValueError("retained active/extra/incomplete evidence")
    frames = {f["url"]: f for f in plan["frames"]}
    inventory = []
    for row, receipt in zip(plan["contexts"], summary["contexts"], strict=True):
        values = np.load(work / receipt["filename"], allow_pickle=False)
        if (
            values.dtype != np.dtype("float64")
            or values.shape
            != (int((row["context_end"] - row["context_start"]) * method.rate),)
            or not np.isfinite(values).all()
            or [r["frame"] for r in receipt["transport"]]
            != [frames[u] for u in row["files"]]
        ):
            raise ValueError("retained finite/grid/frame mismatch")
        native._verify_context(work, row, receipt, values, receipt["transport"])
        inventory.append(
            {
                "index": row["cohort_index"],
                "npy_sha256": receipt["sha256"],
                "receipt_sha256": catalogue_api._sha(
                    work / f"receipt_{row['cohort_index']:06d}.json"
                ),
            }
        )
    retained_pins(job)
    return canonical_json_sha256(inventory)


def execute(
    *,
    method,
    cohort,
    job,
    options,
    spec,
    source,
    plan,
    summary,
    report,
    guard,
    results=cached_results,
):
    """Exactly the frozen native comparison on every identity; writes only new evidence."""
    import numpy as np

    report = Path(report)
    if report.exists() or report.resolve().is_relative_to(source):
        raise ValueError("fresh independent report namespace required")
    guard()
    inventory = validate_retained(method, cohort, job, source, plan, summary)
    guard()
    report.mkdir(parents=True, exist_ok=False)
    lock = report / "controller.lock"
    with lock.open("x") as stream:
        stream.write(json.dumps({"stage": "verify", "pid": os.getpid()}))
    try:
        write_json(
            report / "local_integrity.json",
            sealed(
                {
                    "inventory_sha256": inventory,
                    "identities": len(cohort),
                    "fresh_remote_verified": False,
                    "source_root": str(source),
                }
            ),
        )
        with closing(
            results(native._tasks(plan, options), options["workers"])
        ) as replay:
            for position, (row, (values, ranges)) in enumerate(
                zip(plan["contexts"], replay, strict=True)
            ):
                if (
                    values.dtype != np.dtype("float64")
                    or values.shape
                    != (int((row["context_end"] - row["context_start"]) * method.rate),)
                    or not np.isfinite(values).all()
                ):
                    raise ValueError("fresh finite/grid/context mismatch")
                native._verify_context(
                    source / "contexts",
                    row,
                    summary["contexts"][position],
                    values,
                    ranges,
                )
                write_json(
                    report / "progress.verify.json",
                    {
                        "completed": position + 1,
                        "total": len(cohort),
                        "stage": "verify",
                    },
                )
        guard()
        # Recheck every retained file, not only metadata, before sealing success.
        if validate_retained(method, cohort, job, source, plan, summary) != inventory:
            raise ValueError("retained inventory changed during fresh verification")
        guard()
        result = sealed(
            {
                "status": base.VERIFY_PASS,
                "scope": base.SCOPE,
                "workflow_digest": spec.contract_digest,
                "job_digest": job["digest"],
                "source_root": str(source),
                "run_dir": str(report),
                "source_summary_sha256": job["retained_pins"]["contexts/summary.json"],
                "original_workflow_digest": summary["workflow_digest"],
                "original_job_digest": summary["job_digest"],
                "method_digest": summary["method_digest"],
                "ledger_sha256": summary["ledger_sha256"],
                "reference_index_sha256": summary["reference_index_sha256"],
                "identities": len(cohort),
                "counts_by_detector": summary["counts_by_detector"],
                "adopted_contexts": summary["adopted_contexts"],
                "new_contexts": summary["new_contexts"],
                "retained_inventory_sha256": inventory,
                "all_contexts_exact_float64_fresh_replay": True,
                "independent_empty_remote_cache": True,
                "run_command_executed": False,
                "calibration_scoring_verified": False,
                "whole_file_md5_verified": False,
                "source_pins": {
                    k: {"path": v.path, "sha256": v.sha256}
                    for k, v in spec.scientific_configs.items()
                },
            }
        )
        write_json(report / "verification.json", result)
        return result
    except BaseException as exc:
        write_json(
            report / "failure.verify.json",
            {"type": type(exc).__name__, "error": str(exc), "automatic_retry": False},
        )
        raise
    finally:
        lock.unlink()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", required=True, choices=("run", "verify"))
    parser.add_argument("--preflight", action="store_true")
    for name in ("repository-root", "raw-root", "cache-root"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args(argv)
    if args.stage != "verify":
        raise ValueError("verification-only profile: acquisition forbidden")
    prepared = prepare(args.repository_root)
    method, cohort, job, options, spec, source, plan, summary = prepared
    report = args.cache_root / job["report_subdirectory"]

    def guard():
        current = prepare(args.repository_root)
        if (
            current[2] != job
            or current[4].contract_digest != spec.contract_digest
            or current[7] != summary
        ):
            raise ValueError("verification source/parent binding changed")

    if args.preflight:
        guard()
        digest = validate_retained(method, cohort, job, source, plan, summary)
        guard()
        print(
            json.dumps(
                {
                    "status": "PASS_OFFLINE_RETAINED_C1_INPUT_INTEGRITY_ONLY",
                    "identities": len(cohort),
                    "inventory_sha256": digest,
                    "fresh_remote_verified": False,
                }
            )
        )
        return 0
    result = execute(
        method=method,
        cohort=cohort,
        job=job,
        options=options,
        spec=spec,
        source=source,
        plan=plan,
        summary=summary,
        report=report,
        guard=guard,
    )
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0
