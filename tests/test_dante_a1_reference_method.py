"""Synthetic native contexts only; no real raw, reference fit or stage launch."""

from copy import deepcopy
from dataclasses import replace
import hashlib
import json
from pathlib import Path

import numpy as np
import pytest

from src.dante_workflow import a1_reference_method as a1
from src.dante_workflow.schema import canonical_json_sha256


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def method():
    return a1.load_method(ROOT)


def seal(c):
    c.pop("contract_digest", None)
    c["contract_digest"] = canonical_json_sha256(c)
    return c


def synthetic_cohort(method, tmp_path, mutate=None):
    """Bind a synthetic ledger to test projection, not the real approved SHA."""
    rows = []
    for detector, count in method.parents["cohort"]["counts_by_detector"].items():
        for _ in range(count):
            i = len(rows)
            begin = 1000 + i * 64
            rows.append(
                {
                    "cohort_index": i,
                    "detector": detector,
                    "gps_start": begin,
                    "gps_end": begin + method.duration,
                    "clean_window_sha256": "old4k-hash-must-not-be-read",
                    "context_sources": ["old4k-must-not-be-read"],
                }
            )
    if mutate:
        mutate(rows)
    raw = "\n".join(json.dumps(row) for row in rows).encode()
    path = tmp_path / "fixture.jsonl"
    path.write_bytes(raw)
    parents = deepcopy(dict(method.parents))
    parents["cohort"]["ledger"]["sha256"] = hashlib.sha256(raw).hexdigest()
    bound = replace(method, parents=parents)
    return bound, path


@pytest.fixture
def bound(method, tmp_path):
    observed, path = synthetic_cohort(method, tmp_path)
    return observed, a1.project_cohort(observed, path)


def test_contract_retains_approved_values_and_defaults(method):
    assert method.rate == 16384
    assert method.duration == 32
    assert method.pad == 4
    assert method.parents["index"]["clustering"]["centroid_count"] == 1216
    assert method.parents["index"]["clustering"]["random_seed"] == 42
    assert all(value is False for value in method.contract["boundary"].values())
    legacy = json.loads((ROOT / "config/dante_workflow_runs_v1.json").read_text())
    o4b = next(row for row in legacy["runs"] if row["name"] == "O4b")
    assert o4b["method_contract"] is None
    assert o4b["workflow_contract"] is None
    assert (
        method.parents["allocation"]["execution"]["scientific_stage_launch_authorized"]
        is False
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("release", "O4a_4KHZ_R1"),
        ("scope", "PRODUCTION"),
        ("veto_policy", "diagnostic_only"),
        ("historical_lineage", "reuse_old_rgb"),
        ("boundary", {key: 0 for key in a1.BOUNDARY}),
    ],
)
def test_resigned_different_authority_rejected(method, tmp_path, field, value):
    c = deepcopy(dict(method.contract))
    c[field] = value
    path = tmp_path / "altered.json"
    path.write_text(json.dumps(seal(c)))
    with pytest.raises(a1.A1MethodError, match="authority|boundary"):
        a1.load_method(ROOT, contract_path=path)


def test_seal_tamper_rejected(method, tmp_path):
    c = deepcopy(dict(method.contract))
    c["release"] = "wrong"
    path = tmp_path / "altered.json"
    path.write_text(json.dumps(c))
    with pytest.raises(a1.A1MethodError, match="seal"):
        a1.load_method(ROOT, contract_path=path)


def test_source_hash_tamper_never_waived(method, tmp_path):
    c = deepcopy(dict(method.contract))
    c["references"]["preprocessor_source"]["sha256"] = "0" * 64
    path = tmp_path / "altered.json"
    path.write_text(json.dumps(seal(c)))
    with pytest.raises(a1.A1MethodError, match="source SHA"):
        a1.load_method(ROOT, contract_path=path)


def test_projection_retains_all_ordered_identities_not_old_hashes(bound):
    method, cohort = bound
    assert len(cohort) == method.parents["cohort"]["row_total"]
    assert [x.cohort_index for x in cohort] == list(range(len(cohort)))
    assert set(cohort[0].to_dict()) == {
        "cohort_index",
        "detector",
        "gps_start",
        "gps_end",
    }
    assert cohort[0].detector == "H1"


@pytest.mark.parametrize(
    "mutation",
    [
        lambda rows: rows[0].update(detector="V1"),
        lambda rows: rows[0].update(cohort_index=True),
        lambda rows: rows[0].update(cohort_index=1),
        lambda rows: rows[0].update(gps_start=True),
        lambda rows: rows[0].update(gps_end=1031),
        lambda rows: rows[0].update(gps_start=1000.00001, gps_end=1032.00001),
        lambda rows: rows[1].update(gps_start=1000, gps_end=1032),
        lambda rows: rows.pop(),
    ],
)
def test_malformed_projection_rejected(method, tmp_path, mutation):
    altered, path = synthetic_cohort(method, tmp_path, mutation)
    with pytest.raises(a1.A1MethodError, match="identity|identities"):
        a1.project_cohort(altered, path)


def test_ledger_tamper_not_reinterpreted(method, tmp_path):
    observed, path = synthetic_cohort(method, tmp_path)
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(a1.A1MethodError, match="ledger SHA"):
        a1.project_cohort(observed, path)


@pytest.mark.parametrize("field", ["method_digest", "ledger_sha256"])
def test_other_binding_rejected_before_science(bound, monkeypatch, field):
    method, cohort = bound
    other = replace(cohort, **{field: "0" * 64})
    monkeypatch.setattr(
        a1, "_runtime_primitives", lambda _: pytest.fail("science reached")
    )
    with pytest.raises(a1.A1MethodError, match="member"):
        a1.preprocess_context(
            series_fixture(method, cohort[0]),
            method=method,
            identity=cohort[0],
            cohort=other,
        )


def test_preprocessing_runtime_drift_rejected(method, monkeypatch):
    monkeypatch.setattr(a1, "version", lambda _: "wrong-version")
    with pytest.raises(a1.A1MethodError, match="package drift"):
        a1._runtime_primitives(method)


def test_loaded_preprocessing_defaults_drift_rejected(method, monkeypatch):
    from src.core import preprocessor

    monkeypatch.setitem(preprocessor._PREPROC, "f_high", 999)
    with pytest.raises(a1.A1MethodError, match="defaults differ"):
        a1._runtime_primitives(method)


def test_actual_frozen_veto_primitive_is_dispatched(method):
    from gwpy.timeseries import TimeSeries
    from src.pipeline_v3_multiscale.micro_mdc_multiscale import excess_power_veto

    _, primitive = a1._runtime_primitives(method)
    assert primitive is excess_power_veto
    # Synthetic impulse at the beginning gives an early positive exit; this
    # only exercises the inherited primitive, not real native-cohort disposition.
    values = np.random.default_rng(8).normal(size=method.rate * 2)
    values[: method.rate // 100] *= 1000
    assert (
        primitive(TimeSeries(values, sample_rate=method.rate), sample_rate=method.rate)
        is True
    )


def series_fixture(method, identity):
    from gwpy.timeseries import TimeSeries

    count = int(method.rate * (method.duration + 2 * method.pad))
    # Test-only seed; not a reference/population/scientific production constant.
    values = np.random.default_rng(7).normal(size=count)
    return TimeSeries(
        values, sample_rate=method.rate, t0=identity.gps_start - method.pad
    )


@pytest.mark.parametrize("invalid", ["rate", "short", "start", "nonfinite", "member"])
def test_invalid_context_rejected_before_science(bound, monkeypatch, invalid):
    method, cohort = bound
    identity = cohort[0]
    series = series_fixture(method, identity)
    if invalid == "rate":
        series.sample_rate = method.rate // 4
    elif invalid == "short":
        series = series[:-1]
    elif invalid == "start":
        series.t0 = identity.gps_start
    elif invalid == "nonfinite":
        series.value[1] = np.nan
    else:
        identity = replace(identity, detector="V1")
    monkeypatch.setattr(
        a1, "_runtime_primitives", lambda _: pytest.fail("science reached")
    )
    with pytest.raises(a1.A1MethodError, match="member|native context"):
        a1.preprocess_context(series, method=method, identity=identity, cohort=cohort)


def test_veto_stops_before_q_no_silent_drop(bound, monkeypatch):
    from src.core import preprocessor
    from src.pipeline_v3_multiscale import micro_mdc_multiscale as native_veto

    method, cohort = bound
    seen = []
    monkeypatch.setattr(
        native_veto,
        "excess_power_veto",
        lambda clean, sample_rate: seen.append((len(clean), sample_rate)) or True,
    )
    monkeypatch.setattr(
        preprocessor,
        "generate_qtransform",
        lambda *a, **k: pytest.fail("rendered vetoed member"),
    )
    with pytest.raises(a1.A1MethodError, match="stop whole reference"):
        a1.preprocess_context(
            series_fixture(method, cohort[0]),
            method=method,
            identity=cohort[0],
            cohort=cohort,
        )
    assert seen == [(int(method.rate * method.duration), method.rate)]


def test_native_rgb_exact_official_chain(bound, monkeypatch):
    from matplotlib import colormaps
    from src.core import preprocessor
    from src.pipeline_v3_multiscale import micro_mdc_multiscale as native_veto

    method, cohort = bound
    identity = cohort[0]
    series = series_fixture(method, identity)
    # This fixture qualifies preprocessing; it does not qualify real veto behavior.
    monkeypatch.setattr(
        native_veto, "excess_power_veto", lambda clean, sample_rate: False
    )
    image, receipt = a1.preprocess_context(
        series, method=method, identity=identity, cohort=cohort
    )
    whitened, _ = preprocessor.whiten_context(
        series, identity.gps_start, identity.gps_end, pad=method.pad
    )
    clean = preprocessor.extract_clean_subwindow(
        whitened, identity.gps_start, identity.gps_end
    )
    p = method.parents["preprocessing"]["preprocessing"]
    scalar = preprocessor.generate_qtransform(
        clean,
        qrange=tuple(p["qrange"]),
        frange=tuple(p["frange"]),
        output_size=tuple(p["output_size"]),
        cmap=p["colormap"],
    )
    expected = (colormaps[p["colormap"]](scalar)[:, :, :3] * 255).astype(np.uint8)
    assert np.array_equal(image, expected)
    assert image.dtype == np.uint8
    assert (
        receipt["raw_context_sha256"]
        == hashlib.sha256(series.value.tobytes()).hexdigest()
    )
    assert (
        receipt["clean_window_sha256"]
        == hashlib.sha256(clean.value.tobytes()).hexdigest()
    )
    assert receipt["raw_admission_verified"] is False
    assert receipt["sample_rate_hz"] == method.rate
    body = dict(receipt)
    assert body.pop("digest") == canonical_json_sha256(body)
