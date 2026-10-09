"""Isolated official DINO/index fit for the explicitly approved native subset.

Fresh full encoder replay is exact. Clustering dispatches the frozen official
primitive; verification retains its existing stored-index gates, not a new
statistical criterion or an independent clustering-algorithm claim.
"""

import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

from . import a1_selected_reference as parent
from .calibration_recovery import read_sealed, sealed, write_json
from .schema import canonical_json_sha256, load_workflow_spec

WORKFLOW = "config/dante_workflow_a1_selected_index_v1.json"
JOB = "config/dante_a1_selected_index_v1.json"
SCOPE = "ISOLATED_APPROVED_SELECTED_NATIVE_A1_INDEX_ONLY"
RUN_PASS = "PASS_BUILT_A1_SELECTED_NATIVE_INDEX_ONLY"
VERIFY_PASS = "PASS_VERIFIED_A1_SELECTED_NATIVE_INDEX_ONLY"
STAGE = "REFERENCE_INDEX"
BOUNDARY = {
    "default_promotion": False,
    "calibration_or_scoring": False,
    "o4b": False,
    "virgo": False,
    "historical_population_identical": False,
}
SOURCES = {
    "official_index": "src/dante_light/o4a_corrected_native_index.py",
    "encoder": "src/core/encoder.py",
    "model_loader": "src/core/model_loader.py",
    "artifact_helper": "src/core/artifact_manifest.py",
    "artifact_manifest": "config/reference_artifacts.json",
    "runtime_helper": "src/dante_light/o4a_corrected_runtime.py",
    "runtime_parent": "config/dante_o4a_corrected_runtime_v1.json",
    "runtime_qualification": "src/dante_workflow/scoring_replay.py",
}


def bytes_sha(values):
    return hashlib.sha256(values.tobytes()).hexdigest()


def primitive_lineage(root, job, parameters):
    """Exact historical primitive AST plus exact current source SHA, no waiver."""
    ref = job["official_primitive_parent"]
    parent_ref = parameters["references"]["implementation"]
    if (
        not re.fullmatch(r"[0-9a-f]{40}", ref["commit"])
        or ref["sha256"] != parent_ref["sha256"]
        or ref["path"] != SOURCES["official_index"]
    ):
        raise ValueError("selected index historical primitive lineage mismatch")
    old = subprocess.run(
        ["git", "show", f"{ref['commit']}:{ref['path']}"],
        cwd=root,
        check=True,
        capture_output=True,
    ).stdout
    if hashlib.sha256(old).hexdigest() != ref["sha256"]:
        raise ValueError("selected index historical source SHA mismatch")
    current = (root / ref["path"]).read_bytes()
    if (
        hashlib.sha256(current).hexdigest()
        != job["sources"]["official_index"]["sha256"]
    ):
        raise ValueError("selected index current official source SHA mismatch")

    def extract(raw):
        functions = {
            n.name: ast.dump(n, include_attributes=False)
            for n in ast.parse(raw.decode()).body
            if isinstance(n, ast.FunctionDef)
            and n.name in {"_encode_images", "cluster_native_tokens"}
        }
        if set(functions) != {"_encode_images", "cluster_native_tokens"}:
            raise ValueError("selected index official primitives missing")
        return functions

    if extract(old) != extract(current):
        raise ValueError("selected index official primitive implementation drift")
    return {
        "historical_source_sha256": ref["sha256"],
        "current_source_sha256": job["sources"]["official_index"]["sha256"],
        "primitive_AST_exact": True,
        "legacy_reconciliation_waived": False,
    }


def prepare(root, contexts):
    """Bind completed parents and inherited parameters, without scientific fit."""
    root, contexts = Path(root).resolve(), Path(contexts).resolve()
    spec = load_workflow_spec(root / WORKFLOW, root=root)
    job = read_sealed(root / JOB)
    if (
        spec.adapter != "a1_selected_index"
        or job["scope"] != SCOPE
        or job["boundary"] != BOUNDARY
        or any(type(v) is not bool for v in job["boundary"].values())
        or job["encoder_batch_source"] != "official_build_native_index_default"
        or type(job["encoder_batch_size"]) is not int
        or job["encoder_batch_size"] < 1
        or job["automatic_resume"] is not False
        or tuple(s.name for s in spec.stages) != (STAGE,)
        or set(job["sources"]) != set(SOURCES)
        or any(job["sources"][k]["path"] != v for k, v in SOURCES.items())
    ):
        raise ValueError("selected index authority/scope mismatch")
    method, cohort, _, _, binding, indices, manifest = parent.prepare(root, contexts)
    summary_path = parent.original.pinned(job["parent_summary"])
    verification_path = parent.original.pinned(job["parent_verification"])
    manifest_path = parent.original.pinned(job["parent_manifest"])
    directory = summary_path.parent
    if (
        verification_path.parent != directory
        or manifest_path.parent != directory
        or read_sealed(summary_path) != sealed({**binding, "status": parent.RUN_PASS})
        or read_sealed(verification_path)
        != sealed({**binding, "status": parent.VERIFY_PASS})
        or read_sealed(manifest_path) != manifest
    ):
        raise ValueError("selected index preprocessing parent mismatch")
    receipt_path = parent.original.pinned(job["parent_executed_receipt"])
    receipt = parent.original.strict_read(receipt_path)
    expected = {
        "status": "VERIFIED_STAGE_RECEIPT",
        "stage": "REFERENCE_PREPROCESS",
        "workflow_id": "dante-a1-selected-native-reference-v1",
        "execution_mode": "EXECUTED_AND_VERIFIED",
        "run_command_executed": True,
        "run_exit_status": 0,
        "verify_exit_status": 0,
        "run_key": job["parent_run_key"],
        "attempt_id": job["parent_attempt_id"],
        "contract_digest": binding["workflow_digest"],
    }
    if any(
        type(receipt.get(k)) is not type(v) or receipt.get(k) != v
        for k, v in expected.items()
    ):
        raise ValueError(
            "selected index requires executed preprocessing run/verify OS0"
        )
    if set(receipt["logs"]) != {
        "run.stdout.txt",
        "run.stderr.txt",
        "verify.stdout.txt",
        "verify.stderr.txt",
    }:
        raise ValueError("selected index parent log set mismatch")
    for name, ref in receipt["logs"].items():
        if parent.original.pinned(ref) != receipt_path.parent / name:
            raise ValueError("selected index parent log origin mismatch")
    if parent.original.strict_read(
        receipt_path.parent / "run.stdout.txt"
    ) != read_sealed(summary_path) or parent.original.strict_read(
        receipt_path.parent / "verify.stdout.txt"
    ) != read_sealed(verification_path):
        raise ValueError("selected index parent standalone payload mismatch")
    expected_files = {
        "summary.json",
        "verification.json",
        "population_manifest.json",
        "progress.run.json",
        "progress.verify.json",
    }
    expected_files.update(
        f"{kind}_{i:06d}.{ext}"
        for i in indices
        for kind, ext in (("image", "npy"), ("receipt", "json"))
    )
    if {p.name for p in directory.iterdir()} != expected_files:
        raise ValueError("selected preprocessing parent active/failed/incomplete/extra")
    hashes, images = [], []
    for position, i in enumerate(indices):
        path = directory / f"receipt_{i:06d}.json"
        value = read_sealed(path)
        science = value["original_preprocessing_receipt"]["scientific"]
        if (
            value["population_manifest_digest"] != manifest["digest"]
            or value["original_cohort_index"] != i
            or value["selected_position"] != position
            or value["reference_verified"] is not False
            or science["identity"] != cohort[i].to_dict()
            or science["veto_disposition"] != "PASS_CLEAN"
        ):
            raise ValueError("selected index preprocessing identity/veto mismatch")
        hashes.append(parent.original.sha(path))
        images.append(
            {
                "identity": cohort[i].to_dict(),
                "position": position,
                "image_path": str(directory / f"image_{i:06d}.npy"),
                "image_sha256": science["image_sha256"],
                "receipt_sha256": hashes[-1],
            }
        )
    if canonical_json_sha256(hashes) != job["parent_receipts_sha256"]:
        raise ValueError("selected index preprocessing receipts changed")
    from src.dante_light.o4a_corrected_native_index import build_native_index
    import inspect

    if (
        job["encoder_batch_size"]
        != inspect.signature(build_native_index)
        .parameters["encoder_batch_size"]
        .default
    ):
        raise ValueError(
            "selected encoder batch differs from inherited official default"
        )
    for ref in job["sources"].values():
        raw = parent.original.sha(root / ref["path"])
        if raw != ref["sha256"]:
            raise ValueError(f"selected index source SHA mismatch: {ref['path']}")
    lineage = primitive_lineage(root, job, method.parents["index"])
    state = {
        "job": job,
        "indices": indices,
        "manifest": manifest,
        "images": images,
        "parameters": method.parents["index"],
        "protocol": method.parents["protocol"],
        "root": root,
        "sample_rate_hz": method.rate,
    }
    state["binding"] = {
        "scope": SCOPE,
        "boundary": BOUNDARY,
        "workflow_digest": spec.contract_digest,
        "job_digest": job["digest"],
        "preprocessing_parent": binding,
        "population_manifest_digest": manifest["digest"],
        "identities": len(indices),
        "counts_by_detector": manifest["counts_by_detector"],
        "parameter_parent_digest": method.parents["index"]["contract_digest"],
        "encoder_batch_size": job["encoder_batch_size"],
        "input_images_digest": canonical_json_sha256(images),
        "official_primitive_lineage": lineage,
    }
    return state


class Engine:
    def __init__(self, state):
        import sklearn
        from src.core.encoder import build_dinov2_transform
        from src.core.model_loader import load_dinov2_model
        from src.dante_light.o4a_corrected_runtime import (
            capture_runtime_environment,
            load_canonical_runtime_contract,
        )
        from .scoring_replay import compare_runtime

        self.device = state["parameters"]["runtime"]["device"]
        self.runtime = capture_runtime_environment(self.device)
        frozen = load_canonical_runtime_contract(
            root=state["root"], require_current=False
        )
        self.qualification = compare_runtime(
            frozen["runtime_environment"], self.runtime
        )
        if sklearn.__version__ != state["parameters"]["runtime"]["sklearn_version"]:
            raise ValueError("selected index sklearn runtime drift")
        self.model = load_dinov2_model(
            self.device,
            allow_download=False,
            manifest_path=state["root"]
            / state["job"]["sources"]["artifact_manifest"]["path"],
        )
        self.provenance = self.model.dante_model_provenance
        rep = state["protocol"]["representation"]
        for key, expected in (
            ("weights_sha256", "weights_sha256"),
            ("revision", "model_revision"),
            ("source_python_tree_sha256", "model_source_sha256"),
            ("artifact_id", "model_artifact_id"),
        ):
            if self.provenance[key] != rep[expected]:
                raise ValueError("selected index frozen model differs")
        if len(set(rep["encoder_input_size"])) != 1:
            raise ValueError("selected encoder transform size mismatch")
        self.transform = build_dinov2_transform(rep["encoder_input_size"][0])
        self.guard()

    def guard(self):
        from src.core.model_loader import python_source_tree_sha256
        from src.dante_light.o4a_corrected_runtime import capture_runtime_environment

        if (
            capture_runtime_environment(self.device) != self.runtime
            or parent.original.sha(self.provenance["weights_path"])
            != self.provenance["weights_sha256"]
            or python_source_tree_sha256(Path(self.provenance["source"]))
            != self.provenance["source_python_tree_sha256"]
        ):
            raise ValueError("selected index observed runtime/model changed")

    def encode(self, images):
        from src.dante_light.o4a_corrected_native_index import _encode_images

        return _encode_images(
            images, model=self.model, transform=self.transform, device=self.device
        )


def read_image(row, shape):
    import numpy as np

    path = Path(row["image_path"])
    values = parent.original.image_check(np.load(path, allow_pickle=False), shape)
    if bytes_sha(values) != row["image_sha256"]:
        raise ValueError("selected encoder input image bytes differ")
    return values, parent.original.sha(path)


def check_values(values, shape, maximum_error):
    import numpy as np

    if (
        values.dtype != np.float32
        or values.shape != tuple(shape)
        or not np.isfinite(values).all()
        or float(np.max(np.abs(np.linalg.norm(values, axis=-1) - 1))) > maximum_error
    ):
        raise ValueError(
            "selected index inherited shape/finite/normalization gate failed"
        )


def fit(tokens, parameters):
    from src.dante_light.o4a_corrected_native_index import cluster_native_tokens

    c = parameters["clustering"]
    return cluster_native_tokens(
        tokens,
        centroid_count=c["centroid_count"],
        batch_size=c["minibatch_kmeans_batch_size"],
        seed=c["random_seed"],
        n_init=c["minibatch_kmeans_n_init"],
        raw_sample_size=c["raw_embedding_sample_size"],
    )


def index_payload(state, centroids, raw_sample, token_total):
    import numpy as np

    p = state["parameters"]
    dim, c, gate = (
        p["representation"]["embedding_dimension"],
        p["clustering"],
        p["gates"]["maximum_l2_norm_error"],
    )
    check_values(centroids, (c["centroid_count"], dim), gate)
    check_values(raw_sample, (c["raw_embedding_sample_size"], dim), gate)
    meta = {
        "schema_version": 3,
        "run": "O4a",
        "detectors": ["H1", "L1"],
        "counts_by_detector": state["manifest"]["counts_by_detector"],
        "K": c["centroid_count"],
        "seed": c["random_seed"],
        "n_segments": len(state["indices"]),
        "population_manifest_digest": state["manifest"]["digest"],
        "preprocessing_parent": state["binding"]["preprocessing_parent"],
        "index_contract_digest": state["binding"]["workflow_digest"],
        "historical_population_identical": False,
        "detector_identity_inferred": False,
        "sample_rate_hz": state["sample_rate_hz"],
        "representation": p["representation"],
        "colormap": p["representation"]["colormap"],
        "qrange": p["representation"]["qrange"],
        "qtransform_frange_hz": p["representation"]["frequency_range_hz"],
        "qtransform_logf": True,
        "qtransform_output_size": p["representation"]["image_shape"][:2],
        "preprocessing": "whiten_context_v1_single_bandpass_native16384",
        "raw_sample_size": c["raw_embedding_sample_size"],
        "raw_sample_seed": c["random_seed"],
        "raw_sample_total_tokens": token_total,
        "default_promotion": False,
    }
    return {
        "embeddings": centroids,
        "raw_embeddings_sample": raw_sample,
        "labels": np.asarray(["BG_O4a"] * len(centroids), dtype=str),
        "meta": json.dumps(meta, sort_keys=True, allow_nan=False),
    }


def inventory(work, indices, *, verified=False):
    expected = {
        "tokens.float32.mmap",
        "index.npz",
        "population_manifest.json",
        "summary.json",
        "progress.run.json",
    }
    expected.update(f"encoder_{i:06d}.json" for i in indices)
    if verified:
        expected.update({"verification.json", "progress.verify.json"})
    if {p.name for p in work.iterdir()} != expected:
        raise ValueError("selected index active/failed/incomplete/extra")


def execute(stage, *, root, contexts, work, engine_factory=Engine):
    import numpy as np

    if stage not in {"run", "verify"}:
        raise ValueError("unsupported selected index stage")
    root, contexts, work = map(lambda p: Path(p).resolve(), (root, contexts, work))
    state = prepare(root, contexts)
    images = state["images"]
    image_dir = Path(images[0]["image_path"]).parent
    if (
        work.is_relative_to(image_dir)
        or image_dir.is_relative_to(work)
        or work.is_relative_to(contexts)
        or contexts.is_relative_to(work)
        or work.is_relative_to(root)
        or root.is_relative_to(work)
    ):
        raise ValueError("selected index output/input/source overlap")
    engine = engine_factory(state)
    binding = {
        **state["binding"],
        "runtime": engine.runtime,
        "runtime_qualification": engine.qualification,
        "model": engine.provenance,
    }
    p = state["parameters"]
    rep = p["representation"]
    dim, per_image = rep["embedding_dimension"], rep["patch_tokens_per_image"]
    shape = (len(images) * per_image, dim)
    batch_size = state["job"]["encoder_batch_size"]
    maximum_error = p["gates"]["maximum_l2_norm_error"]
    if stage == "run":
        work.mkdir(parents=True, exist_ok=False)
        write_json(work / "population_manifest.json", state["manifest"])
        summary = None
    else:
        inventory(work, state["indices"])
        if (work / "tokens.float32.mmap").stat().st_size != int(
            np.prod(shape)
        ) * np.dtype(np.float32).itemsize:
            raise ValueError("selected token matrix byte geometry mismatch")
        summary = read_sealed(work / "summary.json")
        if (
            any(summary.get(k) != v for k, v in binding.items())
            or summary["status"] != RUN_PASS
            or read_sealed(work / "population_manifest.json") != state["manifest"]
            or parent.original.sha(work / "index.npz") != summary["index_sha256"]
            or parent.original.sha(work / "tokens.float32.mmap")
            != summary["tokens_file_sha256"]
        ):
            raise ValueError("selected index summary/artifact binding mismatch")
    lock = work / "controller.lock"
    with lock.open("x") as stream:
        stream.write(json.dumps({"pid": os.getpid(), "stage": stage}))
    completed = 0
    try:
        tokens = np.memmap(
            work / "tokens.float32.mmap",
            dtype=np.float32,
            mode="w+" if stage == "run" else "r",
            shape=shape,
        )
        proofs = []
        for start in range(0, len(images), batch_size):
            batch = images[start : start + batch_size]
            prepared = [read_image(r, rep["image_shape"]) for r in batch]
            values = engine.encode([item[0] for item in prepared])
            check_values(values, (len(batch), per_image, dim), maximum_error)
            flat = values.reshape(-1, dim)
            left = start * per_image
            if stage == "run":
                tokens[left : left + len(flat)] = flat
            elif tokens[left : left + len(flat)].tobytes() != flat.tobytes():
                raise ValueError(
                    "selected index full fresh exact encoder token mismatch"
                )
            for row, item, patch in zip(batch, prepared, values, strict=True):
                i = row["identity"]["cohort_index"]
                proof = sealed(
                    {
                        **row,
                        "input_npy_sha256": item[1],
                        "population_manifest_digest": state["manifest"]["digest"],
                        "patch_tokens_sha256": bytes_sha(patch),
                        "encoder_batch_start": start,
                        "encoder_batch_count": len(batch),
                    }
                )
                path = work / f"encoder_{i:06d}.json"
                if stage == "run":
                    write_json(path, proof)
                elif read_sealed(path) != proof:
                    raise ValueError("selected encoder receipt changed")
                proofs.append(proof)
                completed += 1
            write_json(
                work / f"progress.{stage}.json",
                {"stage": stage, "completed": completed, "total": len(images)},
            )
        if stage == "run":
            tokens.flush()
            centroids, raw_sample = fit(tokens, p)
            payload = index_payload(state, centroids, raw_sample, shape[0])
            temporary = work / "index.npz.partial"
            with temporary.open("xb") as stream:
                np.savez_compressed(stream, **payload)
            temporary.rename(work / "index.npz")
            summary = sealed(
                {
                    **binding,
                    "status": RUN_PASS,
                    "token_total": shape[0],
                    "encoder_proofs_digest": canonical_json_sha256(proofs),
                    "index_sha256": parent.original.sha(work / "index.npz"),
                    "tokens_file_sha256": parent.original.sha(
                        work / "tokens.float32.mmap"
                    ),
                    "centroid_bytes_sha256": bytes_sha(centroids),
                    "raw_sample_bytes_sha256": bytes_sha(raw_sample),
                    "clustering_verification": "inherited_stored_index_gates_not_independent_refit",
                }
            )
        else:
            with np.load(work / "index.npz", allow_pickle=False) as a:
                if set(a.files) != {
                    "embeddings",
                    "labels",
                    "raw_embeddings_sample",
                    "meta",
                }:
                    raise ValueError("selected index NPZ schema mismatch")
                expected = index_payload(
                    state, a["embeddings"], a["raw_embeddings_sample"], shape[0]
                )
                if (
                    a["labels"].dtype != expected["labels"].dtype
                    or not np.array_equal(a["labels"], expected["labels"])
                    or str(a["meta"].item()) != expected["meta"]
                    or bytes_sha(a["embeddings"]) != summary["centroid_bytes_sha256"]
                    or bytes_sha(a["raw_embeddings_sample"])
                    != summary["raw_sample_bytes_sha256"]
                    or summary["token_total"] != shape[0]
                    or summary["encoder_proofs_digest"] != canonical_json_sha256(proofs)
                ):
                    raise ValueError(
                        "selected index inherited schema/hash/provenance gate failed"
                    )
            summary = sealed(
                {
                    **{
                        k: v
                        for k, v in summary.items()
                        if k not in {"status", "digest"}
                    },
                    "status": VERIFY_PASS,
                }
            )
        del tokens
        engine.guard()
        if prepare(root, contexts)["binding"] != state["binding"]:
            raise ValueError("selected index source/parent/population drift")
        if stage == "verify" and (
            parent.original.sha(work / "index.npz") != summary["index_sha256"]
            or parent.original.sha(work / "tokens.float32.mmap")
            != summary["tokens_file_sha256"]
        ):
            raise ValueError("selected index artifact drift during verifier")
        write_json(
            work / ("summary.json" if stage == "run" else "verification.json"), summary
        )
        return summary
    except BaseException as exc:
        write_json(
            work / "failure.json",
            sealed(
                {
                    **binding,
                    "status": "FAILED_A1_SELECTED_INDEX",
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("run", "verify"), required=True)
    for name in ("repository-root", "raw-root", "cache-root"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args(argv)
    result = execute(
        args.stage,
        root=args.repository_root,
        contexts=args.raw_root,
        work=args.cache_root / "a1_selected_index_v1",
    )
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0
