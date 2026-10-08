"""Administrative worker entry-point regression tests; no scientific jobs."""

from types import SimpleNamespace
from pathlib import Path
import json
import sys

import pytest

from src.dante_workflow import cli


ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("command", ["plan", "run", "resume", "verify", "status"])
@pytest.mark.parametrize("explicit", [False, True])
def test_common_cli_forwards_worker_before_orchestrator_creation(
    monkeypatch, tmp_path, command, explicit
):
    calls = []
    marker = object()
    monkeypatch.setattr(
        cli.WorkflowOrchestrator,
        "from_spec",
        lambda **kwargs: calls.append(kwargs) or marker,
    )
    executable = str(tmp_path / "scientific environment" / "python")
    monkeypatch.setattr(cli.shutil, "which", lambda value: executable)
    argv = [command, "--repository-root", str(ROOT)]
    if explicit:
        argv += ["--worker-python", executable]
    args = cli._parser().parse_args(argv)
    assert args.worker_python == (executable if explicit else sys.executable)
    assert cli._orchestrator(args) is marker
    assert len(calls) == 1
    assert calls[0]["python_executable"] == executable
    assert not (tmp_path / "scientific environment").exists()


def test_worker_name_resolves_from_path_without_changing_venv_symlink(
    monkeypatch, tmp_path
):
    executable = str(tmp_path / "venv" / "bin" / "python")
    looked_up = []
    calls = []
    monkeypatch.setattr(
        cli.shutil, "which", lambda value: looked_up.append(value) or executable
    )
    monkeypatch.setattr(
        cli.WorkflowOrchestrator, "from_spec", lambda **kwargs: calls.append(kwargs)
    )
    args = cli._parser().parse_args(
        ["plan", "--repository-root", str(ROOT), "--worker-python", "science-python"]
    )
    cli._orchestrator(args)
    assert looked_up == ["science-python"]
    assert calls[0]["python_executable"] == executable


@pytest.mark.parametrize("worker", ["", "absent-science-python", "python -c exit()"])
def test_missing_worker_fails_without_fallback_or_state(
    monkeypatch, tmp_path, capsys, worker
):
    monkeypatch.setattr(cli.shutil, "which", lambda value: None)
    monkeypatch.setattr(
        cli.WorkflowOrchestrator,
        "from_spec",
        lambda **kwargs: pytest.fail("missing worker must not open a ledger"),
    )
    workflow = tmp_path / "workflow"
    assert (
        cli.main(
            [
                "run",
                "--repository-root",
                str(ROOT),
                "--workflow-root",
                str(workflow),
                "--worker-python",
                worker,
            ]
        )
        == 1
    )
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "WORKFLOW_ERROR"
    assert "worker Python is not executable" in payload["error"]
    assert not workflow.exists()


def test_worker_change_preserves_science_argv_but_changes_run_key(
    monkeypatch, tmp_path
):
    monkeypatch.setattr(
        cli.shutil, "which", lambda value: str(tmp_path / value / "bin" / "python")
    )
    workers = []
    for worker in ("first", "second"):
        args = cli._parser().parse_args(
            [
                "plan",
                "--repository-root",
                str(ROOT),
                "--workflow-root",
                str(tmp_path / "workflows"),
                "--raw-root",
                str(tmp_path / "raw"),
                "--cache-root",
                str(tmp_path / "cache"),
                "--worker-python",
                worker,
            ]
        )
        workers.append(cli._orchestrator(args))
    first, second = workers
    assert first.run_key != second.run_key
    assert first.spec == second.spec
    for stage in first.commands:
        for action in first.commands[stage]:
            before = first.commands[stage][action]
            after = second.commands[stage][action]
            assert before.argv[0] != after.argv[0]
            assert before.argv[1:] == after.argv[1:]
            assert before.scientific_config_digests == after.scientific_config_digests
    # Planning already persists administrative state in the legacy controller.
    # No worker lease or scientific attempt may be created by selecting Python.
    for orchestrator in workers:
        assert (orchestrator.run_dir / "run_contract.json").is_file()
        assert orchestrator.ledger.next_incomplete_stage() == "PREFLIGHT"
        assert not orchestrator.ledger.lease_path.exists()


@pytest.mark.parametrize(
    "status,stage,results",
    [
        ("WORKFLOW_EXECUTION_STOPPED", "ACQUIRE", []),
        ("WORKFLOW_EXECUTION_COMPLETE", "SCAN", [{"status": "FAILED"}]),
    ],
)
def test_report_command_does_not_render_incomplete_runs(
    monkeypatch, status, stage, results
):
    worker = SimpleNamespace(
        run_key="test-run",
        spec=SimpleNamespace(retained_only=False),
        ledger=SimpleNamespace(next_incomplete_stage=lambda: stage),
        execute=lambda **kw: {"status": status, "results": results},
    )
    monkeypatch.setattr(cli, "_orchestrator", lambda args: worker)
    monkeypatch.setattr(
        cli, "write_workflow_report", lambda obj: pytest.fail("incomplete report")
    )
    assert cli.main(["report"]) == (1 if results else 0)


def test_worker_refuses_run_key_changed_since_ui_display(monkeypatch, capsys):
    worker = SimpleNamespace(
        run_key="new-run",
        execute=lambda **kw: pytest.fail("changed run must not execute"),
    )
    monkeypatch.setattr(cli, "_orchestrator", lambda args: worker)
    assert cli.main(["report", "--expected-run-key", "displayed-run"]) == 1
    assert "requested run key differs" in capsys.readouterr().out


def test_adopt_verified_command_never_routes_to_execute(monkeypatch):
    calls = []
    worker = SimpleNamespace(
        run_key="test-run",
        adopt_verified_existing=lambda **kwargs: (
            calls.append(kwargs) or {"status": "WORKFLOW_ADOPTION", "results": []}
        ),
        execute=lambda **kwargs: pytest.fail("adoption must not execute science"),
    )
    monkeypatch.setattr(cli, "_orchestrator", lambda args: worker)

    assert cli.main(["adopt-verified", "--through-stage", "SCAN"]) == 0
    assert calls == [{"through_stage": "SCAN"}]
