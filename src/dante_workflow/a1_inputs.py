"""Isolated A1 native raw acquisition/admission; never preprocessing or scoring."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
from urllib.parse import urlsplit
from urllib.request import Request, build_opener

from .a1_reference_method import load_method, project_cohort
from .calibration_recovery import (
    download,
    file_hashes,
    official_checksums,
    read_sealed,
    samples_from_frames,
    sealed,
    write_json,
)
from .calibration_transport import _NoRedirect

# Operational headroom, not a scientific tolerance or population parameter.
DISK_HEADROOM = 10 * 1024**3
SOURCES = (
    "src/dante_workflow/a1_inputs.py",
    "scripts/run_dante_a1_inputs.py",
    "scripts/check_dante_o4a_transfer_metadata.py",
    "src/dante_workflow/calibration_recovery.py",
    "src/dante_workflow/calibration_transport.py",
)


def _sha(path):
    return file_hashes(path)[0]


def _sources(root):
    return {name: _sha(root / name) for name in SOURCES}


def ledger_path(method):
    """Translate the pinned historical identity location, not its old raw paths."""
    ref = method.parents["cohort"]["external_run"]
    value = ref["directory"] + "/" + ref["ledger_filename"]
    if os.name != "nt" and re.match(r"^[A-Za-z]:/", value):
        value = f"/mnt/{value[0].lower()}/{value[3:]}"
    return Path(value)


def _url(url, release):
    parsed = urlsplit(url)
    pattern = rf"/archive/data/{re.escape(release)}/[0-9]+/[HL]-[HL]1_GWOSC_{re.escape(release)}-[0-9]+-[0-9]+\.hdf5"
    if (
        parsed.scheme != "https"
        or parsed.netloc != "gwosc.org"
        or parsed.query
        or parsed.fragment
        or not re.fullmatch(pattern, parsed.path)
    ):
        raise ValueError("unexpected official A1 frame URL")
    return parsed.path.rsplit("/", 1)[-1]


def head_length(url):
    """Metadata only: reject redirects, missing/invalid lengths, no strain body."""
    with build_opener(_NoRedirect()).open(
        Request(url, method="HEAD"), timeout=40
    ) as response:
        length = response.headers.get("Content-Length", "")
        if response.status != 200 or not length.isdecimal() or int(length) <= 0:
            raise ValueError("positive complete Content-Length required")
        return int(length)


def inventory(method, cohort, snapshots, checksums):
    # Reuse the already tested frozen metadata selector, not new DQ selection.
    from scripts.check_dante_o4a_transfer_metadata import covered, data_rows, file_rows

    release, frames, contexts = method.contract["release"], {}, []
    definition = snapshots["definition"]
    if (
        definition["shortName"] != release
        or definition["npoints"] / definition["duration"] != method.rate
    ):
        raise ValueError("dataset/native rate mismatch")
    for detector in method.parents["cohort"]["counts_by_detector"]:
        members = [row for row in cohort if row.detector == detector]
        start = int(min(row.gps_start for row in members) - method.pad)
        end = int(max(row.gps_end for row in members) + method.pad)
        files = file_rows(
            snapshots[detector + "_files"], release, detector, start, end, method.rate
        )
        data = data_rows(snapshots[detector + "_data"], detector, start, end)
        for row in members:
            left, right = row.gps_start - method.pad, row.gps_end + method.pad
            if not covered(left, right, data):
                raise ValueError("approved full padded DATA coverage missing")
            selected = [(a, b, u) for a, b, u in files if a < right and b > left]
            cursor, urls = left, []
            for a, b, url in selected:
                if a > cursor or (urls and a < cursor):
                    raise ValueError("ambiguous or missing frame coverage")
                name = _url(url, release)
                expected_name = (
                    f"{detector[0]}-{detector}_GWOSC_{release}-{a}-{b - a}.hdf5"
                )
                if name != expected_name or name not in checksums:
                    raise ValueError("frame identity/official checksum missing")
                frames[url] = {
                    "url": url,
                    "filename": name,
                    "detector": detector,
                    "gps_start": a,
                    "gps_end": b,
                    "official_md5": checksums[name],
                }
                urls.append(url)
                cursor = b
            if cursor < right:
                raise ValueError("incomplete native file coverage")
            contexts.append(
                {
                    **row.to_dict(),
                    "context_start": left,
                    "context_end": right,
                    "files": urls,
                }
            )
    frames = sorted(frames.values(), key=lambda x: (x["detector"], x["gps_start"]))
    if len({row["filename"] for row in frames}) != len(frames):
        raise ValueError("duplicate archive destination")
    return frames, sorted(contexts, key=lambda x: x["cohort_index"])


def _checksum_snapshot(raw):
    from .calibration_raw_transport import checksum_map

    return checksum_map(raw)


def capacity(plan, raw_root, work_root, *, disk_usage=shutil.disk_usage):
    def free(path):
        path = Path(path).resolve()
        while not path.exists():
            path = path.parent
        return disk_usage(path).free

    raw_free, work_free = free(raw_root), free(work_root)
    raw_need, work_need = plan["download_bytes"], plan["context_storage_bytes"]

    # Conservative if both paths use the same device; no overcommit.
    def device(path):
        path = Path(path).resolve()
        while not path.exists():
            path = path.parent
        return path.stat().st_dev

    if device(raw_root) == device(work_root):
        enough = raw_free >= raw_need + work_need + DISK_HEADROOM
    else:
        enough = (
            raw_free >= raw_need + DISK_HEADROOM
            and work_free >= work_need + DISK_HEADROOM
        )
    return {
        "status": "CAPACITY_AVAILABLE" if enough else "BLOCKED_STORAGE",
        "raw_free_bytes": raw_free,
        "work_free_bytes": work_free,
        "raw_required_bytes": raw_need,
        "work_required_bytes": work_need,
        "operational_headroom_bytes": DISK_HEADROOM,
    }


def catalogue(
    method,
    cohort,
    directory,
    *,
    fetch=None,
    checksum_fetch=official_checksums,
    head=head_length,
):
    from scripts.check_dante_o4a_transfer_metadata import fetch_metadata

    fetch = fetch or fetch_metadata
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    release = method.contract["release"]
    urls = {"definition": f"https://gwosc.org/archive/dataset/{release}/json/"}
    for detector in method.parents["cohort"]["counts_by_detector"]:
        members = [row for row in cohort if row.detector == detector]
        start = int(min(row.gps_start for row in members) - method.pad)
        end = int(max(row.gps_end for row in members) + method.pad)
        urls[detector + "_files"] = (
            f"https://gwosc.org/archive/links/{release}/{detector}/{start}/{end}/json/"
        )
        urls[detector + "_data"] = (
            f"https://gwosc.org/timeline/segments/json/O4a/{detector}_DATA/{start}/{end - start}/"
        )
    snapshots, refs = {}, {}
    for name, url in urls.items():
        payload, response_sha = fetch(url)
        snapshots[name] = payload
        write_json(directory / (name + ".json"), payload)
        refs[name] = {
            "url": url,
            "response_sha256": response_sha,
            "snapshot_sha256": _sha(directory / (name + ".json")),
        }
    md5_raw, checksums = checksum_fetch(release)
    if _checksum_snapshot(md5_raw) != checksums:
        raise ValueError("checksum response mismatch")
    with (directory / "official_md5.txt").open("xb") as stream:
        stream.write(md5_raw)
    frames, contexts = inventory(method, cohort, snapshots, checksums)
    # Eight network-only HEADs at most; does not change numeric execution.
    with ThreadPoolExecutor(max_workers=8) as pool:
        lengths = list(pool.map(head, (row["url"] for row in frames)))
    for row, length in zip(frames, lengths, strict=True):
        if type(length) is not int or length <= 0:
            raise ValueError("invalid complete frame length")
        row["size_bytes"] = length
    plan = sealed(
        {
            "status": "A1_INPUT_CATALOG_ONLY",
            "method_digest": cohort.method_digest,
            "ledger_sha256": cohort.ledger_sha256,
            "release": release,
            "sample_rate_hz": method.rate,
            "frames": frames,
            "contexts": contexts,
            "snapshots": refs,
            "official_md5_sha256": _sha(directory / "official_md5.txt"),
            "source_pins": _sources(method.root),
            "download_bytes": sum(lengths),
            "context_storage_bytes": len(cohort)
            * (int((method.duration + 2 * method.pad) * method.rate) * 8 + 4096),
            "scientific_reference_verified": False,
        }
    )
    write_json(directory / "plan.json", plan)
    return plan


def verify_catalogue(method, cohort, directory):
    if load_method(method.root).contract != method.contract:
        raise ValueError("approved method changed")
    directory = Path(directory)
    plan = read_sealed(directory / "plan.json")
    if (
        plan["method_digest"] != cohort.method_digest
        or plan["ledger_sha256"] != cohort.ledger_sha256
        or plan["source_pins"] != _sources(method.root)
        or plan["release"] != method.contract["release"]
        or plan["sample_rate_hz"] != method.rate
        or plan["status"] != "A1_INPUT_CATALOG_ONLY"
        or plan["scientific_reference_verified"] is not False
    ):
        raise ValueError("catalogue parent/source/scope mismatch")
    snapshots = {}
    for name in ("definition", "H1_files", "H1_data", "L1_files", "L1_data"):
        path = directory / (name + ".json")
        if _sha(path) != plan["snapshots"][name]["snapshot_sha256"]:
            raise ValueError("metadata snapshot SHA mismatch")
        snapshots[name] = json.loads(path.read_text())
    path = directory / "official_md5.txt"
    if _sha(path) != plan["official_md5_sha256"]:
        raise ValueError("official checksum SHA mismatch")
    frames, contexts = inventory(
        method, cohort, snapshots, _checksum_snapshot(path.read_bytes())
    )
    observed = [
        {k: v for k, v in row.items() if k != "size_bytes"} for row in plan["frames"]
    ]
    lengths = [row["size_bytes"] for row in plan["frames"]]
    expected_work = len(cohort) * (
        int((method.duration + 2 * method.pad) * method.rate) * 8 + 4096
    )
    if (
        frames != observed
        or contexts != plan["contexts"]
        or any(type(n) is not int or n <= 0 for n in lengths)
        or sum(lengths) != plan["download_bytes"]
        or expected_work != plan["context_storage_bytes"]
    ):
        raise ValueError("reconstructed catalogue/cardinality/size mismatch")
    return plan


def _channel(path, frame, release):
    import h5py

    # GWOSCmeta contains the released GWF channel, not the original GDS name.
    with h5py.File(path, "r") as stream:
        value = stream["strain/GWOSCmeta"][()].decode("utf-8")
    expected = "GWOSC-" + release.split("_", 1)[1] + "_STRAIN"
    if value != expected:
        raise ValueError("released native strain channel mismatch")
    return frame["detector"] + ":" + value


def _context(method, row, frames, paths):
    interval = {
        "detector": row["detector"],
        "gps_start": int(row["context_start"]),
        "gps_end": int(row["context_end"]),
        "files": [frames[url] for url in row["files"]],
    }
    return samples_from_frames(interval, paths, int(method.rate))


def acquire(
    method,
    cohort,
    directory,
    raw_root,
    work_root,
    *,
    downloader=download,
    disk_usage=shutil.disk_usage,
):
    import numpy as np

    plan = verify_catalogue(method, cohort, directory)
    space = capacity(plan, raw_root, work_root, disk_usage=disk_usage)
    if space["status"] != "CAPACITY_AVAILABLE":
        raise ValueError("BLOCKED_STORAGE: no strain downloaded")
    raw_root, work_root = Path(raw_root).resolve(), Path(work_root).resolve()
    if (
        raw_root == work_root
        or raw_root.is_relative_to(work_root)
        or work_root.is_relative_to(raw_root)
    ):
        raise ValueError("separate raw archive and working directories required")
    raw_root.mkdir(parents=True, exist_ok=False)
    work_root.mkdir(parents=True, exist_ok=False)
    lock = work_root / "controller.lock"
    lock.write_text(str(os.getpid()))
    files, paths, receipts = [], {}, []
    try:
        for frame in plan["frames"]:
            if shutil.disk_usage(raw_root).free < frame["size_bytes"] + DISK_HEADROOM:
                raise ValueError("storage exhausted; preserve partial")
            path = raw_root / frame["filename"]
            partial = path.with_suffix(path.suffix + ".partial")
            downloader(frame["url"], partial)
            sha, md5 = file_hashes(partial)
            if (
                partial.stat().st_size != frame["size_bytes"]
                or md5 != frame["official_md5"]
            ):
                raise ValueError("official whole-file size/checksum mismatch")
            channel = _channel(partial, frame, plan["release"])
            partial.rename(path)
            files.append({**frame, "sha256": sha, "channel": channel})
            paths[frame["url"]] = path
        frame_map = {row["url"]: row for row in plan["frames"]}
        for row in plan["contexts"]:
            values = _context(method, row, frame_map, paths)
            name = f"context_{row['cohort_index']:06d}.npy"
            with (work_root / name).open("xb") as stream:
                np.save(stream, values, allow_pickle=False)
            receipts.append(
                {
                    "cohort_index": row["cohort_index"],
                    "filename": name,
                    "sha256": _sha(work_root / name),
                    "values_sha256": hashlib.sha256(values.tobytes()).hexdigest(),
                }
            )
            write_json(
                work_root / f"receipt_{row['cohort_index']:06d}.json", receipts[-1]
            )
        # Parent/source recheck after all reads, before publishing completion.
        verify_catalogue(method, cohort, directory)
        summary = sealed(
            {
                "status": "A1_RAW_COMPLETE_NOT_YET_VERIFIED",
                "plan_sha256": _sha(Path(directory) / "plan.json"),
                "raw_root": str(raw_root),
                "work_root": str(work_root),
                "files": files,
                "contexts": receipts,
                "scientific_reference_verified": False,
            }
        )
        write_json(work_root / "summary.json", summary)
        return summary
    except BaseException as exc:
        write_json(
            work_root / "failure.json", {"error": str(exc), "automatic_retry": False}
        )
        raise
    finally:
        lock.unlink()


def verify_acquisition(method, cohort, directory, raw_root, work_root):
    import numpy as np

    raw_root, work_root = Path(raw_root).resolve(), Path(work_root).resolve()
    plan = verify_catalogue(method, cohort, directory)
    summary = read_sealed(work_root / "summary.json")
    if (
        summary["status"] != "A1_RAW_COMPLETE_NOT_YET_VERIFIED"
        or summary["plan_sha256"] != _sha(Path(directory) / "plan.json")
        or summary["raw_root"] != str(raw_root)
        or summary["work_root"] != str(work_root)
        or summary["scientific_reference_verified"] is not False
        or len(summary["files"]) != len(plan["frames"])
        or len(summary["contexts"]) != len(cohort)
    ):
        raise ValueError("acquisition binding/cardinality mismatch")
    if any((work_root / name).exists() for name in ("failure.json", "controller.lock")):
        raise ValueError("acquisition failed/active")
    if list(raw_root.glob("*.partial")) or list(work_root.glob("*.tmp")):
        raise ValueError("incomplete acquisition evidence")
    expected_raw = {row["filename"] for row in plan["frames"]}
    if {p.name for p in raw_root.iterdir()} != expected_raw:
        raise ValueError("raw archive cardinality mismatch")
    paths = {}
    for frame, receipt in zip(plan["frames"], summary["files"], strict=True):
        if any(receipt[k] != v for k, v in frame.items()):
            raise ValueError("raw frame receipt changed")
        path = raw_root / frame["filename"]
        sha, md5 = file_hashes(path)
        if (
            sha != receipt["sha256"]
            or md5 != frame["official_md5"]
            or path.stat().st_size != frame["size_bytes"]
            or _channel(path, frame, plan["release"]) != receipt["channel"]
        ):
            raise ValueError("raw SHA/checksum/channel changed")
        paths[frame["url"]] = path
    frame_map = {row["url"]: row for row in plan["frames"]}
    expected_npy = {f"context_{row.cohort_index:06d}.npy" for row in cohort}
    if {p.name for p in work_root.glob("*.npy")} != expected_npy:
        raise ValueError("native context cardinality mismatch")
    if {p.name for p in work_root.glob("receipt_*.json")} != {
        f"receipt_{row.cohort_index:06d}.json" for row in cohort
    }:
        raise ValueError("native receipt cardinality mismatch")
    for row, receipt in zip(plan["contexts"], summary["contexts"], strict=True):
        expected = f"context_{row['cohort_index']:06d}.npy"
        if (
            receipt["filename"] != expected
            or receipt["cohort_index"] != row["cohort_index"]
        ):
            raise ValueError("native context identity mismatch")
        path = work_root / expected
        if _sha(path) != receipt["sha256"]:
            raise ValueError("native context SHA mismatch")
        stored = np.load(path, allow_pickle=False)
        values = _context(method, row, frame_map, paths)
        if (
            stored.dtype != np.dtype("float64")
            or stored.shape != values.shape
            or not np.array_equal(stored, values)
            or hashlib.sha256(values.tobytes()).hexdigest() != receipt["values_sha256"]
        ):
            raise ValueError("native content replay mismatch")
        if (
            json.loads(
                (work_root / f"receipt_{row['cohort_index']:06d}.json").read_text()
            )
            != receipt
        ):
            raise ValueError("context receipt mismatch")
    verify_catalogue(method, cohort, directory)
    return {
        "status": "PASS_VERIFIED_A1_RAW_INPUTS_ONLY",
        "summary_sha256": _sha(work_root / "summary.json"),
        "identities": len(cohort),
        "files": len(paths),
        "scientific_reference_verified": False,
    }


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--stage",
        required=True,
        choices=("catalogue", "verify-catalogue", "acquire", "verify-acquire"),
    )
    for name in ("repository-root", "raw-root", "cache-root"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args(argv)
    method = load_method(args.repository_root)
    cohort = project_cohort(method, ledger_path(method))
    directory = args.cache_root / "a1_inputs_v1" / "catalogue"
    raw_root = args.raw_root / "a1_native_reference_v1"
    work_root = args.cache_root / "a1_inputs_v1" / "contexts"
    if args.stage == "catalogue":
        result = catalogue(method, cohort, directory)
        result = {
            "status": result["status"],
            "files": len(result["frames"]),
            "identities": len(cohort),
            "download_bytes": result["download_bytes"],
            "capacity": capacity(result, raw_root, work_root),
        }
    elif args.stage == "verify-catalogue":
        plan = verify_catalogue(method, cohort, directory)
        result = {
            "status": "PASS_VERIFIED_A1_INPUT_CATALOG_ONLY",
            "plan_sha256": _sha(directory / "plan.json"),
            "files": len(plan["frames"]),
            "identities": len(cohort),
            "capacity": capacity(plan, raw_root, work_root),
        }
    elif args.stage == "acquire":
        result = acquire(method, cohort, directory, raw_root, work_root)
        result = {"status": result["status"], "identities": len(result["contexts"])}
    else:
        result = verify_acquisition(method, cohort, directory, raw_root, work_root)
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0
