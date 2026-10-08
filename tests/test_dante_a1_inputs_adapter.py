"""Common A1 command routing; no public network, raw or scientific run."""

from dataclasses import replace
import json
from pathlib import Path
import sys

import pytest

from src.dante_workflow import cli
from src.dante_workflow.adapters import AdapterError, WorkflowPaths, build_adapter
from src.dante_workflow.orchestrator import CommandResult, WorkflowOrchestrator
from src.dante_workflow.schema import load_workflow_spec

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/dante_workflow_a1_inputs_v1.json"


@pytest.fixture
def spec():
    return load_workflow_spec(CONFIG, root=ROOT)


def test_explicit_inputs_graph_leaves_defaults_and_o4b_blocked(spec):
    assert spec.topological_stage_names() == ("INPUT_CATALOG", "INPUT_ACQUIRE")
    assert spec.graph_profile.observing_run == "O4a"
    registry = json.loads((ROOT / "config/dante_workflow_runs_v1.json").read_text())
    for run in registry["runs"]:
        assert run["workflow_contract"] is None or run["workflow_contract"][
            "path"
        ] != str(CONFIG.relative_to(ROOT))
        if run["name"] == "O4b":
            assert run["method_contract"] is None and run["workflow_contract"] is None


@pytest.mark.parametrize(
    "stage,selector", [("INPUT_CATALOG", "catalogue"), ("INPUT_ACQUIRE", "acquire")]
)
@pytest.mark.parametrize("action", ["run", "verify"])
def test_path_only_command_matches_worker_contract(
    spec, tmp_path, stage, selector, action
):
    adapter = build_adapter(spec, python_executable="/science/bin/python")
    paths = WorkflowPaths(ROOT, tmp_path / "raw", tmp_path / "cache")
    command = adapter.build_command(stage, action, paths)
    assert command.argv[:4] == (
        "/science/bin/python",
        "scripts/run_dante_a1_inputs.py",
        "--stage",
        selector if action == "run" else "verify-" + selector,
    )
    assert "--sample-rate" not in command.argv
    assert "--threshold" not in command.argv
    assert command.scientific_config_digests == {
        k: v.sha256 for k, v in spec.scientific_configs.items()
    }


@pytest.mark.parametrize(
    "alter", ["run", "detectors", "population_stage", "binding", "dependency"]
)
def test_resigned_unsupported_profile_refused(spec, alter):
    if alter == "run":
        spec = replace(
            spec, graph_profile=replace(spec.graph_profile, observing_run="O4b")
        )
    elif alter == "detectors":
        spec = replace(
            spec, graph_profile=replace(spec.graph_profile, detectors=("V1",))
        )
    elif alter == "population_stage":
        spec = replace(
            spec, stages=(replace(spec.stages[0], name="INDEX"), spec.stages[1])
        )
    elif alter == "binding":
        refs = dict(spec.scientific_configs)
        refs["a1_method"] = replace(
            refs["a1_method"], path="config/dante_o4_transfer_allocation_v1.json"
        )
        spec = replace(spec, scientific_configs=refs)
    else:
        spec = replace(
            spec, stages=(spec.stages[0], replace(spec.stages[1], dependencies=()))
        )
    with pytest.raises(AdapterError):
        build_adapter(spec)


def test_no_legacy_cohort_or_index_adoption(spec, tmp_path):
    adapter = build_adapter(spec)
    with pytest.raises(AdapterError, match="index"):
        adapter.index_window_manifest_receipt(tmp_path / "old")
    with pytest.raises(AdapterError, match="historical"):
        adapter.cohort_manifest_receipt_from_verifier({})
    with pytest.raises(AdapterError, match="command"):
        adapter.build_command("SCAN", "run", WorkflowPaths(ROOT, tmp_path, tmp_path))


def test_common_orchestrator_runs_catalogue_only_then_stops(spec, tmp_path):
    calls = []

    def runner(command):
        calls.append((command.stage, command.action))
        return CommandResult(
            0,
            json.dumps(
                {"status": "FIXTURE_ONLY", "capacity": {"status": "BLOCKED_STORAGE"}}
            ),
            "",
        )

    orchestrator = WorkflowOrchestrator(
        spec=spec,
        adapter=build_adapter(spec),
        paths=WorkflowPaths(ROOT, tmp_path / "raw", tmp_path / "cache"),
        workflow_root=tmp_path / "workflow",
        runner=runner,
        source_identity={
            "git_head": "a" * 40,
            "tracked_worktree_diff_sha256": "b" * 64,
        },
    )
    result = orchestrator.execute(through_stage="INPUT_CATALOG")
    assert result["results"] == [{"stage": "INPUT_CATALOG", "status": "VERIFIED"}]
    assert calls == [("INPUT_CATALOG", "run"), ("INPUT_CATALOG", "verify")]
    assert orchestrator.ledger.stage_status("INPUT_ACQUIRE") == "PENDING"
    assert not orchestrator.ledger.lease_path.exists()
    assert not (tmp_path / "raw").exists()


def test_common_cli_plan_binds_science_interpreter_and_explicit_profile(
    tmp_path, capsys
):
    args = [
        "plan",
        "--repository-root",
        str(ROOT),
        "--config",
        str(CONFIG),
        "--worker-python",
        sys.executable,
        "--raw-root",
        str(tmp_path / "raw"),
        "--cache-root",
        str(tmp_path / "cache"),
        "--workflow-root",
        str(tmp_path / "workflow"),
    ]
    assert cli.main(args) == 0
    payload = json.loads(capsys.readouterr().out)
    assert [s["name"] for s in payload["stages"]] == ["INPUT_CATALOG", "INPUT_ACQUIRE"]
    orchestrator = cli._orchestrator(cli._parser().parse_args(args))
    for stage in payload["stages"]:
        command = orchestrator.commands[stage["name"]]["run"]
        assert command.argv[0] == sys.executable
        assert stage["run_command_digest"] == command.command_digest
    assert not (tmp_path / "raw").exists()


def test_input_readiness_does_not_claim_scientific_readiness(spec):
    from src.dante_workflow.input_preflight import inspect_input_binding

    result = inspect_input_binding(spec, build_adapter(spec), root=ROOT)
    assert result["status"] == "BLOCKED_INPUT_CONTRACT_BINDING"
    assert result["blockers"] == ["MISSING_AUDITED_INPUT_BINDING"]
