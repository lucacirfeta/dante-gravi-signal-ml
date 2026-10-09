"""Explicit diagnostic authorization and same-primitive exact replay fixtures."""

from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from tests.test_dante_a1_reference_method import (
    bound as bound,
    method as method,
    series_fixture,
)
from tests.test_dante_a1_reference_preprocessing import InlinePool
from src.dante_workflow import a1_reference_method as original
from src.dante_workflow import a1_veto_diagnostic as d
from src.dante_workflow.adapters import AdapterError, WorkflowPaths, build_adapter
from src.dante_workflow.calibration_recovery import sealed
from src.dante_workflow.schema import load_workflow_spec

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("rejected", [False, True])
def test_same_primitives_pass_parity_or_nonblocking_rejection(
    bound, monkeypatch, rejected
):
    method, cohort = bound
    pre, real_veto = original._runtime_primitives(method)
    assert real_veto.__name__ == "excess_power_veto"
    calls = []

    def veto(clean, sample_rate):
        calls.append(sample_rate)
        return rejected

    monkeypatch.setattr(original, "_runtime_primitives", lambda _: (pre, veto))
    monkeypatch.setattr(d, "_runtime_primitives", lambda _: (pre, veto))
    identity = cohort[0]
    series = series_fixture(method, identity)
    image, receipt = d.diagnostic_image(series, method, identity, cohort)
    assert receipt["veto_rejected"] is rejected
    assert receipt["veto_nonblocking"] is True
    assert receipt["reference_verified"] is False
    assert image.dtype == np.uint8
    if rejected:
        with pytest.raises(original.A1MethodError, match="native veto"):
            original.preprocess_context(
                series, method=method, identity=identity, cohort=cohort
            )
    else:
        reference_image, reference_receipt = original.preprocess_context(
            series, method=method, identity=identity, cohort=cohort
        )
        np.testing.assert_array_equal(image, reference_image)
        for key in ("raw_context_sha256", "clean_window_sha256", "image_sha256"):
            assert receipt[key] == reference_receipt[key]
    assert calls == [method.rate, method.rate]


@pytest.mark.parametrize("alter", ["rate", "length", "nonfinite", "dtype", "t0"])
def test_invalid_native_before_primitive(bound, monkeypatch, alter):
    method, cohort = bound
    series = series_fixture(method, cohort[0])
    if alter == "rate":
        series.sample_rate = method.rate // 4
    elif alter == "length":
        series = series[:-1]
    elif alter == "nonfinite":
        series.value[0] = np.nan
    elif alter == "dtype":
        series = series.astype(np.float32)
    else:
        series.t0 = series.t0.value + 1
    monkeypatch.setattr(
        d, "_runtime_primitives", lambda _: pytest.fail("science reached")
    )
    with pytest.raises(ValueError, match="native context"):
        d.diagnostic_image(series, method, cohort[0], cohort)


def test_diagnostic_is_only_opt_in_graph_and_no_reference_promotion(tmp_path):
    spec = load_workflow_spec(ROOT / d.WORKFLOW, root=ROOT)
    adapter = build_adapter(spec, python_executable="/explicit/python")
    paths = WorkflowPaths(ROOT, tmp_path / "inputs", tmp_path / "outputs")
    for action in ("run", "verify"):
        command = adapter.build_command("VETO_DIAGNOSTIC", action, paths)
        assert command.argv[:4] == (
            "/explicit/python",
            "scripts/run_dante_a1_veto_diagnostic.py",
            "--stage",
            action,
        )
    for stage in ("REFERENCE_PREPROCESS", "INDEX", "NATIVE_CALIBRATION"):
        with pytest.raises(AdapterError):
            adapter.build_command(stage, "run", paths)
    with pytest.raises(AdapterError):
        adapter.index_window_manifest_receipt(tmp_path / "unused")


def test_real_spawn_rejects_invalid_native_before_diagnostic_science(tmp_path):
    import hashlib
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor
    from src.dante_workflow.calibration_recovery import write_json

    method = d.inputs.load_method(ROOT)
    cohort = d.inputs.project_cohort(method, d.inputs.ledger_path(method))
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
        "sha256": d.inputs.sha(path),
        "values_sha256": hashlib.sha256(values.tobytes()).hexdigest(),
    }
    write_json(tmp_path / "receipt_000000.json", row)
    with ProcessPoolExecutor(max_workers=1, mp_context=mp.get_context("spawn")) as pool:
        future = pool.submit(d.process_member, (str(ROOT), str(tmp_path), 0, row))
        with pytest.raises(ValueError, match="native context geometry"):
            future.result(timeout=45)


@pytest.fixture
def engine(tmp_path, monkeypatch):
    method = SimpleNamespace(
        parents={"index": {"representation": {"image_shape": [2, 2, 3]}}}
    )
    cohort = [SimpleNamespace(detector="H1"), SimpleNamespace(detector="L1")]
    job = {"operational": {"workers": 2}}
    summary = {"contexts": [{}, {}]}
    binding = {
        "identities": 2,
        "counts_by_detector": {"H1": 1, "L1": 1},
        "reference_verified": False,
    }
    monkeypatch.setattr(
        d, "prepare", lambda *args: (method, cohort, job, summary, deepcopy(binding))
    )
    monkeypatch.setattr(d, "ProcessPoolExecutor", InlinePool)

    def processor(task):
        i = task[2]
        return np.full((2, 2, 3), i, np.uint8), sealed(
            {
                "scientific": {
                    "veto_rejected": i == 1,
                    "veto_nonblocking": True,
                    "reference_verified": False,
                }
            }
        )

    work = tmp_path / "diagnostic"
    kwargs = {
        "root": ROOT,
        "contexts": tmp_path / "inputs",
        "work": work,
        "processor": processor,
    }
    return kwargs, work


def test_all_members_including_reject_written_and_verified(engine):
    kwargs, work = engine
    result = d.execute("run", **kwargs)
    assert result["status"] == d.RUN_PASS
    assert result["reference_verified"] is False
    assert result["veto_rejected_by_detector"] == {"H1": 0, "L1": 1}
    assert len(list(work.glob("image_*.npy"))) == 2
    assert d.execute("verify", **kwargs)["status"] == d.VERIFY_PASS
    assert not (work / "failure.json").exists()


@pytest.mark.parametrize("change", ["pixel", "veto", "promotion", "extra", "count"])
def test_changed_diagnostic_output_or_disposition_rejected(engine, change):
    from src.dante_workflow.calibration_recovery import read_sealed, write_json

    kwargs, work = engine
    d.execute("run", **kwargs)
    if change == "pixel":
        np.save(work / "image_000001.npy", np.zeros((2, 2, 3), np.uint8))
    elif change in {"veto", "promotion"}:
        receipt = read_sealed(work / "receipt_000001.json")
        receipt.pop("digest")
        receipt["scientific"][
            "veto_rejected" if change == "veto" else "reference_verified"
        ] = False if change == "veto" else True
        write_json(work / "receipt_000001.json", sealed(receipt))
    elif change == "count":
        summary = read_sealed(work / "summary.json")
        summary.pop("digest")
        summary["veto_rejected_by_detector"]["L1"] = 0
        write_json(work / "summary.json", sealed(summary))
    else:
        (work / "foreign.npy").touch()
    with pytest.raises(ValueError):
        d.execute("verify", **kwargs)
    assert not (work / "verification.json").exists()


def test_exception_preserves_failed_arm_without_resume(engine):
    kwargs, work = engine
    original_processor = kwargs["processor"]

    def failed(task):
        if task[2] == 1:
            raise ValueError("fixture scientific failure")
        return original_processor(task)

    kwargs["processor"] = failed
    with pytest.raises(ValueError):
        d.execute("run", **kwargs)
    assert (work / "image_000000.npy").exists()
    assert (work / "failure.json").exists()
    assert not (work / "summary.json").exists()
    assert not (work / "controller.lock").exists()
    with pytest.raises(FileExistsError):
        d.execute("run", **kwargs)
