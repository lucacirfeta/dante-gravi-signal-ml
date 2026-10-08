"""Metadata checks only; no scientific pipeline or network calls."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "transfer_metadata", ROOT / "scripts/check_dante_o4a_transfer_metadata.py"
)
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


@pytest.mark.parametrize(
    "intervals,expected",
    [
        ([(0, 5), (5, 10)], True),
        ([(0, 5), (6, 10)], False),
        ([(5, 10), (0, 5)], True),
        ([(0, 10)], True),
        ([(0, 5)], False),
        ([], False),
    ],
)
def test_exact_coverage(intervals, expected):
    assert module.covered(2, 8, intervals) is expected


def test_malformed_powershell_precedence_result_rejected():
    with pytest.raises(ValueError, match="two endpoints"):
        module.covered(1370439068, 1370439108, [(1370435584, 1370435584, 4096)])


def test_file_duration_is_added_to_start():
    payload = dict(
        dataset="example",
        GPSstart=2,
        GPSend=8,
        strain=[
            dict(
                format="hdf5",
                detector="H1",
                sampling_rate=16384,
                GPSstart=0,
                duration=10,
                url="https://gwosc.org/archive/data/example/file.hdf5",
            )
        ],
    )
    rows = module.file_rows(payload, "example", "H1", 2, 8, 16384)
    assert rows[0][:2] == (0, 10)


def test_wrong_rate_fails():
    payload = dict(
        dataset="example",
        GPSstart=2,
        GPSend=8,
        strain=[
            dict(
                format="hdf5",
                detector="H1",
                sampling_rate=4096,
            )
        ],
    )
    with pytest.raises(ValueError, match="rate"):
        module.file_rows(payload, "example", "H1", 2, 8, 16384)


def test_timeline_end_is_bound_not_duration():
    payload = dict(
        dataset="O4a", id="H1_DATA", start=100, end=120, segments=[[100, 120]]
    )
    assert module.data_rows(payload, "H1", 100, 120) == [[100, 120]]
    payload["end"] = 220
    with pytest.raises(ValueError, match="binding"):
        module.data_rows(payload, "H1", 100, 120)


@pytest.mark.parametrize(
    "url",
    [
        "https://gwosc.org/archive/data/example/file.hdf5",
        "https://evil.example/archive/dataset/O4a/json/",
        "http://gwosc.org/archive/dataset/O4a/json/",
    ],
)
def test_strain_or_external_fetch_forbidden(url):
    with pytest.raises(ValueError):
        module.check_metadata_url(url)
