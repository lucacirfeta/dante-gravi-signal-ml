"""Synthetic raw transport/admission; never real science or population approval."""

from copy import deepcopy
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import shutil
from types import SimpleNamespace

import h5py
import numpy as np
import pytest

from src.dante_workflow import a1_inputs as a
from src.dante_workflow.a1_reference_method import A1Cohort, A1Identity, load_method
from src.dante_workflow.calibration_recovery import file_hashes, sealed

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def bundle(tmp_path):
    method = load_method(ROOT)
    parents = deepcopy(dict(method.parents))
    parents["cohort"]["counts_by_detector"] = {"H1": 1, "L1": 1}
    method = replace(method, parents=parents)
    cohort = A1Cohort(
        method.contract["contract_digest"],
        "fixture-identity-only",
        (A1Identity(0, "H1", 1000.0, 1032.0), A1Identity(1, "L1", 2000.0, 2032.0)),
    )
    snapshots = {
        "definition": {
            "shortName": method.contract["release"],
            "duration": 64,
            "npoints": 64 * method.rate,
        }
    }
    frames, checksums, paths = [], {}, {}
    for row in cohort:
        begin, end = int(row.gps_start - 8), int(row.gps_start + 56)
        name = f"{row.detector[0]}-{row.detector}_GWOSC_{method.contract['release']}-{begin}-64.hdf5"
        url = f"https://gwosc.org/archive/data/{method.contract['release']}/{begin}/{name}"
        path = tmp_path / name
        values = np.arange(64 * method.rate, dtype=np.float64) * 1e-24
        with h5py.File(path, "w") as stream:
            ds = stream.create_dataset("strain/Strain", data=values)
            ds.attrs["Xstart"], ds.attrs["Xspacing"] = begin, 1 / method.rate
            for key, value in {
                "Detector": row.detector,
                "GPSstart": begin,
                "Duration": 64,
            }.items():
                stream.create_dataset("meta/" + key, data=str(value).encode())
            stream.create_dataset("strain/GWOSCmeta", data=b"GWOSC-16KHZ_R1_STRAIN")
        checksums[name] = file_hashes(path)[1]
        paths[url] = path
        frames.append(
            {
                "format": "hdf5",
                "detector": row.detector,
                "sampling_rate": method.rate,
                "GPSstart": begin,
                "duration": end - begin,
                "url": url,
            }
        )
        start, finish = int(row.gps_start - method.pad), int(row.gps_end + method.pad)
        snapshots[row.detector + "_files"] = {
            "dataset": method.contract["release"],
            "GPSstart": start,
            "GPSend": finish,
            "strain": [frames[-1]],
        }
        snapshots[row.detector + "_data"] = {
            "dataset": "O4a",
            "id": row.detector + "_DATA",
            "start": start,
            "end": finish,
            "segments": [[start, finish]],
        }
    return method, cohort, snapshots, checksums, paths


def make_catalogue(bundle, tmp_path):
    method, cohort, snapshots, checksums, paths = bundle

    def fetch(url):
        if "/dataset/" in url:
            value = snapshots["definition"]
        else:
            detector = "H1" if "H1" in url else "L1"
            value = snapshots[detector + ("_files" if "/links/" in url else "_data")]
        return value, hashlib.sha256(json.dumps(value).encode()).hexdigest()

    raw = "\n".join(md5 + "  " + name for name, md5 in checksums.items()).encode()
    directory = tmp_path / "catalogue"
    plan = a.catalogue(
        method,
        cohort,
        directory,
        fetch=fetch,
        checksum_fetch=lambda _: (raw, checksums),
        head=lambda url: paths[url].stat().st_size,
    )
    return directory, plan


def abundant(_):
    return SimpleNamespace(free=10**15)


def transfer(paths):
    def copy(url, target):
        assert not target.exists()
        shutil.copyfile(paths[url], target)

    return copy


def test_catalogue_complete_fixed_order_no_raw(bundle, tmp_path):
    directory, plan = make_catalogue(bundle, tmp_path)
    verified = a.verify_catalogue(bundle[0], bundle[1], directory)
    assert verified == plan
    assert [row["cohort_index"] for row in plan["contexts"]] == [0, 1]
    assert plan["download_bytes"] == sum(
        path.stat().st_size for path in bundle[-1].values()
    )
    assert not list(directory.glob("*.hdf5"))
    assert plan["scientific_reference_verified"] is False


@pytest.mark.parametrize(
    "mutation,match",
    [
        (lambda s: s["H1_data"].update(segments=[]), "DATA"),
        (lambda s: s["H1_files"].update(strain=[]), "coverage"),
        (lambda s: s["H1_files"]["strain"][0].update(sampling_rate=4096), "rate"),
        (lambda s: s["definition"].update(shortName="O4b"), "dataset"),
        (
            lambda s: s["H1_files"]["strain"][0].update(
                url="https://example.org/raw.hdf5"
            ),
            "URL",
        ),
        (
            lambda s: s["H1_files"]["strain"].append(
                {**s["H1_files"]["strain"][0], "duration": 63}
            ),
            "ambiguous|checksum",
        ),
    ],
)
def test_no_reselection_on_metadata_mismatch(bundle, mutation, match):
    method, cohort, snapshots, checksums, _ = bundle
    mutation(snapshots)
    with pytest.raises(ValueError, match=match):
        a.inventory(method, cohort, snapshots, checksums)


def test_missing_official_checksum_refuses(bundle):
    method, cohort, snapshots, _, _ = bundle
    with pytest.raises(ValueError, match="checksum"):
        a.inventory(method, cohort, snapshots, {})


@pytest.mark.parametrize(
    "kind", ["snapshot", "source", "population", "length", "total", "method"]
)
def test_catalogue_tamper_refuses(bundle, tmp_path, kind):
    directory, plan = make_catalogue(bundle, tmp_path)
    if kind == "snapshot":
        (directory / "H1_data.json").write_text("{}")
    else:
        body = dict(plan)
        body.pop("digest")
        if kind == "source":
            body["source_pins"][a.SOURCES[0]] = "0" * 64
        elif kind == "population":
            body["contexts"].pop()
        elif kind == "length":
            body["frames"][0]["size_bytes"] = True
        elif kind == "total":
            body["download_bytes"] += 1
        else:
            body["method_digest"] = "altered"
        (directory / "plan.json").write_text(json.dumps(sealed(body)))
    with pytest.raises(ValueError):
        a.verify_catalogue(bundle[0], bundle[1], directory)


def test_shortage_blocks_before_directory_or_get(bundle, tmp_path):
    directory, plan = make_catalogue(bundle, tmp_path)
    raw, work = tmp_path / "raw", tmp_path / "work"
    status = a.capacity(plan, raw, work, disk_usage=lambda _: SimpleNamespace(free=1))
    assert status["status"] == "BLOCKED_STORAGE"
    with pytest.raises(ValueError, match="BLOCKED_STORAGE"):
        a.acquire(
            bundle[0],
            bundle[1],
            directory,
            raw,
            work,
            downloader=lambda *_: pytest.fail("no GET permitted"),
            disk_usage=lambda _: SimpleNamespace(free=1),
        )
    assert not raw.exists() and not work.exists()


def test_shared_device_capacity_sums_both_destinations(bundle, tmp_path):
    _, plan = make_catalogue(bundle, tmp_path)
    free = plan["download_bytes"] + a.DISK_HEADROOM
    assert (
        a.capacity(
            plan,
            tmp_path / "raw",
            tmp_path / "work",
            disk_usage=lambda _: SimpleNamespace(free=free),
        )["status"]
        == "BLOCKED_STORAGE"
    )


def test_complete_native_acquisition_and_read_only_verify(bundle, tmp_path):
    directory, _ = make_catalogue(bundle, tmp_path)
    method, cohort, _, _, paths = bundle
    raw, work = tmp_path / "raw", tmp_path / "work"
    summary = a.acquire(
        method,
        cohort,
        directory,
        raw,
        work,
        downloader=transfer(paths),
        disk_usage=abundant,
    )
    assert summary["status"] == "A1_RAW_COMPLETE_NOT_YET_VERIFIED"
    before = {p.name: a._sha(p) for p in work.iterdir()}
    result = a.verify_acquisition(method, cohort, directory, raw, work)
    assert result["status"] == "PASS_VERIFIED_A1_RAW_INPUTS_ONLY"
    assert result["scientific_reference_verified"] is False
    assert before == {p.name: a._sha(p) for p in work.iterdir()}
    assert np.load(work / "context_000000.npy").shape == (40 * method.rate,)
    with pytest.raises(FileExistsError):
        a.acquire(
            method,
            cohort,
            directory,
            raw,
            work,
            downloader=transfer(paths),
            disk_usage=abundant,
        )


def test_transfer_corruption_preserved_no_resume(bundle, tmp_path):
    directory, _ = make_catalogue(bundle, tmp_path)
    raw, work = tmp_path / "raw", tmp_path / "work"

    def corrupt(_, target):
        target.write_bytes(b"broken")

    with pytest.raises(ValueError, match="checksum"):
        a.acquire(
            bundle[0],
            bundle[1],
            directory,
            raw,
            work,
            downloader=corrupt,
            disk_usage=abundant,
        )
    assert list(raw.glob("*.partial"))
    assert (work / "failure.json").exists()
    assert not (work / "summary.json").exists()
    assert not (work / "controller.lock").exists()


@pytest.mark.parametrize("kind", ["raw", "context", "receipt", "extra", "lock"])
def test_retained_content_tamper_refuses(bundle, tmp_path, kind):
    directory, _ = make_catalogue(bundle, tmp_path)
    raw, work = tmp_path / "raw", tmp_path / "work"
    a.acquire(
        bundle[0],
        bundle[1],
        directory,
        raw,
        work,
        downloader=transfer(bundle[-1]),
        disk_usage=abundant,
    )
    if kind == "raw":
        next(raw.iterdir()).write_bytes(b"changed")
    elif kind == "context":
        (work / "context_000000.npy").write_bytes(b"changed")
    elif kind == "receipt":
        (work / "receipt_000000.json").write_text("{}")
    elif kind == "extra":
        (work / "context_extra.npy").write_bytes(b"extra")
    else:
        (work / "controller.lock").write_text("active")
    with pytest.raises(ValueError):
        a.verify_acquisition(bundle[0], bundle[1], directory, raw, work)


@pytest.mark.parametrize("kind", ["channel", "rate", "detector", "nonfinite"])
def test_native_container_wrong_content_refuses(bundle, tmp_path, kind):
    method, cohort, _, checksums, paths = bundle
    path = next(iter(paths.values()))
    with h5py.File(path, "r+") as stream:
        if kind == "channel":
            del stream["strain/GWOSCmeta"]
            stream.create_dataset("strain/GWOSCmeta", data=b"GWOSC-4KHZ_R1_STRAIN")
        elif kind == "rate":
            stream["strain/Strain"].attrs["Xspacing"] = 1 / 4096
        elif kind == "detector":
            del stream["meta/Detector"]
            stream.create_dataset("meta/Detector", data=b"L1")
        else:
            stream["strain/Strain"][8 * method.rate] = np.nan
    checksums[path.name] = file_hashes(path)[1]
    directory, _ = make_catalogue(bundle, tmp_path)
    with pytest.raises(ValueError, match="channel|grid|nonfinite"):
        a.acquire(
            method,
            cohort,
            directory,
            tmp_path / "raw",
            tmp_path / "work",
            downloader=transfer(paths),
            disk_usage=abundant,
        )


def test_ledger_path_only_approved_historical_descriptor(bundle):
    path = a.ledger_path(bundle[0])
    assert path.name == "native_cohort.jsonl"
    assert "a1_native_reference_v1" not in str(path)
