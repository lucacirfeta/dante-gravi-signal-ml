"""Isolated selected reference: official dispatch, full exact replay, no promotion."""

from copy import deepcopy
from pathlib import Path

import numpy as np
import pytest

from src.dante_workflow import a1_selected_index as s
from src.dante_workflow.adapters import AdapterError, WorkflowPaths, build_adapter
from src.dante_workflow.calibration_recovery import read_sealed, sealed, write_json
from src.dante_workflow.schema import canonical_json_sha256, load_workflow_spec

ROOT = Path(__file__).resolve().parents[1]


def test_common_isolated_index_only(tmp_path):
    spec = load_workflow_spec(ROOT / s.WORKFLOW, root=ROOT)
    adapter = build_adapter(spec, python_executable="/explicit/python")
    paths = WorkflowPaths(ROOT, tmp_path / "inputs", tmp_path / "cache")
    for action in ("run", "verify"):
        command = adapter.build_command(s.STAGE, action, paths)
        assert command.argv[:4] == (
            "/explicit/python",
            "scripts/run_dante_a1_selected_index.py",
            "--stage",
            action,
        )
    for stage in (
        "INDEX",
        "REFERENCE_PREPROCESS",
        "NATIVE_CALIBRATION",
        "RESCORE",
        "REPORT",
    ):
        with pytest.raises(AdapterError):
            adapter.build_command(stage, "run", paths)
    with pytest.raises(AdapterError):
        adapter.cohort_manifest_receipt_from_verifier({})
    with pytest.raises(AdapterError):
        adapter.index_window_manifest_receipt([])


def test_common_end_to_end_receipt_without_legacy_cohort_adoption(tmp_path):
    import json
    from src.dante_workflow.orchestrator import WorkflowOrchestrator, CommandResult

    spec = load_workflow_spec(ROOT / s.WORKFLOW, root=ROOT)
    calls = []

    def runner(command):
        calls.append((command.stage, command.action))
        return CommandResult(0, json.dumps({"fixture": "not a scientific PASS"}), "")

    controller = WorkflowOrchestrator(
        spec=spec,
        adapter=build_adapter(spec),
        paths=WorkflowPaths(ROOT, tmp_path / "inputs", tmp_path / "cache"),
        workflow_root=tmp_path / "workflow",
        runner=runner,
        source_identity={
            "git_head": "a" * 40,
            "tracked_worktree_diff_sha256": "b" * 64,
        },
    )
    result = controller.execute(through_stage=s.STAGE)
    assert calls == [(s.STAGE, "run"), (s.STAGE, "verify")]
    assert result["results"][-1]["status"] == "VERIFIED"
    receipts = list((tmp_path / "workflow").rglob("verified_stage_receipt.json"))
    assert len(receipts) == 1
    receipt = json.loads(receipts[0].read_text())
    assert receipt["stage"] == s.STAGE
    assert receipt["run_exit_status"] == receipt["verify_exit_status"] == 0


def test_clustering_official_dispatch(monkeypatch):
    from src.dante_light import o4a_corrected_native_index as official

    parameters = {
        "clustering": {
            "centroid_count": 5,
            "minibatch_kmeans_batch_size": 11,
            "random_seed": 9,
            "minibatch_kmeans_n_init": "auto",
            "raw_embedding_sample_size": 7,
        }
    }
    values = np.zeros((20, 384), np.float32)
    calls = []

    def spy(tokens, **kwargs):
        calls.append((tokens, kwargs))
        return "centroids", "raw"

    monkeypatch.setattr(official, "cluster_native_tokens", spy)
    assert s.fit(values, parameters) == ("centroids", "raw")
    assert calls[0][0] is values
    assert calls[0][1] == dict(
        centroid_count=5, batch_size=11, seed=9, n_init="auto", raw_sample_size=7
    )


@pytest.mark.parametrize("change", ("dtype", "shape", "finite", "norm"))
def test_inherited_numeric_gate(change):
    values = np.asarray([[1, 0, 0]], dtype=np.float32)
    if change == "dtype":
        values = values.astype(np.float64)
    elif change == "shape":
        values = values.reshape(3, 1)
    elif change == "finite":
        values[0, 0] = np.nan
    else:
        values[0, 0] = 0.5
    with pytest.raises(ValueError):
        s.check_values(values, (1, 3), 2e-6)


class FixtureEngine:
    runtime = {"fixture": "same runtime"}
    qualification = {"historical_numerical_equivalence_proved": False}
    provenance = {"fixture": "not a real model PASS"}

    def __init__(self, state):
        self.state = state

    def encode(self, images):
        values = np.zeros((len(images), 2, 3), np.float32)
        values[..., 0] = 1
        return values

    def guard(self):
        pass


def fixture_state(tmp_path):
    directory = tmp_path / "images"
    directory.mkdir()
    images = []
    for position, i in enumerate((0, 2, 4)):
        value = np.full((2, 2, 3), i, np.uint8)
        path = directory / f"image_{i:06d}.npy"
        np.save(path, value, allow_pickle=False)
        images.append(
            {
                "identity": {"cohort_index": i},
                "position": position,
                "image_path": str(path),
                "image_sha256": s.bytes_sha(value),
                "receipt_sha256": str(i) * 64,
            }
        )
    manifest = sealed(
        {"counts_by_detector": {"H1": 2, "L1": 1}, "original_indices": [0, 2, 4]}
    )
    parameters = {
        "representation": {
            "embedding_dimension": 3,
            "patch_tokens_per_image": 2,
            "image_shape": [2, 2, 3],
            "colormap": "cividis",
            "qrange": [4, 64],
            "frequency_range_hz": [20, 2048],
        },
        "clustering": {
            "centroid_count": 2,
            "raw_embedding_sample_size": 2,
            "random_seed": 42,
        },
        "gates": {"maximum_l2_norm_error": 2e-6},
    }
    return {
        "images": images,
        "indices": (0, 2, 4),
        "manifest": manifest,
        "job": {"encoder_batch_size": 2},
        "parameters": parameters,
        "sample_rate_hz": 16384,
        "binding": {
            "preprocessing_parent": {"fixture": True},
            "workflow_digest": "f" * 64,
            "boundary": s.BOUNDARY,
            "input_images_digest": canonical_json_sha256(images),
        },
    }


def setup_run(tmp_path, monkeypatch):
    state = fixture_state(tmp_path)
    monkeypatch.setattr(s, "prepare", lambda *args: deepcopy(state))

    def fake_fit(tokens, parameters):
        assert tokens.shape == (6, 3)
        return tokens[:2].copy(), tokens[2:4].copy()

    monkeypatch.setattr(s, "fit", fake_fit)
    kwargs = dict(
        root=tmp_path / "repo",
        contexts=tmp_path / "inputs",
        work=tmp_path / "index",
        engine_factory=FixtureEngine,
    )
    summary = s.execute("run", **kwargs)
    assert summary["status"] == s.RUN_PASS
    assert summary["token_total"] == 6
    return state, kwargs, summary


def test_all_selected_members_exact_replay_no_reindex(tmp_path, monkeypatch):
    state, kwargs, summary = setup_run(tmp_path, monkeypatch)
    verification = s.execute("verify", **kwargs)
    assert verification["status"] == s.VERIFY_PASS
    assert verification["index_sha256"] == summary["index_sha256"]
    for position, i in enumerate(state["indices"]):
        receipt = read_sealed(kwargs["work"] / f"encoder_{i:06d}.json")
        assert receipt["position"] == position
        assert receipt["identity"]["cohort_index"] == i
    s.inventory(kwargs["work"], state["indices"], verified=True)
    assert not (kwargs["work"] / "controller.lock").exists()
    assert not any(kwargs["work"].glob("*.partial"))
    assert verification["boundary"] == s.BOUNDARY
    with pytest.raises(FileExistsError):
        s.execute("run", **kwargs)


@pytest.mark.parametrize(
    "change", ("input", "tokens", "receipt", "index", "extra", "runtime")
)
def test_drift_fails_closed_preserves_outputs(tmp_path, monkeypatch, change):
    state, kwargs, _ = setup_run(tmp_path, monkeypatch)
    work = kwargs["work"]
    if change == "input":
        np.save(state["images"][-1]["image_path"], np.zeros((2, 2, 3), np.uint8))
    elif change == "tokens":
        values = np.memmap(
            work / "tokens.float32.mmap", dtype=np.float32, mode="r+", shape=(6, 3)
        )
        values[-1, 0] = 0
        values.flush()
        del values
    elif change == "receipt":
        value = read_sealed(work / "encoder_000004.json")
        value.pop("digest")
        value["position"] = 0
        write_json(work / "encoder_000004.json", sealed(value))
    elif change == "index":
        (work / "index.npz").write_bytes(b"corrupt fixture")
    elif change == "extra":
        (work / "unexpected.tmp").touch()
    else:

        class DriftEngine(FixtureEngine):
            runtime = {"fixture": "different runtime"}

        kwargs["engine_factory"] = DriftEngine
    with pytest.raises(ValueError):
        s.execute("verify", **kwargs)
    assert (work / "summary.json").exists()
    assert (work / "tokens.float32.mmap").exists()
    assert not (work / "verification.json").exists()
    assert not (work / "controller.lock").exists()


def test_fresh_encoder_mismatch_preserves_failure(tmp_path, monkeypatch):
    _, kwargs, _ = setup_run(tmp_path, monkeypatch)

    class WrongEngine(FixtureEngine):
        def encode(self, images):
            values = super().encode(images)
            values[..., 0] = 0
            values[..., 1] = 1
            return values

    kwargs["engine_factory"] = WrongEngine
    with pytest.raises(ValueError, match="exact encoder token mismatch"):
        s.execute("verify", **kwargs)
    failure = read_sealed(kwargs["work"] / "failure.json")
    assert failure["stage"] == "verify"
    assert failure["completed"] == 0
    assert not (kwargs["work"] / "verification.json").exists()


def test_encoder_official_dispatch(monkeypatch):
    from src.dante_light import o4a_corrected_native_index as official

    engine = object.__new__(s.Engine)
    engine.model, engine.transform, engine.device = object(), object(), "cuda"
    calls = []

    def spy(images, **kwargs):
        calls.append((images, kwargs))
        return "normalized_patch_tokens"

    monkeypatch.setattr(official, "_encode_images", spy)
    images = [object()]
    assert engine.encode(images) == "normalized_patch_tokens"
    assert calls == [
        (images, dict(model=engine.model, transform=engine.transform, device="cuda"))
    ]


def test_exact_historical_primitive_lineage_and_current_pin():
    from src.dante_workflow.a1_reference_method import load_method

    job = read_sealed(ROOT / s.JOB)
    parameters = load_method(ROOT).parents["index"]
    proof = s.primitive_lineage(ROOT, job, parameters)
    assert proof["primitive_AST_exact"] is True
    assert proof["legacy_reconciliation_waived"] is False
    job = deepcopy(job)
    job["sources"]["official_index"]["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="current official source SHA mismatch"):
        s.primitive_lineage(ROOT, job, parameters)
