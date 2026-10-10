"""C1 authority/membership fixtures; no strain/scoring or bootstrap execution."""

from copy import deepcopy
from dataclasses import replace
import hashlib
import json
from pathlib import Path

import pytest

from src.dante_workflow import a1_calibration_method as c
from src.dante_workflow import a1_reference_method as a
from src.dante_workflow.calibration_recovery import sealed

ROOT = Path(__file__).resolve().parents[1]


def fixture(tmp_path, mutate=None):
    method, job, calibration = c.load(ROOT)
    calibration = deepcopy(calibration)
    calibration["population"]["run_bounds_gps"] = [0, 10000000]
    rows = []
    for d, count in method.parents["cohort"]["counts_by_detector"].items():
        for n in range(count):
            i = len(rows)
            rows.append(
                {
                    "calibration_index": i,
                    "row_number": n,
                    "detector": d,
                    "gps_start": 1000 + i * 64,
                    "gps_end": 1032 + i * 64,
                    "bootstrap_block_index": n
                    // calibration["population"]["temporal_block_length"],
                    "context_sources": ["historical raw NEVER opened"],
                    "expected_image_sha256": "historical image NEVER expected",
                    "identity_digest": f"identity-{i}",
                    "plan_priority_rank": 0,
                }
            )
    if mutate:
        mutate(rows)
    raw = b"\n".join(json.dumps(r).encode() for r in rows)
    ledger = tmp_path / "ledger.jsonl"
    ledger.write_bytes(raw)
    parents = deepcopy(dict(method.parents))
    parents["cohort"]["ledger"]["sha256"] = hashlib.sha256(raw).hexdigest()
    return replace(method, parents=parents), calibration, ledger


def test_C1_uses_new_authority_without_promoting_old_contract():
    method, job, calibration = c.load(ROOT)
    old = a.load_method(ROOT)
    assert old.contract["scope"] == "APPROVED_ISOLATED_A1_REFERENCE_ONLY"
    assert method.contract["scope"] == c.SCOPE
    assert method.rate == old.rate
    assert method.parents["cohort"]["row_total"] == sum(
        calibration["population"]["target_rows_by_detector"].values()
    )
    assert job["boundary"] == c.BOUNDARY
    assert (
        method.parents["allocation"]["execution"]["scientific_stage_launch_authorized"]
        is False
    )
    assert (
        calibration["future_threshold_contract"]["method"]
        == "non_overlapping_block_bootstrap_p99"
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("scope", "PRODUCTION"),
        ("approval", "draft_only"),
        ("release", "O4b_16KHZ_R1"),
        ("statistics", "new_estimator"),
        ("veto_policy", "skip_failed_rows"),
        ("historical_use", "old_scores"),
        ("input_policy", "reselect"),
        ("boundary", {k: 0 for k in c.BOUNDARY}),
    ],
)
def test_resigned_scientific_changes_rejected(tmp_path, field, value):
    job = deepcopy(c.load(ROOT)[1])
    job.pop("digest")
    job[field] = value
    path = tmp_path / "job.json"
    path.write_text(json.dumps(sealed(job)))
    with pytest.raises(ValueError, match="authority"):
        c.load(ROOT, contract_path=path)


def test_exact_projection_and_two_tail_rows(tmp_path):
    method, calibration, path = fixture(tmp_path)
    cohort, blocks = c.project(method, calibration, path)
    assert len(cohort) == method.parents["cohort"]["row_total"]
    assert [r.cohort_index for r in cohort] == list(range(len(cohort)))
    assert set(cohort[0].to_dict()) == {
        "cohort_index",
        "detector",
        "gps_start",
        "gps_end",
    }
    block_length = calibration["population"]["temporal_block_length"]
    for detector, count in method.parents["cohort"]["counts_by_detector"].items():
        rows = [r for r in blocks if r["detector"] == detector]
        assert rows[-1]["row_number"] == count - 1
        assert rows[-1]["bootstrap_block_index"] == count // block_length
        assert (
            count % block_length
            == method.parents["cohort"]["bootstrap_geometry"][
                "tail_rows_excluded_from_bootstrap_draw"
            ]
        )


@pytest.mark.parametrize(
    "field,value",
    [
        ("calibration_index", 1),
        ("calibration_index", False),
        ("row_number", 1),
        ("bootstrap_block_index", 1),
        ("bootstrap_block_index", False),
        ("detector", "V1"),
        ("gps_end", 1031),
        ("gps_start", float("nan")),
        ("score", 0.1),
    ],
)
def test_resealed_invalid_ledger_rejected(tmp_path, field, value):
    method, calibration, path = fixture(
        tmp_path, lambda rows: rows[0].update({field: value})
    )
    with pytest.raises(ValueError):
        c.project(method, calibration, path)


def test_block_gap_never_recomposed(tmp_path):
    def gap(rows):
        rows[1]["gps_start"] += 1
        rows[1]["gps_end"] += 1

    method, calibration, path = fixture(tmp_path, gap)
    with pytest.raises(ValueError, match="block"):
        c.project(method, calibration, path)


def test_changed_parent_pin_rejected(tmp_path):
    job = deepcopy(c.load(ROOT)[1])
    job.pop("digest")
    job["parents"]["scorer"]["sha256"] = "0" * 64
    path = tmp_path / "job.json"
    path.write_text(json.dumps(sealed(job)))
    with pytest.raises(ValueError, match="SHA"):
        c.load(ROOT, contract_path=path)


def test_ledger_hash_failure_not_bypassed(tmp_path):
    method, calibration, path = fixture(tmp_path)
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="SHA"):
        c.project(method, calibration, path)


def test_complete_context_firewall_cross_detector(tmp_path):
    method, calibration, path = fixture(tmp_path)
    cohort, _ = c.project(method, calibration, path)
    other = {
        "identities": [
            {
                "detector": "L1",
                "gps_start": cohort[0].gps_end + method.pad,
                "gps_end": cohort[0].gps_end + method.pad + method.duration,
            }
        ]
    }
    with pytest.raises(ValueError, match="overlap"):
        c.context_firewall(cohort, other, method.pad)
    other["identities"][0]["gps_start"] = cohort[0].gps_end + 2 * method.pad
    other["identities"][0]["gps_end"] = (
        other["identities"][0]["gps_start"] + method.duration
    )
    c.context_firewall(
        a.A1Cohort(cohort.method_digest, cohort.ledger_sha256, (cohort[0],)),
        other,
        method.pad,
    )
