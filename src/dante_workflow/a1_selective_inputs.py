"""Opt-in native context transport/replay, not official whole-frame verification."""

from collections import OrderedDict, deque
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack, closing
import hashlib
import io
import json
import multiprocessing
import os
from pathlib import Path
import shutil
import ssl
import sys
import time
from http.client import IncompleteRead
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener

from . import a1_inputs as legacy
from .a1_reference_method import load_method, project_cohort
from .calibration_recovery import read_sealed, sealed, write_json
from .calibration_transport import _NoRedirect

CONTRACT = "config/dante_a1_selective_transport_v2.json"
SOURCES = (
    "src/dante_workflow/a1_selective_inputs.py",
    "scripts/run_dante_a1_selective_inputs.py",
    *legacy.SOURCES,
)


def load_transport(root):
    root = Path(root)
    contract = read_sealed(root / CONTRACT)
    return validate_transport(root, contract)


def validate_transport(root, contract):
    body = dict(contract)
    digest = body.pop("digest", None)
    if (
        sealed(body)["digest"] != digest
        or contract["schema_version"] != 1
        or contract["transport_id"] != "a1-selective-native-contexts-v2"
        or contract["scope"] != "APPROVED_A1_NATIVE_CONTEXTS_ONLY"
        or contract["whole_file_md5_verified"] is not False
        or contract["fresh_replay"] != "all_contexts_exact_float64"
        or contract["catalogue_subdirectory"] != "a1_inputs_v1/catalogue"
        or contract["output_subdirectory"] != "a1_selective_inputs_v2/contexts"
        or contract["source_pins"] != source_pins(root)
    ):
        raise ValueError("selective transport source/scope mismatch")
    options = contract["operational"]
    expected = {
        "read_ahead_bytes",
        "cache_bytes",
        "max_bytes_per_frame_context",
        "max_requests_per_frame_context",
        "timeout_seconds",
        "workers",
        "request_attempts",
        "retry_backoff_ms",
        "retry_http_statuses",
    }
    if set(options) != expected or any(
        type(v) is not int or v <= 0
        for k, v in options.items()
        if k != "retry_http_statuses"
    ):
        raise ValueError("invalid operational transport bounds")
    statuses = options["retry_http_statuses"]
    if (
        not isinstance(statuses, list)
        or not statuses
        or any(
            type(code) is not int or code not in {408, 429, 500, 502, 503, 504}
            for code in statuses
        )
        or len(set(statuses)) != len(statuses)
    ):
        raise ValueError("only transient HTTP statuses may be retried")
    if (
        options["cache_bytes"] < options["read_ahead_bytes"]
        or options["max_bytes_per_frame_context"] < options["read_ahead_bytes"]
    ):
        raise ValueError("invalid operational cache bounds")
    return contract


def source_pins(root):
    return {name: legacy._sha(Path(root) / name) for name in SOURCES}


def validated_plan(method, cohort, catalogue, contract):
    validate_transport(method.root, contract)
    plan = legacy.verify_catalogue(method, cohort, catalogue)
    if legacy._sha(Path(catalogue) / "plan.json") != contract["catalogue_plan_sha256"]:
        raise ValueError("pinned selective catalogue mismatch")
    return plan


class RangeTransportError(RuntimeError):
    """A message-only exception can cross a spawned process without response IO."""


class RangeFile(io.RawIOBase):
    """Seekable bounded range reader; caching changes I/O only, never samples."""

    def __init__(self, frame, release, options, *, opener=None):
        super().__init__()
        legacy._url(frame["url"], release)
        self.frame, self.options = frame, options
        self.pos, self.transferred = 0, 0
        self.request_count, self.requested_bytes = 0, 0
        self.cache, self.ranges = OrderedDict(), []
        self.validators = None
        self.opener = opener or build_opener(_NoRedirect())

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        if self.closed:
            raise ValueError("closed range reader")
        if whence not in (0, 1, 2):
            raise ValueError("invalid seek origin")
        offset += (0, self.pos, self.frame["size_bytes"])[whence]
        if offset < 0:
            raise ValueError("negative seek")
        self.pos = offset
        return offset

    def _block(self, start):
        if start in self.cache:
            self.cache.move_to_end(start)
            return self.cache[start]
        length = min(self.options["read_ahead_bytes"], self.frame["size_bytes"] - start)
        if (
            self.transferred + length > self.options["max_bytes_per_frame_context"]
            or len(self.ranges) >= self.options["max_requests_per_frame_context"]
        ):
            raise ValueError("partial transport budget exhausted; no full GET fallback")
        end = start + length - 1
        headers = {"Range": f"bytes={start}-{end}", "Accept-Encoding": "identity"}
        if (
            self.validators
            and self.validators[0]
            and not self.validators[0].startswith("W/")
        ):
            headers["If-Match"] = self.validators[0]
        block = self._fetch(start, end, headers, length)
        self.transferred += length
        self.ranges.append(
            {"start": start, "end": end, "sha256": hashlib.sha256(block).hexdigest()}
        )
        self.cache[start] = block
        while sum(map(len, self.cache.values())) > self.options["cache_bytes"]:
            self.cache.popitem(last=False)
        return block

    def _fetch(self, start, end, headers, length):
        for attempt in range(1, self.options["request_attempts"] + 1):
            if (
                self.request_count >= self.options["max_requests_per_frame_context"]
                or self.requested_bytes + length
                > self.options["max_bytes_per_frame_context"]
            ):
                raise RangeTransportError(
                    "partial transport attempt budget exhausted; no fallback"
                )
            self.request_count += 1
            # Charge the full requested range even if an attempt returns no body.
            self.requested_bytes += length
            try:
                return self._response_block(headers, start, end, length)
            except HTTPError as exc:
                message = f"HTTP {exc.code}: {exc.reason} for {self.frame['url']} bytes={start}-{end}"
                retryable = exc.code in self.options["retry_http_statuses"]
                exc.close()
            except URLError as exc:
                message = f"{type(exc).__name__}: {exc.reason} for {self.frame['url']} bytes={start}-{end}"
                retryable = not isinstance(exc.reason, ssl.SSLError)
            except (TimeoutError, ConnectionError, IncompleteRead) as exc:
                message = f"{type(exc).__name__}: {exc} for {self.frame['url']} bytes={start}-{end}"
                retryable = True
            if not retryable or attempt == self.options["request_attempts"]:
                # Do not send urllib.HTTPError's unpicklable response to the parent.
                raise RangeTransportError(
                    f"{message}; attempts={attempt}; no stage retry"
                )
            print(
                json.dumps(
                    {
                        "event": "TRANSIENT_RANGE_RETRY",
                        "attempt": attempt,
                        "error": message,
                    }
                ),
                file=sys.stderr,
                flush=True,
            )
            time.sleep(self.options["retry_backoff_ms"] / 1000 * 2 ** (attempt - 1))
        raise AssertionError("bounded request loop must return or raise")

    def _response_block(self, headers, start, end, length):
        with self.opener.open(
            Request(self.frame["url"], headers=headers),
            timeout=self.options["timeout_seconds"],
        ) as response:
            if response.status != 206 or response.geturl() != self.frame["url"]:
                raise ValueError("exact partial response without redirect required")
            if (
                response.headers.get("Content-Range")
                != f"bytes {start}-{end}/{self.frame['size_bytes']}"
            ):
                raise ValueError("Content-Range mismatch")
            if response.headers.get("Content-Encoding", "identity") != "identity":
                raise ValueError("encoded partial response refused")
            if response.headers.get("Content-Length") != str(length):
                raise ValueError("partial Content-Length mismatch")
            validators = (
                response.headers.get("ETag"),
                response.headers.get("Last-Modified"),
            )
            if self.validators is not None and validators != self.validators:
                raise ValueError("remote object validators changed")
            self.validators = validators
            block = response.read(length + 1)
            if len(block) != length:
                raise ValueError("partial body length mismatch")
        return block

    def read(self, size=-1):
        if self.closed:
            raise ValueError("closed range reader")
        if self.pos >= self.frame["size_bytes"]:
            return b""
        size = (
            self.frame["size_bytes"] - self.pos
            if size < 0
            else min(size, self.frame["size_bytes"] - self.pos)
        )
        if size > self.options["max_bytes_per_frame_context"]:
            raise ValueError("unbounded/full-file read refused")
        pieces = []
        while size:
            start = (
                self.pos
                // self.options["read_ahead_bytes"]
                * self.options["read_ahead_bytes"]
            )
            block = self._block(start)
            offset = self.pos - start
            count = min(size, len(block) - offset)
            pieces.append(block[offset : offset + count])
            self.pos += count
            size -= count
        return b"".join(pieces)

    def readinto(self, buffer):
        data = self.read(len(buffer))
        buffer[: len(data)] = data
        return len(data)

    def receipt(self):
        return {
            "frame": self.frame,
            "transferred_bytes": self.transferred,
            "ranges": self.ranges,
            "validators": list(self.validators or (None, None)),
            "whole_file_md5_verified": False,
        }


def read_context(task, *, opener=None):
    """Dispatch the SAME frozen native primitive, including metadata/grid checks."""
    import numpy as np

    row, frames, rate, release, options = task
    frame_map = {f["url"]: f for f in frames}
    with ExitStack() as stack:
        paths = {}
        for url in row["files"]:
            frame = frame_map[url]
            reader = stack.enter_context(
                RangeFile(frame, release, options, opener=opener)
            )
            legacy._channel(reader, frame, release)
            paths[url] = reader
        for gps in (row["context_start"], row["context_end"]):
            if int(gps) != gps:
                raise ValueError(
                    "approved legacy native reader requires integer GPS bounds"
                )
        interval = {
            "detector": row["detector"],
            "gps_start": int(row["context_start"]),
            "gps_end": int(row["context_end"]),
            "files": [frame_map[u] for u in row["files"]],
        }
        values = legacy.samples_from_frames(interval, paths, int(rate))
        if values.dtype != np.dtype("float64") or not np.isfinite(values).all():
            raise ValueError("native context dtype/nonfinite mismatch")
        transport = [paths[url].receipt() for url in row["files"]]
    return values, transport


def _tasks(plan, options):
    frames = {frame["url"]: frame for frame in plan["frames"]}
    return [
        (
            row,
            [frames[url] for url in row["files"]],
            plan["sample_rate_hz"],
            plan["release"],
            options,
        )
        for row in plan["contexts"]
    ]


def _results(tasks, workers, *, reader=read_context):
    if workers == 1:
        yield from map(reader, tasks)
    else:
        # Separate processes avoid holding h5py's global lock over parallel HTTP.
        # map retains the approved cohort order; no scientific sample aggregation.
        with ProcessPoolExecutor(
            max_workers=workers, mp_context=multiprocessing.get_context("spawn")
        ) as pool:
            pending, remaining = deque(), iter(tasks)
            for _ in range(workers):
                task = next(remaining, None)
                if task is not None:
                    pending.append(pool.submit(reader, task))
            while pending:
                yield pending.popleft().result()
                task = next(remaining, None)
                if task is not None:
                    pending.append(pool.submit(reader, task))


def _binding(plan, catalogue, contract, work):
    return {
        "catalogue_plan_sha256": legacy._sha(Path(catalogue) / "plan.json"),
        "transport_digest": contract["digest"],
        "source_pins": contract["source_pins"],
        "work_root": str(Path(work).resolve()),
        "method_digest": plan["method_digest"],
        "ledger_sha256": plan["ledger_sha256"],
        "integrity_scope": "context_sha256_and_fresh_https_native_replay_only",
        "whole_file_md5_verified": False,
        "scientific_reference_verified": False,
    }


def acquire(
    method,
    cohort,
    catalogue,
    contract,
    work,
    *,
    results=_results,
    disk_usage=shutil.disk_usage,
):
    import numpy as np

    plan = validated_plan(method, cohort, catalogue, contract)
    work = Path(work).resolve()
    ancestor = work.parent
    while not ancestor.exists():
        ancestor = ancestor.parent
    if disk_usage(ancestor).free < plan["context_storage_bytes"] + legacy.DISK_HEADROOM:
        raise ValueError("BLOCKED_STORAGE before partial GET")
    work.mkdir(parents=True, exist_ok=False)
    lock = work / "controller.lock"
    with lock.open("x") as stream:
        stream.write(str(os.getpid()))
    receipts, replay = [], None
    try:
        replay = results(
            _tasks(plan, contract["operational"]), contract["operational"]["workers"]
        )
        for row, (values, ranges) in zip(plan["contexts"], replay, strict=True):
            expected_shape = (
                int(
                    (row["context_end"] - row["context_start"]) * plan["sample_rate_hz"]
                ),
            )
            if (
                values.dtype != np.dtype("float64")
                or values.shape != expected_shape
                or not np.isfinite(values).all()
            ):
                raise ValueError("native returned context geometry/finite mismatch")
            name = f"context_{row['cohort_index']:06d}.npy"
            partial = work / (name + ".partial")
            with partial.open("xb") as stream:
                np.save(stream, values, allow_pickle=False)
            partial.rename(work / name)
            receipt = {
                "identity": row,
                "filename": name,
                "sha256": legacy._sha(work / name),
                "values_sha256": hashlib.sha256(values.tobytes()).hexdigest(),
                "transport": ranges,
                "whole_file_md5_verified": False,
            }
            write_json(work / f"receipt_{row['cohort_index']:06d}.json", receipt)
            receipts.append(receipt)
            write_json(
                work / "progress.run.json",
                {
                    "completed": len(receipts),
                    "total": len(plan["contexts"]),
                    "stage": "acquire-selective",
                },
            )
        validated_plan(method, cohort, catalogue, contract)
        if contract["source_pins"] != source_pins(method.root):
            raise ValueError("selective sources changed during acquisition")
        summary = sealed(
            {
                **_binding(plan, catalogue, contract, work),
                "status": "A1_SELECTIVE_CONTEXTS_COMPLETE_NOT_YET_VERIFIED",
                "contexts": receipts,
            }
        )
        write_json(work / "summary.json", summary)
        return summary
    except BaseException as exc:
        write_json(
            work / "failure.json",
            {"error": str(exc), "type": type(exc).__name__, "automatic_retry": False},
        )
        raise
    finally:
        try:
            close = getattr(replay, "close", None)
            if close:
                close()
        finally:
            lock.unlink()


def _verify_context(work, row, receipt, fresh, transport):
    import numpy as np

    name = f"context_{row['cohort_index']:06d}.npy"
    if (
        receipt["identity"] != row
        or receipt["filename"] != name
        or receipt["whole_file_md5_verified"] is not False
    ):
        raise ValueError("selective receipt identity/scope mismatch")
    if (
        legacy._sha(work / name) != receipt["sha256"]
        or json.loads((work / f"receipt_{row['cohort_index']:06d}.json").read_text())
        != receipt
    ):
        raise ValueError("selective retained receipt/context SHA mismatch")
    retained = np.load(work / name, allow_pickle=False)
    if (
        retained.dtype != np.dtype("float64")
        or retained.shape != fresh.shape
        or not np.array_equal(retained, fresh)
        or hashlib.sha256(fresh.tobytes()).hexdigest() != receipt["values_sha256"]
    ):
        raise ValueError("selective exact fresh native replay mismatch")
    if transport != receipt["transport"]:
        raise ValueError("selective compressed range/provenance replay changed")


def verify(method, cohort, catalogue, contract, work, *, results=_results):
    work = Path(work).resolve()
    plan = validated_plan(method, cohort, catalogue, contract)
    summary = read_sealed(work / "summary.json")
    if (
        any(
            summary.get(k) != v
            for k, v in _binding(plan, catalogue, contract, work).items()
        )
        or summary["status"] != "A1_SELECTIVE_CONTEXTS_COMPLETE_NOT_YET_VERIFIED"
        or len(summary["contexts"]) != len(cohort)
    ):
        raise ValueError("selective summary binding/cardinality mismatch")
    expected = {"summary.json", "progress.run.json"}
    expected.update(f"context_{r['cohort_index']:06d}.npy" for r in plan["contexts"])
    expected.update(f"receipt_{r['cohort_index']:06d}.json" for r in plan["contexts"])
    if {p.name for p in work.iterdir()} != expected:
        raise ValueError("selective evidence incomplete/active/failed/extra")
    replay = results(
        _tasks(plan, contract["operational"]), contract["operational"]["workers"]
    )
    with closing(replay):
        for row, receipt, (fresh, transport) in zip(
            plan["contexts"], summary["contexts"], replay, strict=True
        ):
            _verify_context(work, row, receipt, fresh, transport)
    validated_plan(method, cohort, catalogue, contract)
    if contract["source_pins"] != source_pins(method.root):
        raise ValueError("selective sources changed during verification")
    return {
        "status": "PASS_VERIFIED_A1_SELECTIVE_CONTEXT_REPLAY_ONLY",
        "identities": len(cohort),
        "summary_sha256": legacy._sha(work / "summary.json"),
        "whole_file_md5_verified": False,
        "scientific_reference_verified": False,
    }


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--stage", required=True, choices=("acquire-selective", "verify-selective")
    )
    for name in ("repository-root", "raw-root", "cache-root"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args(argv)
    method = load_method(args.repository_root)
    cohort = project_cohort(method, legacy.ledger_path(method))
    contract = load_transport(method.root)
    catalogue = args.cache_root / contract["catalogue_subdirectory"]
    work = args.cache_root / contract["output_subdirectory"]
    operation = acquire if args.stage == "acquire-selective" else verify
    result = operation(method, cohort, catalogue, contract, work)
    if args.stage == "acquire-selective":
        result = {
            "status": result["status"],
            "identities": len(result["contexts"]),
            "whole_file_md5_verified": False,
        }
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0
