"""Bounded read-only transport probe; not a production verifier or science stage."""
import hashlib
import io
import json
import time
from pathlib import Path
from urllib.request import HTTPRedirectHandler, Request, build_opener

import h5py
import numpy as np


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class RangeReader(io.RawIOBase):
    def __init__(self, url, size):
        self.url, self.size, self.pos = url, size, 0
        self.bytes = 0
        self.requests = []
        self.identity = None
        self.opener = build_opener(NoRedirect())
        self.started = time.monotonic()

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = offset if whence == 0 else self.pos + offset if whence == 1 else self.size + offset
        if self.pos < 0:
            raise ValueError("negative offset")
        return self.pos

    def read(self, size=-1):
        size = self.size - self.pos if size < 0 else min(size, self.size - self.pos)
        if size <= 0:
            return b""
        if self.bytes + size > 32 * 1024 * 1024 or len(self.requests) >= 80:
            raise ValueError("bounded probe exhausted; never fall back to full GET")
        if time.monotonic() - self.started > 120:
            raise ValueError("bounded probe time exhausted")
        begin, end = self.pos, self.pos + size - 1
        req = Request(self.url, headers={"Range": f"bytes={begin}-{end}", "Accept-Encoding": "identity"})
        with self.opener.open(req, timeout=15) as response:
            if response.status != 206 or response.headers.get("Content-Range") != f"bytes {begin}-{end}/{self.size}":
                raise ValueError("exact partial response required; full body refused")
            identity = (response.headers.get("ETag"), response.headers.get("Last-Modified"))
            if self.identity is not None and identity != self.identity:
                raise ValueError("remote object validators changed")
            self.identity = identity
            data = response.read(size + 1)
            if len(data) != size:
                raise ValueError("partial length mismatch")
        self.pos += size
        self.bytes += size
        self.requests.append({"start": begin, "end": end, "bytes": size})
        return data

    def readinto(self, buffer):
        data = self.read(len(buffer))
        buffer[:len(data)] = data
        return len(data)


def main():
    base = Path("/home/atafe/dante_bench/a1_inputs_20261008/profile_v1/a1_inputs_v1")
    plan = json.loads((base / "catalogue/plan.json").read_text())
    frame = plan["frames"][0]
    context = next(row for row in plan["contexts"] if frame["url"] in row["files"])
    left = max(context["context_start"], frame["gps_start"])
    right = min(context["context_end"], frame["gps_end"])
    config = json.loads((Path(__file__).resolve().parents[2] / "config/dante_cw_stage_a_v1.json").read_text())
    rate = config["noise"]["sample_rate_hz"]
    offsets = ((left - frame["gps_start"]) * rate, (right - frame["gps_start"]) * rate)
    if any(int(value) != value for value in offsets):
        raise ValueError("selected context is not on native sample grid")
    a, b = map(int, offsets)
    local = Path("/mnt/e/dante_cache/dante_workflow/a1_inputs_20261008/raw/a1_native_reference_v1") / frame["filename"]
    result = {"probe_only": True, "production_admission": False, "filename": frame["filename"], "url": frame["url"], "frame_bytes": frame["size_bytes"], "context_start": left, "context_end": right}
    with h5py.File(local, "r") as handle:
        ds = handle["strain/Strain"]
        expected = ds[a:b]
        result["layout"] = {"shape": ds.shape, "chunks": ds.chunks, "compression": ds.compression, "dtype": str(ds.dtype)}
        result["expected_sha256"] = hashlib.sha256(expected.tobytes()).hexdigest()
    reader = RangeReader(frame["url"], frame["size_bytes"])
    started = time.monotonic()
    try:
        with h5py.File(reader, "r") as handle:
            observed = handle["strain/Strain"][a:b]
            result["exact_equal"] = bool(np.array_equal(expected, observed))
            result["observed_sha256"] = hashlib.sha256(observed.tobytes()).hexdigest()
            result["sample_count"] = observed.size
            result["finite"] = bool(np.isfinite(observed).all())
        result["status"] = "PASS_BOUNDED_SINGLE_CONTEXT_TRANSPORT_PROBE_ONLY" if result["exact_equal"] else "FAIL_EXACT_EQUALITY"
    except Exception as exc:
        result["status"] = "PROBE_FAILED_NO_FALLBACK"
        result["error"] = repr(exc)
    finally:
        result.update(downloaded_bytes=reader.bytes, requests=reader.requests, validators=reader.identity, elapsed_seconds=time.monotonic() - started)
        reader.close()
    print(json.dumps(result, indent=2), flush=True)
    with Path("/home/atafe/dante_bench/a1_range_probe_20261008.json").open("x") as stream:
        json.dump(result, stream, indent=2)


if __name__ == "__main__":
    main()
