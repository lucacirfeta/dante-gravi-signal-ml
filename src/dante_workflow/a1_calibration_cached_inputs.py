"""Opt-in cached native inputs; new attempt and independently cold verifier."""

import argparse
import json
from pathlib import Path
import shutil

from . import a1_calibration_inputs as base
from . import a1_calibration_resume_inputs as copy_worker
from .cached_native_transport import cached_results
from .calibration_recovery import read_sealed
from .schema import load_workflow_spec

JOB = "config/dante_a1_calibration_cached_inputs_v1.json"
WORKFLOW = "config/dante_workflow_a1_calibration_cached_inputs_v1.json"
POLICY = {
    "cache_scope": "process_local_single_stage_empty_at_start",
    "capacity": "inherited_transport_cache_bytes",
    "key": "full_frozen_frame_metadata_and_exact_range",
    "connection": "persistent_tls_or_standard_proxy_opener",
    "logical_receipts": "unchanged_frozen_native_reader",
    "verification": "independent_new_pool_all_contexts_exact_float64",
    "whole_file_md5_verified": False,
}


def prepare(root):
    method, cohort, _, options, parent, blocks = base.prepare(root)
    job = read_sealed(Path(root) / JOB)
    spec = load_workflow_spec(Path(root) / WORKFLOW, root=root)
    if (
        job["scope"] != base.SCOPE
        or job["automatic_resume"] is not False
        or job["mode"] != "VALIDATED_COPY_CACHED_NATIVE_NEW_ATTEMPT"
        or job["transport_policy"] != POLICY
        or spec.adapter != "a1_calibration_cached_inputs"
        or job["seed"]["total"] != len(cohort)
        or type(job["seed"]["count"]) is not int
        or not 0 < job["seed"]["count"] < len(cohort)
        or job["catalogue_subdirectory"] != "a1_calibration_cached_inputs_v1/catalogue"
        or job["contexts_subdirectory"] != "a1_calibration_cached_inputs_v1/contexts"
    ):
        raise ValueError("cached transport authority/scope mismatch")
    copy_worker.seed_markers(job["seed"])
    binding = {
        **parent,
        "parent_workflow_digest": parent["workflow_digest"],
        "parent_job_digest": parent["job_digest"],
        "workflow_digest": spec.contract_digest,
        "job_digest": job["digest"],
        "seed": job["seed"],
        "adopted_contexts": job["seed"]["count"],
        "new_contexts": len(cohort) - job["seed"]["count"],
        "seed_was_verified": False,
        "transport_policy": POLICY,
    }
    return method, cohort, job, options, binding, blocks


def execute(stage, **args):
    args.setdefault("results", cached_results)
    return copy_worker.execute(stage, **args)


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
        if catalogue.exists() or work.exists():
            raise ValueError("fresh catalogue/context namespaces required")
        source = copy_worker.seed_markers(job["seed"]) / "catalogue"
        base.verify_catalogue(method, cohort, source)
        catalogue.mkdir(parents=True, exist_ok=False)
        for name in (
            "plan.json",
            "definition.json",
            "H1_files.json",
            "H1_data.json",
            "L1_files.json",
            "L1_data.json",
            "official_md5.txt",
        ):
            if (source / name).is_symlink():
                raise ValueError("seed catalogue symlink refused")
            shutil.copyfile(source / name, catalogue / name)

    def guard():
        if prepare(args.repository_root)[4] != binding:
            raise ValueError("cached transport parent/source/authority changed")

    result = execute(
        args.stage,
        seed=job["seed"],
        method=method,
        cohort=cohort,
        options=options,
        binding=binding,
        catalogue=catalogue,
        work=work,
        guard=guard,
        results=cached_results,
    )
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0
