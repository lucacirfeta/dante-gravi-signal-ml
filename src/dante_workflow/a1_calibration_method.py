"""C1 native calibration authority and identity-only projection.

No downloads, model forward or score reads. Historical images/raw/scores are
never numerical expectations. The reference-only method contract is unchanged.
"""

from collections import Counter
from dataclasses import replace
import hashlib
import math
from pathlib import Path
from types import MappingProxyType

from .a1_reference_method import A1Cohort, A1Identity, load_method
from .a1_reference_preprocessing import pinned, strict_read
from .calibration_recovery import read_sealed
from .schema_v2 import strict_json_object

CONTRACT = "config/dante_a1_calibration_method_v1.json"
SCOPE = "APPROVED_ISOLATED_A1_NATIVE_CALIBRATION_C1_ONLY"
BOUNDARY = {
    "evaluation": False,
    "o4b": False,
    "virgo": False,
    "default_promotion": False,
    "general_fpr_claim": False,
    "automatic_resume": False,
}
PARENTS = {
    "reference_method": "config/dante_a1_reference_method_v1.json",
    "calibration": "config/dante_o4a_corrected_native_calibration_v2.json",
    "descriptor": "artifacts/dante_light/o4a_v1_parity/corrected_native_calibration_v2.json",
    "selected_index_job": "config/dante_a1_selected_index_v1.json",
    "scorer": "src/core/patch_scorer.py",
    "bootstrap": "src/pipeline_v2_production/background_calibration.py",
}


def checked_parent(root, ref):
    path = (Path(root) / ref["path"]).resolve()
    if not path.is_relative_to(Path(root).resolve()):
        raise ValueError("calibration parent escapes repository")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != ref["sha256"]:
        raise ValueError(f"calibration parent SHA mismatch: {ref['path']}")
    return raw


def load(root, *, contract_path=None):
    """C1 is an explicit new authority, not promotion of the reference job."""
    root = Path(root).resolve()
    job = read_sealed(contract_path or root / CONTRACT)
    if (
        job["schema_version"] != 1
        or job["scope"] != SCOPE
        or job["approval"] != "author_C1_procedi_2026_10_10"
        or job["release"] != "O4a_16KHZ_R1"
        or job["boundary"] != BOUNDARY
        or any(type(v) is not bool for v in job["boundary"].values())
        or job["input_policy"] != "fixed_all_identities_full_padded_DATA_no_reselection"
        or job["veto_policy"] != "original_veto_stops_entire_calibration"
        or job["historical_use"] != "identities_order_blocks_firewalls_only"
        or job["statistics"] != "inherit_C1_parent_exact_no_override"
        or set(job["parents"]) != set(PARENTS)
    ):
        raise ValueError("calibration C1 authority/scope mismatch")
    payloads = {}
    for name, relative in PARENTS.items():
        ref = job["parents"][name]
        if set(ref) != {"path", "sha256"} or ref["path"] != relative:
            raise ValueError("calibration parent path mismatch")
        raw = checked_parent(root, ref)
        if relative.endswith(".json"):
            payloads[name] = strict_json_object(raw.decode(), label=name)
    reference = load_method(root)
    c, descriptor = payloads["calibration"], payloads["descriptor"]
    allocation = reference.parents["allocation"]["approved_identity_sources"][
        "A1.calibration"
    ]
    if (
        job["parents"]["descriptor"]["sha256"] != allocation["descriptor_sha256"]
        or descriptor["ledger"]["sha256"] != allocation["ledger_sha256"]
        or descriptor["contract_digest"] != c["contract_digest"]
        or descriptor["counts_by_detector"] != c["gates"]["exact_rows_by_detector"]
        or descriptor["counts_by_detector"]
        != c["population"]["target_rows_by_detector"]
        or descriptor["row_total"] != sum(descriptor["counts_by_detector"].values())
        or reference.duration != c["population"]["window_duration_s"]
        or reference.pad != c["population"]["whitening_pad_s"]
    ):
        raise ValueError("calibration approved population/method mismatch")
    # Existing native primitives require these references; inherit them without
    # changing the old contract or claiming old reference scope permits scores.
    native_contract = {
        **job,
        "contract_digest": job["digest"],
        "references": dict(reference.contract["references"]),
    }
    native_parents = {**reference.parents, "cohort": descriptor}
    return (
        replace(
            reference,
            contract=MappingProxyType(native_contract),
            parents=MappingProxyType(native_parents),
        ),
        job,
        c,
    )


def project(method, calibration, ledger):
    """Exact historical global/local order and block membership; no old arrays."""
    raw = Path(ledger).read_bytes()
    descriptor = method.parents["cohort"]
    sha = hashlib.sha256(raw).hexdigest()
    if sha != descriptor["ledger"]["sha256"]:
        raise ValueError("calibration identity ledger SHA mismatch")
    population = calibration["population"]
    rows = [
        strict_json_object(line.decode(), label="calibration identity")
        for line in raw.splitlines()
    ]
    forbidden = set(calibration["scientific_boundary"]["forbidden_fields"])
    expected_fields = {
        "bootstrap_block_index",
        "calibration_index",
        "context_sources",
        "detector",
        "expected_image_sha256",
        "gps_end",
        "gps_start",
        "identity_digest",
        "plan_priority_rank",
        "row_number",
    }
    identities, blocks, local = [], [], Counter()
    previous, seen, detector_order = {}, set(), []
    length = population["temporal_block_length"]
    for i, row in enumerate(rows):
        d, a, b = row.get("detector"), row.get("gps_start"), row.get("gps_end")
        if (
            set(row) != expected_fields
            or forbidden & set(row)
            or d not in population["detectors"]
            or type(row["calibration_index"]) is not int
            or row["calibration_index"] != i
            or type(row["row_number"]) is not int
            or row["row_number"] != local[d]
            or type(row["bootstrap_block_index"]) is not int
            or row["bootstrap_block_index"] != local[d] // length
            or any(type(x) not in (int, float) or not math.isfinite(x) for x in (a, b))
            or b - a != method.duration
            or any(x * method.rate != int(x * method.rate) for x in (a, b))
            or a < population["run_bounds_gps"][0]
            or b > population["run_bounds_gps"][1]
            or (d, a) in seen
            or (d in previous and a <= previous[d])
        ):
            raise ValueError("calibration identity/order/geometry mismatch")
        if not detector_order or detector_order[-1] != d:
            detector_order.append(d)
        if local[d] % length and a - previous[d] != population["window_stride_s"]:
            raise ValueError("calibration temporal block is incomplete")
        seen.add((d, a))
        previous[d] = a
        local[d] += 1
        identities.append(A1Identity(i, d, float(a), float(b)))
        blocks.append(
            {
                "calibration_index": i,
                "row_number": row["row_number"],
                "detector": d,
                "bootstrap_block_index": row["bootstrap_block_index"],
                "identity_digest": row["identity_digest"],
            }
        )
    if (
        len(rows) != descriptor["row_total"]
        or dict(local) != descriptor["counts_by_detector"]
        or detector_order != population["detectors"]
    ):
        raise ValueError("calibration population cardinality/order mismatch")
    return A1Cohort(method.contract["contract_digest"], sha, tuple(identities)), blocks


def context_firewall(cohort, reference_manifest, pad):
    """Complete padded intervals, cross-detector: never weaken old guards."""
    reference = sorted(
        (r["gps_start"] - pad, r["gps_end"] + pad)
        for r in reference_manifest["identities"]
    )
    from bisect import bisect_left

    starts = [a for a, _ in reference]
    # All native reference durations are identical. Endpoints equal => disjoint.
    for identity in cohort:
        a, b = identity.gps_start - pad, identity.gps_end + pad
        j = bisect_left(starts, b)
        if j and reference[j - 1][1] > a:
            raise ValueError("calibration/reference complete-context overlap")


def admit_reference(job):
    """Bind terminal reference receipt, standalone logs and exact file hashes."""
    refs = job["reference"]
    paths = {name: pinned(ref) for name, ref in refs.items()}
    summary, verification = (read_sealed(paths[k]) for k in ("summary", "verification"))
    manifest = read_sealed(paths["manifest"])
    receipt = strict_read(paths["executed_receipt"])
    expected = {
        "status": "VERIFIED_STAGE_RECEIPT",
        "stage": "REFERENCE_INDEX",
        "workflow_id": "dante-a1-selected-native-index-v1",
        "execution_mode": "EXECUTED_AND_VERIFIED",
        "run_command_executed": True,
        "run_exit_status": 0,
        "verify_exit_status": 0,
        "run_key": job["reference_run_key"],
        "attempt_id": job["reference_attempt_id"],
        "contract_digest": summary["workflow_digest"],
    }
    if any(
        type(receipt.get(k)) is not type(v) or receipt.get(k) != v
        for k, v in expected.items()
    ):
        raise ValueError("calibration reference requires executed run/verify OS0")
    directory = paths["summary"].parent
    if any(paths[k].parent != directory for k in ("verification", "manifest", "index")):
        raise ValueError("calibration reference root mismatch")
    if (
        summary["status"] != "PASS_BUILT_A1_SELECTED_NATIVE_INDEX_ONLY"
        or verification["status"] != "PASS_VERIFIED_A1_SELECTED_NATIVE_INDEX_ONLY"
        or {k: v for k, v in summary.items() if k not in {"status", "digest"}}
        != {k: v for k, v in verification.items() if k not in {"status", "digest"}}
        or summary["identities"] != len(manifest["identities"])
        or summary["counts_by_detector"] != manifest["counts_by_detector"]
        or summary["population_manifest_digest"] != manifest["digest"]
        or summary["index_sha256"] != refs["index"]["sha256"]
        or any(v is not False for v in summary["boundary"].values())
    ):
        raise ValueError("calibration reference terminal binding mismatch")
    names = {
        "run.stdout.txt",
        "run.stderr.txt",
        "verify.stdout.txt",
        "verify.stderr.txt",
    }
    if set(receipt["logs"]) != names:
        raise ValueError("calibration reference log set mismatch")
    for name, ref in receipt["logs"].items():
        if pinned(ref) != paths["executed_receipt"].parent / name:
            raise ValueError("calibration reference log origin mismatch")
    if (
        strict_read(paths["executed_receipt"].parent / "run.stdout.txt") != summary
        or strict_read(paths["executed_receipt"].parent / "verify.stdout.txt")
        != verification
    ):
        raise ValueError("calibration reference standalone proof mismatch")
    from .a1_selected_index import inventory

    inventory(
        directory, [r["cohort_index"] for r in manifest["identities"]], verified=True
    )
    return summary, manifest
