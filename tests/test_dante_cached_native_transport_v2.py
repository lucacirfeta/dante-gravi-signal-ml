"""Offline tests of transport only; no scoring or population changes."""

from urllib.request import Request

import numpy as np
import pytest

from src.dante_workflow.cached_native_transport_v2 import CachedOpener, PersistentHTTPS
from src.dante_workflow import a1_selective_inputs as native
from tests.test_dante_a1_inputs import bundle as bundle
from tests.test_dante_a1_inputs import make_catalogue
from tests.test_dante_a1_selective_inputs import FixtureServer

_spawn_opener = None


def test_only_short_body_classification_differs_from_frozen_transport():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    old = (root / "src/dante_workflow/cached_native_transport.py").read_text()
    new = (root / "src/dante_workflow/cached_native_transport_v2.py").read_text()
    expected = old.replace(old.splitlines()[0], new.splitlines()[0]).replace(
        'if len(body) != length:\n                raise ValueError("partial body length mismatch")',
        'if len(body) < length:\n                raise http.client.IncompleteRead(body, length - len(body))\n            if len(body) > length:\n                raise ValueError("partial body length mismatch")',
    )
    assert expected == new


@pytest.mark.parametrize("backend", ["persistent", "proxy"])
def test_short_body_is_incomplete_not_cached_and_native_retry_is_bounded(
    bundle, tmp_path, monkeypatch, backend
):
    import http.client
    from src.dante_workflow import cached_native_transport_v2 as module

    plan, options, tasks = prepared(bundle, tmp_path)
    frame = plan["frames"][0]
    responses = []

    def short(response, count):
        response.truncate(3)
        responses.append(response)

    server = FixtureServer(bundle[-1], short)
    if backend == "persistent":

        class Connection:
            sock = None

            def __init__(self, *a, **k):
                pass

            def request(self, method, path, headers):
                self.req = Request(frame["url"], headers=headers)

            def getresponse(self):
                r = server.open(self.req, 1)
                r.reason = "Partial Content"
                return r

            def close(self):
                pass

        monkeypatch.setattr(module.http.client, "HTTPSConnection", Connection)
        transport = PersistentHTTPS()
    else:
        transport = server
    opener = CachedOpener(options["cache_bytes"], transport)
    opener.bind([frame])
    request = Request(
        frame["url"], headers={"Range": "bytes=0-7", "Accept-Encoding": "identity"}
    )
    with pytest.raises(http.client.IncompleteRead) as exc:
        opener.open(request, 1)
    assert len(exc.value.partial) == 3 and exc.value.expected == 5
    assert not opener.cache and opener.size == 0
    if backend == "persistent":
        assert transport.connection is None
    monkeypatch.setattr(native.time, "sleep", lambda _: None)
    row, frames, rate, release, _ = tasks[0]
    count_before = len(server.calls)
    with pytest.raises(
        native.RangeTransportError, match="IncompleteRead.*no stage retry"
    ):
        native.read_context((row, frames, rate, release, options), opener=opener)
    assert len(server.calls) - count_before == options["request_attempts"]
    assert not opener.cache


def test_short_body_then_complete_retry_preserves_exact_receipt(
    bundle, tmp_path, monkeypatch
):
    plan, options, tasks = prepared(bundle, tmp_path)

    def short_once(response, count):
        if count == 1:
            response.truncate(3)

    server = FixtureServer(bundle[-1], short_once)
    opener = CachedOpener(options["cache_bytes"], server)
    opener.bind(plan["frames"])
    monkeypatch.setattr(native.time, "sleep", lambda _: None)
    actual = native.read_context(tasks[0], opener=opener)
    expected = native.read_context(tasks[0], opener=FixtureServer(bundle[-1]))
    assert actual[0].tobytes() == expected[0].tobytes() and actual[1] == expected[1]


def test_overlong_body_remains_fatal_without_retry(bundle, tmp_path, monkeypatch):
    import io

    plan, options, tasks = prepared(bundle, tmp_path)

    class Overlong:
        def open(self, request, timeout):
            r = FixtureServer(bundle[-1]).open(request, timeout)
            r.seek(0, io.SEEK_END)
            r.write(b"X")
            r.seek(0)
            return r

    # Direct response supplies more bytes than declared; never an IncompleteRead.
    frame = plan["frames"][0]
    opener = CachedOpener(8, Overlong())
    opener.bind([frame])
    req = Request(
        frame["url"], headers={"Range": "bytes=0-7", "Accept-Encoding": "identity"}
    )
    with pytest.raises(ValueError, match="body length"):
        opener.open(req, 1)
    assert not opener.cache


def spawned_cached_fixture(task):
    global _spawn_opener
    from pathlib import Path

    if _spawn_opener is None:
        paths = {frame["url"]: Path(frame["fixture_path"]) for frame in task[1]}
        _spawn_opener = CachedOpener(task[4]["cache_bytes"], FixtureServer(paths))
    _spawn_opener.bind(task[1])
    return native.read_context(task, opener=_spawn_opener)


def prepared(bundle, tmp_path):
    _, plan = make_catalogue(bundle, tmp_path)
    options = native.load_transport(
        __import__("pathlib").Path(__file__).resolve().parents[1]
    )["operational"]
    return plan, options, native._tasks(plan, options)


def test_all_contexts_exact_samples_and_logical_receipts(bundle, tmp_path):
    plan, options, tasks = prepared(bundle, tmp_path)
    server = FixtureServer(bundle[-1])
    opener = CachedOpener(options["cache_bytes"], server)
    opener.bind(plan["frames"])
    baseline = [
        native.read_context(task, opener=FixtureServer(bundle[-1])) for task in tasks
    ]
    actual = [native.read_context(task, opener=opener) for task in tasks]
    for (a, ar), (b, br) in zip(baseline, actual, strict=True):
        assert a.dtype == b.dtype == np.dtype("float64")
        assert np.array_equal(a, b)
        assert a.tobytes() == b.tobytes()
        assert ar == br
    before = len(server.calls)
    repeated = native.read_context(tasks[0], opener=opener)
    assert repeated[1] == baseline[0][1]
    assert len(server.calls) == before
    assert opener.stats["cache_hits"] > 0


def test_phase_cache_is_empty_independent(bundle, tmp_path):
    plan, options, tasks = prepared(bundle, tmp_path)
    counts = []
    for _ in range(2):
        server = FixtureServer(bundle[-1])
        opener = CachedOpener(options["cache_bytes"], server)
        opener.bind(plan["frames"])
        native.read_context(tasks[0], opener=opener)
        counts.append(len(server.calls))
        assert opener.stats["cache_hits"] == 0
        opener.close()
        assert opener.size == 0 and not opener.cache
    assert counts[0] == counts[1] > 0


@pytest.mark.parametrize(
    "kind", ["range", "length", "encoding", "status", "redirect", "body"]
)
def test_bad_responses_never_cached(bundle, tmp_path, kind):
    plan, options, tasks = prepared(bundle, tmp_path)

    def alter(response, count):
        if kind == "range":
            response.headers["Content-Range"] = "wrong"
        if kind == "length":
            response.headers["Content-Length"] = "1"
        if kind == "encoding":
            response.headers["Content-Encoding"] = "gzip"
        if kind == "status":
            response.status = 200
        if kind == "redirect":
            response.url += "?redirect"
        if kind == "body":
            response.truncate(1)

    server = FixtureServer(bundle[-1], alter)
    opener = CachedOpener(options["cache_bytes"], server)
    opener.bind(plan["frames"])
    with pytest.raises(native.RangeTransportError if kind == "body" else ValueError):
        native.read_context(tasks[0], opener=opener)
    assert not opener.cache


def test_same_url_changed_frozen_metadata_rejected(bundle, tmp_path):
    plan, options, _ = prepared(bundle, tmp_path)
    opener = CachedOpener(options["cache_bytes"], FixtureServer(bundle[-1]))
    opener.bind(plan["frames"])
    with pytest.raises(ValueError, match="metadata changed"):
        opener.bind([{**plan["frames"][0], "size_bytes": 1}])


def test_bounds_ifmatch_and_lru(bundle, tmp_path):
    plan, options, _ = prepared(bundle, tmp_path)
    frame = plan["frames"][0]
    server = FixtureServer(bundle[-1])
    opener = CachedOpener(8, server)
    opener.bind([frame])

    def request(start, end, extra=None):
        return Request(
            frame["url"],
            headers={
                "Range": f"bytes={start}-{end}",
                "Accept-Encoding": "identity",
                **(extra or {}),
            },
        )

    with pytest.raises(ValueError, match="outside"):
        opener.open(request(0, frame["size_bytes"]), 1)
    opener.open(request(0, 7), 1).close()
    opener.open(request(0, 7), 1).close()
    assert len(server.calls) == 1
    with pytest.raises(ValueError, match="validator"):
        opener.open(request(0, 7, {"If-Match": "wrong"}), 1)
    opener.open(request(8, 15), 1).close()
    assert opener.size == 8 and len(opener.cache) == 1
    opener.open(request(0, 7), 1).close()
    assert len(server.calls) == 3


def test_cross_context_validator_change_rejected(bundle, tmp_path):
    plan, options, _ = prepared(bundle, tmp_path)
    frame = plan["frames"][0]

    def alter(response, count):
        response.headers["ETag"] = str(count)

    opener = CachedOpener(8, FixtureServer(bundle[-1], alter))
    opener.bind([frame])
    for start in [0, 8]:
        req = Request(
            frame["url"],
            headers={
                "Range": f"bytes={start}-{start + 7}",
                "Accept-Encoding": "identity",
            },
        )
        if start == 0:
            opener.open(req, 1).close()
        else:
            with pytest.raises(ValueError, match="across contexts"):
                opener.open(req, 1)


def test_native_budget_still_applies_on_cache_hits(bundle, tmp_path):
    plan, options, tasks = prepared(bundle, tmp_path)
    opener = CachedOpener(options["cache_bytes"], FixtureServer(bundle[-1]))
    opener.bind(plan["frames"])
    native.read_context(tasks[0], opener=opener)
    row, frames, rate, release, opts = tasks[0]
    with pytest.raises(ValueError, match="budget"):
        native.read_context(
            (row, frames, rate, release, {**opts, "max_requests_per_frame_context": 1}),
            opener=opener,
        )


def test_persistent_tls_connection_reused_no_hidden_retry(monkeypatch):
    from src.dante_workflow import cached_native_transport_v2 as module

    connections = []

    class Socket:
        def settimeout(self, value):
            pass

    class Connection:
        def __init__(self, *args, **kwargs):
            assert kwargs["context"].verify_mode == __import__("ssl").CERT_REQUIRED
            assert kwargs["context"].check_hostname
            self.sock, self.calls, self.closed = Socket(), 0, False
            connections.append(self)

        def request(self, method, path, headers):
            assert method == "GET" and headers["Range"] == "bytes=0-7"
            self.calls += 1

        def getresponse(self):
            from tests.test_dante_a1_selective_inputs import Response

            response = Response(b"12345678", {"Content-Length": "8"}, "unused")
            response.reason = "Partial Content"
            return response

        def close(self):
            self.closed = True

    monkeypatch.setattr(module.http.client, "HTTPSConnection", Connection)
    backend = PersistentHTTPS()
    req = Request("https://gwosc.org/a", headers={"Range": "bytes=0-7"})
    assert backend.open(req, 30).read() == b"12345678"
    assert backend.open(req, 30).read() == b"12345678"
    assert len(connections) == 1 and connections[0].calls == 2

    def error():
        raise ConnectionResetError("fixture")

    connections[0].getresponse = error
    with pytest.raises(ConnectionResetError):
        backend.open(req, 30)
    assert connections[0].calls == 3 and connections[0].closed
    assert backend.connection is None


def test_proxy_configuration_retains_standard_secure_backend(monkeypatch):
    from src.dante_workflow import cached_native_transport_v2 as module

    sentinel = object()
    monkeypatch.setattr(module, "getproxies", lambda: {"https": "present"})
    monkeypatch.setattr(module, "build_opener", lambda *args: sentinel)
    assert CachedOpener(8).backend is sentinel


def test_real_spawn_order_and_exact_cache_replay(bundle, tmp_path):
    plan, options, tasks = prepared(bundle, tmp_path)
    selected = []
    for task in tasks:
        row, frames, rate, release, opts = task
        selected.append(
            (
                row,
                [{**f, "fixture_path": str(bundle[-1][f["url"]])} for f in frames],
                rate,
                release,
                opts,
            )
        )
    expected = [
        native.read_context(t, opener=FixtureServer(bundle[-1])) for t in selected
    ]
    actual = list(native._results(selected, 2, reader=spawned_cached_fixture))
    for (a, ar), (b, br) in zip(expected, actual, strict=True):
        assert a.tobytes() == b.tobytes() and ar == br


@pytest.mark.parametrize("kind", ["dns", "tls"])
def test_persistent_dns_tls_keep_urllib_retry_classification(monkeypatch, kind):
    import socket
    import ssl
    from urllib.error import URLError
    from src.dante_workflow import cached_native_transport_v2 as module

    reason = (
        socket.gaierror("fixture DNS") if kind == "dns" else ssl.SSLError("fixture TLS")
    )

    class FailedConnection:
        sock = None

        def __init__(self, *args, **kwargs):
            pass

        def request(self, *args, **kwargs):
            raise reason

        def close(self):
            pass

    monkeypatch.setattr(module.http.client, "HTTPSConnection", FailedConnection)
    backend = PersistentHTTPS()
    with pytest.raises(URLError) as exc:
        backend.open(Request("https://gwosc.org/a", headers={"Range": "bytes=0-7"}), 30)
    assert exc.value.reason is reason
    assert isinstance(exc.value.reason, ssl.SSLError) == (kind == "tls")
    assert backend.connection is None
