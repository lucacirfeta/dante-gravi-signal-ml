"""Verification-only recovery fixtures: never public strain or scores."""

from pathlib import Path
import shutil
from types import SimpleNamespace

import pytest

from src.dante_workflow import a1_calibration_inputs as base
from src.dante_workflow import a1_calibration_verify_inputs as verify
from src.dante_workflow import a1_inputs as cat
from src.dante_workflow.calibration_recovery import sealed, write_json, read_sealed
from src.dante_workflow.schema import load_workflow_spec
from src.dante_workflow.adapters import AdapterError, WorkflowPaths
from src.dante_workflow.verify_inputs_workflow import build_adapter
from tests.test_dante_a1_inputs import bundle as bundle
from tests.test_dante_a1_calibration_inputs import setup

ROOT = Path(__file__).resolve().parents[1]


def retained(bundle, tmp_path):
    args = setup(bundle, tmp_path)
    base.execute("run", **args)
    source = tmp_path / "retained"
    source.mkdir()
    shutil.move(args["work"], source / "contexts")
    shutil.move(args["catalogue"], source / "catalogue")
    summary = read_sealed(source / "contexts/summary.json")
    summary.pop("digest")
    summary.update(
        workflow_digest="original",
        job_digest="original-job",
        method_digest="method",
        ledger_sha256="ledger",
        reference_index_sha256="index",
        counts_by_detector={"H1": len(bundle[1])},
        adopted_contexts=1,
        new_contexts=len(bundle[1]) - 1,
    )
    write_json(source / "contexts/summary.json", sealed(summary))
    write_json(
        source / "contexts/failure.verify.json",
        {
            "type": "ValueError",
            "error": "partial body length mismatch",
            "automatic_retry": False,
        },
    )
    write_json(
        source / "contexts/progress.verify.json",
        {"completed": 1, "total": len(bundle[1]), "stage": "verify"},
    )
    pins = {
        str(p.relative_to(source)): cat._sha(p)
        for p in source.rglob("*")
        if p.is_file() and not p.name.startswith(("context_", "receipt_"))
    }
    job = dict(retained_root=str(source), retained_pins=pins, digest="fixture")
    summary = read_sealed(source / "contexts/summary.json")
    return dict(
        method=args["method"],
        cohort=args["cohort"],
        job=job,
        options=args["options"],
        spec=SimpleNamespace(contract_digest="new", scientific_configs={}),
        source=source,
        plan=read_sealed(source / "catalogue/plan.json"),
        summary=summary,
        report=tmp_path / "new-report",
        guard=lambda: None,
        results=args["results"],
    )


def test_all_full_fresh_exact_replay_source_immutable(bundle, tmp_path):
    args = retained(bundle, tmp_path)
    source = args["source"]
    before = {
        str(p.relative_to(source)): cat._sha(p)
        for p in source.rglob("*")
        if p.is_file()
    }
    indices = []
    original = args["results"]

    def results(tasks, workers):
        tasks = list(tasks)
        indices.extend(t[0]["cohort_index"] for t in tasks)
        yield from original(tasks, workers)

    args["results"] = results
    result = verify.execute(**args)
    assert result["status"] == base.VERIFY_PASS
    assert (
        result["run_command_executed"] is False
        and result["calibration_scoring_verified"] is False
    )
    assert indices == list(range(len(bundle[1])))
    assert before == {
        str(p.relative_to(source)): cat._sha(p)
        for p in source.rglob("*")
        if p.is_file()
    }
    assert read_sealed(args["report"] / "verification.json") == result
    assert not (args["report"] / "controller.lock").exists()


@pytest.mark.parametrize("change", ["metadata", "npy", "receipt", "extra", "symlink"])
def test_retained_corruption_refused_before_first_fetch(bundle, tmp_path, change):
    args = retained(bundle, tmp_path)
    p = args["source"] / "contexts"
    if change == "metadata":
        (p / "summary.json").write_text("{}")
    elif change == "npy":
        (p / "context_000000.npy").write_bytes(b"wrong")
    elif change == "receipt":
        (p / "receipt_000000.json").write_text("{}")
    elif change == "extra":
        (p / "extra.tmp").touch()
    else:
        (p / "link").symlink_to(p / "context_000000.npy")
    calls = []
    args["results"] = lambda *a: calls.append(True)
    with pytest.raises((ValueError, KeyError)):
        verify.execute(**args)
    assert not calls and not args["report"].exists()


@pytest.mark.parametrize("change", ["value", "range"])
def test_fresh_mismatch_new_failure_only_no_pass(bundle, tmp_path, change):
    args = retained(bundle, tmp_path)
    original = args["results"]

    def wrong(tasks, workers):
        for i, (values, ranges) in enumerate(original(tasks, workers)):
            if i == 0:
                if change == "value":
                    values = values.copy()
                    values[0] += 1
                else:
                    ranges = []
            yield values, ranges

    args["results"] = wrong
    with pytest.raises(ValueError):
        verify.execute(**args)
    assert (args["report"] / "failure.verify.json").exists()
    assert not (args["report"] / "verification.json").exists()
    assert not (args["report"] / "controller.lock").exists()


def test_report_namespace_refuses_old_or_existing(bundle, tmp_path):
    args = retained(bundle, tmp_path)
    args["report"] = args["source"] / "contexts"
    with pytest.raises(ValueError, match="namespace"):
        verify.execute(**args)


def test_acquisition_runtime_forbidden_before_prepare(tmp_path, monkeypatch):
    monkeypatch.setattr(
        verify, "prepare", lambda *a: pytest.fail("prepare must not run")
    )
    with pytest.raises(ValueError, match="acquisition forbidden"):
        verify.main(
            [
                "--stage",
                "run",
                "--repository-root",
                str(ROOT),
                "--raw-root",
                str(tmp_path),
                "--cache-root",
                str(tmp_path),
            ]
        )


def test_common_profile_adoption_and_no_other_stage(tmp_path):
    spec = load_workflow_spec(ROOT / verify.WORKFLOW, root=ROOT)
    adapter = build_adapter(spec)
    command = adapter.build_command(
        "INPUT_ACQUIRE", "verify", WorkflowPaths(ROOT, tmp_path, tmp_path)
    )
    assert "scripts/run_dante_a1_calibration_verify_inputs.py" in command.argv
    with pytest.raises(AdapterError):
        adapter.build_command(
            "CALIBRATE", "run", WorkflowPaths(ROOT, tmp_path, tmp_path)
        )


def test_router_restored_on_exception(monkeypatch):
    from src.dante_workflow import verify_inputs_workflow as router

    old = router.cli.build_adapter, router.orchestrator.build_adapter

    def fail(*a, **k):
        raise ValueError("fixture")

    monkeypatch.setattr(router.cli, "main", fail)
    with pytest.raises(ValueError):
        router.main([])
    assert old == (router.cli.build_adapter, router.orchestrator.build_adapter)


def test_retained_file_changed_during_replay_refused_at_final_guard(bundle, tmp_path):
    args = retained(bundle, tmp_path)
    original = args["results"]

    def changed(tasks, workers):
        yield from original(tasks, workers)
        (args["source"] / "contexts/context_000000.npy").write_bytes(b"changed")

    args["results"] = changed
    with pytest.raises(ValueError):
        verify.execute(**args)
    assert (args["report"] / "failure.verify.json").exists()
    assert not (args["report"] / "verification.json").exists()


def test_fresh_report_namespace_never_restarted(bundle, tmp_path):
    args = retained(bundle, tmp_path)
    verify.execute(**args)
    before = {p.name: cat._sha(p) for p in args["report"].iterdir()}
    with pytest.raises(ValueError, match="namespace"):
        verify.execute(**args)
    assert before == {p.name: cat._sha(p) for p in args["report"].iterdir()}
