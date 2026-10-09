"""Approved exclusion without replacement; unchanged original blocking veto."""

from copy import deepcopy
import inspect
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from src.dante_workflow import a1_selected_reference as s
from src.dante_workflow.adapters import AdapterError, WorkflowPaths, build_adapter
from src.dante_workflow.calibration_recovery import read_sealed, sealed, write_json
from src.dante_workflow.schema import canonical_json_sha256, load_workflow_spec
from tests.test_dante_a1_reference_preprocessing import InlinePool

ROOT = Path(__file__).resolve().parents[1]


def population():
    cohort = []
    rows = []
    for i, (detector, reject) in enumerate(
        (("H1", False), ("H1", True), ("L1", False))
    ):
        identity = {
            "cohort_index": i,
            "detector": detector,
            "gps_start": float(i),
            "gps_end": float(i + 1),
        }
        cohort.append(
            SimpleNamespace(detector=detector, to_dict=lambda value=identity: value)
        )
        rows.append(
            {
                "reference_verified": False,
                "scientific": {
                    "identity": identity,
                    "veto_rejected": reject,
                    "veto_nonblocking": True,
                    "reference_verified": False,
                },
            }
        )
    hashes = ["a" * 64, "b" * 64, "c" * 64]
    job = {
        "diagnostic_receipts_sha256": canonical_json_sha256(hashes),
        "excluded_original_indices": [1],
        "selected_total": 2,
        "selected_counts_by_detector": {"H1": 1, "L1": 1},
    }
    return cohort, job, rows, hashes


def test_exact_approved_exclusion_order_no_replacement():
    cohort, job, rows, hashes = population()
    assert s.select_indices(cohort, job, rows, hashes) == (0, 2)
    assert cohort[2].to_dict()["cohort_index"] == 2


@pytest.mark.parametrize(
    "change",
    [
        "hash",
        "boolean",
        "identity",
        "disposition",
        "count",
        "exclusion",
        "short",
        "promotion",
    ],
)
def test_selection_drift_fails_closed(change):
    cohort, job, rows, hashes = population()
    if change == "hash":
        hashes[0] = "d" * 64
    elif change == "boolean":
        rows[0]["scientific"]["veto_rejected"] = 0
    elif change == "identity":
        rows[0]["scientific"]["identity"] = cohort[2].to_dict()
    elif change == "disposition":
        rows[1]["scientific"]["veto_rejected"] = False
    elif change == "count":
        job["selected_counts_by_detector"] = {"H1": 2, "L1": 0}
    elif change == "exclusion":
        job["excluded_original_indices"] = []
    elif change == "short":
        rows.pop()
    else:
        rows[0]["reference_verified"] = True
    with pytest.raises(ValueError):
        s.select_indices(cohort, job, rows, hashes)


def test_same_official_processor_no_nonblocking_dispatch():
    assert (
        inspect.signature(s.execute).parameters["processor"].default
        is s.original.process_member
    )


def test_common_selected_scope_cannot_fit_or_promote(tmp_path):
    spec = load_workflow_spec(ROOT / s.WORKFLOW, root=ROOT)
    adapter = build_adapter(spec, python_executable="/explicit/python")
    paths = WorkflowPaths(ROOT, tmp_path / "inputs", tmp_path / "cache")
    for action in ("run", "verify"):
        command = adapter.build_command("REFERENCE_PREPROCESS", action, paths)
        assert command.argv[:4] == (
            "/explicit/python",
            "scripts/run_dante_a1_selected_reference.py",
            "--stage",
            action,
        )
    for stage in ("VETO_DIAGNOSTIC", "INDEX", "NATIVE_CALIBRATION"):
        with pytest.raises(AdapterError):
            adapter.build_command(stage, "run", paths)
    with pytest.raises(AdapterError):
        adapter.index_window_manifest_receipt(tmp_path / "unused")


@pytest.fixture
def engine(tmp_path, monkeypatch):
    cohort, job, _, _ = population()
    job["operational"] = {"workers": 2}
    method = SimpleNamespace(
        parents={"index": {"representation": {"image_shape": [2, 2, 3]}}}
    )
    inputs = {"contexts": [{}, {}, {}]}
    indices = (0, 2)
    manifest = sealed(
        {
            "identities": [cohort[i].to_dict() for i in indices],
            "historical_population_identical": False,
        }
    )
    binding = {
        "identities": 2,
        "counts_by_detector": {"H1": 1, "L1": 1},
        "reference_verified": False,
        "historical_population_identical": False,
        "population_manifest_digest": manifest["digest"],
    }
    monkeypatch.setattr(
        s,
        "prepare",
        lambda *args: (
            method,
            cohort,
            job,
            inputs,
            deepcopy(binding),
            indices,
            deepcopy(manifest),
        ),
    )
    monkeypatch.setattr(s, "ProcessPoolExecutor", InlinePool)
    calls = []

    def processor(task):
        i = task[2]
        calls.append(i)
        return np.full((2, 2, 3), i, np.uint8), sealed(
            {
                "scientific": {
                    "identity": cohort[i].to_dict(),
                    "veto_disposition": "PASS_CLEAN",
                }
            }
        )

    work = tmp_path / "new_reference"
    return (
        {
            "root": ROOT,
            "contexts": tmp_path / "inputs",
            "work": work,
            "processor": processor,
        },
        work,
        calls,
    )


def test_fresh_subset_original_indices_full_exact_replay(engine):
    kwargs, work, calls = engine
    result = s.execute("run", **kwargs)
    assert result["status"] == s.RUN_PASS and result["reference_verified"] is False
    assert calls == [0, 2]
    assert not (work / "image_000001.npy").exists()
    receipt = read_sealed(work / "receipt_000002.json")
    assert receipt["original_cohort_index"] == 2 and receipt["selected_position"] == 1
    assert s.execute("verify", **kwargs)["status"] == s.VERIFY_PASS
    assert calls == [0, 2, 0, 2]


@pytest.mark.parametrize("change", ["pixel", "manifest", "identity", "veto", "extra"])
def test_verifier_rejects_changed_outputs(engine, change):
    kwargs, work, _ = engine
    s.execute("run", **kwargs)
    if change == "pixel":
        np.save(work / "image_000002.npy", np.zeros((2, 2, 3), np.uint8))
    elif change == "manifest":
        write_json(
            work / "population_manifest.json",
            sealed({"identities": [], "historical_population_identical": False}),
        )
    elif change in {"identity", "veto"}:
        path = work / "receipt_000002.json"
        receipt = read_sealed(path)
        receipt.pop("digest")
        original = receipt["original_preprocessing_receipt"]
        original.pop("digest")
        if change == "identity":
            original["scientific"]["identity"]["cohort_index"] = 1
        else:
            original["scientific"]["veto_disposition"] = "REJECT"
        receipt["original_preprocessing_receipt"] = sealed(original)
        write_json(path, sealed(receipt))
    else:
        (work / "image_000001.npy").touch()
    with pytest.raises(ValueError):
        s.execute("verify", **kwargs)
    assert not (work / "verification.json").exists()


def test_new_veto_rejection_stops_whole_arm_no_skip_retry(engine):
    kwargs, work, calls = engine
    processor = kwargs["processor"]

    def reject(task):
        if task[2] == 2:
            raise ValueError("native veto stops whole reference")
        return processor(task)

    kwargs["processor"] = reject
    with pytest.raises(ValueError, match="native veto"):
        s.execute("run", **kwargs)
    assert calls == [0]
    assert (work / "failure.json").exists() and (work / "image_000000.npy").exists()
    assert (
        not (work / "summary.json").exists() and not (work / "controller.lock").exists()
    )
    with pytest.raises(FileExistsError):
        s.execute("run", **kwargs)
