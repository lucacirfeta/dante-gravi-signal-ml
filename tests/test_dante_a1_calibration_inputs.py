"""Selective C1 fixtures; never read public strain or score science."""

from copy import deepcopy
import json
from pathlib import Path

import numpy as np
import pytest

from tests.test_dante_a1_inputs import bundle as bundle, make_catalogue, abundant
from tests.test_dante_a1_selective_inputs import FixtureServer, fixture_results
from src.dante_workflow import a1_calibration_inputs as c
from src.dante_workflow.adapters import build_adapter, WorkflowPaths, AdapterError
from src.dante_workflow.calibration_recovery import read_sealed, sealed, write_json
from src.dante_workflow.schema import load_workflow_spec

ROOT = Path(__file__).resolve().parents[1]


def setup(bundle, tmp_path):
    method, cohort, _, _, paths = bundle
    catalogue, _ = make_catalogue(bundle, tmp_path)
    work = tmp_path / "inputs"
    options = deepcopy(
        json.loads((ROOT / "config/dante_a1_selective_transport_v2.json").read_text())[
            "operational"
        ]
    )
    options["workers"] = 1
    args = dict(
        method=method,
        cohort=cohort,
        options=options,
        binding={"scope": c.SCOPE},
        catalogue=catalogue,
        work=work,
        guard=lambda: None,
        results=fixture_results(FixtureServer(paths)),
        disk_usage=abundant,
    )
    return args


def test_common_profile_only_inputs_and_pinned_new_authority(tmp_path):
    spec = load_workflow_spec(ROOT / c.WORKFLOW, root=ROOT)
    adapter = build_adapter(spec)
    paths = WorkflowPaths(ROOT, tmp_path / "raw", tmp_path / "work")
    assert tuple(s.name for s in spec.stages) == ("INPUT_ACQUIRE",)
    for stage in ("run", "verify"):
        command = adapter.build_command("INPUT_ACQUIRE", stage, paths)
        assert "scripts/run_dante_a1_calibration_inputs.py" in command.argv
        assert command.argv[command.argv.index("--stage") + 1] == stage
    with pytest.raises(AdapterError):
        adapter.build_command("CALIBRATE", "run", paths)
    with pytest.raises(AdapterError):
        adapter.index_window_manifest_receipt(tmp_path / "old")
    with pytest.raises(AdapterError):
        adapter.cohort_manifest_receipt_from_verifier({})


def test_full_exact_fresh_run_verify(bundle, tmp_path):
    args = setup(bundle, tmp_path)
    run = c.execute("run", **args)
    assert run["status"] == c.RUN_PASS
    result = c.execute("verify", **args)
    assert result["status"] == c.VERIFY_PASS
    assert result["all_contexts_exact_float64_fresh_replay"] is True
    assert len(list(args["work"].glob("context_*.npy"))) == len(bundle[1])
    assert not (args["work"] / "controller.lock").exists()
    assert read_sealed(args["work"] / "verification.json") == result


def test_no_run_resume_or_reselection(bundle, tmp_path):
    args = setup(bundle, tmp_path)
    c.execute("run", **args)
    with pytest.raises(FileExistsError):
        c.execute("run", **args)


@pytest.mark.parametrize(
    "extra",
    ["controller.lock", "failure.json", "x.partial", "x.tmp", "verification.json"],
)
def test_verifier_refuses_active_failed_incomplete_or_prior_verification(
    bundle, tmp_path, extra
):
    args = setup(bundle, tmp_path)
    c.execute("run", **args)
    (args["work"] / extra).touch()
    with pytest.raises(ValueError, match="evidence"):
        c.execute("verify", **args)


def test_one_numeric_mismatch_fails_entire_replay(bundle, tmp_path):
    args = setup(bundle, tmp_path)
    c.execute("run", **args)
    original = args["results"]

    def corrupt(tasks, workers):
        for values, ranges in original(tasks, workers):
            values = values.copy()
            values[0] += 1
            yield values, ranges

    args["results"] = corrupt
    with pytest.raises(ValueError, match="replay"):
        c.execute("verify", **args)
    assert (args["work"] / "failure.verify.json").exists()
    assert not (args["work"] / "verification.json").exists()


def test_stopped_acquire_preserves_prior_outputs_no_automatic_retry(bundle, tmp_path):
    args = setup(bundle, tmp_path)
    original = args["results"]

    def interrupted(tasks, workers):
        yield next(original(tasks, workers))
        raise RuntimeError("fixture transport failure")

    args["results"] = interrupted
    with pytest.raises(RuntimeError, match="transport"):
        c.execute("run", **args)
    assert len(list(args["work"].glob("context_*.npy"))) == 1
    assert not (args["work"] / "summary.json").exists()
    assert (
        json.loads((args["work"] / "failure.run.json").read_text())["automatic_retry"]
        is False
    )


def test_entire_DATA_context_required_before_GET(bundle, tmp_path):
    args = setup(bundle, tmp_path)
    data = json.loads((args["catalogue"] / "H1_data.json").read_text())
    data["segments"][0][0] += 1
    write_json(args["catalogue"] / "H1_data.json", data)
    # Even a re-sealed snapshot binding cannot admit incomplete DATA.
    plan = read_sealed(args["catalogue"] / "plan.json")
    plan.pop("digest")
    plan["snapshots"]["H1_data"]["snapshot_sha256"] = c.catalogue_api._sha(
        args["catalogue"] / "H1_data.json"
    )
    write_json(args["catalogue"] / "plan.json", sealed(plan))
    with pytest.raises(ValueError, match="DATA"):
        c.execute("run", **args)
    assert not args["work"].exists()


def test_insufficient_storage_no_strain_GET(bundle, tmp_path):
    args = setup(bundle, tmp_path)
    from types import SimpleNamespace

    args["disk_usage"] = lambda path: SimpleNamespace(free=0)
    with pytest.raises(ValueError, match="STORAGE"):
        c.execute("run", **args)
    assert not args["work"].exists()


@pytest.mark.parametrize("kind", ["shape", "dtype", "finite"])
def test_invalid_context_fails_without_partial_population(bundle, tmp_path, kind):
    args = setup(bundle, tmp_path)
    original = args["results"]

    def invalid(tasks, workers):
        for values, ranges in original(tasks, workers):
            if kind == "shape":
                values = values[:-1]
            elif kind == "dtype":
                values = values.astype(np.float32)
            else:
                values[0] = np.nan
            yield values, ranges

    args["results"] = invalid
    with pytest.raises(ValueError, match="context"):
        c.execute("run", **args)
    assert not (args["work"] / "summary.json").exists()
