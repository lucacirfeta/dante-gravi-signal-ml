"""Author-approved copy into a fresh C1 attempt; never resume an old attempt.

Only acquisition skips validated saved contexts. The unchanged verifier reads
all contexts freshly through the original native reader, with exact equality.
"""

import argparse
from contextlib import closing
import json
from pathlib import Path
import re
import shutil

from . import a1_calibration_inputs as base
from . import a1_inputs as catalogue_api
from . import a1_selective_inputs as transport
from .calibration_recovery import read_sealed, sealed, write_json
from .schema import canonical_json_sha256, load_workflow_spec

JOB = "config/dante_a1_calibration_resume_inputs_v1.json"
WORKFLOW = "config/dante_workflow_a1_calibration_resume_inputs_v1.json"


def seed_markers(seed):
    root = Path(seed["root"])
    if root.resolve() != root or root.is_symlink():
        raise ValueError("seed must be an independent absolute directory")
    if (root / "contexts/controller.lock").exists():
        raise ValueError("seed active evidence refused")
    for relative, sha in seed["pins"].items():
        path = root / relative
        if path.is_symlink() or catalogue_api._sha(path) != sha:
            raise ValueError("interrupted seed evidence SHA mismatch")
    failure = json.loads((root / "contexts/failure.run.json").read_text())
    progress = json.loads((root / "contexts/progress.run.json").read_text())
    if failure != {"automatic_retry": False, "error": "", "type": "KeyboardInterrupt"}:
        raise ValueError("only an explicit author-interrupted seed is admitted")
    if progress != {"completed": seed["count"], "stage": "run", "total": seed["total"]}:
        raise ValueError("seed progress/cardinality mismatch")
    return root


def prepare(root):
    method, cohort, _, options, old_binding, blocks = base.prepare(root)
    job = read_sealed(Path(root) / JOB)
    spec = load_workflow_spec(Path(root) / WORKFLOW, root=root)
    if (
        job["scope"] != base.SCOPE
        or job["automatic_resume"] is not False
        or job["mode"] != "VALIDATED_COPY_NEW_ATTEMPT_FULL_FRESH_VERIFY"
        or spec.adapter != "a1_calibration_resume_inputs"
        or job["seed"]["total"] != len(cohort)
        or type(job["seed"]["count"]) is not int
        or not 0 < job["seed"]["count"] < len(cohort)
        or job["catalogue_subdirectory"] != "a1_calibration_resume_inputs_v1/catalogue"
        or job["contexts_subdirectory"] != "a1_calibration_resume_inputs_v1/contexts"
    ):
        raise ValueError("controlled copy authority/scope mismatch")
    seed_markers(job["seed"])
    binding = {
        **old_binding,
        "parent_workflow_digest": old_binding["workflow_digest"],
        "parent_job_digest": old_binding["job_digest"],
        "workflow_digest": spec.contract_digest,
        "job_digest": job["digest"],
        "seed": job["seed"],
        "adopted_contexts": job["seed"]["count"],
        "new_contexts": len(cohort) - job["seed"]["count"],
        "seed_was_verified": False,
    }
    return method, cohort, job, options, binding, blocks


def validate_seed(method, cohort, seed):
    """All saved inputs checked before the first GET; no scientific promotion."""
    import numpy as np

    root = seed_markers(seed)
    plan = base.verify_catalogue(method, cohort, root / "catalogue")
    work = root / "contexts"
    if work.resolve() != work or (root / "catalogue").resolve() != root / "catalogue":
        raise ValueError("seed child directory symlink refused")
    expected = {"failure.run.json", "progress.run.json"}
    for row in plan["contexts"][: seed["count"]]:
        expected.update(
            (
                f"context_{row['cohort_index']:06d}.npy",
                f"receipt_{row['cohort_index']:06d}.json",
            )
        )
    if {p.name for p in work.iterdir()} != expected or any(
        p.is_symlink() or not p.is_file() for p in work.iterdir()
    ):
        raise ValueError(
            "seed active/extra/incomplete evidence or non-prefix membership"
        )
    frames = {f["url"]: f for f in plan["frames"]}
    inventory = []
    for row in plan["contexts"][: seed["count"]]:
        path = work / f"receipt_{row['cohort_index']:06d}.json"
        receipt = json.loads(path.read_text())
        values = np.load(
            work / f"context_{row['cohort_index']:06d}.npy", allow_pickle=False
        )
        if (
            values.dtype != np.dtype("float64")
            or values.shape
            != (int((row["context_end"] - row["context_start"]) * method.rate),)
            or not np.isfinite(values).all()
        ):
            raise ValueError("seed finite/grid/dtype mismatch")
        if [r["frame"] for r in receipt["transport"]] != [
            frames[url] for url in row["files"]
        ]:
            raise ValueError("seed transport frame provenance mismatch")
        for read in receipt["transport"]:
            ranges = read["ranges"]
            if (
                not ranges
                or read["whole_file_md5_verified"] is not False
                or len(read["validators"]) != 2
            ):
                raise ValueError("seed native transport schema mismatch")
            if any(
                type(r["start"]) is not int
                or type(r["end"]) is not int
                or not 0 <= r["start"] <= r["end"] < read["frame"]["size_bytes"]
                or not re.fullmatch("[0-9a-f]{64}", r["sha256"])
                for r in ranges
            ):
                raise ValueError("seed native range provenance mismatch")
            if read["transferred_bytes"] != sum(
                r["end"] - r["start"] + 1 for r in ranges
            ):
                raise ValueError("seed transferred byte accounting mismatch")
        # Same receipt/hash/identity checks as the final verifier; this call is
        # local integrity only, NOT a fresh remote replay or verified result.
        transport._verify_context(work, row, receipt, values, receipt["transport"])
        inventory.append(
            {
                "index": row["cohort_index"],
                "receipt_sha256": catalogue_api._sha(path),
                "npy_sha256": receipt["sha256"],
            }
        )
    if canonical_json_sha256(inventory) != seed["inventory_sha256"]:
        raise ValueError("seed frozen inventory SHA mismatch")
    seed_markers(seed)
    return sealed(
        {
            "seed": seed,
            "inventory": inventory,
            "local_integrity_checked": True,
            "fresh_remote_verified": False,
        }
    )


def execute(stage, *, seed, **args):
    """Delegate scientific transport and complete verification without changes."""
    import numpy as np

    catalogue = Path(args["catalogue"])
    manifest_path = catalogue / "adoption.json"
    original_results = args.get("results", transport._results)
    original_guard = args["guard"]
    if stage == "run":
        if Path(args["work"]).exists():
            raise ValueError("fresh attempt required; no in-place resume")
        manifest = validate_seed(args["method"], args["cohort"], seed)
        write_json(manifest_path, manifest)
    else:
        manifest = read_sealed(manifest_path)
        if (
            manifest["seed"] != seed
            or canonical_json_sha256(manifest["inventory"]) != seed["inventory_sha256"]
            or manifest["fresh_remote_verified"] is not False
            or manifest["local_integrity_checked"] is not True
        ):
            raise ValueError("adoption manifest binding mismatch")
    args["binding"] = {
        **args["binding"],
        "adoption_manifest_sha256": catalogue_api._sha(manifest_path),
    }

    def guard():
        original_guard()
        seed_markers(seed)
        if (
            catalogue_api._sha(manifest_path)
            != args["binding"]["adoption_manifest_sha256"]
        ):
            raise ValueError("adoption manifest changed")
        if stage == "run" and (Path(args["work"]) / "progress.run.json").exists():
            for item in manifest["inventory"]:
                receipt_path = (
                    Path(seed["root"])
                    / "contexts"
                    / f"receipt_{item['index']:06d}.json"
                )
                if catalogue_api._sha(receipt_path) != item["receipt_sha256"]:
                    raise ValueError("seed receipt changed during acquisition")
                if (
                    catalogue_api._sha(
                        receipt_path.with_name(f"context_{item['index']:06d}.npy")
                    )
                    != item["npy_sha256"]
                ):
                    raise ValueError("seed context changed during acquisition")
                path = Path(args["work"]) / f"context_{item['index']:06d}.npy"
                if catalogue_api._sha(path) != item["npy_sha256"]:
                    raise ValueError("adopted copy changed before completion")

    def acquire(tasks, workers):
        work = Path(seed["root"]) / "contexts"
        for task in tasks[: seed["count"]]:
            row = task[0]
            receipt_path = work / f"receipt_{row['cohort_index']:06d}.json"
            if (
                catalogue_api._sha(receipt_path)
                != manifest["inventory"][row["cohort_index"]]["receipt_sha256"]
            ):
                raise ValueError("seed receipt changed before copy")
            receipt = json.loads(
                (work / f"receipt_{row['cohort_index']:06d}.json").read_text()
            )
            values = np.load(work / receipt["filename"], allow_pickle=False)
            transport._verify_context(work, row, receipt, values, receipt["transport"])
            yield values, receipt["transport"]
        with closing(original_results(tasks[seed["count"] :], workers)) as missing:
            yield from missing

    args["guard"] = guard
    if stage == "run":
        args["results"] = acquire
    # For verify, original_results is unchanged and receives ALL plan contexts.
    return base.execute(stage, **args)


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
        source = seed_markers(job["seed"]) / "catalogue"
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
            raise ValueError("controlled copy parent/source/authority changed")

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
    )
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0
