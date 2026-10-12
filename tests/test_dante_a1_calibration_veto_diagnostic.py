"""Veto-only same-chain replay fixtures; no scientific population promotion."""

from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from src.dante_workflow import a1_calibration_veto_diagnostic as d
from src.dante_workflow import a1_reference_method as original
from src.dante_workflow.calibration_recovery import read_sealed, sealed, write_json
from tests.test_dante_a1_reference_method import (
    bound as bound,
    method as method,
    series_fixture,
)
from tests.test_dante_a1_reference_preprocessing import InlinePool

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("rejected", [False, True])
def test_same_original_chain_and_no_q_score_or_gate(bound, monkeypatch, rejected):
    method, cohort = bound
    pre, real_veto = original._runtime_primitives(method)
    assert real_veto.__name__ == "excess_power_veto"
    calls = []

    def veto(clean, sample_rate):
        calls.append(sample_rate)
        return rejected

    monkeypatch.setattr(d, "_runtime_primitives", lambda _: (pre, veto))
    monkeypatch.setattr(original, "_runtime_primitives", lambda _: (pre, veto))
    identity = cohort[0]
    series = series_fixture(method, identity)
    receipt = d.measure_veto(series, method=method, identity=identity, cohort=cohort)
    assert receipt["veto_rejected"] is rejected
    assert all(v is False for v in receipt["boundary"].values())
    if rejected:
        with pytest.raises(original.A1MethodError, match="native veto"):
            original.preprocess_context(
                series, method=method, identity=identity, cohort=cohort
            )
    else:
        _, expected = original.preprocess_context(
            series, method=method, identity=identity, cohort=cohort
        )
        for key in ("raw_context_sha256", "clean_window_sha256"):
            assert receipt[key] == expected[key]
    assert calls == [method.rate, method.rate]
    monkeypatch.setattr(
        pre, "generate_qtransform", lambda *a, **k: pytest.fail("Q-transform reached")
    )
    assert (
        d.measure_veto(series, method=method, identity=identity, cohort=cohort)[
            "veto_rejected"
        ]
        is rejected
    )


@pytest.mark.parametrize("alter", ["rate", "length", "nonfinite", "dtype", "t0"])
def test_invalid_input_is_fatal_before_science(bound, monkeypatch, alter):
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
        d.measure_veto(series, method=method, identity=cohort[0], cohort=cohort)


def test_non_boolean_veto_fatal(bound, monkeypatch):
    method, cohort = bound
    pre, _ = original._runtime_primitives(method)
    monkeypatch.setattr(d, "_runtime_primitives", lambda _: (pre, lambda *a, **k: 1))
    with pytest.raises(ValueError, match="explicit boolean"):
        d.measure_veto(
            series_fixture(method, cohort[0]),
            method=method,
            identity=cohort[0],
            cohort=cohort,
        )


@pytest.fixture
def engine(tmp_path, monkeypatch):
    cohort = [
        SimpleNamespace(detector=x, to_dict=lambda i=i: {"cohort_index": i})
        for i, x in enumerate(("H1", "L1"))
    ]
    job = {"operational": {"workers": 2}}
    binding = {"identities": 2, "counts_by_detector": {"H1": 1, "L1": 1}}
    manifest = sealed({"identities": [x.to_dict() for x in cohort], "blocks": [0, 1]})
    state = (None, cohort, job, {"contexts": [{}, {}]}, binding, manifest)
    monkeypatch.setattr(d, "prepare", lambda *a: deepcopy(state))
    monkeypatch.setattr(d, "ProcessPoolExecutor", InlinePool)

    def processor(task):
        i = task[2]
        return sealed(
            {
                "measurement": {
                    "identity": cohort[i].to_dict(),
                    "scope": d.SCOPE,
                    "boundary": d.BOUNDARY,
                    "veto_rejected": i == 1,
                }
            }
        )

    return {
        "root": ROOT,
        "contexts": tmp_path / "source",
        "work": tmp_path / "diagnostic",
        "processor": processor,
    }


def test_all_members_exact_replay_no_images_or_promotions(engine):
    run = d.execute("run", **engine)
    verify = d.execute("verify", **engine)
    assert run["status"] == d.RUN_PASS and verify["status"] == d.VERIFY_PASS
    assert run["veto_rejected_by_detector"] == {"H1": 0, "L1": 1}
    assert len(list(engine["work"].glob("receipt_*.json"))) == 2
    assert not list(engine["work"].glob("*.npy"))
    assert not (engine["work"] / "controller.lock").exists()


@pytest.mark.parametrize(
    "change", ["veto", "identity", "promotion", "hash", "manifest", "count", "extra"]
)
def test_drift_fatal_never_verified(engine, change):
    d.execute("run", **engine)
    work = engine["work"]
    path = work / "receipt_000001.json"
    receipt = read_sealed(path)
    if change in {"veto", "identity", "promotion", "hash"}:
        receipt.pop("digest")
        measurement = receipt["measurement"]
        if change == "veto":
            measurement["veto_rejected"] = False
        elif change == "identity":
            measurement["identity"] = {"cohort_index": 0}
        elif change == "promotion":
            measurement["boundary"] = {**d.BOUNDARY, "calibration_verified": True}
        else:
            measurement["clean_window_sha256"] = "changed"
        write_json(path, sealed(receipt))
    elif change == "manifest":
        write_json(work / "population_manifest.json", sealed({"changed": True}))
    elif change == "count":
        body = read_sealed(work / "summary.json")
        body.pop("digest")
        body["veto_rejected_by_detector"]["L1"] = 0
        write_json(work / "summary.json", sealed(body))
    else:
        (work / "unexpected.tmp").touch()
    with pytest.raises(ValueError):
        d.execute("verify", **engine)
    assert not (work / "verification.json").exists()


def test_error_preserves_partial_attempt_no_resume(engine):
    processor = engine["processor"]

    def fail(task):
        if task[2] == 1:
            raise ValueError("technical failure not veto")
        return processor(task)

    engine["processor"] = fail
    with pytest.raises(ValueError):
        d.execute("run", **engine)
    assert (engine["work"] / "receipt_000000.json").exists()
    assert (engine["work"] / "failure.json").exists()
    assert not (engine["work"] / "summary.json").exists()
    with pytest.raises(FileExistsError):
        d.execute("run", **engine)


def test_failed_parent_and_full_population_admission(tmp_path, monkeypatch):
    job = read_sealed(ROOT / d.JOB)
    job["parent_preprocessing_job"] = {
        "path": str(ROOT / d.parent.JOB),
        "sha256": d.parent.sha(ROOT / d.parent.JOB),
    }
    binding = {
        "scope": d.parent.SCOPE,
        "identities": job["identities"],
        "counts_by_detector": job["counts_by_detector"],
    }
    failure = sealed(
        {
            **binding,
            "status": "FAILED_C1_NATIVE_PREPROCESSING",
            "stage": "run",
            "no_reselection": True,
            "error_type": "ValueError",
            "error": "native veto changed disposition",
        }
    )
    path = tmp_path / "failure.json"
    write_json(path, failure)
    job["failed_preprocessing_receipt"] = {
        "path": str(path),
        "sha256": d.parent.sha(path),
    }
    real_read = d.read_sealed
    monkeypatch.setattr(
        d, "read_sealed", lambda p: job if Path(p) == ROOT / d.JOB else real_read(p)
    )
    state = (
        None,
        range(job["identities"]),
        {"operational": job["operational"]},
        {},
        binding,
        {"digest": "manifest"},
    )
    monkeypatch.setattr(d.parent, "prepare", lambda *a, **k: state)
    assert d.prepare(ROOT, tmp_path / "contexts")[4]["identities"] == job["identities"]
    failure.pop("digest")
    failure["error"] = "unexplained numerical mismatch"
    write_json(path, sealed(failure))
    job["failed_preprocessing_receipt"]["sha256"] = d.parent.sha(path)
    with pytest.raises(ValueError, match="parent/population/failure"):
        d.prepare(ROOT, tmp_path / "contexts")


def test_real_spawn_geometry_failure_before_measurement(tmp_path):
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor
    from src.dante_workflow.a1_inputs import ledger_path

    method, _, calibration = d.parent.method_api.load(ROOT)
    cohort, _ = d.parent.method_api.project(method, calibration, ledger_path(method))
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
        "sha256": d.parent.sha(path),
        "values_sha256": d.hashlib.sha256(values.tobytes()).hexdigest(),
    }
    write_json(tmp_path / "receipt_000000.json", row)
    with ProcessPoolExecutor(max_workers=1, mp_context=mp.get_context("spawn")) as pool:
        with pytest.raises(ValueError, match="native context"):
            pool.submit(d.process_member, (str(ROOT), str(tmp_path), 0, row)).result(
                timeout=60
            )
