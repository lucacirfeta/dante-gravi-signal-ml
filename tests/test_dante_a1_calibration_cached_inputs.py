"""New transport profile fixtures only; never science/calibration evidence."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.dante_workflow import a1_calibration_cached_inputs as fast
from src.dante_workflow import a1_calibration_inputs as base
from src.dante_workflow import a1_calibration_resume_inputs as copy_worker
from src.dante_workflow import a1_inputs as cat
from src.dante_workflow import a1_selective_inputs as native
from src.dante_workflow.adapters import AdapterError, WorkflowPaths
from src.dante_workflow.cached_inputs_workflow import build_adapter
from src.dante_workflow.cached_native_transport import CachedOpener, cached_results
from src.dante_workflow.schema import load_workflow_spec
from tests.test_dante_a1_inputs import bundle as bundle
from tests.test_dante_a1_calibration_resume_inputs import interrupted
from tests.test_dante_a1_selective_inputs import FixtureServer

ROOT = Path(__file__).resolve().parents[1]


def test_copy_missing_acquire_and_all_fresh_cold_cached_verify(bundle, tmp_path):
    args, seed = interrupted(bundle, tmp_path)
    calls, servers = [], []

    def results(tasks, workers):
        tasks = list(tasks)
        calls.append([t[0]["cohort_index"] for t in tasks])
        server = FixtureServer(bundle[-1])
        servers.append(server)
        opener = CachedOpener(tasks[0][4]["cache_bytes"], server)
        try:
            for task in tasks:
                opener.bind(task[1])
                yield native.read_context(task, opener=opener)
        finally:
            opener.close()

    args["results"] = results
    seed_work = Path(seed["root"]) / "contexts"
    before = {p.name: cat._sha(p) for p in seed_work.iterdir()}
    assert fast.execute("run", seed=seed, **args)["status"] == base.RUN_PASS
    assert calls[0] == list(range(seed["count"], len(bundle[1])))
    assert fast.execute("verify", seed=seed, **args)["status"] == base.VERIFY_PASS
    assert calls[1] == list(range(len(bundle[1])))
    assert len(servers) == 2 and servers[0] is not servers[1]
    assert all(server.calls for server in servers)
    assert before == {p.name: cat._sha(p) for p in seed_work.iterdir()}
    assert not (args["work"] / "controller.lock").exists()


def test_default_results_is_cached_without_changing_base(monkeypatch):
    def execute(stage, **args):
        assert stage == "verify" and args["results"] is cached_results
        return "delegated"

    monkeypatch.setattr(copy_worker, "execute", execute)
    assert fast.execute("verify") == "delegated"


def test_opt_in_common_profile_cannot_score_or_promote(tmp_path):
    spec = load_workflow_spec(ROOT / fast.WORKFLOW, root=ROOT)
    adapter = build_adapter(spec)
    paths = WorkflowPaths(ROOT, tmp_path / "raw", tmp_path / "cache")
    for action in ("run", "verify"):
        assert (
            "scripts/run_dante_a1_calibration_cached_inputs.py"
            in adapter.build_command("INPUT_ACQUIRE", action, paths).argv
        )
    for stage in ("CALIBRATE", "SCORE", "REFERENCE_INDEX"):
        with pytest.raises(AdapterError):
            adapter.build_command(stage, "run", paths)
    with pytest.raises(AdapterError):
        adapter.index_window_manifest_receipt(tmp_path)


@pytest.mark.parametrize(
    "change", ["cache_scope", "whole_file_md5_verified", "verification"]
)
def test_policy_drift_rejected_before_any_fetch(bundle, tmp_path, monkeypatch, change):
    args, seed = interrupted(bundle, tmp_path)
    parent = {"workflow_digest": "parent", "job_digest": "parent"}
    monkeypatch.setattr(
        base,
        "prepare",
        lambda root: (args["method"], args["cohort"], {}, args["options"], parent, []),
    )
    job = dict(
        scope=base.SCOPE,
        automatic_resume=False,
        mode="VALIDATED_COPY_CACHED_NATIVE_NEW_ATTEMPT",
        seed=seed,
        transport_policy={**fast.POLICY, change: "invalid"},
        catalogue_subdirectory="a1_calibration_cached_inputs_v1/catalogue",
        contexts_subdirectory="a1_calibration_cached_inputs_v1/contexts",
        digest="fixture",
    )
    monkeypatch.setattr(fast, "read_sealed", lambda path: job)
    monkeypatch.setattr(
        fast,
        "load_workflow_spec",
        lambda *a, **k: SimpleNamespace(
            adapter="a1_calibration_cached_inputs", contract_digest="fixture"
        ),
    )
    with pytest.raises(ValueError, match="authority/scope"):
        fast.prepare(ROOT)


def test_frozen_reader_and_science_sources_remain_exact():
    workflow = json.loads((ROOT / fast.WORKFLOW).read_text())
    for key in (
        "native_reader",
        "copy_worker",
        "input_worker",
        "method_worker",
        "method",
    ):
        pin = workflow["scientific_configs"][key]
        assert cat._sha(ROOT / pin["path"]) == pin["sha256"]


def test_bad_fresh_adopted_context_still_fails_whole_verifier(bundle, tmp_path):
    args, seed = interrupted(bundle, tmp_path)
    fast.execute("run", seed=seed, **args)
    original = args["results"]

    def wrong(tasks, workers):
        for i, (values, transport) in enumerate(original(tasks, workers)):
            if i == 0:
                values = values.copy()
                values[0] += 1
            yield values, transport

    args["results"] = wrong
    with pytest.raises(ValueError):
        fast.execute("verify", seed=seed, **args)
    assert (args["work"] / "failure.verify.json").exists()
    assert not (args["work"] / "verification.json").exists()


def test_router_restores_common_dispatch_even_on_error(monkeypatch):
    from src.dante_workflow import cached_inputs_workflow as router

    original = (router.cli.build_adapter, router.orchestrator.build_adapter)

    def failure(*args, **kwargs):
        assert router.cli.build_adapter is router.build_adapter
        assert router.orchestrator.build_adapter is router.build_adapter
        raise ValueError("fixture")

    monkeypatch.setattr(router.cli, "main", failure)
    with pytest.raises(ValueError, match="fixture"):
        router.main(["plan"])
    assert (router.cli.build_adapter, router.orchestrator.build_adapter) == original


def test_ordinary_dispatch_remains_historical(tmp_path):
    from src.dante_workflow.adapters import build_adapter as historical

    spec = load_workflow_spec(ROOT / copy_worker.WORKFLOW, root=ROOT)
    assert type(build_adapter(spec)) is type(historical(spec))
    fast_spec = load_workflow_spec(ROOT / fast.WORKFLOW, root=ROOT)
    with pytest.raises(AdapterError):
        historical(fast_spec)
