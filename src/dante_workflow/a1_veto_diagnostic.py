"""Author-approved nonblocking veto diagnostic, never a qualified reference.

Production A1 method and its failed run are immutable. This separate arm uses
the same official scientific primitives but records rather than gates the veto.
"""

from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import multiprocessing as mp
import os
from pathlib import Path

from . import a1_reference_preprocessing as inputs
from .a1_reference_method import _runtime_primitives
from .calibration_recovery import read_sealed, sealed, write_json
from .schema import load_workflow_spec

WORKFLOW = "config/dante_workflow_a1_veto_diagnostic_v1.json"
JOB = "config/dante_a1_veto_diagnostic_v1.json"
SCOPE = "AUTHOR_APPROVED_NONBLOCKING_VETO_DIAGNOSTIC_ONLY"
RUN_PASS = "PASS_COMPLETE_A1_NATIVE_VETO_DIAGNOSTIC_ONLY"
VERIFY_PASS = "PASS_VERIFIED_A1_NATIVE_VETO_DIAGNOSTIC_ONLY"
BOUNDARY = {
    "reference_verified": False,
    "encoder_or_index": False,
    "scoring_or_calibration": False,
    "default_promotion": False,
    "o4b": False,
    "virgo": False,
}


def prepare(root, contexts):
    root = Path(root).resolve()
    spec = load_workflow_spec(root / WORKFLOW, root=root)
    job = read_sealed(root / JOB)
    if (
        spec.adapter != "a1_veto_diagnostic"
        or job["scope"] != SCOPE
        or job["boundary"] != BOUNDARY
        or any(value is not False for value in job["boundary"].values())
        or type(job["operational"]["workers"]) is not int
        or job["operational"]["workers"] < 1
        or job["veto_policy"] != "record_original_boolean_no_gate_no_reselection"
    ):
        raise ValueError("A1 diagnostic authority/boundary mismatch")
    method, cohort, _, summary, parent = inputs.prepare(root, contexts)
    failure = read_sealed(inputs.pinned(job["failed_reference_receipt"]))
    if (
        failure["status"] != "FAILED_A1_NATIVE_REFERENCE_PREPROCESSING"
        or failure["reference_verified"] is not False
        or failure["no_reselection"] is not True
        or failure["method_digest"] != parent["method_digest"]
        or failure["input_summary_sha256"] != parent["input_summary_sha256"]
        or failure["input_receipt_sha256"] != parent["input_receipt_sha256"]
    ):
        raise ValueError("A1 immutable failed-reference parent differs")
    binding = {
        "scope": SCOPE,
        "boundary": BOUNDARY,
        "workflow_digest": spec.contract_digest,
        "job_digest": job["digest"],
        "approved_reference_parent_binding": parent,
        "failed_reference_sha256": job["failed_reference_receipt"]["sha256"],
        "identities": len(cohort),
        "counts_by_detector": method.parents["cohort"]["counts_by_detector"],
        "veto_policy": job["veto_policy"],
        "reference_verified": False,
    }
    return method, cohort, job, summary, binding


def diagnostic_image(series, method, identity, cohort):
    """No alternative scientific algorithm: explicitly dispatch frozen components."""
    import numpy as np
    from matplotlib import colormaps

    if (
        cohort.method_digest != method.contract["contract_digest"]
        or cohort.ledger_sha256 != method.parents["cohort"]["ledger"]["sha256"]
        or cohort[identity.cohort_index] != identity
        or len(cohort) != method.parents["cohort"]["row_total"]
    ):
        raise ValueError("diagnostic context is not a fixed bound member")
    raw = np.ascontiguousarray(series.value)
    rate, start, end = method.rate, identity.gps_start, identity.gps_end
    if (
        float(series.sample_rate.value) != rate
        or float(series.t0.value) != start - method.pad
        or raw.dtype != np.float64
        or raw.ndim != 1
        or raw.shape != (int(rate * (method.duration + 2 * method.pad)),)
        or not np.isfinite(raw).all()
    ):
        raise ValueError("diagnostic native context geometry/finite/dtype mismatch")
    preprocessor, veto = _runtime_primitives(method)
    whitened, padding = preprocessor.whiten_context(series, start, end, pad=method.pad)
    if (
        padding["left"]
        or padding["right"]
        or padding["effective_left"] != method.pad
        or padding["effective_right"] != method.pad
    ):
        raise ValueError("diagnostic whitening lost complete padding")
    clean = preprocessor.extract_clean_subwindow(whitened, start, end)
    values = np.ascontiguousarray(clean.value)
    if (
        float(clean.sample_rate.value) != rate
        or float(clean.t0.value) != start
        or values.shape != (int(rate * method.duration),)
        or not np.isfinite(values).all()
    ):
        raise ValueError("diagnostic clean window geometry/finite mismatch")
    rejected = veto(clean, sample_rate=rate)
    if type(rejected) is not bool:
        raise ValueError("frozen veto must return an explicit boolean")
    rep = method.parents["preprocessing"]["preprocessing"]
    scalar = preprocessor.generate_qtransform(
        clean,
        qrange=tuple(rep["qrange"]),
        frange=tuple(rep["frange"]),
        output_size=tuple(rep["output_size"]),
        cmap=rep["colormap"],
    )
    if scalar.shape != tuple(rep["output_size"]) or not np.isfinite(scalar).all():
        raise ValueError("invalid diagnostic Q image")
    image = np.ascontiguousarray(
        (colormaps[rep["colormap"]](scalar)[:, :, :3] * 255).astype(np.uint8)
    )
    inputs.image_check(image, method.parents["index"]["representation"]["image_shape"])
    return image, sealed(
        {
            "scope": SCOPE,
            "original_reference_method_digest": method.contract["contract_digest"],
            "identity": identity.to_dict(),
            "sample_rate_hz": rate,
            "raw_context_sha256": hashlib.sha256(raw.tobytes()).hexdigest(),
            "clean_window_sha256": hashlib.sha256(values.tobytes()).hexdigest(),
            "image_sha256": hashlib.sha256(image.tobytes()).hexdigest(),
            "veto_rejected": rejected,
            "veto_nonblocking": True,
            "reference_verified": False,
        }
    )


def process_member(task):
    import numpy as np
    from gwpy.timeseries import TimeSeries

    root, contexts, index, row = task
    method = inputs.load_method(root)
    cohort = inputs.project_cohort(method, inputs.ledger_path(method))
    identity = cohort[index]
    inputs.validate_member(method, identity, row)
    path = Path(contexts) / row["filename"]
    receipt_path = Path(contexts) / f"receipt_{index:06d}.json"
    receipt_sha = inputs.sha(receipt_path)
    if inputs.sha(path) != row["sha256"] or inputs.strict_read(receipt_path) != row:
        raise ValueError("diagnostic per-read NPY/receipt provenance mismatch")
    values = np.load(path, allow_pickle=False)
    if hashlib.sha256(values.tobytes()).hexdigest() != row["values_sha256"]:
        raise ValueError("diagnostic input values SHA mismatch")
    image, scientific = diagnostic_image(
        TimeSeries(values, sample_rate=method.rate, t0=identity.gps_start - method.pad),
        method,
        identity,
        cohort,
    )
    if inputs.sha(path) != row["sha256"] or inputs.sha(receipt_path) != receipt_sha:
        raise ValueError("diagnostic input changed during preprocessing")
    return image, sealed(
        {
            "scientific": scientific,
            "input_npy_sha256": row["sha256"],
            "input_receipt_sha256": receipt_sha,
            "admitted_scope": "verified_context_sha256_and_fresh_https_native_replay_only",
            "whole_file_md5_verified": False,
            "reference_verified": False,
        }
    )


def execute(stage, *, root, contexts, work, processor=process_member):
    import numpy as np

    if stage not in {"run", "verify"}:
        raise ValueError("unsupported diagnostic stage")
    root, contexts, work = map(
        lambda path: Path(path).resolve(), (root, contexts, work)
    )
    if work.is_relative_to(contexts) or contexts.is_relative_to(work):
        raise ValueError("diagnostic output must be isolated from inputs")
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
        if {path.name for path in work.iterdir()} != expected:
            raise ValueError("diagnostic evidence incomplete/active/failed/extra")
        retained = read_sealed(work / "summary.json")
        if (
            any(retained.get(key) != value for key, value in binding.items())
            or retained.get("status") != RUN_PASS
        ):
            raise ValueError("diagnostic summary binding mismatch")
    lock = work / "controller.lock"
    with lock.open("x") as stream:
        stream.write(json.dumps({"pid": os.getpid(), "stage": stage}))
    counts = {detector: 0 for detector in binding["counts_by_detector"]}
    completed = 0
    try:
        with ProcessPoolExecutor(
            max_workers=job["operational"]["workers"],
            mp_context=mp.get_context("spawn"),
        ) as pool:
            for start in range(0, len(cohort), job["operational"]["workers"]):
                stop = min(start + job["operational"]["workers"], len(cohort))
                tasks = [
                    (str(root), str(contexts), i, summary["contexts"][i])
                    for i in range(start, stop)
                ]
                for i, (image, receipt) in zip(
                    range(start, stop), pool.map(processor, tasks), strict=True
                ):
                    inputs.image_check(image, shape)
                    scientific = receipt["scientific"]
                    if (
                        type(scientific["veto_rejected"]) is not bool
                        or scientific["reference_verified"] is not False
                        or scientific["veto_nonblocking"] is not True
                    ):
                        raise ValueError(
                            "diagnostic receipt falsely qualifies reference"
                        )
                    counts[cohort[i].detector] += int(scientific["veto_rejected"])
                    if stage == "run":
                        path = work / f"image_{i:06d}.npy"
                        partial = path.with_suffix(".npy.partial")
                        with partial.open("xb") as stream:
                            np.save(stream, image, allow_pickle=False)
                        partial.rename(path)
                        write_json(work / f"receipt_{i:06d}.json", receipt)
                    else:
                        inputs.compare_retained(work, i, image, receipt, shape)
                    completed = i + 1
                    write_json(
                        work / f"progress.{stage}.json",
                        {"stage": stage, "completed": completed, "total": len(cohort)},
                    )
        if prepare(root, contexts)[4] != binding:
            raise ValueError("diagnostic source/parent/runtime changed during stage")
        if stage == "verify" and retained["veto_rejected_by_detector"] != counts:
            raise ValueError("diagnostic veto disposition replay differs")
        result = sealed(
            {
                **binding,
                "status": RUN_PASS if stage == "run" else VERIFY_PASS,
                "veto_rejected_by_detector": counts,
            }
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
                    "status": "FAILED_A1_VETO_DIAGNOSTIC",
                    "stage": stage,
                    "completed": completed,
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                }
            ),
        )
        raise
    finally:
        lock.unlink()


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", required=True, choices=("run", "verify"))
    parser.add_argument("--repository-root", type=Path, required=True)
    parser.add_argument("--raw-root", type=Path, required=True)
    parser.add_argument("--cache-root", type=Path, required=True)
    args = parser.parse_args(argv)
    result = execute(
        args.stage,
        root=args.repository_root,
        contexts=args.raw_root,
        work=args.cache_root / "a1_veto_diagnostic_v1",
    )
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0
