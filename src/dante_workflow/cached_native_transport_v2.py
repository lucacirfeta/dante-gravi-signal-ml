"""V2 transport: truncated bodies use the inherited bounded IncompleteRead policy."""

from collections import OrderedDict
from copy import copy
import http.client
import io
import json
import os
import sys
import re
import ssl
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import build_opener, getproxies

from . import a1_selective_inputs as native


class Response(io.BytesIO):
    def __init__(self, body, headers, url):
        super().__init__(body)
        self.headers, self.url, self.status = headers, url, 206

    def geturl(self):
        return self.url


class PersistentHTTPS:
    """One bounded TLS connection, no redirects, no implicit retries."""

    def __init__(self):
        self.connection, self.origin = None, None
        self.context = ssl.create_default_context()

    def close(self):
        if self.connection is not None:
            self.connection.close()
        self.connection, self.origin = None, None

    def open(self, request, timeout):
        parsed = urlsplit(request.full_url)
        if (
            parsed.scheme != "https"
            or parsed.username
            or parsed.password
            or parsed.fragment
        ):
            raise ValueError("plain HTTPS without credentials/fragment required")
        origin = (parsed.hostname, parsed.port or 443)
        if self.origin != origin:
            self.close()
            self.connection = http.client.HTTPSConnection(
                *origin, timeout=timeout, context=self.context
            )
            self.origin = origin
        try:
            self.connection.timeout = timeout
            if self.connection.sock is not None:
                self.connection.sock.settimeout(timeout)
            path = parsed.path or "/"
            if parsed.query:
                path += "?" + parsed.query
            self.connection.request("GET", path, headers=dict(request.header_items()))
            response = self.connection.getresponse()
            headers = response.headers
            if response.status != 206:
                # Do not drain arbitrary error/full-file bodies; original reader
                # owns bounded status-specific retry decisions.
                status, reason = response.status, response.reason
                response.close()
                self.close()
                raise HTTPError(request.full_url, status, reason, headers, None)
            match = re.fullmatch(
                r"bytes=(\d+)-(\d+)", request.get_header("Range") or ""
            )
            if match is None:
                raise ValueError("bounded range required")
            start, end = map(int, match.groups())
            length = end - start + 1
            if headers.get("Content-Length") != str(length):
                raise ValueError("partial Content-Length mismatch")
            # length+1 detects overlong fixture/body; HTTP framing independently
            # enforces declared Content-Length. Whole-file GET is never issued.
            body = response.read(length + 1)
            response.close()
            if len(body) < length:
                raise http.client.IncompleteRead(body, length - len(body))
            if len(body) > length:
                raise ValueError("partial body length mismatch")
            return Response(body, headers, request.full_url)
        except OSError as exc:
            self.close()
            if isinstance(exc, (TimeoutError, ConnectionError)):
                raise
            # Match urllib's DNS/TLS exception contract, so the unchanged native
            # retry loop remains the sole authority (TLS errors are NOT retried).
            raise URLError(exc) from exc
        except BaseException:
            self.close()
            raise


class CachedOpener:
    """Phase-local worker LRU. Logical native receipts stay byte-identical.

    The cache key includes the FULL frozen frame metadata, not merely its URL.
    Physical request/cache statistics are deliberately outside context receipts.
    A new instance starts empty: acquisition and verification cannot share it.
    """

    def __init__(self, cache_bytes, backend=None):
        if type(cache_bytes) is not int or cache_bytes <= 0:
            raise ValueError("positive integer cache capacity required")
        self.capacity, self.size = cache_bytes, 0
        self.cache, self.frames, self.validators = OrderedDict(), {}, {}
        self.backend = backend or (
            build_opener(native._NoRedirect()) if getproxies() else PersistentHTTPS()
        )
        self.stats = dict(network_requests=0, network_requested_bytes=0, cache_hits=0)

    def bind(self, frames):
        for frame in frames:
            key = json.dumps(frame, sort_keys=True, separators=(",", ":"))
            previous = self.frames.get(frame["url"])
            if previous is not None and previous[0] != key:
                raise ValueError("frozen frame metadata changed for the same URL")
            self.frames[frame["url"]] = (key, frame)

    def close(self):
        close = getattr(self.backend, "close", None)
        if close is not None:
            close()
        self.cache.clear()
        self.size = 0

    def open(self, request, timeout):
        url = request.full_url
        identity, frame = self.frames[url]
        match = re.fullmatch(r"bytes=(\d+)-(\d+)", request.get_header("Range") or "")
        if match is None or request.get_method() != "GET":
            raise ValueError("bounded GET range required")
        start, end = map(int, match.groups())
        length = end - start + 1
        if not 0 <= start <= end < frame["size_bytes"]:
            raise ValueError("range outside frozen frame")
        if request.get_header("Accept-encoding") != "identity":
            raise ValueError("identity encoding required")
        key = (identity, start, end)
        if key in self.cache:
            headers, body = self.cache[key]
            etag = request.get_header("If-match")
            if etag is not None and etag != headers.get("ETag"):
                raise ValueError("cached object validator mismatch")
            self.cache.move_to_end(key)
            self.stats["cache_hits"] += 1
            return Response(body, copy(headers), url)
        self.stats["network_requests"] += 1
        self.stats["network_requested_bytes"] += length
        with self.backend.open(request, timeout=timeout) as response:
            if response.status != 206 or response.geturl() != url:
                raise ValueError("exact partial response without redirect required")
            headers = copy(response.headers)
            if (
                response.headers.get("Content-Range")
                != f"bytes {start}-{end}/{frame['size_bytes']}"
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
            if identity in self.validators and self.validators[identity] != validators:
                raise ValueError("remote object validators changed across contexts")
            etag = request.get_header("If-match")
            if etag is not None and etag != validators[0]:
                raise ValueError("remote object If-Match mismatch")
            body = response.read(length + 1)
            if len(body) < length:
                raise http.client.IncompleteRead(body, length - len(body))
            if len(body) > length:
                raise ValueError("partial body length mismatch")
        self.validators[identity] = validators
        if length <= self.capacity:
            while self.size + length > self.capacity:
                _, (_, evicted) = self.cache.popitem(last=False)
                self.size -= len(evicted)
            self.cache[key] = (headers, body)
            self.size += length
        return Response(body, copy(headers), url)


_worker_opener = None
_worker_contexts = 0


def cached_read_context(task):
    global _worker_opener, _worker_contexts
    if _worker_opener is None:
        _worker_opener = CachedOpener(task[4]["cache_bytes"])
    if _worker_opener.capacity != task[4]["cache_bytes"]:
        raise ValueError("worker cache configuration changed")
    _worker_opener.bind(task[1])
    result = native.read_context(task, opener=_worker_opener)
    _worker_contexts += 1
    if _worker_contexts == 1 or _worker_contexts % 128 == 0:
        print(
            json.dumps(
                {
                    "event": "NATIVE_CACHE_PHYSICAL_ACCOUNTING",
                    "pid": os.getpid(),
                    "contexts": _worker_contexts,
                    "capacity_bytes": _worker_opener.capacity,
                    **_worker_opener.stats,
                }
            ),
            file=sys.stderr,
            flush=True,
        )
    return result


def cached_results(tasks, workers):
    # Each invocation has a NEW spawned pool, hence empty independent caches.
    # Single-worker fixture callers also receive a fresh explicit cache.
    if workers == 1:
        opener = None
        try:
            for task in tasks:
                if opener is None:
                    opener = CachedOpener(task[4]["cache_bytes"])
                opener.bind(task[1])
                yield native.read_context(task, opener=opener)
        finally:
            if opener is not None:
                opener.close()
    else:
        yield from native._results(tasks, workers, reader=cached_read_context)
