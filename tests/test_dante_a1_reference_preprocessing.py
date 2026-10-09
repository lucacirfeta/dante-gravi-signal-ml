"""Fail-closed consumer/replay fixtures; no scientific reference PASS claim."""

from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from src.dante_workflow import a1_reference_preprocessing as p
from src.dante_workflow.a1_reference_method import A1Identity
from src.dante_workflow.adapters import AdapterError, WorkflowPaths, build_adapter
from src.dante_workflow.calibration_recovery import sealed, write_json
from src.dante_workflow.schema import load_workflow_spec

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def inputs(tmp_path):
    contexts = tmp_path / "contexts"
    logs = tmp_path / "attempt"
    contexts.mkdir()
    logs.mkdir()
    cohort = [A1Identity(0, "H1", 100, 132), A1Identity(1, "L1", 200, 232)]
    method = SimpleNamespace(pad=4, contract={"contract_digest": "method"})
    rows = []
    for identity in cohort:
        row = {
            "identity": {
                **identity.to_dict(),
                "context_start": identity.gps_start - 4,
                "context_end": identity.gps_end + 4,
            },
            "filename": f"context_{identity.cohort_index:06d}.npy",
            "whole_file_md5_verified": False,
        }
        np.save(contexts / row["filename"], np.zeros(3))
        write_json(contexts / f"receipt_{identity.cohort_index:06d}.json", row)
        rows.append(row)
    summary = sealed(
        {
            "status": "A1_SELECTIVE_CONTEXTS_COMPLETE_NOT_YET_VERIFIED",
            "method_digest": "method",
            "ledger_sha256": "ledger",
            "contexts": rows,
            "work_root": str(contexts),
            "whole_file_md5_verified": False,
            "scientific_reference_verified": False,
            "integrity_scope": "context_sha256_and_fresh_https_native_replay_only",
        }
    )
    write_json(contexts / "summary.json", summary)
    write_json(contexts / "progress.run.json", {})
    cohort = Cohort(cohort)
    payload = {
        "status": "PASS_VERIFIED_A1_SELECTIVE_CONTEXT_REPLAY_ONLY",
        "identities": len(cohort),
        "summary_sha256": p.sha(contexts / "summary.json"),
        "whole_file_md5_verified": False,
        "scientific_reference_verified": False,
    }
    write_json(logs / "verify.stdout.txt", payload)
    for name in ("run.stdout.txt", "run.stderr.txt", "verify.stderr.txt"):
        (logs / name).write_text("")
    receipt = {
        "status": "VERIFIED_STAGE_RECEIPT",
        "stage": "INPUT_ACQUIRE",
        "workflow_id": "dante-a1-selective-native-inputs-v2",
        "execution_mode": "ADOPTED_VERIFIED_EXISTING",
        "run_command_executed": False,
        "run_exit_status": None,
        "verify_exit_status": 0,
        "contract_digest": "input",
        "run_key": "run",
        "attempt_id": "attempt",
        "logs": {f.name: {"path": str(f), "sha256": p.sha(f)} for f in logs.iterdir()},
    }
    write_json(logs / "verified_stage_receipt.json", receipt)
    job = {
        "input_summary": {
            "path": str(contexts / "summary.json"),
            "sha256": p.sha(contexts / "summary.json"),
        },
        "verified_input_receipt": {
            "path": str(logs / "verified_stage_receipt.json"),
            "sha256": p.sha(logs / "verified_stage_receipt.json"),
        },
        "input_workflow_digest": "input",
        "input_run_key": "run",
        "input_attempt_id": "attempt",
    }
    return method, cohort, job, contexts, receipt, logs


class Cohort(list):
    ledger_sha256 = "ledger"


def test_admits_verified_context_scope_not_whole_md5(inputs):
    method, cohort, job, contexts, _, _ = inputs
    observed = p.admit_inputs(method, cohort, job, contexts)
    assert observed["whole_file_md5_verified"] is False
    assert observed["scientific_reference_verified"] is False


@pytest.mark.parametrize(
    "field,value",
    [
        ("status", "RUN_COMPLETE"),
        ("verify_exit_status", None),
        ("verify_exit_status", False),
        ("verify_exit_status", 1),
        ("run_exit_status", 0),
        ("run_command_executed", True),
        ("execution_mode", "EXECUTED_RUN_AND_VERIFIER"),
        ("stage", "INDEX"),
        ("contract_digest", "changed"),
        ("run_key", "other"),
        ("attempt_id", "other"),
    ],
)
def test_rejects_changed_admission_even_if_repinned(inputs, field, value):
    method, cohort, job, contexts, receipt, logs = inputs
    receipt[field] = value
    write_json(logs / "verified_stage_receipt.json", receipt)
    job["verified_input_receipt"]["sha256"] = p.sha(
        logs / "verified_stage_receipt.json"
    )
    with pytest.raises(ValueError, match="admission receipt"):
        p.admit_inputs(method, cohort, job, contexts)


@pytest.mark.parametrize(
    "name",
    ["controller.lock", "failure.json", "context_000002.npy", "image.npy.partial"],
)
def test_rejects_incomplete_active_extra_inventory(inputs, name):
    method, cohort, job, contexts, _, _ = inputs
    (contexts / name).touch()
    with pytest.raises(ValueError, match="active/failed/extra/incomplete"):
        p.admit_inputs(method, cohort, job, contexts)


def test_rejects_changed_parent_or_log(inputs):
    method, cohort, job, contexts, _, logs = inputs
    (logs / "verify.stdout.txt").write_text("{}")
    with pytest.raises(ValueError, match="SHA/path"):
        p.admit_inputs(method, cohort, job, contexts)


@pytest.mark.parametrize(
    "field,value",
    [
        ("cohort_index", 1),
        ("detector", "V1"),
        ("gps_start", 101),
        ("context_start", 100),
    ],
)
def test_rejects_changed_member_identity(inputs, field, value):
    method, cohort, _, contexts, _, _ = inputs
    row = p.strict_read(contexts / "receipt_000000.json")
    row["identity"][field] = value
    with pytest.raises(ValueError, match="identity/order/context"):
        p.validate_member(method, cohort[0], row)


@pytest.mark.parametrize("dtype,shape", [(np.float32, (2, 2, 3)), (np.uint8, (2, 2))])
def test_rejects_rgb_geometry_dtype(dtype, shape):
    with pytest.raises(ValueError, match="RGB"):
        p.image_check(np.zeros(shape, dtype=dtype), (2, 2, 3))


def test_exact_replay_and_one_pixel_or_receipt_mismatch(tmp_path):
    image = np.zeros((2, 2, 3), np.uint8)
    receipt = sealed({"scientific": {"veto_disposition": "PASS_CLEAN"}})
    np.save(tmp_path / "image_000000.npy", image)
    write_json(tmp_path / "receipt_000000.json", receipt)
    p.compare_retained(tmp_path, 0, image, receipt, image.shape)
    altered = image.copy()
    altered[0, 0, 0] = 1
    with pytest.raises(ValueError, match="exact native"):
        p.compare_retained(tmp_path, 0, altered, receipt, image.shape)
    other = sealed({"scientific": {"veto_disposition": "OTHER"}})
    with pytest.raises(ValueError, match="exact native"):
        p.compare_retained(tmp_path, 0, image, other, image.shape)


def test_real_spawn_rejects_invalid_native_before_science(tmp_path):
    """Real pool dispatch and retained per-read checks, without real strain."""
    import hashlib
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor

    method = p.load_method(ROOT)
    cohort = p.project_cohort(method, p.ledger_path(method))
    identity = cohort[0]
    values = np.zeros(3, dtype=np.float64)
    path = tmp_path / "context_000000.npy"
    np.save(path, values)
    row = {
        "identity": {
            **identity.to_dict(),
            "context_start": identity.gps_start - method.pad,
            "context_end": identity.gps_end + method.pad,
        },
        "filename": path.name,
        "whole_file_md5_verified": False,
        "sha256": p.sha(path),
        "values_sha256": hashlib.sha256(values.tobytes()).hexdigest(),
    }
    write_json(tmp_path / "receipt_000000.json", row)
    with ProcessPoolExecutor(max_workers=1, mp_context=mp.get_context("spawn")) as pool:
        future = pool.submit(p.process_member, (str(ROOT), str(tmp_path), 0, row))
        with pytest.raises(ValueError, match="native values geometry"):
            future.result(timeout=45)


def test_common_adapter_only_preprocessing(tmp_path):
    spec = load_workflow_spec(ROOT / p.WORKFLOW, root=ROOT)
    adapter = build_adapter(spec, python_executable="/explicit/python")
    paths = WorkflowPaths(ROOT, tmp_path / "contexts", tmp_path / "cache")
    for action in ("run", "verify"):
        command = adapter.build_command("REFERENCE_PREPROCESS", action, paths)
        assert command.argv[:4] == (
            "/explicit/python",
            "scripts/run_dante_a1_reference_preprocessing.py",
            "--stage",
            action,
        )
        assert not any("download" in arg or "score" in arg for arg in command.argv)
    with pytest.raises(AdapterError):
        adapter.build_command("INDEX", "run", paths)
    with pytest.raises(AdapterError):
        adapter.index_window_manifest_receipt(tmp_path / "unused")


class InlinePool:
    """Execution protocol fixture only; real scientific spawn parity is separate."""

    def __init__(self, **kwargs):
        assert kwargs["mp_context"].get_start_method() == "spawn"

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def map(self, function, tasks):
        return map(function, tasks)


def test_stage_run_verify_and_veto_preserves_failure(tmp_path, monkeypatch):
    method = SimpleNamespace(
        parents={"index": {"representation": {"image_shape": [2, 2, 3]}}}
    )
    cohort = [0, 1]
    job = {"operational": {"workers": 2}}
    summary = {"contexts": [{}, {}]}
    binding = {"identities": 2}
    monkeypatch.setattr(
        p, "prepare", lambda *args: (method, cohort, job, summary, deepcopy(binding))
    )
    monkeypatch.setattr(p, "ProcessPoolExecutor", InlinePool)

    def processor(task):
        return np.full((2, 2, 3), task[2], np.uint8), sealed({"identity": task[2]})

    work = tmp_path / "complete"
    assert (
        p.execute(
            "run",
            root=ROOT,
            contexts=tmp_path / "inputs",
            work=work,
            processor=processor,
        )["status"]
        == p.RUN_PASS
    )
    assert (
        p.execute(
            "verify",
            root=ROOT,
            contexts=tmp_path / "inputs",
            work=work,
            processor=processor,
        )["status"]
        == p.VERIFY_PASS
    )

    def veto(task):
        if task[2] == 1:
            raise ValueError(
                "native veto changed disposition; stop whole reference, no reselection"
            )
        return processor(task)

    failed = tmp_path / "failed"
    with pytest.raises(ValueError, match="native veto"):
        p.execute(
            "run", root=ROOT, contexts=tmp_path / "inputs", work=failed, processor=veto
        )
    failure = p.read_sealed(failed / "failure.json")
    assert failure["last_completed_index"] == 0
    assert failure["no_reselection"] is True
    assert not (failed / "summary.json").exists()
    assert (failed / "image_000000.npy").exists()
    assert not (failed / "controller.lock").exists()
    with pytest.raises(FileExistsError):
        p.execute(
            "run",
            root=ROOT,
            contexts=tmp_path / "inputs",
            work=failed,
            processor=processor,
        )


def test_output_cannot_pollute_retained_input_directory(tmp_path):
    with pytest.raises(ValueError, match="isolated from retained inputs"):
        p.execute("run", root=ROOT, contexts=tmp_path, work=tmp_path / "nested")
