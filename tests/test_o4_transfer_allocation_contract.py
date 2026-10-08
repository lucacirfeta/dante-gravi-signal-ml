"""Approved role bookkeeping only: no selection, strain or scientific execution."""

import hashlib
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CONTRACT_PATH = ROOT / "config/dante_o4_transfer_allocation_v1.json"


@pytest.fixture(scope="module")
def contract():
    return json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))


def test_planning_does_not_authorize_execution(contract):
    assert contract["scope"] == "APPROVED_PARTIAL_PLANNING_ONLY_NOT_EXECUTABLE"
    assert contract["scientific_execution_ready"] is False
    assert not any(contract["execution"].values())
    assert all(value is None for value in contract["pending"].values())
    assert (
        contract["approved_method_scope_not_qualification"][
            "complete_scientific_method_contract"
        ]
        is None
    )


@pytest.mark.parametrize("budget", ["reference", "calibration_and_evaluation"])
def test_parent_budget_pins(contract, budget):
    source = contract["budget_sources"][budget]
    assert (
        hashlib.sha256((ROOT / source["path"]).read_bytes()).hexdigest()
        == (source["sha256"])
    )
    parent = json.loads((ROOT / source["path"]).read_text(encoding="utf-8"))
    value = parent
    for field in source["field"].split("."):
        value = value[field]
    arms = contract["arms"]
    if budget == "reference":
        for arm in ("A1", "B"):
            assert arms[arm]["reference"]["target_by_detector"] == dict.fromkeys(
                contract["detectors"], value
            )
    else:
        for arm, role in (
            ("A1", "calibration"),
            ("A1", "evaluation"),
            ("A2", "calibration"),
            ("A2", "evaluation"),
        ):
            assert arms[arm][role]["target_by_detector"] == value
        assert source["application_to_new_roles_explicitly_approved"] is True
        assert source["historical_statistical_rules_automatically_adopted"] is False


@pytest.mark.parametrize("role", ["A1.reference", "A1.calibration"])
def test_identity_descriptor_binding_only(contract, role):
    source = contract["approved_identity_sources"][role]
    raw = (ROOT / source["descriptor"]).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == source["descriptor_sha256"]
    descriptor = json.loads(raw)
    assert source["ledger_sha256"] == descriptor["ledger"]["sha256"]
    arm, role_name = role.split(".")
    allocation = contract["arms"][arm][role_name]
    assert allocation["identity_source"] == role
    assert allocation["target_by_detector"] == descriptor["counts_by_detector"]


def test_reference_and_identity_sharing_are_distinct(contract):
    arms = contract["arms"]
    assert arms["A2"]["reference"]["byte_identical_index_from"] == "A1.reference"
    assert arms["B"]["calibration"]["same_identities_as"] == "A2.calibration"
    assert arms["B"]["evaluation"]["same_identities_as"] == "A2.evaluation"
    assert arms["B"]["calibration"]["own_scores_and_thresholds_required"] is True
    assert arms["A1"]["calibration"]["fresh_16k_scoring_required"] is True
    assert arms["A2"]["calibration"]["fresh_16k_scoring_required"] is True


def test_new_members_are_not_selected(contract):
    for arm, role in (
        ("A1", "evaluation"),
        ("A2", "calibration"),
        ("A2", "evaluation"),
        ("B", "reference"),
    ):
        assert contract["arms"][arm][role]["members"] is None
    boundaries = contract["boundaries"]
    assert boundaries["disjoint_reference_calibration_evaluation_required"] is True
    assert boundaries["complete_padded_context_firewall_required"] is True
    assert boundaries["new_selection_must_not_read_scores"] is True
    assert boundaries["historical_rgb_embedding_score_threshold_reuse_allowed"] is False
    assert boundaries["v1_included"] is False
    assert boundaries["v1_h1_l1_null_reuse_allowed"] is False


def test_partial_allocation_is_not_registered_as_active_method(contract):
    registry = (ROOT / "config/dante_workflow_runs_v1.json").read_text(encoding="utf-8")
    assert CONTRACT_PATH.name not in registry
    assert contract["arms"]["A1"]["evaluation"]["historical_exposure_must_be_reported"]
