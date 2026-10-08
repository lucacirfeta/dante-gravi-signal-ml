"""Approved native A1 foundation; not raw admission or an executable workflow.

Historical evidence supplies only membership. New native outputs cannot satisfy
old4k replay hashes. The frozen scientific primitives themselves stay unchanged.
"""

from collections import Counter
from dataclasses import dataclass
import hashlib
from importlib.metadata import version
import math
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

from .schema import canonical_json_sha256
from .schema_v2 import strict_json_object


METHOD_REL = Path("config/dante_a1_reference_method_v1.json")
BOUNDARY = {
    "default_promotion": False,
    "scoring": False,
    "thresholds_or_nulls": False,
    "o4b": False,
    "virgo": False,
    "automatic_resume": False,
}
REFERENCE_PATHS = {
    "preprocessing": "config/dante_cw_stage_a_v1.json",
    "index": "config/dante_o4a_corrected_native_index_v1.json",
    "protocol": "config/dante_o4a_corrected_protocol_v4.json",
    "allocation": "config/dante_o4_transfer_allocation_v1.json",
    "cohort": "artifacts/dante_light/o4a_v1_parity/corrected_native_cohort.json",
    "preprocessor_source": "src/core/preprocessor.py",
    "utils_source": "src/core/utils.py",
    "veto_source": "src/pipeline_v3_multiscale/micro_mdc_multiscale.py",
    "runtime_config": "config.yaml",
}


class A1MethodError(ValueError):
    """Refuse changed authority, population, context or scientific output."""


@dataclass(frozen=True)
class A1Identity:
    cohort_index: int
    detector: str
    gps_start: float
    gps_end: float

    def to_dict(self):
        return {
            "cohort_index": self.cohort_index,
            "detector": self.detector,
            "gps_start": self.gps_start,
            "gps_end": self.gps_end,
        }


@dataclass(frozen=True)
class A1Method:
    root: Path
    contract: Mapping
    parents: Mapping

    @property
    def rate(self):
        return self.parents["preprocessing"]["noise"]["sample_rate_hz"]

    @property
    def duration(self):
        return self.parents["index"]["preprocessing"]["analysis_duration_s"]

    @property
    def pad(self):
        return self.parents["index"]["preprocessing"]["whitening_pad_s"]


@dataclass(frozen=True)
class A1Cohort:
    """Projection bound to the approved ledger and this native method."""

    method_digest: str
    ledger_sha256: str
    identities: tuple[A1Identity, ...]

    def __len__(self):
        return len(self.identities)

    def __getitem__(self, index):
        return self.identities[index]

    def __iter__(self):
        return iter(self.identities)


def _hash(data):
    return hashlib.sha256(data).hexdigest()


def _pinned(root, ref):
    if not isinstance(ref, Mapping) or set(ref) != {"path", "sha256"}:
        raise A1MethodError("invalid method reference")
    path = (root / ref["path"]).resolve()
    if not path.is_relative_to(root):
        raise A1MethodError("method source escapes checkout")
    raw = path.read_bytes()
    if _hash(raw) != ref["sha256"]:
        raise A1MethodError(f"method source SHA mismatch: {ref['path']}")
    return raw


def load_method(root, *, contract_path=None):
    """Check approved authority and exact parameter/source bytes, no science."""
    root = Path(root).resolve()
    path = Path(contract_path) if contract_path else root / METHOD_REL
    c = strict_json_object(path.read_text(encoding="utf-8"), label="A1 method")
    body = dict(c)
    seal = body.pop("contract_digest", None)
    if seal != canonical_json_sha256(body):
        raise A1MethodError("A1 method seal mismatch")
    expected = {
        "schema_version": 1,
        "method_id": "dante-a1-native-reference-v1",
        "scope": "APPROVED_ISOLATED_A1_REFERENCE_ONLY",
        "approval": "author_procedi_after_3b67ace_M1_R1_veto_fail",
        "release": "O4a_16KHZ_R1",
        "input_policy": "fixed_approved_identities_full_padded_DATA_finite_native_grid_no_reselection",
        "veto_policy": "inherited_excess_power_true_stops_whole_reference",
        "historical_lineage": "identity_and_order_only_no_4k_hash_or_array_reuse",
        "boundary": BOUNDARY,
    }
    if set(body) != set(expected) | {"references"} or any(
        c.get(key) != value or type(c.get(key)) is not type(value)
        for key, value in expected.items()
    ):
        raise A1MethodError("A1 method authority/scope mismatch")
    if any(value is not False for value in c["boundary"].values()):
        raise A1MethodError("A1 method boundary must stay disabled")
    refs = c["references"]
    if not isinstance(refs, dict) or set(refs) != set(REFERENCE_PATHS):
        raise A1MethodError("incomplete method references")
    parents = {}
    for name, relative in REFERENCE_PATHS.items():
        if not isinstance(refs[name], dict) or refs[name].get("path") != relative:
            raise A1MethodError("unexpected method source path")
        raw = _pinned(root, refs[name])
        if relative.endswith(".json"):
            parents[name] = strict_json_object(raw.decode("utf-8"), label=name)
    p, idx, alloc = parents["preprocessing"], parents["index"], parents["allocation"]
    approved = alloc["approved_method_scope_not_qualification"]
    rep = idx["representation"]
    if (
        p["noise"]["sample_rate_hz"] != approved["sample_rate_hz"]
        or [p["preprocessing"]["f_low"], p["preprocessing"]["f_high"]]
        != approved["bandpass_hz"]
        or p["preprocessing"]["frange"] != approved["q_transform_frequency_range_hz"]
        or p["preprocessing"]["frange"] != rep["frequency_range_hz"]
        or p["preprocessing"]["qrange"] != rep["qrange"]
        or p["preprocessing"]["output_size"] != rep["image_shape"][:2]
        or p["preprocessing"]["colormap"] != rep["colormap"]
        or p["noise"]["analysis_seconds"] != idx["preprocessing"]["analysis_duration_s"]
        or p["noise"]["pad_seconds"] != idx["preprocessing"]["whitening_pad_s"]
        or p["noise"]["context_seconds"]
        != p["noise"]["analysis_seconds"] + 2 * p["noise"]["pad_seconds"]
    ):
        raise A1MethodError("inherited native method parameter mismatch")
    approved_cohort = alloc["approved_identity_sources"]["A1.reference"]
    cohort = parents["cohort"]
    if (
        refs["cohort"]["sha256"] != approved_cohort["descriptor_sha256"]
        or cohort["ledger"]["sha256"] != approved_cohort["ledger_sha256"]
        or cohort["counts_by_detector"] != idx["gates"]["exact_counts_by_detector"]
        or cohort["row_total"] != idx["gates"]["exact_cohort_rows"]
    ):
        raise A1MethodError("approved cohort binding mismatch")
    return A1Method(root, MappingProxyType(c), MappingProxyType(parents))


def project_cohort(method, ledger_path):
    """Return only immutable identities in historical order, never old arrays."""
    raw = Path(ledger_path).read_bytes()
    cohort = method.parents["cohort"]
    if _hash(raw) != cohort["ledger"]["sha256"]:
        raise A1MethodError("approved identity ledger SHA mismatch")
    identities = []
    for line in raw.splitlines():
        row = strict_json_object(line.decode("utf-8"), label="A1 identity row")
        index, detector = row.get("cohort_index"), row.get("detector")
        begin, end = row.get("gps_start"), row.get("gps_end")
        if (
            type(index) is not int
            or index != len(identities)
            or detector not in cohort["counts_by_detector"]
            or any(
                type(x) not in (int, float) or not math.isfinite(x)
                for x in (begin, end)
            )
            or end - begin != method.duration
            or any(x * method.rate != int(x * method.rate) for x in (begin, end))
        ):
            raise A1MethodError("invalid approved identity geometry/order")
        identities.append(A1Identity(index, detector, float(begin), float(end)))
    if (
        len(identities) != cohort["row_total"]
        or dict(Counter(x.detector for x in identities)) != cohort["counts_by_detector"]
        or len({(x.detector, x.gps_start) for x in identities}) != len(identities)
    ):
        raise A1MethodError("approved identity count/duplicates mismatch")
    return A1Cohort(method.contract["contract_digest"], _hash(raw), tuple(identities))


def _runtime_primitives(method):
    """Observe frozen packages and loaded origins before executing primitives."""
    from src.core import preprocessor, utils
    from src.pipeline_v3_multiscale import micro_mdc_multiscale as veto

    for module, key in (
        (preprocessor, "preprocessor_source"),
        (utils, "utils_source"),
        (veto, "veto_source"),
    ):
        ref = method.contract["references"][key]
        if Path(module.__file__).resolve() != (method.root / ref["path"]).resolve():
            raise A1MethodError("loaded scientific source origin mismatch")
        _pinned(method.root, ref)
    _pinned(method.root, method.contract["references"]["runtime_config"])
    p = method.parents["preprocessing"]
    for name in ("numpy", "scipy", "gwpy", "matplotlib", "astropy"):
        if version(name) != p["runtime_versions"][name]:
            raise A1MethodError(f"preprocessing package drift: {name}")
    for key in ("f_low", "f_high"):
        if preprocessor._PREPROC[key] != p["preprocessing"][key]:
            raise A1MethodError("loaded preprocessing defaults differ from method")
    return preprocessor, veto.excess_power_veto


def preprocess_context(series, *, method, identity, cohort):
    """Execute official native chain for a bound member; veto raises, no skip.

    Caller must separately admit DATA/release/file provenance. A returned image
    and its new byte hashes do not certify those external input conditions.
    """
    import numpy as np

    if (
        not isinstance(cohort, A1Cohort)
        or cohort.method_digest != method.contract["contract_digest"]
        or cohort.ledger_sha256 != method.parents["cohort"]["ledger"]["sha256"]
        or not isinstance(identity, A1Identity)
        or identity.cohort_index < 0
        or identity.cohort_index >= len(cohort)
        or cohort[identity.cohort_index] != identity
        or len(cohort) != method.parents["cohort"]["row_total"]
    ):
        raise A1MethodError("context is not a bound approved member")
    rate, start, end = method.rate, identity.gps_start, identity.gps_end
    raw = np.ascontiguousarray(series.value)
    if (
        float(series.sample_rate.value) != rate
        or float(series.t0.value) != start - method.pad
        or raw.ndim != 1
        or len(raw) != int(rate * (method.duration + 2 * method.pad))
        or not np.isfinite(raw).all()
    ):
        raise A1MethodError("incomplete/nonfinite/wrong-rate native context")
    preprocessor, veto = _runtime_primitives(method)
    whitened, padding = preprocessor.whiten_context(series, start, end, pad=method.pad)
    if (
        padding["left"]
        or padding["right"]
        or padding["effective_left"] != method.pad
        or padding["effective_right"] != method.pad
    ):
        raise A1MethodError("whitening lost complete padding")
    clean = preprocessor.extract_clean_subwindow(whitened, start, end)
    values = np.ascontiguousarray(clean.value)
    if (
        float(clean.sample_rate.value) != rate
        or float(clean.t0.value) != start
        or values.ndim != 1
        or len(values) != int(rate * method.duration)
        or not np.isfinite(values).all()
    ):
        raise A1MethodError("invalid native clean window")
    if veto(clean, sample_rate=rate):
        raise A1MethodError(
            "native veto changed disposition; stop whole reference, no reselection"
        )
    rep = method.parents["preprocessing"]["preprocessing"]
    scalar = preprocessor.generate_qtransform(
        clean,
        qrange=tuple(rep["qrange"]),
        frange=tuple(rep["frange"]),
        output_size=tuple(rep["output_size"]),
        cmap=rep["colormap"],
    )
    if scalar.shape != tuple(rep["output_size"]) or not np.isfinite(scalar).all():
        raise A1MethodError("invalid native Q image")
    from matplotlib import colormaps

    image = np.ascontiguousarray(
        (colormaps[rep["colormap"]](scalar)[:, :, :3] * 255).astype(np.uint8)
    )
    if image.shape != tuple(method.parents["index"]["representation"]["image_shape"]):
        raise A1MethodError("invalid native RGB geometry")
    receipt = {
        "scope": "NATIVE_PREPROCESSING_ONLY_NOT_RAW_ADMISSION_OR_VERIFIED_REFERENCE",
        "method_digest": method.contract["contract_digest"],
        "historical_identity_ledger_sha256": method.parents["cohort"]["ledger"][
            "sha256"
        ],
        "identity": identity.to_dict(),
        "sample_rate_hz": rate,
        "raw_context_sha256": _hash(raw.tobytes()),
        "raw_context_dtype": str(raw.dtype),
        "clean_window_sha256": _hash(values.tobytes()),
        "clean_window_dtype": str(values.dtype),
        "image_sha256": _hash(image.tobytes()),
        "veto_disposition": "PASS_CLEAN",
        "raw_admission_verified": False,
    }
    receipt["digest"] = canonical_json_sha256(receipt)
    return image, receipt
