"""Selective fresh native inputs for C1; no preprocessing/model/scoring.

Reuse frozen range/native reader, with distinct authority and terminal evidence.
No download of full frames, historical arrays or automatic stage resume.
"""

import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import shutil

from . import a1_calibration_method as method_api
from . import a1_inputs as catalogue_api
from . import a1_selective_inputs as transport_api
from .calibration_recovery import read_sealed, sealed, write_json
from .schema import load_workflow_spec

WORKFLOW = "config/dante_workflow_a1_calibration_inputs_v1.json"
JOB = "config/dante_a1_calibration_inputs_v1.json"
SCOPE = "ISOLATED_C1_CALIBRATION_NATIVE_INPUTS_ONLY"
RUN_PASS = "PASS_COMPLETE_A1_CALIBRATION_SELECTIVE_INPUTS_ONLY"
VERIFY_PASS = "PASS_VERIFIED_A1_CALIBRATION_SELECTIVE_INPUTS_ONLY"


def prepare(root):
    root = Path(root).resolve()
    spec = load_workflow_spec(root / WORKFLOW, root=root)
    job = read_sealed(root / JOB)
    if (
        spec.adapter != "a1_calibration_inputs"
        or tuple(s.name for s in spec.stages) != ("INPUT_ACQUIRE",)
        or job["scope"] != SCOPE
        or job["automatic_resume"] is not False
        or job["catalogue_subdirectory"] != "a1_calibration_inputs_v1/catalogue"
        or job["contexts_subdirectory"] != "a1_calibration_inputs_v1/contexts"
        or set(job["parents"]) != {"method", "transport"}
        or job["parents"]["method"]["path"] != method_api.CONTRACT
        or job["parents"]["transport"]["path"] != transport_api.CONTRACT
    ):
        raise ValueError("C1 input authority/scope mismatch")
    for ref in job["parents"].values():
        method_api.checked_parent(root, ref)
    method, authority, calibration = method_api.load(root)
    cohort, blocks = method_api.project(
        method, calibration, catalogue_api.ledger_path(method)
    )
    reference, manifest = method_api.admit_reference(authority)
    method_api.context_firewall(cohort, manifest, method.pad)
    transport = transport_api.load_transport(root)
    binding = {
        "scope": SCOPE,
        "workflow_digest": spec.contract_digest,
        "job_digest": job["digest"],
        "method_digest": cohort.method_digest,
        "ledger_sha256": cohort.ledger_sha256,
        "reference_summary_sha256": authority["reference"]["summary"]["sha256"],
        "reference_index_sha256": reference["index_sha256"],
        "identities": len(cohort),
        "counts_by_detector": method.parents["cohort"]["counts_by_detector"],
        "whole_file_md5_verified": False,
        "calibration_scoring_verified": False,
    }
    return method, cohort, job, transport["operational"], binding, blocks


def verify_catalogue(method, cohort, directory):
    """Reconstruct all coverage from sealed snapshots, not a second DQ policy."""
    directory = Path(directory)
    plan = read_sealed(directory / "plan.json")
    if (
        plan["method_digest"] != cohort.method_digest
        or plan["ledger_sha256"] != cohort.ledger_sha256
        or plan["source_pins"] != catalogue_api._sources(method.root)
        or plan["release"] != method.contract["release"]
        or plan["sample_rate_hz"] != method.rate
        or plan["status"] != "A1_INPUT_CATALOG_ONLY"
        or plan["scientific_reference_verified"] is not False
    ):
        raise ValueError("C1 catalogue binding mismatch")
    snapshots = {}
    for name in ("definition", "H1_files", "H1_data", "L1_files", "L1_data"):
        path = directory / (name + ".json")
        if catalogue_api._sha(path) != plan["snapshots"][name]["snapshot_sha256"]:
            raise ValueError("C1 catalogue snapshot SHA mismatch")
        snapshots[name] = json.loads(path.read_text())
    md5 = directory / "official_md5.txt"
    if catalogue_api._sha(md5) != plan["official_md5_sha256"]:
        raise ValueError("C1 catalogue checksum snapshot mismatch")
    frames, contexts = catalogue_api.inventory(
        method, cohort, snapshots, catalogue_api._checksum_snapshot(md5.read_bytes())
    )
    observed = [
        {k: v for k, v in row.items() if k != "size_bytes"} for row in plan["frames"]
    ]
    sizes = [r["size_bytes"] for r in plan["frames"]]
    required = len(cohort) * (
        int((method.duration + 2 * method.pad) * method.rate) * 8 + 4096
    )
    if (
        frames != observed
        or contexts != plan["contexts"]
        or any(type(n) is not int or n <= 0 for n in sizes)
        or sum(sizes) != plan["download_bytes"]
        or required != plan["context_storage_bytes"]
    ):
        raise ValueError("C1 full native coverage/cardinality mismatch")
    return plan


def execute(
    stage,
    *,
    method,
    cohort,
    options,
    binding,
    catalogue,
    work,
    guard,
    results=transport_api._results,
    disk_usage=shutil.disk_usage,
):
    """One acquire or one complete fresh replay; never resume partial outputs."""
    import numpy as np

    if stage not in {"run", "verify"}:
        raise ValueError("unsupported C1 input stage")
    guard()
    plan = verify_catalogue(method, cohort, catalogue)
    work = Path(work).resolve()
    bound = {
        **binding,
        "catalogue_plan_sha256": catalogue_api._sha(Path(catalogue) / "plan.json"),
        "work_root": str(work),
    }
    if stage == "run":
        ancestor = work.parent
        while not ancestor.exists():
            ancestor = ancestor.parent
        if (
            disk_usage(ancestor).free
            < plan["context_storage_bytes"] + catalogue_api.DISK_HEADROOM
        ):
            raise ValueError("BLOCKED_STORAGE before any strain GET")
        work.mkdir(parents=True, exist_ok=False)
        retained = None
    else:
        retained = read_sealed(work / "summary.json")
        if (
            any(retained.get(k) != v for k, v in bound.items())
            or retained["status"] != RUN_PASS
            or len(retained["contexts"]) != len(cohort)
        ):
            raise ValueError("C1 input summary binding mismatch")
        expected = {"summary.json", "progress.run.json"}
        expected.update(
            f"{kind}_{row.cohort_index:06d}.{ext}"
            for row in cohort
            for kind, ext in (("context", "npy"), ("receipt", "json"))
        )
        if {p.name for p in work.iterdir()} != expected:
            raise ValueError("C1 input evidence active/failed/extra/incomplete")
    lock = work / "controller.lock"
    with lock.open("x") as stream:
        stream.write(json.dumps({"stage": stage, "pid": os.getpid()}))
    receipts = []
    try:
        with closing(
            results(transport_api._tasks(plan, options), options["workers"])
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
                    raise ValueError("C1 native finite/grid/context mismatch")
                if stage == "run":
                    filename = f"context_{row['cohort_index']:06d}.npy"
                    partial = work / (filename + ".partial")
                    with partial.open("xb") as stream:
                        np.save(stream, values, allow_pickle=False)
                    partial.rename(work / filename)
                    receipt = {
                        "identity": row,
                        "filename": filename,
                        "sha256": catalogue_api._sha(work / filename),
                        "values_sha256": hashlib.sha256(values.tobytes()).hexdigest(),
                        "transport": ranges,
                        "whole_file_md5_verified": False,
                    }
                    write_json(
                        work / f"receipt_{row['cohort_index']:06d}.json", receipt
                    )
                    receipts.append(receipt)
                else:
                    transport_api._verify_context(
                        work, row, retained["contexts"][position], values, ranges
                    )
                write_json(
                    work / f"progress.{stage}.json",
                    {"completed": position + 1, "total": len(cohort), "stage": stage},
                )
        guard()
        verify_catalogue(method, cohort, catalogue)
        if stage == "run":
            result = sealed({**bound, "status": RUN_PASS, "contexts": receipts})
            write_json(work / "summary.json", result)
            return {
                **bound,
                "status": RUN_PASS,
                "summary_sha256": catalogue_api._sha(work / "summary.json"),
            }
        result = sealed(
            {
                **bound,
                "status": VERIFY_PASS,
                "summary_sha256": catalogue_api._sha(work / "summary.json"),
                "all_contexts_exact_float64_fresh_replay": True,
            }
        )
        write_json(work / "verification.json", result)
        return result
    except BaseException as exc:
        write_json(
            work / f"failure.{stage}.json",
            {"error": str(exc), "type": type(exc).__name__, "automatic_retry": False},
        )
        raise
    finally:
        lock.unlink()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", required=True, choices=("run", "verify"))
    for name in ("repository-root", "raw-root", "cache-root"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args(argv)
    method, cohort, job, options, binding, _ = prepare(args.repository_root)
    catalogue = args.cache_root / job["catalogue_subdirectory"]
    work = args.cache_root / job["contexts_subdirectory"]
    if args.stage == "run":
        # Refuse rerun before creating any metadata or reading any strain.
        if catalogue.exists() or work.exists():
            raise ValueError("fresh C1 catalogue/context roots required; no resume")
        catalogue_api.catalogue(method, cohort, catalogue)

    def guard():
        if prepare(args.repository_root)[4] != binding:
            raise ValueError("C1 parent/source/authority changed during execution")

    result = execute(
        args.stage,
        method=method,
        cohort=cohort,
        options=options,
        binding=binding,
        catalogue=catalogue,
        work=work,
        guard=guard,
    )
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0
