"""C1 official preprocessing only; original veto blocks all calibration members."""

import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
from importlib.metadata import version
import json
import multiprocessing as mp
import os
from pathlib import Path
import platform

from . import a1_calibration_inputs as inputs_api
from . import a1_calibration_method as method_api
from . import a1_calibration_verify_inputs as verified
from .a1_reference_method import preprocess_context
from .a1_reference_preprocessing import (
    compare_retained,
    image_check,
    pinned,
    sha,
    strict_read,
    validate_member,
)
from .calibration_recovery import read_sealed, sealed, write_json
from .schema import load_workflow_spec

JOB = "config/dante_a1_calibration_preprocessing_v1.json"
WORKFLOW = "config/dante_workflow_a1_calibration_preprocessing_v1.json"
SCOPE = "APPROVED_C1_NATIVE_PREPROCESSING_ONLY"
RUN_PASS = "PASS_COMPLETE_A1_CALIBRATION_NATIVE_PREPROCESSING_ONLY"
VERIFY_PASS = "PASS_VERIFIED_A1_CALIBRATION_NATIVE_PREPROCESSING_ONLY"
BOUNDARY = {
    "scoring": False,
    "thresholds": False,
    "evaluation": False,
    "o4b": False,
    "virgo": False,
    "default_promotion": False,
}


def admit_terminal(job, cohort, source, summary):
    vpath, rpath = (pinned(job[k]) for k in ("input_verification", "input_receipt"))
    v, r = read_sealed(vpath), strict_read(rpath)
    expected = {
        "status": "VERIFIED_STAGE_RECEIPT",
        "stage": "INPUT_ACQUIRE",
        "workflow_id": "dante-a1-calibration-verify-inputs-v1",
        "execution_mode": "ADOPTED_VERIFIED_EXISTING",
        "run_command_executed": False,
        "run_exit_status": None,
        "verify_exit_status": 0,
        "run_key": job["input_run_key"],
        "attempt_id": job["input_attempt_id"],
        "contract_digest": v["workflow_digest"],
        "verified_run_dir": str(vpath.parent),
    }
    if any(type(r.get(k)) is not type(x) or r.get(k) != x for k, x in expected.items()):
        raise ValueError("C1 preprocessing requires terminal adopted input proof")
    if set(r["logs"]) != {
        "run.stdout.txt",
        "run.stderr.txt",
        "verify.stdout.txt",
        "verify.stderr.txt",
    }:
        raise ValueError("C1 input terminal log set mismatch")
    for name, ref in r["logs"].items():
        if pinned(ref) != rpath.parent / name:
            raise ValueError("C1 input terminal log origin mismatch")
    if strict_read(rpath.parent / "verify.stdout.txt") != v:
        raise ValueError("C1 standalone input proof differs")
    if (
        v["status"] != inputs_api.VERIFY_PASS
        or v["identities"] != len(cohort)
        or v["counts_by_detector"] != job["counts_by_detector"]
        or v["source_root"] != str(source)
        or v["source_summary_sha256"] != sha(source / "contexts/summary.json")
        or v["ledger_sha256"] != cohort.ledger_sha256
        or v["method_digest"] != cohort.method_digest
        or v["retained_inventory_sha256"] != job["retained_inventory_sha256"]
        or v["calibration_scoring_verified"] is not False
        or v["run_command_executed"] is not False
        or v["all_contexts_exact_float64_fresh_replay"] is not True
        or v["independent_empty_remote_cache"] is not True
        or summary["status"] != inputs_api.RUN_PASS
    ):
        raise ValueError("C1 input terminal scope/member mismatch")
    if {p.name for p in vpath.parent.iterdir()} != {
        "verification.json",
        "progress.verify.json",
        "local_integrity.json",
    }:
        raise ValueError("C1 input proof active/failed/incomplete/extra")
    return v


def prepare(root, contexts, *, full_integrity=False):
    root, contexts = Path(root).resolve(), Path(contexts).resolve()
    spec, job = load_workflow_spec(root / WORKFLOW, root=root), read_sealed(root / JOB)
    if (
        spec.adapter != "a1_calibration_preprocessing"
        or tuple(s.name for s in spec.stages) != ("CALIBRATION_PREPROCESS",)
        or job["scope"] != SCOPE
        or job["boundary"] != BOUNDARY
        or job["veto_policy"] != "original_veto_stops_entire_calibration"
        or job["automatic_resume"] is not False
    ):
        raise ValueError("C1 preprocessing authority/boundary mismatch")
    method, cohort, parentjob, options, _, source, plan, summary = verified.prepare(
        root
    )
    if (
        contexts != source / "contexts"
        or job["identities"] != len(cohort)
        or job["counts_by_detector"] != method.parents["cohort"]["counts_by_detector"]
        or type(job["operational"]["workers"]) is not int
        or job["operational"]["workers"] != options["workers"]
    ):
        raise ValueError("C1 preprocessing fixed input population/geometry mismatch")
    v = admit_terminal(job, cohort, source, summary)
    if full_integrity:
        if (
            verified.validate_retained(method, cohort, parentjob, source, plan, summary)
            != job["retained_inventory_sha256"]
        ):
            raise ValueError("C1 preprocessing full retained integrity changed")
    _, _, calibration = method_api.load(root)
    # The existing authority revalidates exact identity order/blocks/firewalls.
    from .a1_inputs import ledger_path

    projected, blocks = method_api.project(method, calibration, ledger_path(method))
    if tuple(x.to_dict() for x in projected) != tuple(x.to_dict() for x in cohort):
        raise ValueError("C1 preprocessing identity projection differs")
    manifest = sealed(
        {
            "scope": SCOPE,
            "method_digest": cohort.method_digest,
            "ledger_sha256": cohort.ledger_sha256,
            "identities": [x.to_dict() for x in cohort],
            "blocks": blocks,
            "counts_by_detector": job["counts_by_detector"],
            "input_verification_sha256": job["input_verification"]["sha256"],
        }
    )
    binding = {
        "scope": SCOPE,
        "boundary": BOUNDARY,
        "workflow_digest": spec.contract_digest,
        "job_digest": job["digest"],
        "method_digest": cohort.method_digest,
        "input_verification_sha256": job["input_verification"]["sha256"],
        "input_receipt_sha256": job["input_receipt"]["sha256"],
        "input_summary_sha256": v["source_summary_sha256"],
        "reference_index_sha256": v["reference_index_sha256"],
        "population_manifest_digest": manifest["digest"],
        "historical_identity_ledger_sha256": cohort.ledger_sha256,
        "identities": len(cohort),
        "counts_by_detector": job["counts_by_detector"],
        "calibration_scoring_verified": False,
        "runtime": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "packages": {
                n: version(n)
                for n in ("numpy", "scipy", "gwpy", "matplotlib", "astropy")
            },
            "thread_environment": {
                n: os.environ.get(n)
                for n in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")
            },
        },
    }
    return method, cohort, job, summary, binding, manifest


def process_member(task):
    root, contexts, index, row = task
    import numpy as np
    from gwpy.timeseries import TimeSeries

    method, _, calibration = method_api.load(root)
    from .a1_inputs import ledger_path

    cohort, _ = method_api.project(method, calibration, ledger_path(method))
    identity = cohort[index]
    validate_member(method, identity, row)
    contexts = Path(contexts)
    path = contexts / row["filename"]
    receipt_path = contexts / f"receipt_{index:06d}.json"
    input_receipt_sha = sha(receipt_path)
    if sha(path) != row["sha256"] or strict_read(receipt_path) != row:
        raise ValueError("A1 per-read input NPY/receipt SHA mismatch")
    values = np.load(path, allow_pickle=False)
    if (
        values.dtype != np.dtype("float64")
        or values.shape != (int(method.rate * (method.duration + 2 * method.pad)),)
        or not np.isfinite(values).all()
        or hashlib.sha256(values.tobytes()).hexdigest() != row["values_sha256"]
    ):
        raise ValueError("A1 per-read native values geometry/bytes mismatch")
    try:
        image, scientific = preprocess_context(
            TimeSeries(
                values, sample_rate=method.rate, t0=identity.gps_start - method.pad
            ),
            method=method,
            identity=identity,
            cohort=cohort,
        )
    except ValueError as exc:
        raise ValueError(
            f"A1 member {index} {identity.detector} GPS{identity.gps_start}: {exc}"
        ) from exc
    if sha(path) != row["sha256"] or sha(receipt_path) != input_receipt_sha:
        raise ValueError("A1 input changed during scientific preprocessing")
    return image, sealed(
        {
            "scientific": scientific,
            "input_npy_sha256": row["sha256"],
            "input_receipt_sha256": input_receipt_sha,
            "admitted_scope": "verified_context_sha256_and_fresh_https_native_replay_only",
            "whole_file_md5_verified": False,
        }
    )


def execute(stage, *, root, contexts, work, processor=process_member):
    import numpy as np

    if stage not in {"run", "verify"}:
        raise ValueError("unsupported A1 preprocessing stage")
    root, contexts, work = map(lambda p: Path(p).resolve(), (root, contexts, work))
    if work.is_relative_to(contexts) or contexts.is_relative_to(work):
        raise ValueError("A1 outputs must be isolated from retained inputs")
    method, cohort, job, summary, binding, manifest = prepare(
        root, contexts, full_integrity=True
    )
    shape = method.parents["index"]["representation"]["image_shape"]
    if stage == "run":
        work.mkdir(parents=True, exist_ok=False)
        write_json(work / "population_manifest.json", manifest)
    else:
        expected = {"summary.json", "progress.run.json", "population_manifest.json"}
        expected.update(
            f"{kind}_{i:06d}.{ext}"
            for i in range(len(cohort))
            for kind, ext in (("image", "npy"), ("receipt", "json"))
        )
        if {p.name for p in work.iterdir()} != expected:
            raise ValueError("A1 preprocessing active/failed/extra/incomplete")
        if read_sealed(work / "population_manifest.json") != manifest:
            raise ValueError("C1 preprocessing population manifest changed")
        retained_summary = read_sealed(work / "summary.json")
        if retained_summary != sealed({**binding, "status": RUN_PASS}):
            raise ValueError("A1 preprocessing summary binding mismatch")
    lock = work / "controller.lock"
    with lock.open("x") as stream:
        stream.write(json.dumps({"pid": os.getpid(), "stage": stage}))
    completed_index = None
    try:
        with ProcessPoolExecutor(
            max_workers=job["operational"]["workers"],
            mp_context=mp.get_context("spawn"),
        ) as pool:
            # Fixed cohort order; bounded batches avoid buffering entire outputs.
            for start in range(0, len(cohort), job["operational"]["workers"]):
                stop = min(start + job["operational"]["workers"], len(cohort))
                tasks = [
                    (str(root), str(contexts), i, summary["contexts"][i])
                    for i in range(start, stop)
                ]
                for index, (image, receipt) in zip(
                    range(start, stop), pool.map(processor, tasks), strict=True
                ):
                    image_check(image, shape)
                    if (
                        receipt["scientific"]["identity"] != cohort[index].to_dict()
                        or receipt["scientific"]["veto_disposition"] != "PASS_CLEAN"
                    ):
                        raise ValueError("C1 original blocking veto/identity mismatch")
                    if stage == "run":
                        path = work / f"image_{index:06d}.npy"
                        partial = path.with_suffix(".npy.partial")
                        with partial.open("xb") as stream:
                            np.save(stream, image, allow_pickle=False)
                        partial.rename(path)
                        write_json(work / f"receipt_{index:06d}.json", receipt)
                    else:
                        compare_retained(work, index, image, receipt, shape)
                    write_json(
                        work / f"progress.{stage}.json",
                        {"stage": stage, "completed": index + 1, "total": len(cohort)},
                    )
                    completed_index = index
        if prepare(root, contexts, full_integrity=True)[4:] != (binding, manifest):
            raise ValueError("A1 sources/parents changed during stage")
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
                    "stage": stage,
                    "last_completed_index": completed_index,
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                    "status": "FAILED_C1_NATIVE_PREPROCESSING",
                    "reference_verified": False,
                    "no_reselection": True,
                }
            ),
        )
        raise
    finally:
        lock.unlink()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("run", "verify"), required=True)
    parser.add_argument("--preflight", action="store_true")
    for name in ("repository-root", "raw-root", "cache-root"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args(argv)
    if args.preflight:
        state = prepare(args.repository_root, args.raw_root, full_integrity=True)
        result = {
            "status": "PASS_C1_PREPROCESSING_OFFLINE_INPUT_BINDING_ONLY",
            "identities": len(state[1]),
            "manifest_digest": state[5]["digest"],
        }
    else:
        result = execute(
            args.stage,
            root=args.repository_root,
            contexts=args.raw_root,
            work=args.cache_root / "a1_calibration_preprocessing_v1",
        )
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0
