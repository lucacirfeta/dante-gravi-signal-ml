"""Selective transport fixtures only; no public download or science qualification."""

from dataclasses import replace
import io
import json
from pathlib import Path
import re
import pickle
import ssl
from types import SimpleNamespace
from urllib.error import HTTPError, URLError

import h5py
import numpy as np
import pytest

from tests.test_dante_a1_inputs import bundle as bundle  # fixture
from tests.test_dante_a1_inputs import abundant, make_catalogue
from src.dante_workflow import a1_inputs as legacy
from src.dante_workflow import a1_selective_inputs as s
from src.dante_workflow.adapters import AdapterError, WorkflowPaths, build_adapter
from src.dante_workflow.calibration_recovery import file_hashes, sealed
from src.dante_workflow.schema import load_workflow_spec

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/dante_workflow_a1_selective_inputs_v2.json"


class Response(io.BytesIO):
    def __init__(self, body, headers, url, status=206):
        super().__init__(body)
        self.headers, self.url, self.status = headers, url, status
        self.read_calls = 0

    def geturl(self):
        return self.url

    def read(self, size=-1):
        self.read_calls += 1
        return super().read(size)


class FixtureServer:
    def __init__(self, paths, alter=None):
        self.bodies = {url: path.read_bytes() for url, path in paths.items()}
        self.calls, self.responses = [], []
        self.alter = alter

    def open(self, request, timeout):
        url = request.full_url
        start, end = map(
            int,
            re.fullmatch(r"bytes=(\d+)-(\d+)", request.get_header("Range")).groups(),
        )
        self.calls.append((url, start, end))
        data = self.bodies[url]
        response = Response(
            data[start : end + 1],
            {
                "Content-Range": f"bytes {start}-{end}/{len(data)}",
                "Content-Length": str(end - start + 1),
            },
            url,
        )
        if self.alter:
            self.alter(response, len(self.calls))
        self.responses.append(response)
        return response


def setup(bundle, tmp_path):
    catalogue, plan = make_catalogue(bundle, tmp_path)
    contract = dict(s.load_transport(ROOT))
    contract.pop("digest")
    contract["catalogue_plan_sha256"] = legacy._sha(catalogue / "plan.json")
    contract["operational"] = {**contract["operational"], "workers": 1}
    return catalogue, plan, sealed(contract)


def fixture_results(server):
    return lambda tasks, workers: (
        s.read_context(task, opener=server) for task in tasks
    )


def spawned_fixture_reader(task):
    paths = {frame["url"]: Path(frame["fixture_path"]) for frame in task[1]}
    return s.read_context(task, opener=FixtureServer(paths))


class ErrorServer:
    def __init__(self, path, status, failures):
        self.stream = path.open("rb")
        self.status, self.failures, self.calls = status, failures, 0

    def open(self, request, timeout):
        self.calls += 1
        if self.calls <= self.failures:
            raise HTTPError(
                request.full_url, self.status, "fixture proxy error", {}, self.stream
            )
        raise AssertionError("no unexpected extra request")


def spawned_http_failure(task):
    frame, release, options, path = task
    with s.RangeFile(
        frame, release, options, opener=ErrorServer(Path(path), 404, 1)
    ) as reader:
        return reader.read(8)


def test_http_error_crosses_real_spawned_pool_without_pickle_mask(bundle, tmp_path):
    _, plan, contract = setup(bundle, tmp_path)
    frame = plan["frames"][0]
    task = (
        frame,
        plan["release"],
        contract["operational"],
        str(bundle[-1][frame["url"]]),
    )
    with pytest.raises(s.RangeTransportError, match="HTTP 404.*attempts=1"):
        list(s._results([task], 2, reader=spawned_http_failure))


@pytest.mark.parametrize("status", [408, 429, 500, 502, 503, 504])
def test_transient_http_retry_same_range_then_exact_bytes(
    bundle, tmp_path, monkeypatch, status
):
    _, plan, contract = setup(bundle, tmp_path)
    frame = plan["frames"][0]
    fixture = FixtureServer(bundle[-1])
    calls, errors = [], []
    sleeps = []
    monkeypatch.setattr(s.time, "sleep", sleeps.append)

    class RecoveringServer:
        def open(self, request, timeout):
            calls.append((request.full_url, request.get_header("Range")))
            if len(calls) == 1:
                stream = bundle[-1][frame["url"]].open("rb")
                errors.append(stream)
                raise HTTPError(request.full_url, status, "temporary", {}, stream)
            return fixture.open(request, timeout)

    with s.RangeFile(
        frame, plan["release"], contract["operational"], opener=RecoveringServer()
    ) as reader:
        assert reader.read(8) == fixture.bodies[frame["url"]][:8]
        assert calls[0] == calls[1]
        assert reader.request_count == 2
        assert len(reader.receipt()["ranges"]) == 1
        assert reader.receipt()["transferred_bytes"] == min(
            contract["operational"]["read_ahead_bytes"],
            len(fixture.bodies[frame["url"]]),
        )
    assert errors[0].closed
    assert sleeps == [contract["operational"]["retry_backoff_ms"] / 1000]


@pytest.mark.parametrize("status", [301, 400, 401, 403, 404, 412, 416])
def test_nontransient_http_not_retried_and_exception_picklable(
    bundle, tmp_path, monkeypatch, status
):
    _, plan, contract = setup(bundle, tmp_path)
    frame = plan["frames"][0]
    server = ErrorServer(bundle[-1][frame["url"]], status, 1)
    monkeypatch.setattr(s.time, "sleep", lambda _: pytest.fail("no backoff"))
    with s.RangeFile(
        frame, plan["release"], contract["operational"], opener=server
    ) as reader:
        with pytest.raises(s.RangeTransportError) as caught:
            reader.read(8)
        assert str(pickle.loads(pickle.dumps(caught.value))) == str(caught.value)
        assert server.calls == 1 and server.stream.closed


def test_exhaustion_counts_all_attempts_and_preserves_failure_no_summary(
    bundle, tmp_path, monkeypatch
):
    catalogue, plan, contract = setup(bundle, tmp_path)
    frame = s._tasks(plan, contract["operational"])[0][1][0]
    server = ErrorServer(bundle[-1][frame["url"]], 502, 100)
    monkeypatch.setattr(s.time, "sleep", lambda _: None)
    work = tmp_path / "failed_v2"
    with pytest.raises(s.RangeTransportError, match="HTTP 502.*attempts=4"):
        s.acquire(
            bundle[0],
            bundle[1],
            catalogue,
            contract,
            work,
            results=fixture_results(server),
            disk_usage=abundant,
        )
    assert server.calls == contract["operational"]["request_attempts"]
    assert json.loads((work / "failure.json").read_text())["automatic_retry"] is False
    assert not (work / "controller.lock").exists()
    assert not (work / "summary.json").exists()


def test_failed_attempt_budget_refuses_another_request(bundle, tmp_path, monkeypatch):
    _, plan, contract = setup(bundle, tmp_path)
    frame = plan["frames"][0]
    options = {**contract["operational"], "max_requests_per_frame_context": 1}
    server = ErrorServer(bundle[-1][frame["url"]], 502, 100)
    monkeypatch.setattr(s.time, "sleep", lambda _: None)
    with s.RangeFile(frame, plan["release"], options, opener=server) as reader:
        with pytest.raises(s.RangeTransportError, match="attempt budget"):
            reader.read(8)
        assert server.calls == 1


def test_certificate_failure_never_retried(bundle, tmp_path, monkeypatch):
    _, plan, contract = setup(bundle, tmp_path)

    class CertificateServer:
        def open(self, request, timeout):
            raise URLError(ssl.SSLCertVerificationError("untrusted certificate"))

    monkeypatch.setattr(
        s.time, "sleep", lambda _: pytest.fail("no retry of TLS failure")
    )
    with s.RangeFile(
        plan["frames"][0],
        plan["release"],
        contract["operational"],
        opener=CertificateServer(),
    ) as reader:
        with pytest.raises(s.RangeTransportError, match="untrusted certificate"):
            reader.read(8)


def test_real_spawned_pool_preserves_native_results_and_order(bundle, tmp_path):
    _, plan, contract = setup(bundle, tmp_path)
    tasks = s._tasks(plan, contract["operational"])
    for task in tasks:
        for frame in task[1]:
            frame["fixture_path"] = str(bundle[-1][frame["url"]])
    direct = [spawned_fixture_reader(task) for task in tasks]
    parallel = list(s._results(tasks, 2, reader=spawned_fixture_reader))
    assert len(parallel) == len(direct)
    for (expected, source), (observed, replay) in zip(direct, parallel, strict=True):
        assert np.array_equal(expected, observed)
        assert source == replay


@pytest.mark.parametrize("kind", ["channel", "rate", "detector", "nonfinite", "dtype"])
def test_native_metadata_and_finite_guards_retained(bundle, tmp_path, kind):
    method, _, _, checksums, paths = bundle
    path = next(iter(paths.values()))
    with h5py.File(path, "r+") as handle:
        if kind == "channel":
            del handle["strain/GWOSCmeta"]
            handle.create_dataset("strain/GWOSCmeta", data=b"GWOSC-4KHZ_R1_STRAIN")
        elif kind == "rate":
            handle["strain/Strain"].attrs["Xspacing"] *= 2
        elif kind == "detector":
            del handle["meta/Detector"]
            handle.create_dataset("meta/Detector", data=b"L1")
        elif kind == "nonfinite":
            handle["strain/Strain"][8 * method.rate] = np.nan
        else:
            attrs = dict(handle["strain/Strain"].attrs)
            values = handle["strain/Strain"][:].astype(np.float32)
            del handle["strain/Strain"]
            handle.create_dataset("strain/Strain", data=values).attrs.update(attrs)
    checksums[path.name] = file_hashes(path)[1]
    _, plan, contract = setup(bundle, tmp_path)
    with pytest.raises(ValueError, match="channel|grid|nonfinite"):
        s.read_context(
            s._tasks(plan, contract["operational"])[0], opener=FixtureServer(paths)
        )


def test_contract_pins_and_distinct_integrity_scope():
    contract = s.load_transport(ROOT)
    assert contract["whole_file_md5_verified"] is False
    assert contract["fresh_replay"] == "all_contexts_exact_float64"
    assert contract["source_pins"] == s.source_pins(ROOT)


def test_buffered_range_reader_caches_no_full_get(bundle, tmp_path):
    _, plan, contract = setup(bundle, tmp_path)
    server = FixtureServer(bundle[-1])
    frame = plan["frames"][0]
    with s.RangeFile(
        frame, plan["release"], contract["operational"], opener=server
    ) as reader:
        assert reader.read(8) == server.bodies[frame["url"]][:8]
        reader.seek(0)
        assert reader.read(16) == server.bodies[frame["url"]][:16]
        assert len(server.calls) == 1
        assert reader.receipt()["whole_file_md5_verified"] is False
        reader.seek(frame["size_bytes"])
        assert reader.read(8) == b""
        with pytest.raises(ValueError, match="negative"):
            reader.seek(-1)


@pytest.mark.parametrize(
    "bad", ["status", "redirect", "range", "length", "encoding", "short", "long"]
)
def test_malformed_http_refused_without_full_body_fallback(bundle, tmp_path, bad):
    _, plan, contract = setup(bundle, tmp_path)

    def alter(response, _):
        if bad == "status":
            response.status = 200
        elif bad == "redirect":
            response.url = "https://example.org/other"
        elif bad == "range":
            response.headers["Content-Range"] = "bytes 1-2/3"
        elif bad == "length":
            response.headers["Content-Length"] = "1"
        elif bad == "encoding":
            response.headers["Content-Encoding"] = "gzip"
        elif bad == "short":
            response.truncate(3)
        else:
            response.seek(0, 2)
            response.write(b"x")
            response.seek(0)

    server = FixtureServer(bundle[-1], alter)
    with s.RangeFile(
        plan["frames"][0], plan["release"], contract["operational"], opener=server
    ) as reader:
        with pytest.raises(ValueError):
            reader.read(8)
    assert len(server.calls) == 1
    if bad not in {"short", "long"}:
        assert server.responses[0].read_calls == 0


def test_changed_object_validators_refused(bundle, tmp_path):
    _, plan, contract = setup(bundle, tmp_path)
    server = FixtureServer(bundle[-1], lambda r, n: r.headers.update(ETag=str(n)))
    with s.RangeFile(
        plan["frames"][0], plan["release"], contract["operational"], opener=server
    ) as reader:
        reader.read(8)
        reader.seek(contract["operational"]["read_ahead_bytes"])
        with pytest.raises(ValueError, match="validators"):
            reader.read(8)


@pytest.mark.parametrize("budget", ["bytes", "requests", "whole_read"])
def test_bounds_fail_closed_no_fallback(bundle, tmp_path, budget):
    _, plan, contract = setup(bundle, tmp_path)
    options = dict(contract["operational"])
    options["max_bytes_per_frame_context"] = options["read_ahead_bytes"]
    options["max_requests_per_frame_context"] = 1
    server = FixtureServer(bundle[-1])
    with s.RangeFile(
        plan["frames"][0], plan["release"], options, opener=server
    ) as reader:
        if budget == "whole_read":
            with pytest.raises(ValueError, match="full-file"):
                reader.read()
            assert not server.calls
        else:
            reader.read(8)
            reader.seek(options["read_ahead_bytes"])
            with pytest.raises(ValueError, match="budget"):
                reader.read(8)
            assert len(server.calls) == 1


def test_h1_l1_exact_unchanged_native_primitive(bundle, tmp_path):
    _, plan, contract = setup(bundle, tmp_path)
    server = FixtureServer(bundle[-1])
    tasks = s._tasks(plan, contract["operational"])
    for task in tasks:
        values, transport = s.read_context(task, opener=server)
        expected = legacy._context(
            bundle[0], task[0], {f["url"]: f for f in plan["frames"]}, bundle[-1]
        )
        assert np.array_equal(values, expected)
        assert values.dtype == np.float64 and values.shape == (40 * bundle[0].rate,)
        assert all(not row["whole_file_md5_verified"] for row in transport)
    assert len(server.calls) < 30


def test_cross_frame_context_exact_no_gap_or_reselection(bundle, tmp_path):
    method, cohort, snapshots, checksums, paths = bundle
    original_url = snapshots["H1_files"]["strain"][0]["url"]
    original = snapshots["H1_files"]["strain"].pop()
    path = paths.pop(original_url)
    checksums.pop(path.name)
    with h5py.File(path, "r") as handle:
        original_values = handle["strain/Strain"][:]
    start = original["GPSstart"]
    for part in range(2):
        begin = start + 32 * part
        name = f"H-H1_GWOSC_{method.contract['release']}-{begin}-32.hdf5"
        url = f"https://gwosc.org/archive/data/{method.contract['release']}/{begin}/{name}"
        target = tmp_path / name
        with h5py.File(target, "w") as handle:
            ds = handle.create_dataset(
                "strain/Strain",
                data=original_values[
                    part * 32 * method.rate : (part + 1) * 32 * method.rate
                ],
                chunks=(method.rate,),
                compression="gzip",
            )
            ds.attrs.update(Xstart=begin, Xspacing=1 / method.rate)
            for key, value in {
                "Detector": "H1",
                "GPSstart": begin,
                "Duration": 32,
            }.items():
                handle.create_dataset("meta/" + key, data=str(value).encode())
            handle.create_dataset("strain/GWOSCmeta", data=b"GWOSC-16KHZ_R1_STRAIN")
        paths[url] = target
        checksums[name] = file_hashes(target)[1]
        snapshots["H1_files"]["strain"].append(
            {**original, "GPSstart": begin, "duration": 32, "url": url}
        )
    _, plan, contract = setup(bundle, tmp_path)
    values, transport = s.read_context(
        s._tasks(plan, contract["operational"])[0], opener=FixtureServer(paths)
    )
    assert len(transport) == 2
    assert np.array_equal(values, original_values[4 * method.rate : 44 * method.rate])


def test_acquire_then_fresh_readonly_exact_verifier(bundle, tmp_path):
    catalogue, _, contract = setup(bundle, tmp_path)
    server = FixtureServer(bundle[-1])
    work = tmp_path / "selective"
    summary = s.acquire(
        bundle[0],
        bundle[1],
        catalogue,
        contract,
        work,
        results=fixture_results(server),
        disk_usage=abundant,
    )
    assert summary["whole_file_md5_verified"] is False
    before = {p.name: p.read_bytes() for p in work.iterdir()}
    fresh_server = FixtureServer(bundle[-1])
    verdict = s.verify(
        bundle[0],
        bundle[1],
        catalogue,
        contract,
        work,
        results=fixture_results(fresh_server),
    )
    assert verdict["status"] == "PASS_VERIFIED_A1_SELECTIVE_CONTEXT_REPLAY_ONLY"
    assert verdict["scientific_reference_verified"] is False
    assert fresh_server.calls
    assert before == {p.name: p.read_bytes() for p in work.iterdir()}
    with pytest.raises(FileExistsError):
        s.acquire(
            bundle[0],
            bundle[1],
            catalogue,
            contract,
            work,
            results=fixture_results(server),
            disk_usage=abundant,
        )


@pytest.mark.parametrize(
    "kind", ["context", "receipt", "failure", "lock", "partial", "extra", "fresh_bytes"]
)
def test_verifier_refuses_tamper_or_incomplete(bundle, tmp_path, kind):
    catalogue, _, contract = setup(bundle, tmp_path)
    server = FixtureServer(bundle[-1])
    work = tmp_path / "selective"
    s.acquire(
        bundle[0],
        bundle[1],
        catalogue,
        contract,
        work,
        results=fixture_results(server),
        disk_usage=abundant,
    )
    if kind == "context":
        (work / "context_000000.npy").write_bytes(b"changed")
    elif kind == "receipt":
        (work / "receipt_000000.json").write_text("{}")
    elif kind == "fresh_bytes":
        url = next(iter(server.bodies))
        body = bytearray(server.bodies[url])
        body[0] ^= 1
        server.bodies[url] = bytes(body)
    else:
        (
            work
            / {
                "failure": "failure.json",
                "lock": "controller.lock",
                "partial": "context.npy.partial",
                "extra": "unexpected.json",
            }[kind]
        ).write_text("evidence")
    with pytest.raises((ValueError, OSError)):
        s.verify(
            bundle[0],
            bundle[1],
            catalogue,
            contract,
            work,
            results=fixture_results(server),
        )


def test_interrupt_preserves_evidence_no_retry(bundle, tmp_path):
    catalogue, _, contract = setup(bundle, tmp_path)
    work = tmp_path / "selective"

    def interrupt(tasks, workers):
        yield s.read_context(tasks[0], opener=FixtureServer(bundle[-1]))
        raise KeyboardInterrupt("author stop")

    with pytest.raises(KeyboardInterrupt):
        s.acquire(
            bundle[0],
            bundle[1],
            catalogue,
            contract,
            work,
            results=interrupt,
            disk_usage=abundant,
        )
    assert (work / "context_000000.npy").exists()
    assert (
        json.loads((work / "failure.json").read_text())["type"] == "KeyboardInterrupt"
    )
    assert not (work / "controller.lock").exists()
    assert not (work / "summary.json").exists()


def test_shortage_before_network_and_directory(bundle, tmp_path):
    catalogue, _, contract = setup(bundle, tmp_path)
    work = tmp_path / "selective"
    with pytest.raises(ValueError, match="BLOCKED_STORAGE"):
        s.acquire(
            bundle[0],
            bundle[1],
            catalogue,
            contract,
            work,
            results=lambda *_: pytest.fail("no GET"),
            disk_usage=lambda _: SimpleNamespace(free=1),
        )
    assert not work.exists()


def test_contract_catalogue_binding_refuses_before_fetch(bundle, tmp_path):
    catalogue, _, contract = setup(bundle, tmp_path)
    body = dict(contract)
    body.pop("digest")
    body["catalogue_plan_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="catalogue"):
        s.acquire(
            bundle[0],
            bundle[1],
            catalogue,
            sealed(body),
            tmp_path / "selective",
            results=lambda *_: pytest.fail("no GET"),
            disk_usage=abundant,
        )


def test_optin_common_adapter_no_default_promotion(tmp_path):
    spec = load_workflow_spec(CONFIG, root=ROOT)
    adapter = build_adapter(spec, python_executable="/science/bin/python")
    assert spec.topological_stage_names() == ("INPUT_ACQUIRE",)
    paths = WorkflowPaths(ROOT, tmp_path / "raw", tmp_path / "cache")
    assert adapter.build_command("INPUT_ACQUIRE", "run", paths).argv[:4] == (
        "/science/bin/python",
        "scripts/run_dante_a1_selective_inputs.py",
        "--stage",
        "acquire-selective",
    )
    adapter.build_command("INPUT_ACQUIRE", "verify", paths)
    with pytest.raises(AdapterError):
        adapter.build_command("SCAN", "run", paths)
    for altered in (
        replace(spec, graph_profile=replace(spec.graph_profile, observing_run="O4b")),
        replace(spec, graph_profile=replace(spec.graph_profile, detectors=("V1",))),
    ):
        with pytest.raises(AdapterError):
            build_adapter(altered)
    registry = json.loads((ROOT / "config/dante_workflow_runs_v1.json").read_text())
    assert all(
        row["workflow_contract"] is None
        or row["workflow_contract"]["path"] != str(CONFIG.relative_to(ROOT))
        for row in registry["runs"]
    )
