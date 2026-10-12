"""Controlled-copy fixtures: no public strain, no calibration qualification."""

import json
import shutil

import numpy as np
import pytest

from tests.test_dante_a1_inputs import bundle as bundle
from tests.test_dante_a1_calibration_inputs import setup
from src.dante_workflow import a1_calibration_inputs as base
from src.dante_workflow import a1_calibration_resume_inputs as resume
from src.dante_workflow import a1_inputs as cat
from src.dante_workflow.calibration_recovery import write_json, read_sealed
from src.dante_workflow.schema import canonical_json_sha256, load_workflow_spec
from src.dante_workflow.adapters import build_adapter, WorkflowPaths, AdapterError
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def interrupted(bundle, tmp_path):
    args = setup(bundle, tmp_path)
    original = args["results"]

    def stop(tasks, workers):
        yield next(original(tasks, workers))
        raise KeyboardInterrupt

    args["results"] = stop
    with pytest.raises(KeyboardInterrupt):
        base.execute("run", **args)
    seed_root = tmp_path / "seed"
    seed_root.mkdir()
    shutil.move(args["catalogue"], seed_root / "catalogue")
    shutil.move(args["work"], seed_root / "contexts")
    receipt = json.loads((seed_root / "contexts/receipt_000000.json").read_text())
    inventory = [
        {
            "index": 0,
            "receipt_sha256": cat._sha(seed_root / "contexts/receipt_000000.json"),
            "npy_sha256": receipt["sha256"],
        }
    ]
    seed = {
        "root": str(seed_root.resolve()),
        "count": 1,
        "total": len(bundle[1]),
        "inventory_sha256": canonical_json_sha256(inventory),
        "pins": {
            name: cat._sha(seed_root / name)
            for name in (
                "catalogue/plan.json",
                "contexts/failure.run.json",
                "contexts/progress.run.json",
            )
        },
    }
    args["catalogue"] = tmp_path / "new_catalogue"
    shutil.copytree(seed_root / "catalogue", args["catalogue"])
    args["work"] = tmp_path / "new_contexts"
    args["results"] = original
    return args, seed


def test_only_missing_acquired_but_all_fresh_verified(bundle, tmp_path):
    args, seed = interrupted(bundle, tmp_path)
    calls = []
    original = args["results"]

    def counted(tasks, workers):
        calls.append([x[0]["cohort_index"] for x in tasks])
        return original(tasks, workers)

    args["results"] = counted
    before = {p.name: cat._sha(p) for p in (Path(seed["root"]) / "contexts").iterdir()}
    assert resume.execute("run", seed=seed, **args)["status"] == base.RUN_PASS
    assert calls == [list(range(1, len(bundle[1])))]
    assert cat._sha(args["work"] / "context_000000.npy") == before["context_000000.npy"]
    assert (args["work"] / "context_000000.npy").stat().st_ino != (
        Path(seed["root"]) / "contexts/context_000000.npy"
    ).stat().st_ino
    verified = resume.execute("verify", seed=seed, **args)
    assert verified["status"] == base.VERIFY_PASS
    assert calls[-1] == list(range(len(bundle[1])))
    assert before == {
        p.name: cat._sha(p) for p in (Path(seed["root"]) / "contexts").iterdir()
    }
    assert (
        read_sealed(args["catalogue"] / "adoption.json")["fresh_remote_verified"]
        is False
    )
    assert not (args["work"] / "controller.lock").exists()


@pytest.mark.parametrize(
    "extra",
    ["controller.lock", "verification.json", "x.partial", "x.tmp", "summary.json"],
)
def test_invalid_seed_rejected_before_fetch(bundle, tmp_path, extra):
    args, seed = interrupted(bundle, tmp_path)
    (Path(seed["root"]) / "contexts" / extra).touch()
    args["results"] = lambda *a: pytest.fail("no GET for bad seed")
    with pytest.raises(ValueError, match="evidence"):
        resume.execute("run", seed=seed, **args)
    assert not args["work"].exists()


@pytest.mark.parametrize(
    "change",
    [
        "array",
        "receipt",
        "progress",
        "failure",
        "inventory",
        "transport",
        "nan",
        "dtype",
    ],
)
def test_seed_integrity_no_waiver(bundle, tmp_path, change):
    args, seed = interrupted(bundle, tmp_path)
    work = Path(seed["root"]) / "contexts"
    if change in {"array", "nan", "dtype"}:
        values = np.load(work / "context_000000.npy")
        if change == "array":
            values[0] += 1
        elif change == "nan":
            values[0] = np.nan
        else:
            values = values.astype(np.float32)
        np.save(work / "context_000000.npy", values)
    elif change == "inventory":
        seed["inventory_sha256"] = "0" * 64
    elif change == "transport":
        receipt = json.loads((work / "receipt_000000.json").read_text())
        receipt["transport"][0]["frame"]["size_bytes"] += 1
        write_json(work / "receipt_000000.json", receipt)
    else:
        (
            work
            / f"{change if change in {'progress', 'failure'} else 'receipt_000000'}{'.run' if change in {'progress', 'failure'} else ''}.json"
        ).write_text("{}")
    args["results"] = lambda *a: pytest.fail("no GET for corrupt seed")
    with pytest.raises((ValueError, KeyError)):
        resume.execute("run", seed=seed, **args)


def test_bad_fresh_adopted_context_fails_entire_verifier(bundle, tmp_path):
    args, seed = interrupted(bundle, tmp_path)
    resume.execute("run", seed=seed, **args)
    original = args["results"]

    def mismatch(tasks, workers):
        for i, (values, ranges) in enumerate(original(tasks, workers)):
            if i == 0:
                values = values.copy()
                values[0] += 1
            yield values, ranges

    args["results"] = mismatch
    with pytest.raises(ValueError):
        resume.execute("verify", seed=seed, **args)
    assert (args["work"] / "failure.verify.json").exists()
    assert not (args["work"] / "verification.json").exists()


def test_no_in_place_restart_or_tampered_manifest(bundle, tmp_path):
    args, seed = interrupted(bundle, tmp_path)
    resume.execute("run", seed=seed, **args)
    with pytest.raises(ValueError, match="fresh attempt"):
        resume.execute("run", seed=seed, **args)
    manifest = read_sealed(args["catalogue"] / "adoption.json")
    manifest["fresh_remote_verified"] = True
    from src.dante_workflow.calibration_recovery import sealed

    manifest.pop("digest")
    write_json(args["catalogue"] / "adoption.json", sealed(manifest))
    with pytest.raises(ValueError, match="manifest"):
        resume.execute("verify", seed=seed, **args)


def test_common_opt_in_profile_only_inputs(tmp_path):
    spec = load_workflow_spec(ROOT / resume.WORKFLOW, root=ROOT)
    adapter = build_adapter(spec)
    paths = WorkflowPaths(ROOT, tmp_path / "raw", tmp_path / "cache")
    for action in ("run", "verify"):
        assert (
            "scripts/run_dante_a1_calibration_resume_inputs.py"
            in adapter.build_command("INPUT_ACQUIRE", action, paths).argv
        )
    with pytest.raises(AdapterError):
        adapter.build_command("CALIBRATE", "run", paths)
    with pytest.raises(AdapterError):
        adapter.index_window_manifest_receipt(tmp_path)


def test_consistent_source_mutation_after_precheck_is_rejected(bundle, tmp_path):
    args, seed = interrupted(bundle, tmp_path)
    checked = False
    work = Path(seed["root"]) / "contexts"

    def mutate():
        nonlocal checked
        if checked:
            return
        checked = True
        receipt = json.loads((work / "receipt_000000.json").read_text())
        receipt["transport"][0]["validators"] = ["changed", None]
        write_json(work / "receipt_000000.json", receipt)

    args["guard"] = mutate
    with pytest.raises(ValueError, match="receipt changed"):
        resume.execute("run", seed=seed, **args)
    assert (args["work"] / "failure.run.json").exists()


def test_wrong_identity_and_missing_prefix_rejected(bundle, tmp_path):
    args, seed = interrupted(bundle, tmp_path)
    work = Path(seed["root"]) / "contexts"
    receipt = json.loads((work / "receipt_000000.json").read_text())
    receipt["identity"]["detector"] = "V1"
    write_json(work / "receipt_000000.json", receipt)
    with pytest.raises(ValueError):
        resume.execute("run", seed=seed, **args)
    (work / "context_000000.npy").rename(work / "context_000001.npy")
    with pytest.raises(ValueError, match="membership"):
        resume.execute("run", seed=seed, **args)
