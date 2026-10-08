"""Check approved O4a identities against public metadata, never strain or scores."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
from urllib.parse import urlparse
from urllib.request import urlopen


def covered(start, end, intervals):
    """Exact half-open interval union, including adjacent file boundaries."""
    if not math.isfinite(start) or not math.isfinite(end) or start >= end:
        raise ValueError("invalid required interval")
    cursor = start
    for interval in sorted(intervals):
        if len(interval) != 2:
            raise ValueError("two endpoints required")
        left, right = interval
        if not math.isfinite(left) or not math.isfinite(right) or left >= right:
            raise ValueError("invalid available interval")
        if right <= cursor:
            continue
        if left > cursor:
            return False
        cursor = max(cursor, right)
        if cursor >= end:
            return True
    return False


def check_metadata_url(url):
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.netloc != "gwosc.org" or parsed.query:
        raise ValueError("official HTTPS metadata required")
    patterns = (
        r"/archive/dataset/[A-Za-z0-9_]+/json/",
        r"/archive/links/[A-Za-z0-9_]+/(H1|L1)/[0-9]+/[0-9]+/json/",
        r"/timeline/segments/json/O4a/(H1|L1)_DATA/[0-9]+/[0-9]+/",
    )
    if not any(re.fullmatch(pattern, parsed.path) for pattern in patterns):
        raise ValueError("strain download forbidden")


def fetch_metadata(url):
    check_metadata_url(url)
    with urlopen(url, timeout=40) as response:
        check_metadata_url(response.url)
        raw = response.read(16 * 1024 * 1024 + 1)
    if len(raw) > 16 * 1024 * 1024:
        raise ValueError("metadata response too large")
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def file_rows(payload, dataset, detector, start, end, rate):
    if (payload.get("dataset"), payload.get("GPSstart"), payload.get("GPSend")) != (
        dataset,
        start,
        end,
    ):
        raise ValueError("file query binding mismatch")
    result = []
    for row in payload["strain"]:
        if row["format"] != "hdf5":
            continue
        if row["detector"] != detector or row["sampling_rate"] != rate:
            raise ValueError("detector/rate mismatch")
        left, duration = row["GPSstart"], row["duration"]
        if type(left) is not int or type(duration) is not int or duration <= 0:
            raise ValueError("invalid file geometry")
        result.append((left, left + duration, row["url"]))
    return sorted(set(result))


def data_rows(payload, detector, start, end):
    if (
        payload.get("dataset"),
        payload.get("id"),
        payload.get("start"),
        payload.get("end"),
    ) != ("O4a", f"{detector}_DATA", start, end):
        raise ValueError("DATA query binding mismatch")
    result = payload["segments"]
    previous = start
    for row in result:
        if len(row) != 2 or any(type(x) is not int for x in row):
            raise ValueError("invalid DATA interval")
        left, right = row
        if not start <= left < right <= end or left < previous:
            raise ValueError("invalid DATA ordering/bounds")
        previous = right
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort-descriptor", type=Path, required=True)
    parser.add_argument("--cohort-ledger", type=Path, required=True)
    parser.add_argument("--cohort-contract", type=Path, required=True)
    parser.add_argument("--raw-root", type=Path, required=True)
    parser.add_argument("--dataset", required=True)
    args = parser.parse_args()
    descriptor = json.loads(args.cohort_descriptor.read_text())
    contract = json.loads(args.cohort_contract.read_text())
    raw = args.cohort_ledger.read_bytes()
    ledger_sha = hashlib.sha256(raw).hexdigest()
    if ledger_sha != descriptor["ledger"]["sha256"]:
        raise ValueError("approved ledger hash mismatch")
    rows = [json.loads(line) for line in raw.splitlines()]
    identities = {(row["detector"], row["gps_start"]) for row in rows}
    if len(rows) != descriptor["row_total"] or len(identities) != len(rows):
        raise ValueError("cohort cardinality/duplicates")
    pad = contract["preprocessing"]["whitening_pad_s"]
    definition_url = f"https://gwosc.org/archive/dataset/{args.dataset}/json/"
    definition, definition_sha = fetch_metadata(definition_url)
    if definition["shortName"] != args.dataset:
        raise ValueError("dataset identity mismatch")
    rate = definition["npoints"] / definition["duration"]
    evidence = []
    for detector in contract["cohort"]["detectors"]:
        selected = [row for row in rows if row["detector"] == detector]
        if len(selected) != descriptor["counts_by_detector"][detector]:
            raise ValueError("detector cardinality mismatch")
        start = int(min(row["gps_start"] for row in selected) - pad)
        end = int(max(row["gps_end"] for row in selected) + pad)
        files_url = f"https://gwosc.org/archive/links/{args.dataset}/{detector}/{start}/{end}/json/"
        # Archive links take an end GPS; timeline endpoints take a DURATION.
        data_url = f"https://gwosc.org/timeline/segments/json/O4a/{detector}_DATA/{start}/{end - start}/"
        file_payload, file_sha = fetch_metadata(files_url)
        data_payload, data_sha = fetch_metadata(data_url)
        files = file_rows(file_payload, args.dataset, detector, start, end, rate)
        segments = data_rows(data_payload, detector, start, end)
        contexts = [(row["gps_start"] - pad, row["gps_end"] + pad) for row in selected]
        needed = {
            url
            for left, right, url in files
            if any(left < b and right > a for a, b in contexts)
        }
        evidence.append(
            {
                "detector": detector,
                "rows": len(selected),
                "query_gps": [start, end],
                "files_url": files_url,
                "files_response_sha256": file_sha,
                "data_url": data_url,
                "data_response_sha256": data_sha,
                "catalog_hdf5_files": len(files),
                "required_hdf5_files": len(needed),
                "full_context_file_covered": sum(
                    covered(a, b, [(left, right) for left, right, _ in files])
                    for a, b in contexts
                ),
                "full_context_DATA_covered": sum(
                    covered(a, b, segments) for a, b in contexts
                ),
            }
        )
    legacy_paths = {
        item["relative_path"] for row in rows for item in row["context_sources"]
    }
    present = sum((args.raw_root / path).is_file() for path in legacy_paths)
    print(
        json.dumps(
            {
                "scope": "METADATA_COVERAGE_ONLY_NOT_STRAIN_ADMISSION",
                "observed_utc": datetime.now(timezone.utc).isoformat(),
                "source_sha256": hashlib.sha256(
                    Path(__file__).read_bytes()
                ).hexdigest(),
                "ledger_sha256": ledger_sha,
                "total": len(rows),
                "pad_s": pad,
                "dataset": args.dataset,
                "sample_rate_hz": rate,
                "definition_url": definition_url,
                "definition_response_sha256": definition_sha,
                "detectors": evidence,
                "local_root_checked": str(args.raw_root),
                "expected_legacy_local_files": len(legacy_paths),
                "present_legacy_local_files": present,
                "strain_downloaded": False,
                "strain_samples_read": False,
                "scientific_execution_ready": False,
            },
            indent=2,
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
