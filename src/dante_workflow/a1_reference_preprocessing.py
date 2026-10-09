"""Isolated official A1 preprocessing, consuming verified local native inputs.

No acquisition, selection, historical array reuse, encoder, fit or scoring.
The standalone verifier uses the same frozen scientific primitives, not a
second scientific algorithm. Any veto rejection stops the entire reference.
"""

from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import multiprocessing as mp
import os
from pathlib import Path
import platform
from importlib.metadata import version

from .a1_inputs import ledger_path
from .a1_reference_method import load_method, preprocess_context, project_cohort
from .calibration_recovery import read_sealed, sealed, write_json
from .schema import load_workflow_spec
from .schema_v2 import strict_json_object


WORKFLOW = "config/dante_workflow_a1_reference_preprocessing_v1.json"
JOB = "config/dante_a1_reference_preprocessing_v1.json"
RUN_PASS = "PASS_COMPLETE_A1_NATIVE_REFERENCE_PREPROCESSING_ONLY"
VERIFY_PASS = "PASS_VERIFIED_A1_NATIVE_REFERENCE_PREPROCESSING_ONLY"


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def strict_read(path):
    return strict_json_object(Path(path).read_text(encoding="utf-8"), label=str(path))


def pinned(ref):
    path = Path(ref["path"])
    if (
        not path.is_absolute()
        or any(p.is_symlink() for p in (path, *path.parents))
        or sha(path) != ref["sha256"]
    ):
        raise ValueError("A1 external parent SHA/path mismatch")
    return path


def admit_inputs(method, cohort, job, contexts):
    """Admit existing verified input scope; never upgrade it to full-file MD5."""
    contexts = Path(contexts).resolve()
    summary_path = pinned(job["input_summary"])
    if summary_path.parent != contexts:
        raise ValueError("A1 input root differs from pinned summary")
    summary = read_sealed(summary_path)
    receipt_path = pinned(job["verified_input_receipt"])
    receipt = strict_read(receipt_path)
    if (
        receipt.get("status") != "VERIFIED_STAGE_RECEIPT"
        or receipt.get("stage") != "INPUT_ACQUIRE"
        or receipt.get("workflow_id") != "dante-a1-selective-native-inputs-v2"
        or receipt.get("execution_mode") != "ADOPTED_VERIFIED_EXISTING"
        or receipt.get("run_command_executed") is not False
        or receipt.get("run_exit_status") is not None
        or type(receipt.get("verify_exit_status")) is not int
        or receipt["verify_exit_status"] != 0
        or receipt.get("contract_digest") != job["input_workflow_digest"]
        or receipt.get("run_key") != job["input_run_key"]
        or receipt.get("attempt_id") != job["input_attempt_id"]
    ):
        raise ValueError("A1 input verifier admission receipt mismatch")
    expected_logs = {
        "run.stdout.txt",
        "run.stderr.txt",
        "verify.stdout.txt",
        "verify.stderr.txt",
    }
    if set(receipt["logs"]) != expected_logs:
        raise ValueError("A1 input admission log set mismatch")
    for name, ref in receipt["logs"].items():
        if pinned(ref) != receipt_path.parent / name:
            raise ValueError("A1 input admission log origin mismatch")
    payload = strict_read(receipt_path.parent / "verify.stdout.txt")
    if payload != {
        "status": "PASS_VERIFIED_A1_SELECTIVE_CONTEXT_REPLAY_ONLY",
        "identities": len(cohort),
        "summary_sha256": job["input_summary"]["sha256"],
        "whole_file_md5_verified": False,
        "scientific_reference_verified": False,
    }:
        raise ValueError("A1 input standalone verifier evidence mismatch")
    if (
        summary.get("status") != "A1_SELECTIVE_CONTEXTS_COMPLETE_NOT_YET_VERIFIED"
        or summary.get("method_digest") != method.contract["contract_digest"]
        or summary.get("ledger_sha256") != cohort.ledger_sha256
        or summary.get("whole_file_md5_verified") is not False
        or summary.get("scientific_reference_verified") is not False
        or summary.get("integrity_scope")
        != "context_sha256_and_fresh_https_native_replay_only"
        or summary.get("work_root") != str(contexts)
        or len(summary["contexts"]) != len(cohort)
    ):
        raise ValueError("A1 retained input summary binding mismatch")
    expected = {"summary.json", "progress.run.json"}
    for identity, row in zip(cohort, summary["contexts"], strict=True):
        validate_member(method, identity, row)
        expected.update((row["filename"], f"receipt_{identity.cohort_index:06d}.json"))
    if {p.name for p in contexts.iterdir()} != expected:
        raise ValueError("A1 retained inputs active/failed/extra/incomplete")
    return summary


def validate_member(method, identity, row):
    r = row["identity"]
    if (
        {key: r.get(key) for key in identity.to_dict()} != identity.to_dict()
        or r.get("context_start") != identity.gps_start - method.pad
        or r.get("context_end") != identity.gps_end + method.pad
        or row.get("filename") != f"context_{identity.cohort_index:06d}.npy"
        or row.get("whole_file_md5_verified") is not False
    ):
        raise ValueError("A1 native member identity/order/context mismatch")


def prepare(root, contexts):
    root = Path(root).resolve()
    spec = load_workflow_spec(root / WORKFLOW, root=root)
    if spec.adapter != "a1_reference_preprocessing":
        raise ValueError("A1 preprocessing workflow scope mismatch")
    job = read_sealed(root / JOB)
    if job["scope"] != "APPROVED_A1_NATIVE_PREPROCESSING_ONLY" or job["boundary"] != {
        "encoder_or_index": False,
        "scoring_or_calibration": False,
        "default_promotion": False,
        "o4b": False,
        "virgo": False,
    }:
        raise ValueError("A1 preprocessing job boundary mismatch")
    if (
        type(job["operational"]["workers"]) is not int
        or job["operational"]["workers"] < 1
    ):
        raise ValueError("A1 worker count must be a positive integer")
    method = load_method(root)
    cohort = project_cohort(method, ledger_path(method))
    summary = admit_inputs(method, cohort, job, contexts)
    return (
        method,
        cohort,
        job,
        summary,
        {
            "workflow_digest": spec.contract_digest,
            "job_digest": job["digest"],
            "method_digest": method.contract["contract_digest"],
            "input_summary_sha256": job["input_summary"]["sha256"],
            "input_receipt_sha256": job["verified_input_receipt"]["sha256"],
            "historical_identity_ledger_sha256": cohort.ledger_sha256,
            "identities": len(cohort),
            "counts_by_detector": method.parents["cohort"]["counts_by_detector"],
            "runtime": {
                "python": platform.python_version(),
                "platform": platform.platform(),
                "packages": {
                    name: version(name)
                    for name in ("numpy", "scipy", "gwpy", "matplotlib", "astropy")
                },
                "thread_environment": {
                    name: os.environ.get(name)
                    for name in (
                        "OMP_NUM_THREADS",
                        "OPENBLAS_NUM_THREADS",
                        "MKL_NUM_THREADS",
                    )
                },
            },
        },
    )


def process_member(task):
    root, contexts, index, row = task
    import numpy as np
    from gwpy.timeseries import TimeSeries

    method = load_method(root)
    cohort = project_cohort(method, ledger_path(method))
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


def image_check(image, shape):
    import numpy as np

    if image.dtype != np.uint8 or image.shape != tuple(shape):
        raise ValueError("A1 RGB uint8/geometry mismatch")
    return image


def compare_retained(work, index, image, receipt, shape):
    import numpy as np

    retained = read_sealed(work / f"receipt_{index:06d}.json")
    saved = image_check(
        np.load(work / f"image_{index:06d}.npy", allow_pickle=False), shape
    )
    if retained != receipt or not np.array_equal(saved, image_check(image, shape)):
        raise ValueError("A1 exact native preprocessing replay mismatch")


def execute(stage, *, root, contexts, work, processor=process_member):
    import numpy as np

    if stage not in {"run", "verify"}:
        raise ValueError("unsupported A1 preprocessing stage")
    root, contexts, work = map(lambda p: Path(p).resolve(), (root, contexts, work))
    if work.is_relative_to(contexts) or contexts.is_relative_to(work):
        raise ValueError("A1 outputs must be isolated from retained inputs")
    method, cohort, job, summary, binding = prepare(root, contexts)
    shape = method.parents["index"]["representation"]["image_shape"]
    if stage == "run":
        work.mkdir(parents=True, exist_ok=False)
    else:
        expected = {"summary.json", "progress.run.json"}
        expected.update(
            f"{kind}_{i:06d}.{ext}"
            for i in range(len(cohort))
            for kind, ext in (("image", "npy"), ("receipt", "json"))
        )
        if {p.name for p in work.iterdir()} != expected:
            raise ValueError("A1 preprocessing active/failed/extra/incomplete")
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
        if prepare(root, contexts)[4] != binding:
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
                    "status": "FAILED_A1_NATIVE_REFERENCE_PREPROCESSING",
                    "reference_verified": False,
                    "no_reselection": True,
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
    parser.add_argument("--repository-root", type=Path, required=True)
    parser.add_argument(
        "--raw-root",
        type=Path,
        required=True,
        help="Verified context directory, not raw frames",
    )
    parser.add_argument("--cache-root", type=Path, required=True)
    args = parser.parse_args(argv)
    result = execute(
        args.stage,
        root=args.repository_root,
        contexts=args.raw_root,
        work=args.cache_root / "a1_reference_preprocessing_v1",
    )
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0
