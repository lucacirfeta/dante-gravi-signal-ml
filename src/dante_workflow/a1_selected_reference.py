"""Fresh official veto-gated preprocessing of the approved reduced A1 population.

Diagnostic outputs supply dispositions only. Images are recomputed from the
verified native contexts; the original veto still fails the entire new arm.
"""

from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import json
import multiprocessing as mp
import os
from pathlib import Path

from . import a1_reference_preprocessing as original
from . import a1_veto_diagnostic as diagnostic
from .calibration_recovery import read_sealed, sealed, write_json
from .schema import canonical_json_sha256, load_workflow_spec

WORKFLOW = "config/dante_workflow_a1_selected_reference_v1.json"
JOB = "config/dante_a1_selected_reference_v1.json"
SCOPE = "AUTHOR_APPROVED_REDUCED_A1_FRESH_PREPROCESSING_ONLY"
RULE = "exclude_verified_native_veto_true_no_replacements_original_order"
BOUNDARY = {
    "encoder_or_index": False,
    "scoring_or_calibration": False,
    "default_promotion": False,
    "o4b": False,
    "virgo": False,
}
RUN_PASS = "PASS_COMPLETE_A1_SELECTED_NATIVE_PREPROCESSING_ONLY"
VERIFY_PASS = "PASS_VERIFIED_A1_SELECTED_NATIVE_PREPROCESSING_ONLY"


def select_indices(cohort, job, rows, hashes):
    """Freeze the approved exclusion, never silently choose replacements."""
    if len(rows) != len(cohort) or len(hashes) != len(cohort):
        raise ValueError("selected reference diagnostic cardinality mismatch")
    if canonical_json_sha256(hashes) != job["diagnostic_receipts_sha256"]:
        raise ValueError("selected reference diagnostic receipt SHA mismatch")
    excluded, selected = [], []
    for i, (identity, row) in enumerate(zip(cohort, rows, strict=True)):
        science = row["scientific"]
        if (
            science["identity"] != identity.to_dict()
            or type(science["veto_rejected"]) is not bool
            or science["veto_nonblocking"] is not True
            or science["reference_verified"] is not False
            or row["reference_verified"] is not False
        ):
            raise ValueError(
                "selected reference diagnostic identity/disposition mismatch"
            )
        (excluded if science["veto_rejected"] else selected).append(i)
    counts = dict(Counter(cohort[i].detector for i in selected))
    if (
        excluded != job["excluded_original_indices"]
        or len(selected) != job["selected_total"]
        or counts != job["selected_counts_by_detector"]
    ):
        raise ValueError("author-approved selected population differs")
    return tuple(selected)


def prepare(root, contexts):
    root, contexts = Path(root).resolve(), Path(contexts).resolve()
    spec = load_workflow_spec(root / WORKFLOW, root=root)
    job = read_sealed(root / JOB)
    if (
        spec.adapter != "a1_selected_reference"
        or job["scope"] != SCOPE
        or job["selection_rule"] != RULE
        or job["approval"]
        != "author_procedi_20261009_new1271_no_replacements_declared_A1_difference"
        or job["boundary"] != BOUNDARY
        or any(v is not False for v in job["boundary"].values())
        or type(job["operational"]["workers"]) is not int
        or job["operational"]["workers"] < 1
    ):
        raise ValueError("selected reference authority/scope mismatch")
    method, cohort, _, inputs, parent = diagnostic.prepare(root, contexts)
    summary_path = original.pinned(job["diagnostic_summary"])
    verify_path = original.pinned(job["diagnostic_verification"])
    summary, verification = read_sealed(summary_path), read_sealed(verify_path)
    if (
        summary_path.parent != verify_path.parent
        or summary["status"] != diagnostic.RUN_PASS
        or verification["status"] != diagnostic.VERIFY_PASS
        or any(summary.get(k) != v for k, v in parent.items())
        or {k: v for k, v in summary.items() if k not in {"status", "digest"}}
        != {k: v for k, v in verification.items() if k not in {"status", "digest"}}
    ):
        raise ValueError("selected reference diagnostic binding mismatch")
    receipt_path = original.pinned(job["verified_diagnostic_receipt"])
    receipt = original.strict_read(receipt_path)
    expected = {
        "status": "VERIFIED_STAGE_RECEIPT",
        "stage": "VETO_DIAGNOSTIC",
        "workflow_id": "dante-a1-native-veto-diagnostic-v1",
        "execution_mode": "EXECUTED_AND_VERIFIED",
        "run_command_executed": True,
        "run_exit_status": 0,
        "verify_exit_status": 0,
        "run_key": job["diagnostic_run_key"],
        "attempt_id": job["diagnostic_attempt_id"],
        "contract_digest": parent["workflow_digest"],
    }
    if any(
        type(receipt.get(k)) is not type(v) or receipt.get(k) != v
        for k, v in expected.items()
    ):
        raise ValueError(
            "selected reference requires executed diagnostic run/verify OS0"
        )
    if set(receipt["logs"]) != {
        "run.stdout.txt",
        "run.stderr.txt",
        "verify.stdout.txt",
        "verify.stderr.txt",
    }:
        raise ValueError("selected reference diagnostic log set mismatch")
    for name, ref in receipt["logs"].items():
        if original.pinned(ref) != receipt_path.parent / name:
            raise ValueError("selected reference diagnostic log origin mismatch")
    if original.strict_read(receipt_path.parent / "verify.stdout.txt") != verification:
        raise ValueError("selected reference standalone diagnostic evidence differs")
    expected_files = {
        "summary.json",
        "verification.json",
        "progress.run.json",
        "progress.verify.json",
    }
    expected_files.update(
        f"{kind}_{i:06d}.{ext}"
        for i in range(len(cohort))
        for kind, ext in (("image", "npy"), ("receipt", "json"))
    )
    if {p.name for p in summary_path.parent.iterdir()} != expected_files:
        raise ValueError("selected reference diagnostic active/failed/incomplete/extra")
    rows, hashes = [], []
    for i, identity in enumerate(cohort):
        path = summary_path.parent / f"receipt_{i:06d}.json"
        row = read_sealed(path)
        science = row["scientific"]
        source = inputs["contexts"][i]
        if (
            science["original_reference_method_digest"]
            != method.contract["contract_digest"]
            or science["raw_context_sha256"] != source["values_sha256"]
            or row["input_npy_sha256"] != source["sha256"]
            or row["input_receipt_sha256"]
            != original.sha(contexts / f"receipt_{i:06d}.json")
        ):
            raise ValueError("selected reference diagnostic/input origin mismatch")
        rows.append(row)
        hashes.append(original.sha(path))
    indices = select_indices(cohort, job, rows, hashes)
    manifest = sealed(
        {
            "population_id": job["population_id"],
            "selection_rule": RULE,
            "historical_population_identical": False,
            "selected_total": len(indices),
            "counts_by_detector": job["selected_counts_by_detector"],
            "excluded_original_indices": job["excluded_original_indices"],
            "identities": [cohort[i].to_dict() for i in indices],
            "selection_job_digest": job["digest"],
            "diagnostic_verification_sha256": job["diagnostic_verification"]["sha256"],
        }
    )
    binding = {
        "scope": SCOPE,
        "boundary": BOUNDARY,
        "workflow_digest": spec.contract_digest,
        "job_digest": job["digest"],
        "original_method_and_input_binding": parent[
            "approved_reference_parent_binding"
        ],
        "diagnostic_verification_sha256": job["diagnostic_verification"]["sha256"],
        "population_manifest_digest": manifest["digest"],
        "identities": len(indices),
        "counts_by_detector": job["selected_counts_by_detector"],
        "historical_population_identical": False,
        "reference_verified": False,
    }
    return method, cohort, job, inputs, binding, indices, manifest


def execute(stage, *, root, contexts, work, processor=original.process_member):
    import numpy as np

    if stage not in {"run", "verify"}:
        raise ValueError("unsupported selected reference stage")
    root, contexts, work = map(lambda p: Path(p).resolve(), (root, contexts, work))
    if work.is_relative_to(contexts) or contexts.is_relative_to(work):
        raise ValueError("selected reference output/input overlap")
    method, cohort, job, inputs, binding, indices, manifest = prepare(root, contexts)
    shape = method.parents["index"]["representation"]["image_shape"]
    if stage == "run":
        work.mkdir(parents=True, exist_ok=False)
        write_json(work / "population_manifest.json", manifest)
    else:
        expected = {"summary.json", "progress.run.json", "population_manifest.json"}
        expected.update(
            f"{kind}_{i:06d}.{ext}"
            for i in indices
            for kind, ext in (("image", "npy"), ("receipt", "json"))
        )
        if {p.name for p in work.iterdir()} != expected:
            raise ValueError("selected reference active/failed/incomplete/extra")
        if read_sealed(work / "population_manifest.json") != manifest or read_sealed(
            work / "summary.json"
        ) != sealed({**binding, "status": RUN_PASS}):
            raise ValueError("selected reference population/summary mismatch")
    lock = work / "controller.lock"
    with lock.open("x") as stream:
        stream.write(json.dumps({"pid": os.getpid(), "stage": stage}))
    completed = 0
    last_index = None
    try:
        with ProcessPoolExecutor(
            max_workers=job["operational"]["workers"],
            mp_context=mp.get_context("spawn"),
        ) as pool:
            for start in range(0, len(indices), job["operational"]["workers"]):
                batch = indices[start : start + job["operational"]["workers"]]
                tasks = [
                    (str(root), str(contexts), i, inputs["contexts"][i]) for i in batch
                ]
                for i, (image, receipt) in zip(
                    batch, pool.map(processor, tasks), strict=True
                ):
                    original.image_check(image, shape)
                    if (
                        receipt["scientific"]["identity"] != cohort[i].to_dict()
                        or receipt["scientific"]["veto_disposition"] != "PASS_CLEAN"
                    ):
                        raise ValueError(
                            "selected reference identity or blocking veto changed"
                        )
                    receipt = sealed(
                        {
                            "original_preprocessing_receipt": receipt,
                            "population_manifest_digest": manifest["digest"],
                            "original_cohort_index": i,
                            "selected_position": completed,
                            "reference_verified": False,
                        }
                    )
                    if stage == "run":
                        path = work / f"image_{i:06d}.npy"
                        partial = path.with_suffix(".npy.partial")
                        with partial.open("xb") as stream:
                            np.save(stream, image, allow_pickle=False)
                        partial.rename(path)
                        write_json(work / f"receipt_{i:06d}.json", receipt)
                    else:
                        original.compare_retained(work, i, image, receipt, shape)
                    completed += 1
                    last_index = i
                    write_json(
                        work / f"progress.{stage}.json",
                        {
                            "stage": stage,
                            "completed": completed,
                            "total": len(indices),
                            "last_original_index": i,
                        },
                    )
        if prepare(root, contexts)[4:] != (binding, indices, manifest):
            raise ValueError(
                "selected reference source/parent/population/runtime changed"
            )
        result = sealed(
            {**binding, "status": RUN_PASS if stage == "run" else VERIFY_PASS}
        )
        write_json(
            work / ("summary.json" if stage == "run" else "verification.json"), result
        )
        return result
    except BaseException as exc:
        write_json(
            work / "failure.json",
            sealed(
                {
                    **binding,
                    "status": "FAILED_A1_SELECTED_REFERENCE_PREPROCESSING",
                    "stage": stage,
                    "completed": completed,
                    "last_original_index": last_index,
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                    "no_replacements": True,
                }
            ),
        )
        raise
    finally:
        lock.unlink()


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("run", "verify"), required=True)
    for name in ("repository-root", "raw-root", "cache-root"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args(argv)
    result = execute(
        args.stage,
        root=args.repository_root,
        contexts=args.raw_root,
        work=args.cache_root / "a1_selected_reference_v1",
    )
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0
