"""C1 admission and full exact replay, without skips or score computation."""

import ast
from copy import deepcopy
import inspect
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from src.dante_workflow import a1_calibration_preprocessing as p
from src.dante_workflow import a1_reference_preprocessing as official
from src.dante_workflow import calibration_preprocessing_workflow as router
from src.dante_workflow.adapters import AdapterError, WorkflowPaths
from src.dante_workflow.calibration_recovery import read_sealed, sealed, write_json
from src.dante_workflow.schema import load_workflow_spec
from tests.test_dante_a1_reference_preprocessing import InlinePool

ROOT = Path(__file__).resolve().parents[1]


def pin(path):
    return {"path": str(path), "sha256": p.sha(path)}


@pytest.fixture
def terminal(tmp_path):
    source, report, attempt = (tmp_path / n for n in ("source", "report", "attempt"))
    (source / "contexts").mkdir(parents=True)
    report.mkdir()
    attempt.mkdir()
    summary = sealed({"status": p.inputs_api.RUN_PASS})
    write_json(source / "contexts/summary.json", summary)
    cohort = SimpleNamespace(ledger_sha256="a" * 64, method_digest="b" * 64)

    class Cohort(SimpleNamespace):
        def __len__(self):
            return 2

    cohort = Cohort(**vars(cohort))
    v = sealed(
        {
            "status": p.inputs_api.VERIFY_PASS,
            "identities": 2,
            "counts_by_detector": {"H1": 1, "L1": 1},
            "source_root": str(source),
            "source_summary_sha256": p.sha(source / "contexts/summary.json"),
            "ledger_sha256": cohort.ledger_sha256,
            "method_digest": cohort.method_digest,
            "retained_inventory_sha256": "c" * 64,
            "workflow_digest": "d" * 64,
            "calibration_scoring_verified": False,
            "run_command_executed": False,
            "all_contexts_exact_float64_fresh_replay": True,
            "independent_empty_remote_cache": True,
        }
    )
    write_json(report / "verification.json", v)
    write_json(report / "progress.verify.json", {"completed": 2, "total": 2})
    write_json(report / "local_integrity.json", {})
    for n in (
        "run.stdout.txt",
        "run.stderr.txt",
        "verify.stdout.txt",
        "verify.stderr.txt",
    ):
        write_json(attempt / n, v if n == "verify.stdout.txt" else {})
    r = {
        "status": "VERIFIED_STAGE_RECEIPT",
        "stage": "INPUT_ACQUIRE",
        "workflow_id": "dante-a1-calibration-verify-inputs-v1",
        "execution_mode": "ADOPTED_VERIFIED_EXISTING",
        "run_command_executed": False,
        "run_exit_status": None,
        "verify_exit_status": 0,
        "run_key": "e" * 64,
        "attempt_id": "f" * 32,
        "contract_digest": v["workflow_digest"],
        "verified_run_dir": str(report),
        "logs": {
            n: pin(attempt / n)
            for n in (
                "run.stdout.txt",
                "run.stderr.txt",
                "verify.stdout.txt",
                "verify.stderr.txt",
            )
        },
    }
    write_json(attempt / "verified_stage_receipt.json", r)
    job = {
        "input_verification": pin(report / "verification.json"),
        "input_receipt": pin(attempt / "verified_stage_receipt.json"),
        "input_run_key": r["run_key"],
        "input_attempt_id": r["attempt_id"],
        "counts_by_detector": v["counts_by_detector"],
        "retained_inventory_sha256": v["retained_inventory_sha256"],
    }
    return job, cohort, source, summary, v, r


def test_admits_verified_readonly_input_not_failed_attempt(terminal):
    job, cohort, source, summary, v, _ = terminal
    assert p.admit_terminal(job, cohort, source, summary) == v


@pytest.mark.parametrize(
    "field,value",
    [
        ("run_exit_status", 0),
        ("verify_exit_status", True),
        ("verify_exit_status", 1),
        ("execution_mode", "EXECUTED_AND_VERIFIED"),
        ("run_command_executed", True),
        ("run_key", "0" * 64),
        ("attempt_id", "0" * 32),
        ("stage", "REFERENCE_INDEX"),
        ("status", "FAILED"),
    ],
)
def test_rejects_terminal_receipt_drift(terminal, field, value):
    job, cohort, source, summary, _, r = terminal
    r[field] = value
    path = Path(job["input_receipt"]["path"])
    write_json(path, r)
    job["input_receipt"] = pin(path)
    with pytest.raises(ValueError, match="terminal adopted"):
        p.admit_terminal(job, cohort, source, summary)


@pytest.mark.parametrize(
    "extra", ["failure.verify.json", "controller.lock", "extra.tmp"]
)
def test_rejects_active_failed_extra_input_proof(terminal, extra):
    job, cohort, source, summary, _, _ = terminal
    write_json(Path(job["input_verification"]["path"]).parent / extra, {})
    with pytest.raises(ValueError, match="active/failed"):
        p.admit_terminal(job, cohort, source, summary)


def test_loaded_primitive_and_process_ast_same_except_C1_projection():
    assert p.preprocess_context is official.preprocess_context
    source = inspect.getsource(official.process_member).replace(
        "method = load_method(root)\n    cohort = project_cohort(method, ledger_path(method))",
        "method, _, calibration = method_api.load(root)\n    from .a1_inputs import ledger_path\n    cohort, _ = method_api.project(method, calibration, ledger_path(method))",
    )
    assert ast.dump(ast.parse(source)) == ast.dump(
        ast.parse(inspect.getsource(p.process_member))
    )


def state():
    cohort = [
        SimpleNamespace(to_dict=lambda i=i: {"cohort_index": i}) for i in range(2)
    ]
    method = SimpleNamespace(
        parents={"index": {"representation": {"image_shape": [2, 2, 3]}}}
    )
    job = {"operational": {"workers": 2}}
    summary = {"contexts": [{}, {}]}
    manifest = sealed({"identities": [x.to_dict() for x in cohort], "blocks": [0, 1]})
    binding = {"identities": 2, "population_manifest_digest": manifest["digest"]}
    return method, cohort, job, summary, binding, manifest


def clean(task):
    i = task[2]
    return np.full((2, 2, 3), i, np.uint8), sealed(
        {
            "scientific": {
                "identity": {"cohort_index": i},
                "veto_disposition": "PASS_CLEAN",
            }
        }
    )


def test_full_local_exact_replay_and_readonly_inputs(tmp_path, monkeypatch):
    s = state()
    monkeypatch.setattr(p, "prepare", lambda *a, **k: deepcopy(s))
    monkeypatch.setattr(p, "ProcessPoolExecutor", InlinePool)
    source, work = tmp_path / "inputs", tmp_path / "run"
    source.mkdir()
    before = list(source.iterdir())
    assert (
        p.execute("run", root=ROOT, contexts=source, work=work, processor=clean)[
            "status"
        ]
        == p.RUN_PASS
    )
    assert (
        p.execute("verify", root=ROOT, contexts=source, work=work, processor=clean)[
            "status"
        ]
        == p.VERIFY_PASS
    )
    assert list(source.iterdir()) == before
    assert read_sealed(work / "population_manifest.json") == s[5]
    assert not (work / "controller.lock").exists()


@pytest.mark.parametrize("change", ["veto", "identity", "pixel", "receipt", "manifest"])
def test_no_skip_and_exact_mismatch_blocks_whole_arm(tmp_path, monkeypatch, change):
    s = state()
    monkeypatch.setattr(p, "prepare", lambda *a, **k: deepcopy(s))
    monkeypatch.setattr(p, "ProcessPoolExecutor", InlinePool)
    source, work = tmp_path / "inputs", tmp_path / "run"
    source.mkdir()
    if change == "manifest":
        p.execute("run", root=ROOT, contexts=source, work=work, processor=clean)
        write_json(work / "population_manifest.json", sealed({"changed": True}))
        with pytest.raises(ValueError, match="manifest"):
            p.execute("verify", root=ROOT, contexts=source, work=work, processor=clean)
        return

    def altered(task):
        image, receipt = clean(task)
        if task[2] == 1:
            if change == "veto":
                raise ValueError("original veto rejects member")
            if change == "identity":
                receipt["scientific"]["identity"] = {"cohort_index": 0}
            elif change == "pixel":
                image[0, 0, 0] += 1
            else:
                receipt["scientific"]["extra"] = True
        return image, receipt

    action = "run" if change in {"veto", "identity"} else "verify"
    if action == "verify":
        p.execute("run", root=ROOT, contexts=source, work=work, processor=clean)
    with pytest.raises(ValueError):
        p.execute(action, root=ROOT, contexts=source, work=work, processor=altered)
    assert (work / "failure.json").is_file()
    assert not (work / "verification.json").exists()
    assert not (work / "controller.lock").exists()
    if action == "run":
        assert not (work / "summary.json").exists()


def test_profile_commands_cannot_score_download_or_promote(tmp_path):
    spec = load_workflow_spec(ROOT / p.WORKFLOW, root=ROOT)
    adapter = router.build_adapter(spec, python_executable="/explicit/python")
    paths = WorkflowPaths(ROOT, tmp_path / "contexts", tmp_path / "cache")
    for action in ("run", "verify"):
        assert adapter.build_command("CALIBRATION_PREPROCESS", action, paths).argv[
            :4
        ] == (
            "/explicit/python",
            "scripts/run_dante_a1_calibration_preprocessing.py",
            "--stage",
            action,
        )
    for stage in ("INPUT_ACQUIRE", "REFERENCE_INDEX", "NATIVE_CALIBRATION", "O4B"):
        with pytest.raises(AdapterError):
            adapter.build_command(stage, "run", paths)


def test_real_spawn_per_read_native_geometry_before_science(tmp_path):
    from concurrent.futures import ProcessPoolExecutor
    import multiprocessing as mp
    from src.dante_workflow.a1_inputs import ledger_path

    method, _, calibration = p.method_api.load(ROOT)
    cohort, _ = p.method_api.project(method, calibration, ledger_path(method))
    identity = cohort[0]
    values = np.zeros(3, np.float64)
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
        "values_sha256": p.hashlib.sha256(values.tobytes()).hexdigest(),
    }
    write_json(tmp_path / "receipt_000000.json", row)
    with ProcessPoolExecutor(max_workers=1, mp_context=mp.get_context("spawn")) as pool:
        with pytest.raises(ValueError, match="native values geometry"):
            pool.submit(p.process_member, (str(ROOT), str(tmp_path), 0, row)).result(
                timeout=60
            )
