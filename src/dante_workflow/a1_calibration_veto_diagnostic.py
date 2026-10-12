"""Approved all-member C1 veto-only diagnostic; never calibration admission."""

import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import multiprocessing as mp
import os
from pathlib import Path

from . import a1_calibration_preprocessing as parent
from .a1_reference_method import _runtime_primitives
from .calibration_recovery import read_sealed, sealed, write_json

JOB = "config/dante_a1_calibration_veto_diagnostic_v1.json"
SCOPE = "APPROVED_C1_ALL_MEMBER_VETO_ONLY_DIAGNOSTIC"
RUN_PASS = "PASS_COMPLETE_C1_VETO_ONLY_DIAGNOSTIC"
VERIFY_PASS = "PASS_VERIFIED_C1_VETO_ONLY_DIAGNOSTIC"
BOUNDARY = {
    "calibration_verified": False,
    "preprocessing_verified": False,
    "images": False,
    "scoring": False,
    "exclusions": False,
    "threshold_changes": False,
    "default_promotion": False,
    "o4b": False,
}


def prepare(root, contexts):
    root = Path(root).resolve()
    job = read_sealed(root / JOB)
    if (
        job["scope"] != SCOPE
        or job["boundary"] != BOUNDARY
        or any(value is not False for value in job["boundary"].values())
        or job["veto_policy"] != "record_original_boolean_no_gate_no_reselection"
        or job["automatic_resume"] is not False
    ):
        raise ValueError("C1 diagnostic authority/boundary mismatch")
    for name, ref in job["source_pins"].items():
        if parent.pinned(ref) != root / name:
            raise ValueError("C1 diagnostic source origin mismatch")
    parent.pinned(job["parent_preprocessing_job"])
    if Path(job["parent_preprocessing_job"]["path"]).resolve() != root / parent.JOB:
        raise ValueError("C1 diagnostic parent job origin mismatch")
    method, cohort, pjob, summary, pbind, manifest = parent.prepare(
        root, contexts, full_integrity=True
    )
    failure = read_sealed(parent.pinned(job["failed_preprocessing_receipt"]))
    if (
        failure["status"] != "FAILED_C1_NATIVE_PREPROCESSING"
        or failure["stage"] != "run"
        or failure["no_reselection"] is not True
        or failure["error_type"] != "ValueError"
        or "native veto changed disposition" not in failure["error"]
        or any(failure.get(k) != v for k, v in pbind.items())
        or job["identities"] != len(cohort)
        or job["counts_by_detector"] != pbind["counts_by_detector"]
        or type(job["operational"]["workers"]) is not int
        or job["operational"] != pjob["operational"]
    ):
        raise ValueError("C1 diagnostic fixed parent/population/failure mismatch")
    binding = {
        "scope": SCOPE,
        "boundary": BOUNDARY,
        "job_digest": job["digest"],
        "worker_sha256": parent.sha(Path(__file__)),
        "failed_preprocessing_sha256": job["failed_preprocessing_receipt"]["sha256"],
        "original_preprocessing_binding": pbind,
        "population_manifest_digest": manifest["digest"],
        "identities": len(cohort),
        "counts_by_detector": pbind["counts_by_detector"],
    }
    return method, cohort, job, summary, binding, manifest


def measure_veto(series, *, method, identity, cohort):
    """Same official pre-veto chain; no Q-transform or alternative veto formula."""
    import numpy as np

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
    return sealed(
        {
            "scope": SCOPE,
            "boundary": BOUNDARY,
            "method_digest": cohort.method_digest,
            "identity": identity.to_dict(),
            "raw_context_sha256": hashlib.sha256(raw.tobytes()).hexdigest(),
            "clean_window_sha256": hashlib.sha256(values.tobytes()).hexdigest(),
            "veto_rejected": rejected,
        }
    )


def process_member(task):
    import numpy as np
    from gwpy.timeseries import TimeSeries
    from .a1_inputs import ledger_path

    root, contexts, index, row = task
    method, _, calibration = parent.method_api.load(root)
    cohort, _ = parent.method_api.project(method, calibration, ledger_path(method))
    identity = cohort[index]
    parent.validate_member(method, identity, row)
    path = Path(contexts) / row["filename"]
    receipt_path = Path(contexts) / f"receipt_{index:06d}.json"
    receipt_sha = parent.sha(receipt_path)
    if parent.sha(path) != row["sha256"] or parent.strict_read(receipt_path) != row:
        raise ValueError("diagnostic per-read NPY/receipt provenance mismatch")
    values = np.load(path, allow_pickle=False)
    if hashlib.sha256(values.tobytes()).hexdigest() != row["values_sha256"]:
        raise ValueError("diagnostic input values SHA mismatch")
    measurement = measure_veto(
        TimeSeries(values, sample_rate=method.rate, t0=identity.gps_start - method.pad),
        method=method,
        identity=identity,
        cohort=cohort,
    )
    if parent.sha(path) != row["sha256"] or parent.sha(receipt_path) != receipt_sha:
        raise ValueError("diagnostic input changed during measurement")
    return sealed(
        {
            "measurement": measurement,
            "input_npy_sha256": row["sha256"],
            "input_receipt_sha256": receipt_sha,
        }
    )


def execute(stage, *, root, contexts, work, processor=process_member):
    if stage not in {"run", "verify"}:
        raise ValueError("unsupported diagnostic stage")
    root, contexts, work = map(lambda p: Path(p).resolve(), (root, contexts, work))
    if work.is_relative_to(contexts) or contexts.is_relative_to(work):
        raise ValueError("diagnostic output must be isolated from inputs")
    method, cohort, job, summary, binding, manifest = prepare(root, contexts)
    if stage == "run":
        work.mkdir(parents=True, exist_ok=False)
        write_json(work / "population_manifest.json", manifest)
    else:
        expected = {"summary.json", "progress.run.json", "population_manifest.json"}
        expected.update(f"receipt_{i:06d}.json" for i in range(len(cohort)))
        if {p.name for p in work.iterdir()} != expected:
            raise ValueError("diagnostic evidence active/failed/extra/incomplete")
        if read_sealed(work / "population_manifest.json") != manifest:
            raise ValueError("diagnostic population manifest changed")
        retained = read_sealed(work / "summary.json")
        if (
            any(retained.get(k) != v for k, v in binding.items())
            or retained.get("status") != RUN_PASS
        ):
            raise ValueError("diagnostic summary binding mismatch")
    lock = work / "controller.lock"
    with lock.open("x") as stream:
        stream.write(json.dumps({"pid": os.getpid(), "stage": stage}))
    counts = {d: 0 for d in binding["counts_by_detector"]}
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
                for i, receipt in zip(
                    range(start, stop), pool.map(processor, tasks), strict=True
                ):
                    measurement = receipt["measurement"]
                    if (
                        measurement["identity"] != cohort[i].to_dict()
                        or measurement["scope"] != SCOPE
                        or measurement["boundary"] != BOUNDARY
                        or type(measurement["veto_rejected"]) is not bool
                    ):
                        raise ValueError(
                            "diagnostic identity/boolean/boundary mismatch"
                        )
                    counts[cohort[i].detector] += int(measurement["veto_rejected"])
                    path = work / f"receipt_{i:06d}.json"
                    if stage == "run":
                        write_json(path, receipt)
                    elif read_sealed(path) != receipt:
                        raise ValueError(
                            "diagnostic full fresh exact receipt replay differs"
                        )
                    completed = i + 1
                    write_json(
                        work / f"progress.{stage}.json",
                        {"stage": stage, "completed": completed, "total": len(cohort)},
                    )
        if prepare(root, contexts)[4:] != (binding, manifest):
            raise ValueError("diagnostic parent/source/runtime changed during stage")
        if stage == "verify" and retained["veto_rejected_by_detector"] != counts:
            raise ValueError("diagnostic veto counts replay differs")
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
                    "stage": stage,
                    "status": "FAILED_C1_VETO_ONLY_DIAGNOSTIC",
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", required=True, choices=("run", "verify"))
    parser.add_argument("--preflight", action="store_true")
    for name in ("repository-root", "raw-root", "cache-root"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args(argv)
    if args.preflight:
        state = prepare(args.repository_root, args.raw_root)
        result = {
            "status": "PASS_C1_VETO_DIAGNOSTIC_OFFLINE_BINDING_ONLY",
            "identities": len(state[1]),
            "manifest_digest": state[5]["digest"],
        }
    else:
        result = execute(
            args.stage,
            root=args.repository_root,
            contexts=args.raw_root,
            work=args.cache_root / "a1_calibration_veto_diagnostic_v1",
        )
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0
