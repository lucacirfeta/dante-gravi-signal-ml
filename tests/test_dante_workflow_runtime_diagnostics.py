"""Common doctor boundaries; fixtures do not open real data, weights or indices."""

import json
from pathlib import Path
import subprocess

import pytest

from src.dante_workflow import cli, runtime_diagnostics as diagnostics


@pytest.fixture
def checkout(tmp_path):
    for name in diagnostics._CORE_MODULES:
        path = tmp_path / (name.replace(".", "/") + ".py")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# fixture only\n", encoding="utf-8")
    (tmp_path / "config.yaml").write_text("{}\n", encoding="utf-8")
    return tmp_path


def _observation(root):
    return {
        "imports": {
            name: {
                "status": "IMPORTED",
                "origin": str(root / (name.replace(".", "/") + ".py")),
            }
            for name in diagnostics._CORE_MODULES
        },
        "packages": {},
        "resources": {"cpu_count": 8, "torch": {"cuda_available": False}},
        "python": {"executable": "fixture-python"},
        "blockers": [],
    }


def _completed(root, *, observation=None):
    payload = _observation(root) if observation is None else observation
    return subprocess.CompletedProcess(
        [], 0, diagnostics._MARKER + json.dumps(payload) + "\n", ""
    )


def test_success_uses_isolated_worker_and_never_constructs_workflow(
    checkout, monkeypatch
):
    def probe(command, **kwargs):
        assert command[:3] == ["chosen-python", "-I", "-c"]
        assert command[3] == diagnostics._PROBE_CODE
        assert command[4] == str(checkout)
        assert Path(kwargs["cwd"]) != checkout
        assert Path(kwargs["env"]["MPLCONFIGDIR"]).is_relative_to(kwargs["cwd"])
        assert kwargs["timeout"] == 30
        assert kwargs["check"] is False
        return _completed(checkout)

    monkeypatch.setattr(diagnostics, "run_probe", probe)
    result = diagnostics.inspect_scientific_runtime(
        repository_root=checkout, worker_python="chosen-python"
    )
    assert result["status"] == "PASS_ENGINE_IMPORT_DIAGNOSTIC_ONLY"
    assert result["scientific_execution_ready"] is False
    assert result["worker_exit_code"] == 0
    assert len(result["source_sha256"]) == len(diagnostics._CORE_MODULES)
    assert not (checkout / "output").exists()


def test_missing_source_does_not_launch_worker(checkout, monkeypatch):
    name = diagnostics._CORE_MODULES[0]
    (checkout / (name.replace(".", "/") + ".py")).unlink()
    monkeypatch.setattr(
        diagnostics, "run_probe", lambda *a, **kw: pytest.fail("launch")
    )
    result = diagnostics.inspect_scientific_runtime(repository_root=checkout)
    assert result["blockers"] == [f"MISSING_CORE_SOURCE:{name}"]


def test_missing_config_does_not_launch_worker(checkout, monkeypatch):
    (checkout / "config.yaml").unlink()
    monkeypatch.setattr(
        diagnostics, "run_probe", lambda *a, **kw: pytest.fail("launch")
    )
    result = diagnostics.inspect_scientific_runtime(repository_root=checkout)
    assert result["blockers"] == ["MISSING_CORE_CONFIG_YAML"]


@pytest.mark.parametrize("timeout", [0, -1, float("inf"), float("nan")])
def test_invalid_timeout(checkout, timeout):
    with pytest.raises(ValueError, match="positive and finite"):
        diagnostics.inspect_scientific_runtime(
            repository_root=checkout, timeout_seconds=timeout
        )


@pytest.mark.parametrize(
    "error,blocker",
    [
        (FileNotFoundError("python absent"), "WORKER_PYTHON_LAUNCH_FAILED"),
        (subprocess.TimeoutExpired("python", 30), "RUNTIME_PROBE_TIMEOUT"),
    ],
)
def test_failed_launch_or_timeout_is_actionable(checkout, monkeypatch, error, blocker):
    def probe(*args, **kwargs):
        raise error

    monkeypatch.setattr(diagnostics, "run_probe", probe)
    result = diagnostics.inspect_scientific_runtime(repository_root=checkout)
    assert result["status"] == "BLOCKED_ENGINE_IMPORT_DIAGNOSTIC"
    assert result["blockers"] == [blocker]
    assert "worker_exit_code" not in result


@pytest.mark.parametrize(
    "code,stdout",
    [
        (1, ""),
        (0, "no observation"),
        (0, diagnostics._MARKER + "{}\n" + diagnostics._MARKER + "{}\n"),
    ],
)
def test_crashed_or_missing_worker_record(checkout, monkeypatch, code, stdout):
    monkeypatch.setattr(
        diagnostics,
        "run_probe",
        lambda *a, **kw: subprocess.CompletedProcess([], code, stdout, "stderr"),
    )
    result = diagnostics.inspect_scientific_runtime(repository_root=checkout)
    assert result["blockers"] == ["RUNTIME_PROBE_FAILED"]
    assert result["worker_exit_code"] == code
    assert result["worker_stderr"] == "stderr"


@pytest.mark.parametrize("payload", ["not-json", "[]", "{}"])
def test_invalid_worker_record(checkout, monkeypatch, payload):
    monkeypatch.setattr(
        diagnostics,
        "run_probe",
        lambda *a, **kw: subprocess.CompletedProcess(
            [], 0, diagnostics._MARKER + payload, ""
        ),
    )
    result = diagnostics.inspect_scientific_runtime(repository_root=checkout)
    assert result["blockers"] == ["INVALID_RUNTIME_PROBE_OUTPUT"]


def test_wrong_core_origin_cannot_report_import_pass(checkout, monkeypatch):
    observation = _observation(checkout)
    observation["imports"][diagnostics._CORE_MODULES[0]]["origin"] = (
        "/elsewhere/source.py"
    )
    monkeypatch.setattr(
        diagnostics,
        "run_probe",
        lambda *a, **kw: _completed(checkout, observation=observation),
    )
    result = diagnostics.inspect_scientific_runtime(repository_root=checkout)
    assert result["blockers"] == ["INVALID_RUNTIME_PROBE_OUTPUT"]


def test_missing_dependency_report_is_not_numerical_failure(checkout, monkeypatch):
    name = diagnostics._CORE_MODULES[0]
    observation = _observation(checkout)
    observation["imports"][name] = {
        "status": "FAILED",
        "error_type": "ModuleNotFoundError",
        "error": "No module named gwpy",
    }
    observation["blockers"] = [f"IMPORT_FAILED:{name}"]
    monkeypatch.setattr(
        diagnostics,
        "run_probe",
        lambda *a, **kw: _completed(checkout, observation=observation),
    )
    result = diagnostics.inspect_scientific_runtime(repository_root=checkout)
    assert result["blockers"] == [f"IMPORT_FAILED:{name}"]
    assert result["status"] == "BLOCKED_ENGINE_IMPORT_DIAGNOSTIC"
    assert result["observation"]["imports"][name]["error_type"] == "ModuleNotFoundError"


def test_failed_import_without_blocker_rejected(checkout, monkeypatch):
    observation = _observation(checkout)
    observation["imports"][diagnostics._CORE_MODULES[0]] = {"status": "FAILED"}
    monkeypatch.setattr(
        diagnostics,
        "run_probe",
        lambda *a, **kw: _completed(checkout, observation=observation),
    )
    result = diagnostics.inspect_scientific_runtime(repository_root=checkout)
    assert result["blockers"] == ["INVALID_RUNTIME_PROBE_OUTPUT"]


def test_core_changes_during_probe_are_visible(checkout, monkeypatch):
    name = diagnostics._CORE_MODULES[0]

    def probe(*args, **kwargs):
        (checkout / (name.replace(".", "/") + ".py")).write_text(
            "# changed\n", encoding="utf-8"
        )
        return _completed(checkout)

    monkeypatch.setattr(diagnostics, "run_probe", probe)
    result = diagnostics.inspect_scientific_runtime(repository_root=checkout)
    assert result["blockers"] == [f"CORE_SOURCE_CHANGED_DURING_PROBE:{name}"]


@pytest.mark.parametrize("blocked", [False, True])
def test_common_cli_routes_doctor_without_orchestrator(
    checkout, monkeypatch, capsys, blocked
):
    monkeypatch.setattr(cli, "_orchestrator", lambda *a, **kw: pytest.fail("workflow"))
    observation = _observation(checkout)
    if blocked:
        observation["blockers"] = ["TORCH_RESOURCE_PROBE_FAILED"]
    monkeypatch.setattr(
        diagnostics,
        "run_probe",
        lambda *a, **kw: _completed(checkout, observation=observation),
    )
    assert cli.main(["doctor", "--repository-root", str(checkout)]) == (
        2 if blocked else 0
    )
    result = json.loads(capsys.readouterr().out)
    assert result["scientific_execution_ready"] is False


def test_probe_code_compiles_without_optional_imports():
    compile(diagnostics._PROBE_CODE, "<runtime-probe>", "exec")
